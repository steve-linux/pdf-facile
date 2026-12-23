"""Crea un PDF da una serie di immagini (una per pagina A4)."""
import datetime

import pymupdf

from comune import IMMAGINI, aggiungi_immagine, nome_libero
from lingua import Doppia, quante, t
from strumenti import Strumento


def esegui(file, opzioni, ctx):
    doc = pymupdf.open()
    for i, f in enumerate(file):
        ctx.controlla()
        try:
            aggiungi_immagine(doc, f)
            ctx.log(t(f"Pagina {doc.page_count}: {f.name}", f"Page {doc.page_count}: {f.name}"))
        except Exception as e:
            ctx.avviso(t(f"Saltata {f.name}: {e}", f"Skipped {f.name}: {e}"))
        ctx.avanzamento(i + 1, len(file))
    if doc.page_count == 0:
        raise ValueError(t("nessuna immagine valida", "no valid images"))
    ora = datetime.datetime.now().strftime("%Y-%m-%d %H-%M")
    out = nome_libero(file[0].parent, t(f"PDF da immagini {ora}", f"PDF from images {ora}"), ".pdf")
    doc.save(out, garbage=3, deflate=True)
    ctx.log(t(f"Creato {out.name} ({doc.page_count} pagine)",
              f"Created {out.name} ({quante(doc.page_count, 'page')})"))
    return [out]


STRUMENTO = Strumento(
    nome=Doppia("Immagini in PDF", "Images to PDF"),
    descrizione=Doppia("Mette foto e immagini in un PDF, una per pagina",
                       "Puts photos and images into a PDF, one per page"),
    estensioni=IMMAGINI,
    esegui=esegui,
    ordinabile=True,
    nota=Doppia("Le foto vengono raddrizzate e messe su pagine A4. Formati: JPG, PNG, HEIC, TIFF...",
                "Photos are turned upright and placed on A4 pages. Formats: JPG, PNG, HEIC, TIFF..."),
)
