"""Estrae alcune pagine da un PDF, oppure lo divide in un file per pagina."""
import pymupdf

from comune import PDF, apri_pdf, cartella_risultati, leggi_pagine, nome_libero
from strumenti import Opzione, Strumento

UNICO = "Un solo PDF con le pagine scelte"
SEPARATI = "Un PDF per ogni pagina"


def esegui(file, opzioni, ctx):
    creati = []
    for i, f in enumerate(file):
        ctx.controlla()
        with apri_pdf(f) as doc:
            pagine = leggi_pagine(opzioni["pagine"], doc.page_count)
            if opzioni["modo"] == UNICO:
                nuovo = pymupdf.open()
                for p in pagine:
                    nuovo.insert_pdf(doc, from_page=p, to_page=p)
                etichetta = opzioni["pagine"].strip() or "tutte"
                if len(etichetta) > 40:  # i nomi dei file hanno una lunghezza massima
                    etichetta = f"{etichetta[:40].rstrip(' ,-')}..."
                out = nome_libero(f.parent, f"{f.stem} (pagine {etichetta.replace('/', '-')})", ".pdf")
                nuovo.save(out, garbage=3, deflate=True)
                ctx.log(f"{f.name}: creato {out.name} ({len(pagine)} pagine)")
                creati.append(out)
            else:
                cifre = len(str(doc.page_count))
                with cartella_risultati(f.parent, f"{f.stem} - pagine") as cartella:
                    for n, p in enumerate(pagine, 1):
                        ctx.controlla()
                        nuovo = pymupdf.open()
                        nuovo.insert_pdf(doc, from_page=p, to_page=p)
                        nuovo.save(cartella / f"{f.stem} - pagina {p + 1:0{cifre}d}.pdf", garbage=3, deflate=True)
                        ctx.avanzamento(i + n / len(pagine), len(file))
                ctx.log(f"{f.name}: {len(pagine)} file nella cartella \"{cartella.name}\"")
                creati.append(cartella)
        ctx.avanzamento(i + 1, len(file))
    return creati


STRUMENTO = Strumento(
    nome="Dividi / estrai pagine",
    descrizione="Tiene solo alcune pagine, oppure crea un PDF per pagina",
    estensioni=PDF,
    esegui=esegui,
    opzioni=[
        Opzione("pagine", "Pagine", None, "", "Esempio: 1-3, 7, 10-   (vuoto = tutte)"),
        Opzione("modo", "Risultato", [UNICO, SEPARATI], UNICO),
    ],
)
