"""Recupera quello che si può da un PDF danneggiato e lo riscrive da capo."""
import re
import traceback

import pymupdf

from comune import PDF, nome_libero
from lingua import Doppia, quante, t
from strumenti import Strumento


def _apri(dati):
    try:
        doc = pymupdf.open(stream=dati, filetype="pdf")  # l'indice degli oggetti, se è rovinato, lo rifà MuPDF
        return doc if doc.needs_pass or doc.xref_length() > 1 else None
    except Exception:
        return None


def _con_finale(dati):
    """Se il file è troncato manca la parte finale, che dice da dove cominciare: se ne scrive una."""
    numeri = [int(n) for n in re.findall(rb"(?<!\d)(\d{1,7}) \d+ obj\b", dati)]
    nuovo = max(numeri, default=0) + 1
    radici = re.findall(rb"(?<!\d)(\d{1,7}) \d+ obj\s*<<(?:(?!endobj)[^\0]){0,400}?/Type\s*/Catalog\b", dati)
    radice = int(radici[-1]) if radici else nuovo
    return dati + (f"\nendobj\n{nuovo} 0 obj\n<</Type/Catalog/Pages {nuovo + 1} 0 R>>\nendobj\n"
                   f"{nuovo + 1} 0 obj\n<</Type/Pages/Kids[]/Count 0>>\nendobj\n"
                   f"trailer\n<</Root {radice} 0 R/Size {nuovo + 2}>>\nstartxref\n0\n%%EOF\n").encode()


def _pagine_buone(doc):
    """(indici delle pagine che si aprono, numeri di quelle perse)"""
    buone, perse = [], []
    try:
        totale = doc.page_count
    except Exception:
        return [], []
    for n in range(totale):
        try:
            # se manca, MuPDF a volte mette al suo posto una pagina bianca
            if doc.xref_get_key(doc.page_xref(n), "Type")[1] != "/Page" or doc[n].rect.is_empty:
                raise ValueError
            buone.append(n)
        except Exception:
            perse.append(n + 1)
    return buone, perse


def _oggetti(doc, tipo):
    for x in range(1, doc.xref_length()):
        try:
            if doc.xref_get_key(x, "Type")[1] == tipo or doc.xref_get_key(x, "Subtype")[1] == tipo:
                yield x
        except Exception:
            continue


def _ereditato(doc, x, chiave):
    """Il valore scritto in uno degli elenchi che contengono la pagina x, se lei non ce l'ha."""
    for _ in range(20):
        m = re.match(r"(\d+) 0 R", doc.xref_get_key(x, "Parent")[1])
        if not m or int(m[1]) >= doc.xref_length():
            return None
        x = int(m[1])
        tipo, valore = doc.xref_get_key(x, chiave)
        if tipo != "null":
            return valore
    return None


def _con_pagine(doc, pagine):
    """Lo stesso PDF con un elenco nuovo, fatto delle pagine (numeri degli oggetti) indicate."""
    mancano = [(x, k, v) for x in pagine for k in ("Resources", "MediaBox", "CropBox", "Rotate")
               if doc.xref_get_key(x, k)[0] == "null" and (v := _ereditato(doc, x, k))]
    for x, chiave, valore in mancano:
        doc.xref_set_key(x, chiave, valore)
    elenco, radice = doc.get_new_xref(), doc.get_new_xref()
    figli = " ".join(f"{x} 0 R" for x in pagine)
    doc.update_object(elenco, f"<</Type/Pages/Count {len(pagine)}/Kids[{figli}]/MediaBox[0 0 595 842]>>")
    for x in pagine:
        doc.xref_set_key(x, "Parent", f"{elenco} 0 R")
    doc.update_object(radice, f"<</Type/Catalog/Pages {elenco} 0 R>>")
    doc.xref_set_key(-1, "Root", f"{radice} 0 R")
    return pymupdf.open(stream=doc.tobytes(garbage=1), filetype="pdf")


def _immagini(doc):
    """Ultima possibilità, utile con le scansioni: una pagina per ogni immagine grande rimasta."""
    nuovo = pymupdf.open()
    maschere = set()
    for x in _oggetti(doc, "/Image"):
        m = re.match(r"(\d+)", doc.xref_get_key(x, "SMask")[1])
        if m:
            maschere.add(int(m[1]))
    for x in _oggetti(doc, "/Image"):
        try:
            im = doc.extract_image(x)
            if x in maschere or min(im["width"], im["height"]) < 300:
                continue
            scala = 842 / max(im["width"], im["height"])
            pagina = nuovo.new_page(width=im["width"] * scala, height=im["height"] * scala)
            pagina.insert_image(pagina.rect, stream=im["image"])
        except Exception:
            continue
    return nuovo


def _incomplete(doc):
    """Le pagine in cui, a disegnarle, manca qualcosa."""
    trovate = []
    for n in range(doc.page_count):
        pymupdf.TOOLS.reset_mupdf_warnings()
        try:
            pagina = doc[n]
            pagina.get_pixmap(dpi=40)
            guai = pymupdf.TOOLS.mupdf_warnings()
        except Exception:
            guai = "error"
        if re.search(r"error|cannot|premature|corrupt|truncated|invalid|ignoring", guai, re.I):
            trovate.append(n + 1)
    return trovate


def _elenco(numeri):
    from comune import scrivi_pagine

    return scrivi_pagine([n - 1 for n in numeri])


