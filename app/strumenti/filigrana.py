"""Mette una scritta o un logo su tutte le pagine di un PDF."""
import io
import math
from pathlib import Path

import pymupdf

from comune import IMMAGINI, PDF, apri_pdf, immagine_trasparente, leggi_pagine, metti_sopra, nome_libero
from lingua import Doppia, quante, t
from strumenti import Opzione, Strumento

CENTRO = Doppia("Al centro", "Centre")
RIPETUTA = Doppia("Ripetuta su tutta la pagina", "Repeated over the whole page")
POSIZIONI = {  # (orizzontale, verticale): 0 = sinistra o sopra, 1 = destra o sotto
    CENTRO: (.5, .5), RIPETUTA: None,
    Doppia("In alto a sinistra", "Top left"): (0, 0), Doppia("In alto al centro", "Top centre"): (.5, 0),
    Doppia("In alto a destra", "Top right"): (1, 0), Doppia("A sinistra", "Left"): (0, .5),
    Doppia("A destra", "Right"): (1, .5), Doppia("In basso a sinistra", "Bottom left"): (0, 1),
    Doppia("In basso al centro", "Bottom centre"): (.5, 1), Doppia("In basso a destra", "Bottom right"): (1, 1),
}
DIAGONALE = Doppia("In diagonale", "Diagonal")
DIREZIONI = {DIAGONALE: 45, Doppia("Diritta", "Straight"): 0}
MISURE = {  # quanta parte della pagina occupa: (scritta, immagine)
    Doppia("Piccola", "Small"): (.3, .2), Doppia("Media", "Medium"): (.55, .45), Doppia("Grande", "Large"): (.9, .8)}
COLORI = {
    Doppia("Grigio", "Grey"): (.45, .45, .45), Doppia("Nero", "Black"): (0, 0, 0), Doppia("Rosso", "Red"): (.8, .1, .1),
    Doppia("Blu", "Blue"): (.1, .3, .75), Doppia("Verde", "Green"): (.1, .5, .2)}
FORZE = {Doppia("Leggera", "Light"): .18, Doppia("Media", "Medium"): .35, Doppia("Forte", "Strong"): .65,
         Doppia("Piena", "Solid"): 1}
SOPRA = Doppia("Sopra il contenuto", "Over the content")
SOTTO = Doppia("Sotto il contenuto", "Under the content")
MARGINE = 24


class Segno:
    """La scritta o l'immagine, da disporre sulle pagine. Le misure sono quelle prima di girarla."""

    def __init__(self, opzioni):
        self.gradi = DIREZIONI[opzioni["direzione"]]
        self.forza = FORZE[opzioni["forza"]]
        self.colore = COLORI[opzioni["colore"]]
        self.testo, self.immagine = opzioni["testo"].strip(), None
        if opzioni.get("logo"):
            im = immagine_trasparente(Path(opzioni["logo"]))
            im.putalpha(im.getchannel("A").point(lambda v: round(v * self.forza)))
            self.larga, self.alta = im.size
            if self.gradi:
                im = im.rotate(self.gradi, resample=3, expand=True)
            buf = io.BytesIO()
            im.save(buf, "PNG")
            self.immagine = buf.getvalue()
        elif self.testo:
            self.font = pymupdf.Font("hebo")
            if not all(self.font.has_glyph(ord(c)) for c in self.testo):
                self.font = pymupdf.Font("cjk")  # quasi tutti gli alfabeti
            self.larga, self.alta = self.font.text_length(self.testo, 100), 74  # altezza delle maiuscole
        else:
            raise ValueError(t("scrivi il testo della filigrana, oppure scegli un'immagine",
                               "write the watermark text, or choose an image"))
        a = math.radians(self.gradi)
        self.ingombro = (self.larga * math.cos(a) + self.alta * math.sin(a),
                         self.larga * math.sin(a) + self.alta * math.cos(a))

    def foglio(self, larga, alta, posizione, misura):
        """Un PDF di una pagina, trasparente e grande come quella vera, con la sola filigrana."""
        parte = MISURE[misura][bool(self.immagine)]
        spazio_x, spazio_y = max(larga - 2 * MARGINE, larga * .5), max(alta - 2 * MARGINE, alta * .5)
        dove = POSIZIONI[posizione]
        if dove is None:
            parte *= .5
        scala = min(parte * spazio_x / self.ingombro[0], parte * spazio_y / self.ingombro[1])
        if not self.immagine:  # poche lettere non devono diventare enormi
            scala = min(scala, parte * .3 * min(larga, alta) / self.alta)
        w, h = self.ingombro[0] * scala, self.ingombro[1] * scala
        if dove is None:
            passo_x, passo_y = w * 1.35 + 12, h * (1.35 if self.gradi else 3) + 12
            centri = [(x * passo_x + (y % 2) * passo_x / 2, y * passo_y + h / 2)
                      for y in range(int(alta / passo_y) + 2) for x in range(int(larga / passo_x) + 2)]
        else:
            mx, my = (larga - spazio_x) / 2, (alta - spazio_y) / 2
            centri = [(mx + w / 2 + dove[0] * (spazio_x - w), my + h / 2 + dove[1] * (spazio_y - h))]
        doc = pymupdf.open()
        pagina = doc.new_page(width=larga, height=alta)
        disegno = 0
        for x, y in centri:
            if self.immagine:
                disegno = pagina.insert_image(pymupdf.Rect(x - w / 2, y - h / 2, x + w / 2, y + h / 2), xref=disegno,
                                              stream=None if disegno else self.immagine)
            else:
                penna = pymupdf.TextWriter(pagina.rect, opacity=self.forza, color=self.colore)
                penna.append((x - self.larga * scala / 2, y + self.alta * scala / 2), self.testo, font=self.font,
                             fontsize=100 * scala)
                penna.write_text(pagina, morph=(pymupdf.Point(x, y), pymupdf.Matrix(self.gradi)))
        return doc


