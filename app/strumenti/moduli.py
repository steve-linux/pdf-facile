"""Compila i moduli: riempie i campi di un PDF che li ha già.

Il risultato resta un modulo: si può riaprire e correggere, anche con un altro programma.
"""
import re

import pymupdf
from pymupdf import mupdf

from comune import PDF, apri_pdf, nome_libero
from lingua import Doppia, quante, t
from strumenti import Strumento

SPUNTA, SCELTA, ELENCO, RADIO, TESTO = 2, 3, 4, 5, 7  # come li numera PyMuPDF
TIPI = {SPUNTA: "spunta", SCELTA: "scelta", ELENCO: "scelta", RADIO: "radio", TESTO: "testo"}
SOLO_LETTURA, MULTIRIGA, PASSWORD, SCRIVIBILE = 1, 1 << 12, 1 << 13, 1 << 18


def _campi(pagina):
    """I campi della pagina che si possono riempire."""
    for w in pagina.widgets() or ():
        if w.field_type not in TIPI or w.field_flags & SOLO_LETTURA or w.field_display in (1, 2):
            continue
        if w.field_type in (SCELTA, ELENCO) and not any(scritta for _, scritta in _scelte(w)):  # elenco scritto in un modo che non si legge
            continue
        yield w


def _scelte(w):
    """[[valore, scritta]]. Si leggono qui: PyMuPDF non trova quelle scritte nel campo padre o da sole in un elenco."""
    voci = mupdf.pdf_dict_get_inheritable(mupdf.pdf_annot_obj(w._annot.this), mupdf.pdf_new_name("Opt"))
    trovate = []
    for i in range(mupdf.pdf_array_len(voci)):
        voce = mupdf.pdf_array_get(voci, i)
        parti = [mupdf.pdf_array_get(voce, k) for k in range(mupdf.pdf_array_len(voce))] or [voce]
        testi = [mupdf.pdf_to_text_string(x) for x in parti[:2]]
        trovate.append([testi[0], testi[-1]])
    return trovate


def _nome(w):
    """I campi con lo stesso nome sono lo stesso campo, ripetuto in più punti."""
    return w.field_name or f"#{w.xref}"


def _etichetta(w):
    """Quella per chi compila, se c'è; altrimenti il nome, che di solito l'ha scelto un programma."""
    if w.field_label:
        return " ".join(w.field_label.split())
    nome = re.sub(r"\[\d+\]", "", (w.field_name or "").split(".")[-1])
    return " ".join(re.sub(r"[_\W]+", " ", nome).split())


def _stato(w):
    """Come si chiama la casella quando è segnata."""
    return str(w.on_state() or "Yes")


def campi(doc):
    """(campi, valori): dove sono, in parti della pagina come la si vede, e {nome: quello che c'è scritto}.

    Per le caselle il valore è lo stato di quella segnata: chi ha quello stato è acceso.
    """
    trovati, valori = [], {}
    for pagina in doc:
        larga, alta = pagina.rect.width, pagina.rect.height
        for w in _campi(pagina):
            r = w.rect * pagina.rotation_matrix & pagina.rect
            if r.is_empty:
                continue
            nome, tipo, flag = _nome(w), TIPI[w.field_type], w.field_flags
            campo = {"pagina": pagina.number, "nome": nome, "tipo": tipo, "etichetta": _etichetta(w),
                     "area": [r.x0 / larga, r.y0 / alta, r.x1 / larga, r.y1 / alta]}
            if tipo == "testo":
                campo |= {"righe": bool(flag & MULTIRIGA), "segreto": bool(flag & PASSWORD), "massimo": w.text_maxlen or 0}
                valori.setdefault(nome, (w.field_value or "").replace("\r\n", "\n").replace("\r", "\n"))
            elif tipo == "scelta":
                scelte = _scelte(w)
                campo |= {"scelte": scelte, "libera": w.field_type == SCELTA and bool(flag & SCRIVIBILE)}
                ora = w.field_value or ""
                ora = ora[0] if isinstance(ora, (list, tuple)) and ora else str(ora)
                valori.setdefault(nome, next((v for v, scritta in scelte if ora in (v, scritta)), ora))
            else:
                campo["stato"] = _stato(w)
                valori.setdefault(nome, "")
                if doc.xref_get_key(w.xref, "AS")[1] not in ("null", "/Off", ""):
                    valori[nome] = campo["stato"]
            trovati.append(campo)
    return trovati, valori


