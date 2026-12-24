"""Mette le pagine di un PDF in un altro ordine e toglie quelle che non servono."""
import pymupdf
from PIL import Image, ImageChops

from comune import PDF, apri_pdf, nome_libero
from lingua import Doppia, quante, t
from strumenti import Strumento


def bianca(pagina):
    """True se sulla pagina non c'è niente. Nel dubbio no: meglio una pagina bianca in più che una scritta in meno."""
    try:
        if pagina.first_widget:  # un campo da riempire non si vede, ma serve
            return False
        area = abs(pagina.rect)
        scansione = any(abs(pymupdf.Rect(i["bbox"]) & pagina.rect) > area / 4 for i in pagina.get_image_info())
        pymupdf.TOOLS.reset_mupdf_warnings()
        scala = (1700 if scansione else 850) / max(pagina.rect.width, pagina.rect.height)
        pix = pagina.get_pixmap(matrix=pymupdf.Matrix(scala, scala), colorspace=pymupdf.csGRAY, alpha=False)
        if pymupdf.TOOLS.mupdf_warnings():  # c'è qualcosa che non si riesce a disegnare
            return False
    except Exception:
        return False
    im = Image.frombytes("L", (pix.width, pix.height), pix.samples)
    if not scansione:
        basso, alto = im.getextrema()
        return alto - basso <= 8
    # una scansione ha polvere, ombre e carta non proprio bianca. Dal bordo si toglie il segno del coperchio
    lato = round(max(im.size) * .025)
    im = im.crop((lato, lato, im.width - lato, im.height - lato))
    carta = im.reduce(48)
    basso, alto = carta.getextrema()
    if alto < 150 or alto - basso > 60:  # troppo scura o troppo diversa da un punto all'altro: c'è qualcosa
        return False
    scuro = ImageChops.subtract(carta.resize(im.size, Image.Resampling.BILINEAR), im).point(lambda v: 255 if v > 30 else 0)
    # un granello di polvere è fatto di pochi punti: anche un piccolo numero di pagina, in un quadretto di 3 mm, ne ha di più
    for x, y in ((0, 0), (8, 8), (8, 0), (0, 8)):
        if scuro.crop((x, y, *im.size)).reduce(16).getextrema()[1] > 255 * 22 / 256:
            return False
    return True


def esegui(file, opzioni, ctx):
    """opzioni["pagine"]: gli indici, da 0, delle pagine che restano, nell'ordine voluto."""
    pagine = list(opzioni["pagine"])
    creati = []
    for i, f in enumerate(file):
        ctx.controlla()
        with apri_pdf(f) as doc:
            tolte = doc.page_count - len(pagine)
            doc.select(pagine)  # segnalibri e collegamenti seguono le loro pagine
            out = nome_libero(f.parent, t(f"{f.stem} (organizzato)", f"{f.stem} (organized)"), ".pdf")
            doc.save(out, garbage=3, deflate=True)
        ctx.log(t(f"{f.name}: {len(pagine)} pagine, {tolte} tolte -> {out.name}",
                  f"{f.name}: {quante(len(pagine), 'page')}, {tolte} removed -> {out.name}"))
        creati.append(out)
        ctx.avanzamento(i + 1, len(file))
    return creati


def schermata(app, padre, iniziali):
    from schermata_organizza import SchermataOrganizza

    return SchermataOrganizza(app, padre, iniziali)


STRUMENTO = Strumento(
    nome=Doppia("Organizza pagine", "Organize pages"),
    descrizione=Doppia("Sposta le pagine ed elimina quelle che non servono", "Moves pages and deletes the ones you don't need"),
    estensioni=PDF,
    esegui=esegui,
    schermata=schermata,
)
