"""Estrae alcune pagine da un PDF, oppure lo divide in un file per pagina."""
import pymupdf

from comune import PDF, apri_pdf, cartella_risultati, leggi_pagine, nome_libero
from lingua import Doppia, quante, t
from strumenti import Opzione, Strumento

UNICO = Doppia("Un solo PDF con le pagine scelte", "One PDF with the chosen pages")
SEPARATI = Doppia("Un PDF per ogni pagina", "One PDF per page")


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
                etichetta = opzioni["pagine"].strip() or t("tutte", "all")
                if len(etichetta) > 40:  # i nomi dei file hanno una lunghezza massima
                    etichetta = f"{etichetta[:40].rstrip(' ,-')}..."
                etichetta = etichetta.replace("/", "-")
                out = nome_libero(f.parent, t(f"{f.stem} (pagine {etichetta})", f"{f.stem} (pages {etichetta})"), ".pdf")
                nuovo.save(out, garbage=3, deflate=True)
                ctx.log(t(f"{f.name}: creato {out.name} ({len(pagine)} pagine)",
                          f"{f.name}: created {out.name} ({quante(len(pagine), 'page')})"))
                creati.append(out)
            else:
                cifre = len(str(doc.page_count))
                with cartella_risultati(f.parent, t(f"{f.stem} - pagine", f"{f.stem} - pages")) as cartella:
                    for n, p in enumerate(pagine, 1):
                        ctx.controlla()
                        nuovo = pymupdf.open()
                        nuovo.insert_pdf(doc, from_page=p, to_page=p)
                        nome = f"{f.stem} - {t('pagina', 'page')} {p + 1:0{cifre}d}.pdf"
                        nuovo.save(cartella / nome, garbage=3, deflate=True)
                        ctx.avanzamento(i + n / len(pagine), len(file))
                ctx.log(t(f"{f.name}: {len(pagine)} file nella cartella \"{cartella.name}\"",
                          f"{f.name}: {quante(len(pagine), 'file')} in the folder \"{cartella.name}\""))
                creati.append(cartella)
        ctx.avanzamento(i + 1, len(file))
    return creati


STRUMENTO = Strumento(
    nome=Doppia("Dividi / estrai pagine", "Split / extract pages"),
    descrizione=Doppia("Tiene solo alcune pagine, oppure crea un PDF per pagina",
                       "Keeps only some pages, or creates one PDF per page"),
    estensioni=PDF,
    esegui=esegui,
    opzioni=[
        Opzione("pagine", Doppia("Pagine", "Pages"), None, "",
                Doppia("Esempio: 1-3, 7, 10-   (vuoto = tutte)", "Example: 1-3, 7, 10-   (empty = all)")),
        Opzione("modo", Doppia("Risultato", "Result"), [UNICO, SEPARATI], UNICO),
    ],
)
