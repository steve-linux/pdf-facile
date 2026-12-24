"""Oscura dati riservati: cancella dal file quello che sta sotto i riquadri neri.

Non basta disegnare un rettangolo nero: il testo sotto si potrebbe ancora copiare. Per ogni pagina si tolgono
lettere, punti delle immagini e disegni; poi si controlla, e se qualcosa è rimasto la pagina diventa un'immagine.
Si tolgono anche i posti dove un PDF può ripetere quel testo senza farlo vedere (proprietà, allegati, commenti...).
"""
import io
import re
import unicodedata

import pymupdf
from PIL import Image, ImageChops, ImageDraw

from comune import PDF, apri_pdf, nome_libero
from lingua import Doppia, quante, t
from strumenti import Strumento

SOPRA, SOTTO = .75, .22   # quanto una lettera sta sopra e sotto la riga di base, in altezze del carattere
BASSE = set("acemnorsuvwxz.,;:-–_…·•")       # non arrivano in alto
SCENDONO = set("gjpqyçQ,;()[]{}|/\\_@$§µ")    # vanno sotto la riga di base
PUNTI = 200               # per pollice, quando la pagina diventa un'immagine
LEGGI = pymupdf.TEXT_PRESERVE_WHITESPACE | getattr(pymupdf, "TEXT_IGNORE_ACTUALTEXT", 0)
RIPETUTO = re.compile(rb"/(?:ActualText|Alt|E)\s*(?:\((?:\\.|[^\\()])*\)|<[0-9A-Fa-f\s]*>|\d+ \d+ R)", re.S)


# ---------------------------------------------------------------- le lettere della pagina
class Lettera:
    """Un segno con il posto che occupa davvero: quello dato dal PDF comprende anche lo spazio tra le righe."""

    def __init__(self, segno, riga, corpo):  # sono migliaia per pagina: solo numeri, niente Point e Rect
        self.c = segno["c"]
        self.x, self.y = segno["origin"]
        self.vx, self.vy = riga["dir"]
        self.corpo = corpo
        x0, y0, x1, y1 = segno["bbox"]
        self.larga = abs(self.vx) * (x1 - x0) if abs(self.vx) > abs(self.vy) else abs(self.vy) * (y1 - y0)

    def punto(self, avanti, su):
        """avanti: in parti della lettera; su: in altezze del carattere, dalla riga di base."""
        avanti, su = avanti * self.larga, su * self.corpo
        return self.x + self.vx * avanti + self.vy * su, self.y + self.vy * avanti - self.vx * su

    def area(self, sopra=SOPRA, sotto=SOTTO):
        ax, ay = self.punto(0, sopra)
        bx, by = self.punto(1, -sotto)
        return min(ax, bx), min(ay, by), max(ax, bx), max(ay, by)

    def dentro(self, aree):
        """True se il segno, com'è disegnato, tocca una delle aree."""
        x0, y0, x1, y1 = self.area(.56 if self.c in BASSE else .75, SOTTO if self.c in SCENDONO else .02)
        return any(x0 < a[2] and x1 > a[0] and y0 < a[3] and y1 > a[1] for a in aree)


def righe(pagina):
    """Le lettere, riga per riga, anche quelle invisibili delle scansioni ricercabili."""
    trovate = []
    for blocco in pagina.get_text("rawdict", flags=LEGGI)["blocks"]:
        for riga in blocco.get("lines", ()):
            trovate.append([Lettera(s, riga, tratto["size"]) for tratto in riga["spans"] for s in tratto["chars"]])
    return trovate


def _unisci(lettere):
    aree = list(zip(*(x.area() for x in lettere)))
    return min(aree[0]), min(aree[1]), max(aree[2]), max(aree[3])


def _in_parti(pagina, r):
    """Un rettangolo in parti della pagina come la si vede, un po' più largo; None se sta fuori."""
    r = (pymupdf.Rect(r) + (-1, 0, 1, 0)) * pagina.rotation_matrix & pagina.rect
    if r.is_empty:
        return None
    w, h = pagina.rect.width, pagina.rect.height
    return [r.x0 / w, r.y0 / h, r.x1 / w, r.y1 / h]