def _recupera(dati):
    """(documento, pagine buone, pagine perse, True se era rovinato, True se restano solo le immagini)"""
    inizio = dati.find(b"%PDF-")
    if inizio < 0 and not re.search(rb"\d+ \d+ obj\b", dati):
        return None, [], [], True, False
    pulito = dati[max(inizio, 0):]  # davanti ci può essere dell'altro
    intero = pulito[:pulito.rfind(b"endobj") + 6]  # senza l'oggetto rimasto a metà
    aperti = []
    for prova in (pulito, _con_finale(pulito), _con_finale(intero)):
        doc = _apri(prova)
        if doc is None:
            continue
        if doc.needs_pass and not doc.authenticate(""):
            raise ValueError(t("il file è protetto da password: usa prima lo strumento \"Togli password\"",
                               "the file is protected by a password: use the \"Remove password\" tool first"))
        rovinato = doc.is_repaired or inizio > 0 or prova is not pulito
        buone, perse = _pagine_buone(doc)
        try:
            # senza un elenco che funzioni le pagine si cercano una per una
            pagine = [doc.page_xref(n) for n in buone] or list(_oggetti(doc, "/Page"))
            if pagine and (perse or not buone):
                perse = perse if buone else []  # quali mancano lo diceva l'elenco perduto
                rovinato, doc = True, _con_pagine(doc, pagine)
                buone = _pagine_buone(doc)[0]
        except Exception:
            traceback.print_exc()
            continue
        if buone:
            return doc, buone, perse, rovinato, False
        aperti.append(doc)
    for doc in aperti:
        immagini = _immagini(doc)
        if immagini.page_count:
            return immagini, list(range(immagini.page_count)), [], True, True
    return None, [], [], True, False


def ripara(f, ctx):
    dati = f.read_bytes()
    if not dati.strip(b"\0 \r\n\t"):
        raise ValueError(t("il file è vuoto: non c'è niente da recuperare", "the file is empty: there is nothing to recover"))
    doc, buone, perse, rovinato, solo_immagini = _recupera(dati)
    if doc is None:
        raise ValueError(t("non ho trovato pagine da recuperare: il file è troppo rovinato, o non è un PDF",
                           "I found no pages to recover: the file is too damaged, or it isn't a PDF"))
    ctx.controlla()
    if len(buone) < doc.page_count:
        doc.select(buone)
    incomplete = _incomplete(doc)
    out = nome_libero(f.parent, t(f"{f.stem} (riparato)", f"{f.stem} (repaired)"), ".pdf")
    try:
        doc.save(out, garbage=3, deflate=True)
        with pymupdf.open(out) as prova:  # la copia deve aprirsi da sola, senza altre riparazioni
            if prova.is_repaired or prova.page_count != len(buone):
                raise ValueError(t("non sono riuscito a ripararlo", "I couldn't repair it"))
    except (OSError, ValueError):
        out.unlink(missing_ok=True)
        raise
    except Exception:
        out.unlink(missing_ok=True)
        raise ValueError(t("non sono riuscito a ripararlo", "I couldn't repair it"))
    doc.close()
    ctx.log(t(f"{f.name}: recuperate {len(buone)} pagine -> {out.name}",
              f"{f.name}: recovered {quante(len(buone), 'page')} -> {out.name}"))
    if solo_immagini:
        ctx.avviso(t(f"{f.name}: le pagine erano perse, ho recuperato solo le immagini. Controlla l'ordine.",
                     f"{f.name}: the pages were lost, I only recovered the images. Check their order."))
    if perse:
        ctx.avviso(t(f"{f.name}: queste pagine non si possono recuperare: {_elenco(perse)}",
                     f"{f.name}: these pages can't be recovered: {_elenco(perse)}"))
    if incomplete:
        ctx.avviso(t(f"{f.name}: controlla la copia, in queste pagine può mancare qualcosa: {_elenco(incomplete)}",
                     f"{f.name}: check the copy, something may be missing on these pages: {_elenco(incomplete)}"))
    if not (rovinato or perse or incomplete):
        ctx.avviso(t(f"{f.name}: non ho trovato danni. L'ho comunque riscritto da capo: prova se adesso si apre.",
                     f"{f.name}: I found no damage. I rewrote it from scratch anyway: see if it opens now."))
    return out


def esegui(file, opzioni, ctx):
    creati = []
    for i, f in enumerate(file):
        ctx.controlla()
        pymupdf.TOOLS.mupdf_display_errors(False)  # con un file rovinato sarebbero migliaia
        try:
            creati.append(ripara(f, ctx))
        finally:
            pymupdf.TOOLS.mupdf_display_errors(True)
        ctx.avanzamento(i + 1, len(file))
    return creati


STRUMENTO = Strumento(
    nome=Doppia("Ripara PDF", "Repair PDF"),
    descrizione=Doppia("Recupera quello che si può da un PDF che non si apre", "Recovers what it can from a PDF that won't open"),
    estensioni=PDF,
    esegui=esegui,
    nota=Doppia("Serve quando un PDF non si apre o si vede a metà. Se una parte del file manca, per esempio perché il "
                "download si è interrotto, quella parte non si può recuperare.",
                "For PDFs that won't open or only show in part. If a piece of the file is missing, for example because "
                "the download was cut short, that piece can't be recovered."),
)
