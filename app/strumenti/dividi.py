"""Estrae alcune pagine da un PDF, oppure lo divide in più PDF."""
import pymupdf

from comune import PDF, apri_pdf, cartella_risultati, nome_libero, scrivi_pagine
from lingua import Doppia, quante, t
from strumenti import Strumento


def _salva(doc, pagine, out, ctx):
    with pymupdf.open() as nuovo:
        for n, p in enumerate(pagine, 1):
            ctx.controlla()
            # final=0: caratteri e immagini usati da più pagine si copiano una volta sola
            nuovo.insert_pdf(doc, from_page=p, to_page=p, final=n == len(pagine))
        nuovo.save(out, garbage=3, deflate=True)


def _estrai(doc, f, pagine, ctx):
    quali = scrivi_pagine(pagine)
    if len(quali) > 40:  # i nomi dei file hanno una lunghezza massima
        quali = f"{quali[:40].rstrip(' ,-')}..."
    una = len(pagine) == 1
    out = nome_libero(f.parent, t(f"{f.stem} ({'pagina' if una else 'pagine'} {quali})",
                                  f"{f.stem} ({'page' if una else 'pages'} {quali})"), ".pdf")
    _salva(doc, pagine, out, ctx)
    ctx.log(t(f"{f.name}: creato {out.name} ({len(pagine)} {'pagina' if una else 'pagine'})",
              f"{f.name}: created {out.name} ({quante(len(pagine), 'page')})"))
    return out


def _dividi(doc, f, tagli, ctx):
    inizi = [0, *sorted(tagli)]
    parti = list(zip(inizi, [n - 1 for n in inizi[1:]] + [doc.page_count - 1]))
    singole = len(parti) == doc.page_count
    cifre = len(str(len(parti)))
    with cartella_risultati(f.parent, t(f"{f.stem} - diviso", f"{f.stem} - split")) as cartella:
        for n, (prima, ultima) in enumerate(parti, 1):
            if singole:
                nome = t(f"pagina {n:0{cifre}d}", f"page {n:0{cifre}d}")
            else:  # il numero davanti tiene i file in ordine
                quali = scrivi_pagine(range(prima, ultima + 1))
                nome = f"{n:0{cifre}d} " + (t(f"(pagina {quali})", f"(page {quali})") if prima == ultima
                                            else t(f"(pagine {quali})", f"(pages {quali})"))
            _salva(doc, range(prima, ultima + 1), cartella / f"{f.stem} - {nome}.pdf", ctx)
            ctx.avanzamento(n, len(parti))
    ctx.log(t(f"{f.name}: {len(parti)} file nella cartella \"{cartella.name}\"",
              f"{f.name}: {quante(len(parti), 'file')} in the folder \"{cartella.name}\""))
    return cartella


def esegui(file, opzioni, ctx):
    """opzioni["pagine"]: le pagine da mettere in un nuovo PDF, nell'ordine voluto; oppure
    opzioni["tagli"]: le pagine da cui comincia un altro PDF. Sono indici da 0."""
    creati = []
    for f in file:
        ctx.controlla()
        with apri_pdf(f) as doc:
            creati.append(_dividi(doc, f, opzioni["tagli"], ctx) if opzioni.get("tagli")
                          else _estrai(doc, f, opzioni["pagine"], ctx))
    return creati


def schermata(app, padre, iniziali):
    from schermata_dividi import SchermataDividi

    return SchermataDividi(app, padre, iniziali)


STRUMENTO = Strumento(
    nome=Doppia("Dividi / estrai pagine", "Split / extract pages"),
    descrizione=Doppia("Tiene solo alcune pagine, oppure divide un PDF in più file",
                       "Keeps only some pages, or splits a PDF into several files"),
    estensioni=PDF,
    esegui=esegui,
    schermata=schermata,
)