def parole(pagina):
    """Dove sono le parole, per coprirle con un clic."""
    trovate = []
    for riga in righe(pagina):
        parola = []
        for x in [*riga, None]:
            if x and not x.c.isspace():
                parola.append(x)
            elif parola:
                trovate.append(_in_parti(pagina, _unisci(parola)))
                parola = []
    return [p for p in trovate if p]


def _semplice(c):
    """Senza maiuscole né accenti: chi cerca "nicolo" trova anche "Nicolò"."""
    return unicodedata.normalize("NFKD", c.replace("’", "'")).lower()[:1] or c


def cerca(pagina, testo):
    """Le aree da coprire per far sparire testo dalla pagina, una per ogni riga che occupa."""
    numero = any(c.isdigit() for c in testo)  # IBAN, telefoni, carte: gli spazi possono stare ovunque
    voluto = "".join(_semplice(c) for c in ("" if numero else " ").join(testo.split()))
    if not voluto:
        return []
    segni = []  # (carattere, lettera, riga)
    for n, riga in enumerate(righe(pagina)):
        for x in riga:
            if not x.c.isspace():
                segni.append((_semplice(x.c), x, n))
            elif not numero and segni and segni[-1][0] != " ":
                segni.append((" ", None, n))
        if not numero and segni and segni[-1][0] != " ":
            segni.append((" ", None, n))
    tutto = "".join(s[0] for s in segni)
    aree, da = [], 0
    while (i := tutto.find(voluto, da)) >= 0:
        da = i + 1
        if i and not numero and voluto[0].isalpha() and tutto[i - 1].isalpha():  # "anna" non è in "condanna"
            continue
        da = i + len(voluto)
        per_riga = {}
        for _, x, n in segni[i:da]:
            if x:
                per_riga.setdefault(n, []).append(x)
        aree += [_in_parti(pagina, _unisci(g)) for g in per_riga.values()]
    return [a for a in aree if a]


# ---------------------------------------------------------------- cancellare
def _togli_lettere(pagina, aree):
    """Toglie le lettere toccate dai riquadri, e solo quelle: restituisce il testo tolto."""
    tolte = []
    lati = [tuple(a) for a in aree]
    for riga in righe(pagina):
        tratto = []
        for x in [*riga, None]:
            if x and x.dentro(lati):
                tratto.append(x)
            elif tratto:
                # un filo a mezza altezza: MuPDF toglie ogni lettera sfiorata, anche delle righe vicine
                a, b = tratto[0], tratto[-1]
                pagina.add_redact_annot(pymupdf.Quad(a.punto(.3, .32), b.punto(.7, .32), a.punto(.3, .26), b.punto(.7, .26)), fill=False)
                tolte.append("".join(x.c for x in tratto))
                tratto = []
    if tolte:
        pagina.apply_redactions(images=0, graphics=0, text=0)
    return tolte


def _togli_figure(pagina, aree):
    for a in aree:
        pagina.add_redact_annot(a, fill=False)
    pagina.apply_redactions(images=2, graphics=1, text=1)


def _bordi(r, largo):
    r = pymupdf.Rect(r)
    return [pymupdf.Rect(r.x0, y, r.x1, y) + (-largo, -largo, largo, largo) for y in (r.y0, r.y1)] + \
           [pymupdf.Rect(x, r.y0, x, r.y1) + (-largo, -largo, largo, largo) for x in (r.x0, r.x1)]


