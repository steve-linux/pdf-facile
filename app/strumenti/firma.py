"""Mette sulle pagine una firma disegnata, scritta o presa da un'immagine.

È un segno sulla pagina, come una firma su un foglio scansionato: non è una firma digitale certificata.
"""
import io
from pathlib import Path

import pymupdf
from PIL import Image, ImageChops, ImageFilter

from comune import PDF, apri_pdf, immagine_trasparente, metti_sopra, nome_libero
from lingua import Doppia, quante, t
from strumenti import Strumento

CARATTERI = Path(__file__).resolve().parent.parent / "firme"
STILI = {  # nome a schermo: file del carattere, None = stampatello
    Doppia("Corsivo", "Script"): "dancing-script.ttf", Doppia("Elegante", "Elegant"): "great-vibes.ttf",
    Doppia("Fine", "Fine"): "sacramento.ttf", Doppia("A mano", "Handwritten"): "caveat.ttf",
    Doppia("Stampatello", "Plain"): None}
COLORI = {
    Doppia("Nero", "Black"): (.07, .07, .1), Doppia("Blu", "Blue"): (.08, .2, .6),
    Doppia("Rosso", "Red"): (.75, .1, .1), Doppia("Verde", "Green"): (.08, .42, .2)}


def _disegno(pagina, tratti, colore):
    """tratti: per ogni segno della penna i suoi punti [x, y], in parti della larghezza del riquadro."""
    larga = pagina.rect.width
    spessore = larga * .008
    forma = pagina.new_shape()
    for tratto in tratti:
        punti = [pymupdf.Point(x * larga, y * larga) for x, y in tratto]
        if len(punti) == 1:
            forma.draw_circle(punti[0], spessore * .7)
            forma.finish(color=None, fill=colore)
            continue
        # curve che passano a metà tra un punto e l'altro: la mano, non una spezzata
        prima = punti[0]
        for a, b in zip(punti[1:], punti[2:]):
            meta = (a + b) / 2
            forma.draw_bezier(prima, prima + (a - prima) * (2 / 3), meta + (a - meta) * (2 / 3), meta)
            prima = meta
        forma.draw_line(prima, punti[-1])
        forma.finish(color=colore, width=spessore, lineCap=1, lineJoin=1, closePath=False)
    forma.commit()


def _scritta(pagina, testo, stile, colore):
    file = STILI[stile]
    font = pymupdf.Font(fontfile=str(CARATTERI / file)) if file else pymupdf.Font("helv")
    mancano = [c for c in testo if not font.has_glyph(ord(c))]
    if mancano and file:
        raise ValueError(t(f"questo stile non ha il segno \"{mancano[0]}\": prova con Stampatello",
                           f"this style doesn't have the character \"{mancano[0]}\": try Plain"))
    if mancano:
        font = pymupdf.Font("cjk")
    corpo = min(60, 60 * (pagina.rect.width - 120) / font.text_length(testo, 60))
    penna = pymupdf.TextWriter(pagina.rect, color=colore)
    penna.append((60, pagina.rect.height / 2), testo, font=font, fontsize=corpo)
    penna.write_text(pagina)