def _nome_pdf(testo):
    return "/" + "".join(c if c.isalnum() and c.isascii() or c in "-_.+" else "".join(f"#{b:02X}" for b in c.encode())
                         for c in testo)


def _segna(doc, w, valore):
    """Accende o spegne una casella: MuPDF accenderebbe anche le altre dello stesso gruppo."""
    padre = w.xref
    while doc.xref_get_key(padre, "T")[0] == "null" and doc.xref_get_key(padre, "Parent")[0] == "xref":
        padre = int(doc.xref_get_key(padre, "Parent")[1].split()[0])
    stato = _stato(w)
    accesa = valore == stato
    if accesa and w.on_state() is None:  # la casella non ha un disegno: lo fa PyMuPDF
        w.field_value = True
        w.update()
        return
    doc.xref_set_key(w.xref, "AS", _nome_pdf(stato) if accesa else "/Off")
    if padre != w.xref:
        doc.xref_set_key(w.xref, "V", "null")
    doc.xref_set_key(padre, "V", _nome_pdf(valore) if valore else "/Off")


def _scrivi(doc, w, valore):
    annot = w._annot.this
    if w.field_type == TESTO:
        if w.text_maxlen:
            valore = valore[:w.text_maxlen]
        aspetto = doc.xref_get_key(w.xref, "DA")[1]
        if any(ord(c) > 255 for c in valore) and re.search(r"\s0(\.0+)?\s+Tf", aspetto):
            # con il corpo automatico MuPDF scriverebbe questi caratteri alti zero
            corpo = 10 if w.field_flags & MULTIRIGA else min(max(w.rect.height * .65, 4), 12)
            doc.xref_set_key(w.xref, "DA", pymupdf.get_pdf_str(re.sub(r"\s0(\.0+)?\s+Tf", f" {corpo:.1f} Tf", aspetto)))
        mupdf.pdf_set_text_field_value(annot, valore)
    else:
        scelte = _scelte(w)
        if any(scelte) and not any(w.choice_values or []):  # neanche MuPDF le troverebbe: disegnerebbe un elenco vuoto
            doc.xref_set_key(w.xref, "Opt", "[" + "".join(
                pymupdf.get_pdf_str(v) if v == scritta else f"[{pymupdf.get_pdf_str(v)}{pymupdf.get_pdf_str(scritta)}]"
                for v, scritta in scelte) + "]")
        mupdf.pdf_set_choice_field_value(annot, valore)
        quale = next((i for i, v in enumerate(scelte) if v[0] == valore), None)
        doc.xref_set_key(w.xref, "I", "null" if quale is None else f"[{quale}]")
    mupdf.pdf_annot_request_resynthesis(annot)  # altrimenti in certi moduli si vede ancora la scritta di prima
    mupdf.pdf_update_annot(annot)
    if w.field_type == ELENCO and quale is not None:
        _ritocca(doc, w, lambda disegno: _evidenzia(disegno, quale, w.rect.width))
    elif w.field_type == TESTO and not w.field_flags & MULTIRIGA:
        _ritocca(doc, w, _centra)


def _ritocca(doc, w, cambia):
    """Corregge il disegno che MuPDF ha appena fatto del campo."""
    tipo, valore = doc.xref_get_key(w.xref, "AP/N")
    if tipo == "xref":
        x = int(valore.split()[0])
        prima = doc.xref_stream(x)
        dopo = cambia(prima)
        if dopo != prima:
            doc.update_stream(x, dopo)