def _cornice(d):
    """True se il disegno è un riquadro con gli angoli tondi: tutti i suoi punti stanno lungo i lati."""
    r = pymupdf.Rect(d["rect"])
    corto = min(r.width, r.height)
    if 2 < corto < 12:  # potrebbe essere una lettera
        return False
    vicino = max(corto * .3, 2) if corto < 40 else 12
    for tipo, *dati in d["items"]:
        punti = [p for p in dati if isinstance(p, pymupdf.Point)]
        if any(min(p.x - r.x0, r.x1 - p.x, p.y - r.y0, r.y1 - p.y) > vicino for p in punti):
            return False
        if punti and (max if tipo == "c" else min)(max(p.x for p in punti) - min(p.x for p in punti),
                                                   max(p.y for p in punti) - min(p.y for p in punti)) > vicino:
            return False  # una curva lunga non è un angolo, e un lato non è storto
    return True


def _innocui(pagina, area):
    """I bordi di tabelle, sfondi e immagini dentro l'area. None se c'è un disegno che può dire qualcosa."""
    innocui = []
    for d in pagina.get_drawings():
        largo = (d.get("width") or 0) / 2 + 1
        if not (pymupdf.Rect(d["rect"]) + (-largo, -largo, largo, largo)).intersects(area):
            continue
        sfondo = len(d["items"]) <= 24 and _cornice(d)
        dentro = 0
        for tipo, *dati in d["items"]:
            if tipo in ("re", "qu"):
                forme, dritta = _bordi(dati[0] if tipo == "re" else dati[0].rect, largo), tipo == "re" or dati[0].is_rectangular
            else:
                punti = [p for p in dati if isinstance(p, pymupdf.Point)]
                r = pymupdf.Rect(min(p.x for p in punti), min(p.y for p in punti), max(p.x for p in punti), max(p.y for p in punti))
                forme, dritta = [r + (-largo, -largo, largo, largo)], tipo == "l" and min(r.width, r.height) < 1
            qui = [f for f in forme if f.intersects(area)]
            if qui:
                dentro += 1
                if dentro > 24 or not (dritta or sfondo):
                    return None
                innocui += qui
    for i in pagina.get_image_info():
        innocui += _bordi(i["bbox"], 1.5)
    return innocui


def _resta(pagina, aree):
    """True se nelle aree c'è ancora qualcosa: lettere, disegni o segni visibili."""
    lettere = [x for riga in righe(pagina) for x in riga if not x.c.isspace()]
    for a in aree:
        dentro = pymupdf.Rect(a) & pagina.rect
        if dentro.is_empty:
            continue
        if any(x.dentro([tuple(dentro)]) for x in lettere):
            return True
        innocui = _innocui(pagina, dentro)
        if innocui is None:
            return True
        if min(dentro.width, dentro.height) < 4:
            continue
        dentro += (1, 1, -1, -1)
        pix = pagina.get_pixmap(matrix=pymupdf.Matrix(2, 2), clip=dentro, colorspace=pymupdf.csGRAY, alpha=False)
        im = Image.frombytes("L", (pix.width, pix.height), pix.samples)
        buono = Image.new("L", im.size, 255)
        penna = ImageDraw.Draw(buono)
        for r in innocui:
            r = r * 2 - (pix.x, pix.y, pix.x, pix.y)
            penna.rectangle((r.x0 - 1, r.y0 - 1, r.x1 + 1, r.y1 + 1), fill=0)
        for passo in ((1, 0), (0, 1)):  # quanto cambia da un punto a quello accanto
            if im.width > 1 and im.height > 1:
                larga, alta = im.width - passo[0], im.height - passo[1]
                diverso = ImageChops.difference(im.crop((0, 0, larga, alta)), im.crop((*passo, *im.size)))
                if ImageChops.darker(diverso, buono.crop((0, 0, larga, alta))).getextrema()[1] > 20:
                    return True
    return False


def _in_immagine(doc, pagina, livelli):
    """La pagina diventa la sua fotografia: dentro non resta nient'altro."""
    doc.xref_set_key(doc.pdf_catalog(), "OCProperties", livelli)  # i livelli spenti non devono comparire
    with pymupdf.open("pdf", doc.tobytes()) as copia:
        pix = copia[pagina.number].get_pixmap(dpi=PUNTI, alpha=False)
    doc.xref_set_key(doc.pdf_catalog(), "OCProperties", "null")
    dati = min(pix.tobytes("png"), pix.tobytes("jpeg", jpg_quality=88), key=len)
    for chiave in ("Contents", "Annots", "Group", "Tabs"):
        doc.xref_set_key(pagina.xref, chiave, "null")
    doc.xref_set_key(pagina.xref, "Resources", "<<>>")
    pagina = doc.reload_page(pagina)
    pagina.insert_image(pagina.rect, stream=dati)
    return pagina