def senza_carta(im):
    """Da una foto della firma toglie il foglio, anche se è in ombra: resta l'inchiostro."""
    pieno = Image.new("RGB", im.size, "white")
    pieno.paste(im, mask=im.getchannel("A"))
    piccola = pieno.resize([max(v // 8, 1) for v in im.size]).filter(ImageFilter.MaxFilter(9)).filter(
        ImageFilter.GaussianBlur(4))
    inchiostro = ImageChops.subtract(piccola.resize(im.size), pieno).split()
    forza = ImageChops.lighter(ImageChops.lighter(*inchiostro[:2]), inchiostro[2])
    pieno.putalpha(forza.point(lambda v: min(max(v - 28, 0) * 3, 255)))
    return pieno


def crea(firma):
    """La firma da sola: un PDF di una pagina, trasparente e senza spazio attorno.

    firma: {"tipo": "disegno", "tratti", "colore"}, {"tipo": "scritta", "testo", "stile", "colore"}
    oppure {"tipo": "immagine", "file", "carta": True se il foglio va tolto}.
    """
    doc = pymupdf.open()
    tipo = firma["tipo"]
    if tipo == "immagine":
        im = immagine_trasparente(Path(firma["file"]))
        if firma.get("carta"):
            im = senza_carta(im)
        pieno = im.getchannel("A").point(lambda v: 255 if v > 24 else 0).getbbox()
        if not pieno:
            raise ValueError(t("nell'immagine non vedo nessuna firma", "I can't see a signature in the image"))
        im = im.crop(pieno)
        buf = io.BytesIO()
        im.save(buf, "PNG")
        doc.new_page(width=im.width, height=im.height).insert_image(pymupdf.Rect(0, 0, *im.size), stream=buf.getvalue())
        return doc
    colore = COLORI[firma["colore"]]
    if tipo == "scritta":
        testo = " ".join(firma["testo"].split())
        if not testo:
            raise ValueError(t("scrivi il testo da mettere sulla pagina", "write the text to put on the page"))
        pagina = doc.new_page(width=2000, height=300)
        _scritta(pagina, testo, firma["stile"], colore)
    else:
        tratti = [tr for tr in firma["tratti"] if tr]
        if not tratti:
            raise ValueError(t("disegna prima la firma", "draw the signature first"))
        alta = max(y for tr in tratti for x, y in tr)
        pagina = doc.new_page(width=400, height=max(alta * 400, 10) + 10)
        _disegno(pagina, tratti, colore)
    # si toglie lo spazio vuoto attorno
    pix = pagina.get_pixmap(alpha=True)
    x0, y0, x1, y1 = Image.frombytes("RGBA", (pix.width, pix.height), pix.samples).getchannel("A").getbbox()
    area = pymupdf.Rect(x0 - 1, y0 - 1, x1 + 1, y1 + 1) & pagina.rect
    giusta = pymupdf.open()
    giusta.new_page(width=area.width, height=area.height).show_pdf_page(
        pymupdf.Rect(0, 0, area.width, area.height), doc, 0, clip=area)
    doc.close()
    return giusta


def immagine(firma, larga, alta=None):
    """(PNG trasparente che sta in larga x alta punti, altezza / larghezza): per vederla sulla pagina."""
    with crea(firma) as doc:
        r = doc[0].rect
        scala = min(larga / r.width, (alta or larga) / r.height)
        return doc[0].get_pixmap(matrix=pymupdf.Matrix(scala, scala), alpha=True).tobytes("png"), r.height / r.width


def esegui(file, opzioni, ctx):
    """opzioni["firme"]: le firme, come le vuole crea(); opzioni["posti"]: dove vanno, ognuno
    {"firma": quale, "pagina": da 0, "area": [x0, y0, x1, y1] in parti della pagina come la si vede}."""
    creati = []
    segni = {}
    try:
        for i, f in enumerate(file):
            ctx.controlla()
            with apri_pdf(f) as doc:
                for posto in opzioni["posti"]:
                    quale = posto["firma"]
                    if quale not in segni:
                        segni[quale] = crea(opzioni["firme"][quale])
                    pagina = doc[posto["pagina"]]
                    larga, alta = pagina.rect.width, pagina.rect.height
                    x0, y0, x1, y1 = posto["area"]
                    metti_sopra(pagina, (x0 * larga, y0 * alta, x1 * larga, y1 * alta), segni[quale])
                out = nome_libero(f.parent, t(f"{f.stem} (firmato)", f"{f.stem} (signed)"), ".pdf")
                doc.save(out, garbage=3, deflate=True)
            pagine = len({p["pagina"] for p in opzioni["posti"]})
            ctx.log(t(f"{f.name}: firmate {pagine} pagine -> {out.name}",
                      f"{f.name}: signed {quante(pagine, 'page')} -> {out.name}"))
            creati.append(out)
            ctx.avanzamento(i + 1, len(file))
    finally:
        for s in segni.values():
            s.close()
    return creati


def schermata(app, padre, iniziali):
    from schermata_firma import SchermataFirma

    return SchermataFirma(app, padre, iniziali)


STRUMENTO = Strumento(
    nome=Doppia("Firma PDF", "Sign PDF"),
    descrizione=Doppia("Disegni o scrivi la firma e la metti sulla pagina", "Draw or type your signature and put it on the page"),
    estensioni=PDF,
    esegui=esegui,
    schermata=schermata,
)
