"""Salva ogni pagina del PDF come immagine."""
from comune import PDF, apri_pdf, cartella_risultati, leggi_pagine
from lingua import Doppia, quante, t
from strumenti import Opzione, Strumento

QUALITA = {Doppia("Normale (150 dpi)", "Normal (150 dpi)"): 150, Doppia("Alta (300 dpi)", "High (300 dpi)"): 300}
FORMATI = {Doppia("JPG (più leggero)", "JPG (smaller)"): "jpg", Doppia("PNG (senza perdita)", "PNG (lossless)"): "png"}


def esegui(file, opzioni, ctx):
    dpi = QUALITA[opzioni["qualita"]]
    estensione = FORMATI[opzioni["formato"]]
    creati = []
    for i, f in enumerate(file):
        ctx.controlla()
        with apri_pdf(f) as doc:
            pagine = leggi_pagine(opzioni["pagine"], doc.page_count)
            cifre = len(str(doc.page_count))
            with cartella_risultati(f.parent, t(f"{f.stem} - immagini", f"{f.stem} - images")) as cartella:
                for n, p in enumerate(pagine, 1):
                    ctx.controlla()
                    pix = doc[p].get_pixmap(dpi=dpi)
                    destinazione = cartella / f"{f.stem} - {t('pagina', 'page')} {p + 1:0{cifre}d}.{estensione}"
                    if estensione == "jpg":
                        pix.save(destinazione, jpg_quality=90)
                    else:
                        pix.save(destinazione)
                    ctx.avanzamento(i + n / len(pagine), len(file))
        ctx.log(t(f"{f.name}: {len(pagine)} immagini nella cartella \"{cartella.name}\"",
                  f"{f.name}: {quante(len(pagine), 'image')} in the folder \"{cartella.name}\""))
        creati.append(cartella)
    return creati


STRUMENTO = Strumento(
    nome=Doppia("PDF in immagini", "PDF to images"),
    descrizione=Doppia("Salva ogni pagina come foto JPG o PNG", "Saves each page as a JPG or PNG picture"),
    estensioni=PDF,
    esegui=esegui,
    opzioni=[
        Opzione("formato", Doppia("Formato", "Format"), list(FORMATI), "JPG (più leggero)"),
        Opzione("qualita", Doppia("Qualità", "Quality"), list(QUALITA), "Normale (150 dpi)"),
        Opzione("pagine", Doppia("Pagine", "Pages"), None, "",
                Doppia("Esempio: 1-3   (vuoto = tutte)", "Example: 1-3   (empty = all)")),
    ],
)