def _foto(pagina):
    """Larghezza e altezza delle immagini compresse come le foto."""
    return {i[2:4] for i in pagina.get_images() if i[8] in ("DCTDecode", "JPXDecode")}


def _rimpicciolisci(doc, pagina, foto):
    """Le foto e le scansioni toccate escono non compresse: tornano JPEG, come prima."""
    for xref in {i[0] for i in pagina.get_images() if i[2:4] in foto}:
        if doc.xref_get_key(xref, "Filter")[1] in ("/DCTDecode", "/JPXDecode") or doc.xref_get_key(xref, "BitsPerComponent")[1] != "8":
            continue
        pix = pymupdf.Pixmap(doc, xref)
        if pix.width * pix.height < 250_000:
            continue
        if pix.alpha or not pix.colorspace or pix.colorspace.n not in (1, 3):
            pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.Pixmap(pix, 0) if pix.alpha else pix)
        dati = pix.tobytes("jpeg", jpg_quality=88)
        doc.update_stream(xref, dati, compress=False)
        for chiave, valore in (("Filter", "/DCTDecode"), ("DecodeParms", "null"), ("Decode", "null"),
                               ("ColorSpace", "/DeviceRGB" if pix.n == 3 else "/DeviceGray")):
            doc.xref_set_key(xref, chiave, valore)


def oscura_pagina(doc, n, aree, livelli="null"):
    """(testo tolto, True se la pagina è diventata un'immagine). aree: in parti della pagina come la si vede."""
    pagina = doc[n]
    larga, alta = pagina.rect.width, pagina.rect.height
    aree = [pymupdf.Rect(a[0] * larga, a[1] * alta, a[2] * larga, a[3] * alta) * pagina.derotation_matrix for a in aree]
    giro = pagina.rotation
    pagina.set_rotation(0)
    foto = _foto(pagina)
    tolte = _togli_lettere(pagina, aree)
    _togli_figure(pagina, aree)
    _rimpicciolisci(doc, pagina, foto)
    resta = _resta(pagina, aree)
    forma = pagina.new_shape()
    for a in aree:
        forma.draw_rect(a)
    forma.finish(color=None, fill=(0, 0, 0))
    forma.commit()
    if resta:
        pagina = _in_immagine(doc, pagina, livelli)
    pagina.set_rotation(giro)
    return tolte, resta


# ---------------------------------------------------------------- il resto del file
def _togli_alternativo(doc):
    """Il testo alternativo, che i lettori di schermo leggono al posto di quello sulla pagina."""
    for pagina in doc:
        for x in {*pagina.get_contents(), *(f[0] for f in pagina.get_xobjects())}:
            dati = doc.xref_stream(x)
            if dati and (b"/ActualText" in dati or b"/Alt" in dati):
                doc.update_stream(x, RIPETUTO.sub(b"", dati))
    for x in range(1, doc.xref_length()):
        try:
            oggetto = doc.xref_object(x, compressed=True)
            if "/ActualText" in oggetto:
                doc.update_object(x, RIPETUTO.sub(b"", oggetto.encode()).decode())
        except Exception:  # un oggetto rovinato: il salvataggio lo lascia fuori
            continue