def applica(doc, numeri, opzioni, ctx=None):
    """Mette la filigrana sulle pagine di doc indicate."""
    segno = Segno(opzioni)
    fogli = {}  # le pagine della stessa misura usano lo stesso disegno: il file resta leggero
    try:
        for i, n in enumerate(numeri, 1):
            pagina = doc[n]
            misura = round(pagina.rect.width, 1), round(pagina.rect.height, 1)
            if misura not in fogli:
                fogli[misura] = segno.foglio(*misura, opzioni["posizione"], opzioni["misura"])
            metti_sopra(pagina, pagina.rect, fogli[misura], sotto=opzioni["strato"] == SOTTO)
            if ctx:
                ctx.controlla()
                ctx.avanzamento(i, len(numeri))
    finally:
        for f in fogli.values():
            f.close()


def anteprima(doc, n, lato, opzioni):
    """La pagina n come verrà, disegnata in un quadrato di lato punti. Il documento non cambia."""
    with pymupdf.open() as prova:
        prova.insert_pdf(doc, from_page=n, to_page=n)
        if n in leggi_pagine(opzioni["pagine"], doc.page_count):
            applica(prova, [0], opzioni)
        scala = lato / max(prova[0].rect.width, prova[0].rect.height)
        return prova[0].get_pixmap(matrix=pymupdf.Matrix(scala, scala), alpha=False)


def esegui(file, opzioni, ctx):
    creati = []
    for f in file:
        ctx.controlla()
        with apri_pdf(f) as doc:
            numeri = leggi_pagine(opzioni["pagine"], doc.page_count)
            applica(doc, numeri, opzioni, ctx)
            out = nome_libero(f.parent, t(f"{f.stem} (filigrana)", f"{f.stem} (watermark)"), ".pdf")
            doc.save(out, garbage=3, deflate=True)
        ctx.log(t(f"{f.name}: filigrana su {len(numeri)} pagine -> {out.name}",
                  f"{f.name}: watermark on {quante(len(numeri), 'page')} -> {out.name}"))
        creati.append(out)
    return creati


def schermata(app, padre, iniziali):
    from schermata_filigrana import SchermataFiligrana

    return SchermataFiligrana(app, padre, iniziali)


STRUMENTO = Strumento(
    nome=Doppia("Filigrana", "Watermark"),
    descrizione=Doppia("Mette una scritta o un logo su tutte le pagine", "Puts text or a logo on every page"),
    estensioni=PDF,
    esegui=esegui,
    opzioni=[
        Opzione("testo", Doppia("Scritta", "Text"), predefinito=Doppia("BOZZA", "DRAFT")),
        Opzione("logo", Doppia("Oppure un'immagine", "Or an image"), immagine=True),
        Opzione("posizione", Doppia("Posizione", "Position"), list(POSIZIONI), CENTRO),
        Opzione("direzione", Doppia("Direzione", "Direction"), list(DIREZIONI), DIAGONALE),
        Opzione("misura", Doppia("Grandezza", "Size"), list(MISURE), "Media"),
        Opzione("colore", Doppia("Colore della scritta", "Text colour"), list(COLORI), "Grigio"),
        Opzione("forza", Doppia("Intensità", "Strength"), list(FORZE), "Leggera"),
        Opzione("strato", Doppia("Livello", "Layer"), [SOPRA, SOTTO], SOPRA),
        Opzione("pagine", Doppia("Pagine (vuoto = tutte)", "Pages (empty = all)")),
    ],
    schermata=schermata,
)
