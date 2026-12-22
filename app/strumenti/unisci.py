"""Unisce più PDF (e immagini) in un unico file, nell'ordine dell'elenco."""
import datetime

import pymupdf

from comune import IMMAGINI, PDF, aggiungi_immagine, apri_pdf, nome_libero
from strumenti import Strumento


def esegui(file, opzioni, ctx):
    unito = pymupdf.open()
    for i, f in enumerate(file):
        ctx.controlla()
        ctx.log(f"Aggiungo {f.name}")
        try:
            if f.suffix.lower() in IMMAGINI:
                aggiungi_immagine(unito, f)
            else:
                with apri_pdf(f) as doc:
                    unito.insert_pdf(doc)
        except Exception as e:
            raise ValueError(f"non riesco ad aggiungere {f.name}: {e}") from e
        ctx.avanzamento(i + 1, len(file))
    ora = datetime.datetime.now().strftime("%Y-%m-%d %H-%M")
    out = nome_libero(file[0].parent, f"PDF uniti {ora}", ".pdf")
    unito.save(out, garbage=3, deflate=True)
    ctx.log(f"Creato {out.name} ({unito.page_count} pagine)")
    return [out]


STRUMENTO = Strumento(
    nome="Unisci PDF",
    descrizione="Unisce più PDF in uno solo, nell'ordine che scegli",
    estensioni=PDF | IMMAGINI,
    esegui=esegui,
    ordinabile=True,
    minimo_file=2,
    nota="Si possono mettere anche delle immagini: diventano pagine A4.",
)
