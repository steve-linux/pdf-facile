"""Unisce più PDF (e immagini) in un unico file, nell'ordine dell'elenco."""
import datetime

import pymupdf

from comune import IMMAGINI, PDF, aggiungi_immagine, apri_pdf, nome_libero
from lingua import Doppia, quante, t
from strumenti import Strumento


def esegui(file, opzioni, ctx):
    unito = pymupdf.open()
    for i, f in enumerate(file):
        ctx.controlla()
        ctx.log(t(f"Aggiungo {f.name}", f"Adding {f.name}"))
        try:
            if f.suffix.lower() in IMMAGINI:
                aggiungi_immagine(unito, f)
            else:
                with apri_pdf(f) as doc:
                    unito.insert_pdf(doc)
        except Exception as e:
            raise ValueError(t(f"non riesco ad aggiungere {f.name}: {e}", f"I can't add {f.name}: {e}")) from e
        ctx.avanzamento(i + 1, len(file))
    ora = datetime.datetime.now().strftime("%Y-%m-%d %H-%M")
    out = nome_libero(file[0].parent, t(f"PDF uniti {ora}", f"Merged PDF {ora}"), ".pdf")
    unito.save(out, garbage=3, deflate=True)
    ctx.log(t(f"Creato {out.name} ({unito.page_count} pagine)",
              f"Created {out.name} ({quante(unito.page_count, 'page')})"))
    return [out]


STRUMENTO = Strumento(
    nome=Doppia("Unisci PDF", "Merge PDF"),
    descrizione=Doppia("Unisce più PDF in uno solo, nell'ordine che scegli",
                       "Combines several PDFs into one, in the order you choose"),
    estensioni=PDF | IMMAGINI,
    esegui=esegui,
    ordinabile=True,
    minimo_file=2,
    nota=Doppia("Si possono mettere anche delle immagini: diventano pagine A4.",
                "You can add images too: they become A4 pages."),
)
