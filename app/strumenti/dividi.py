"""Estrae alcune pagine da un PDF, oppure lo divide in più PDF: dove si vuole, o perché nessuno pesi troppo."""
import pymupdf

from comune import PDF, apri_pdf, cartella_risultati, dimensione_leggibile, nome_libero, scrivi_pagine
from lingua import Doppia, quante, t
from strumenti import Strumento


MB = 1_000_000  # come lo contano i siti di posta più severi: così un file da 10 MB lo è per tutti


def _nuovo(doc, pagine, ctx):
    """I byte di un PDF con queste pagine."""
    with pymupdf.open() as nuovo:
        for n, p in enumerate(pagine, 1):
            ctx.controlla()
            # final=0: caratteri e immagini usati da più pagine si copiano una volta sola
            nuovo.insert_pdf(doc, from_page=p, to_page=p, final=n == len(pagine))
        return nuovo.tobytes(garbage=3, deflate=True)


def _salva(doc, pagine, out, ctx):
    out.write_bytes(_nuovo(doc, pagine, ctx))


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


def _nome_parte(f, n, quante_parti, prima, ultima, totale):
    cifre = len(str(quante_parti))
    if quante_parti == totale:
        return t(f"{f.stem} - pagina {n:0{cifre}d}.pdf", f"{f.stem} - page {n:0{cifre}d}.pdf")
    quali = scrivi_pagine(range(prima, ultima + 1))  # il numero davanti tiene i file in ordine
    return f"{f.stem} - {n:0{cifre}d} " + (t(f"(pagina {quali})", f"(page {quali})") if prima == ultima
                                           else t(f"(pagine {quali})", f"(pages {quali})")) + ".pdf"


def _finito(f, quanti, cartella, ctx):
    ctx.log(t(f"{f.name}: {quanti} file nella cartella \"{cartella.name}\"",
              f"{f.name}: {quante(quanti, 'file')} in the folder \"{cartella.name}\""))
    return cartella


def _dividi(doc, f, tagli, ctx):
    inizi = [0, *sorted(tagli)]
    parti = list(zip(inizi, [n - 1 for n in inizi[1:]] + [doc.page_count - 1]))
    with cartella_risultati(f.parent, t(f"{f.stem} - diviso", f"{f.stem} - split")) as cartella:
        for n, (prima, ultima) in enumerate(parti, 1):
            _salva(doc, range(prima, ultima + 1), cartella / _nome_parte(f, n, len(parti), prima, ultima, doc.page_count), ctx)
            ctx.avanzamento(n, len(parti))
    return _finito(f, len(parti), cartella, ctx)


def _parte(doc, prima, massimo, prova, ctx):
    """(ultima pagina, byte) del PDF più lungo che comincia da 'prima' e non supera il massimo.

    Quanto pesa si sa solo creandolo: si parte da 'prova' pagine e ci si avvicina in proporzione al peso.
    Se una pagina da sola pesa già troppo, è quella.
    """
    restano = doc.page_count - prima
    buona, dati = 0, None        # quante pagine ci stanno di sicuro
    troppe = restano + 1         # e quante sono di sicuro troppe
    prova = min(max(prova, 1), restano)
    while True:
        byte = _nuovo(doc, range(prima, prima + prova), ctx)
        if len(byte) <= massimo:
            buona, dati = prova, byte
        else:
            troppe = prova
            if prova == 1:
                return prima, byte
        if troppe - buona <= 1:
            return prima + buona - 1, dati
        stima = int(prova * massimo / len(byte))
        # mai troppo vicino agli estremi: se le pagine pesano in modo diverso la stima da sola avanza piano
        aria = (troppe - buona) // 8
        prova = min(max(stima, buona + 1 + aria), troppe - 1 - aria)


def _dividi_per_peso(doc, f, massimo, ctx):
    if f.stat().st_size <= massimo:
        raise ValueError(t(f"pesa {dimensione_leggibile(f.stat().st_size)}: è già sotto il limite, non serve dividerlo",
                           f"it's {dimensione_leggibile(f.stat().st_size)}: already under the limit, no need to split it"))
    totale = doc.page_count
    with cartella_risultati(f.parent, t(f"{f.stem} - diviso", f"{f.stem} - split")) as cartella:
        parti, pesanti = [], []
        prima, prova = 0, int(totale * massimo / f.stat().st_size)
        while prima < totale:
            ultima, dati = _parte(doc, prima, massimo, prova, ctx)
            if len(dati) > massimo:
                pesanti.append(ultima)
            provvisorio = cartella / f"{len(parti)}.parte"  # il nome dice anche quante sono in tutto
            provvisorio.write_bytes(dati)
            parti.append((prima, ultima, provvisorio))
            prima, prova = ultima + 1, ultima - prima + 1
            ctx.avanzamento(prima, totale)
        for n, (prima, ultima, provvisorio) in enumerate(parti, 1):
            provvisorio.rename(cartella / _nome_parte(f, n, len(parti), prima, ultima, totale))
    if pesanti:
        una = len(pesanti) == 1
        ctx.avviso(t(f"{f.name}: {'la pagina' if una else 'le pagine'} {scrivi_pagine(pesanti)} da {'sola pesa' if una else 'sole pesano'} "
                     "più del limite. Prova prima con \"Comprimi PDF\".",
                     f"{f.name}: page{'' if una else 's'} {scrivi_pagine(pesanti)} {'is' if una else 'are'} over the limit even alone. "
                     "Try \"Compress PDF\" first."))
    return _finito(f, len(parti), cartella, ctx)


def leggi_peso(testo):
    """I byte di "10" o "2,5" MB, come li scrive l'utente."""
    try:
        mb = float(testo.strip().lower().removesuffix("mb").strip().replace(",", "."))
    except ValueError:
        mb = 0
    if not 0.1 <= mb <= 10_000:
        raise ValueError(t("scrivi quanti MB al massimo, per esempio 10", "write the maximum size in MB, for example 10"))
    return int(mb * MB)


def esegui(file, opzioni, ctx):
    """opzioni["pagine"]: le pagine da mettere in un nuovo PDF, nell'ordine voluto; oppure
    opzioni["tagli"]: le pagine da cui comincia un altro PDF. Sono indici da 0. Oppure
    opzioni["peso"]: quanti MB può pesare al massimo ogni nuovo PDF, come li ha scritti l'utente."""
    creati = []
    for f in file:
        ctx.controlla()
        with apri_pdf(f) as doc:
            if opzioni.get("peso"):
                creati.append(_dividi_per_peso(doc, f, leggi_peso(opzioni["peso"]), ctx))
                continue
            creati.append(_dividi(doc, f, opzioni["tagli"], ctx) if opzioni.get("tagli")
                          else _estrai(doc, f, opzioni["pagine"], ctx))
    return creati


def schermata(app, padre, iniziali):
    from schermata_dividi import SchermataDividi

    return SchermataDividi(app, padre, iniziali)


STRUMENTO = Strumento(
    nome=Doppia("Dividi / estrai pagine", "Split / extract pages"),
    descrizione=Doppia("Tiene solo alcune pagine o divide il PDF in più file",
                       "Keeps only some pages or splits the PDF"),
    estensioni=PDF,
    esegui=esegui,
    schermata=schermata,
)