def _evidenzia(disegno, quale, larga):
    """La voce scelta di un elenco: MuPDF le scrive tutte uguali."""
    m = re.search(rb"BT\n.*?\S+ (\S+) Td\n0 -(\S+) Td", disegno, re.S)
    if not m:
        return disegno
    alto, riga = float(m[1]), float(m[2])
    fascia = f"q\n.6 .76 .87 rg\n0 {alto - riga * (quale + 1.25):.3f} {larga:.3f} {riga:.3f} re\nf\nQ\n".encode()
    return disegno[:m.start()] + fascia + disegno[m.start():]


def _centra(disegno):
    """Con le lettere che non sono dell'Europa occidentale MuPDF scrive troppo in basso, fino a uscire dal campo."""
    m = re.search(rb"1 0 0 -1 -?0 (\S+) cm\nq\n\S+ (\S+) \S+ \S+ re\nW n.*?/\S+ (\S+) Tf\n1 0 0 -1 \S+ (\S+) Tm", disegno, re.S)
    if not m:
        return disegno
    alta, taglio, corpo, base = (float(v) for v in m.groups())
    giusta = alta / 2 + corpo * .35
    if base <= giusta:
        return disegno
    return (disegno[:m.start(2)] + f"{taglio - base + giusta:.3f}".encode() + disegno[m.end(2):m.start(4)] +
            f"{giusta:.3f}".encode() + disegno[m.end(4):])


def riempi(doc, valori, pagine=None):
    """Scrive i valori {nome: valore} nei campi. pagine: solo queste, quando serve soltanto vederle."""
    for n in range(len(doc)) if pagine is None else pagine:
        for w in _campi(doc[n]):
            valore = valori.get(_nome(w))
            if valore is None:
                continue
            (_segna if w.field_type in (SPUNTA, RADIO) else _scrivi)(doc, w, valore)


def speciale(doc):
    """True per i moduli XFA senza campi normali: li apre solo Adobe Reader."""
    return doc.xref_get_key(doc.pdf_catalog(), "AcroForm/XFA")[0] != "null"


def calcola(doc):
    """True se il modulo farebbe dei calcoli da solo."""
    return doc.xref_get_key(doc.pdf_catalog(), "AcroForm/CO")[0] not in ("null", "") and \
        doc.xref_get_key(doc.pdf_catalog(), "AcroForm/CO")[1] not in ("[]", "[ ]")


def esegui(file, opzioni, ctx):
    """opzioni["valori"]: {nome del campo: valore}, solo quelli cambiati."""
    creati = []
    for i, f in enumerate(file):
        ctx.controlla()
        with apri_pdf(f) as doc:
            riempi(doc, opzioni["valori"])
            if speciale(doc):  # la seconda copia dei dati, che Adobe Reader leggerebbe al posto di questa
                chiave = doc.xref_get_key(doc.pdf_catalog(), "AcroForm")
                dove = (int(chiave[1].split()[0]), "XFA") if chiave[0] == "xref" else (doc.pdf_catalog(), "AcroForm/XFA")
                doc.xref_set_key(*dove, "null")
            out = nome_libero(f.parent, t(f"{f.stem} (compilato)", f"{f.stem} (filled in)"), ".pdf")
            doc.save(out, garbage=3, deflate=True)
        n = len(opzioni["valori"])
        ctx.log(t(f"{f.name}: compilati {n} campi -> {out.name}", f"{f.name}: filled in {quante(n, 'field')} -> {out.name}"))
        creati.append(out)
        ctx.avanzamento(i + 1, len(file))
    return creati


def schermata(app, padre, iniziali):
    from schermata_moduli import SchermataModuli

    return SchermataModuli(app, padre, iniziali)


STRUMENTO = Strumento(
    nome=Doppia("Compila moduli", "Fill in forms"),
    descrizione=Doppia("Riempie i campi di un PDF e segna le caselle", "Fills in a PDF's fields and ticks the boxes"),
    estensioni=PDF,
    esegui=esegui,
    schermata=schermata,
)
