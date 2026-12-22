"""Crea un PDF da una serie di immagini (una per pagina A4)."""
import datetime

import pymupdf

from comune import IMMAGINI, aggiungi_immagine, nome_libero
from strumenti import Strumento


def esegui(file, opzioni, ctx):
    doc = pymupdf.open()
    for i, f in enumerate(file):
        ctx.controlla()
        try:
            aggiungi_immagine(doc, f)
            ctx.log(f"Pagina {doc.page_count}: {f.name}")
        except Exception as e:
            ctx.avviso(f"Saltata {f.name}: {e}")
        ctx.avanzamento(i + 1, len(file))
    if doc.page_count == 0:
        raise ValueError("nessuna immagine valida")
    ora = datetime.datetime.now().strftime("%Y-%m-%d %H-%M")
    out = nome_libero(file[0].parent, f"PDF da immagini {ora}", ".pdf")
    doc.save(out, garbage=3, deflate=True)
    ctx.log(f"Creato {out.name} ({doc.page_count} pagine)")
    return [out]


STRUMENTO = Strumento(
    nome="Immagini in PDF",
    descrizione="Mette foto e immagini in un PDF, una per pagina",
    estensioni=IMMAGINI,
    esegui=esegui,
    ordinabile=True,
    nota="Le foto vengono raddrizzate e messe su pagine A4. Formati: JPG, PNG, HEIC, TIFF...",
)
