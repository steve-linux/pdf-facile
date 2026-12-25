"""Toglie i margini alle pagine di un PDF."""
import pymupdf
from PIL import Image, ImageChops

from comune import PDF, apri_pdf, nome_libero
from lingua import Doppia, quante, t
from strumenti import Strumento

INTERA = [0, 0, 1, 1]
MINIMO = 0.05  # il riquadro non può essere più piccolo di così


def cornice(pagina):
    """[sinistra, sopra, destra, sotto] di quello che c'è scritto, in parti della pagina come la si vede.
    None se la pagina è vuota."""
    scala = 400 / max(pagina.rect.width, pagina.rect.height)
    pix = pagina.get_pixmap(matrix=pymupdf.Matrix(scala, scala), colorspace=pymupdf.csGRAY, alpha=False)
    im = Image.frombytes("L", (pix.width, pix.height), pix.samples)
    angoli = [im.getpixel((x, y)) for x in (1, im.width - 2) for y in (1, im.height - 2)]
    carta = sorted(angoli)[2]  # le scansioni non hanno il foglio proprio bianco
    pieno = ImageChops.difference(im, Image.new("L", im.size, carta)).point(lambda v: 255 if v > 40 else 0).getbbox()
    if not pieno:
        return None
    aria = 6  # un po' di spazio attorno
    return [max(pieno[0] - aria, 0) / im.width, max(pieno[1] - aria, 0) / im.height,
            min(pieno[2] + aria, im.width) / im.width, min(pieno[3] + aria, im.height) / im.height]


def cornice_comune(cornici):
    """La più piccola che va bene per tutte le pagine, così restano tutte uguali."""
    cornici = [c for c in cornici if c]
    if not cornici:
        return None
    return [min(c[0] for c in cornici), min(c[1] for c in cornici), max(c[2] for c in cornici), max(c[3] for c in cornici)]


def ritaglia(pagina, tieni):
    giro = pagina.rotation
    larga, alta = pagina.rect.width, pagina.rect.height
    area = pymupdf.Rect(tieni[0] * larga, tieni[1] * alta, tieni[2] * larga, tieni[3] * alta) * pagina.derotation_matrix
    pagina.set_rotation(0)
    try:
        angolo = pagina.cropbox.tl
        pagina.set_cropbox((area + (angolo.x, angolo.y, angolo.x, angolo.y)) & pagina.cropbox)
    finally:
        pagina.set_rotation(giro)


def esegui(file, opzioni, ctx):
    """opzioni["riquadri"]: per ogni pagina quello che resta, [sinistra, sopra, destra, sotto] in parti
    della pagina come la si vede, da 0 a 1."""
    creati = []
    for i, f in enumerate(file):
        ctx.controlla()
        with apri_pdf(f) as doc:
            fatte = 0
            for n, tieni in enumerate(opzioni["riquadri"]):
                if list(tieni) != INTERA:
                    ritaglia(doc[n], tieni)
                    fatte += 1
            out = nome_libero(f.parent, t(f"{f.stem} (ritagliato)", f"{f.stem} (cropped)"), ".pdf")
            doc.save(out, garbage=3, deflate=True)
        ctx.log(t(f"{f.name}: ritagliate {fatte} pagine -> {out.name}",
                  f"{f.name}: cropped {quante(fatte, 'page')} -> {out.name}"))
        creati.append(out)
        ctx.avanzamento(i + 1, len(file))
    return creati


def schermata(app, padre, iniziali):
    from schermata_ritaglia import SchermataRitaglia

    return SchermataRitaglia(app, padre, iniziali)


STRUMENTO = Strumento(
    nome=Doppia("Ritaglia PDF", "Crop PDF"),
    descrizione=Doppia("Toglie i margini, da tutte le pagine o da una sola", "Removes the margins, from every page or just one"),
    estensioni=PDF,
    esegui=esegui,
    schermata=schermata,
)