def _togli_ripetizioni(doc, tolte):
    """I posti del file dove quel testo può essere ripetuto senza che si veda."""
    doc.scrub(attached_files=True, clean_pages=False, embedded_files=True, hidden_text=False, javascript=True,
              metadata=True, redactions=False, remove_links=False, reset_fields=False, reset_responses=True,
              thumbnails=True, xml_metadata=True)
    radice = doc.pdf_catalog()
    for chiave in ("StructTreeRoot", "MarkInfo", "PieceInfo", "AcroForm", "AF", "OpenAction", "AA", "Names/EmbeddedFiles",
                   "Names/JavaScript"):
        if doc.xref_get_key(radice, chiave)[0] != "null":
            doc.xref_set_key(radice, chiave, "null")
    for pagina in doc:
        for chiave in ("PieceInfo", "Thumb", "AA", "StructParents", "Metadata"):
            doc.xref_set_key(pagina.xref, chiave, "null")
    _togli_alternativo(doc)
    indice = doc.get_toc(simple=False)
    segrete = {p.lower() for testo in tolte for p in re.findall(r"\w{3,}", testo)}
    if indice and segrete:
        def copri(m):
            return "█" * len(m[0]) if m[0].lower() in segrete else m[0]

        nuovo = [[v[0], re.sub(r"\w{3,}", copri, v[1]), *v[2:]] for v in indice]
        if nuovo != indice:
            doc.set_toc(nuovo)


def esegui(file, opzioni, ctx):
    """opzioni["posti"]: i riquadri, ognuno {"pagina": da 0, "area": [x0, y0, x1, y1] in parti della pagina
    come la si vede}."""
    creati = []
    aree = {}
    for p in opzioni["posti"]:
        aree.setdefault(p["pagina"], []).append(p["area"])
    for f in file:
        ctx.controlla()
        with apri_pdf(f) as doc:
            # campi e commenti diventano parte della pagina: si cancellano come il resto, e non lasciano copie
            doc.bake()
            _togli_alternativo(doc)  # altrimenti si leggerebbe quello, e non le lettere vere
            # anche i livelli spenti vanno cancellati: mentre si lavora sono tutti accesi
            radice = doc.pdf_catalog()
            livelli = doc.xref_get_key(radice, "OCProperties")[1]
            doc.xref_set_key(radice, "OCProperties", "null")
            with pymupdf.open("pdf", doc.tobytes()) as lavoro:
                tolte, immagini = [], []
                for i, (n, sue) in enumerate(sorted(aree.items())):
                    ctx.controlla()
                    testo, foto = oscura_pagina(lavoro, n, sue, livelli)
                    tolte += testo
                    if foto:
                        immagini.append(n + 1)
                    ctx.avanzamento(i + 1, len(aree) + 1)
                _togli_ripetizioni(lavoro, tolte)
                lavoro.xref_set_key(lavoro.pdf_catalog(), "OCProperties", livelli)
                out = nome_libero(f.parent, t(f"{f.stem} (oscurato)", f"{f.stem} (redacted)"), ".pdf")
                lavoro.save(out, garbage=4, deflate=True)
        if immagini:
            quali = ", ".join(map(str, immagini))
            ctx.avviso(t(f"Per cancellare davvero tutto, {'la pagina' if len(immagini) == 1 else 'le pagine'} {quali} "
                         f"{'è diventata' if len(immagini) == 1 else 'sono diventate'} un'immagine: lì il testo non si può più "
                         "selezionare.",
                         f"To really delete everything, page{'' if len(immagini) == 1 else 's'} {quali} became "
                         f"{'an image' if len(immagini) == 1 else 'images'}: the text there can no longer be selected."))
        ctx.log(t(f"{f.name}: oscurate {len(aree)} pagine -> {out.name}",
                  f"{f.name}: redacted {quante(len(aree), 'page')} -> {out.name}"))
        creati.append(out)
        ctx.avanzamento(1, 1)
    return creati


def schermata(app, padre, iniziali):
    from schermata_oscura import SchermataOscura

    return SchermataOscura(app, padre, iniziali)


STRUMENTO = Strumento(
    nome=Doppia("Oscura dati riservati", "Redact private data"),
    descrizione=Doppia("Copre di nero nomi e numeri e li cancella dal file", "Blacks out names and numbers and deletes them"),
    estensioni=PDF,
    esegui=esegui,
    schermata=schermata,
)
