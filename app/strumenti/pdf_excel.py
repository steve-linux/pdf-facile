"""Estrae le tabelle da PDF (e foto di documenti) e le salva in Excel.

Ogni pagina con tabelle diventa un foglio. Numeri italiani (1.234,56 / 15% /
10 EUR) e date (31/12/2026) diventano numeri e date veri. Le scansioni
passano dall'OCR.
"""
import datetime
import re

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from comune import IMMAGINI, PDF, apri_come_pdf, nome_libero
from ocr import e_scansione, ocr, ocr_disponibile
from strumenti import Strumento

DATA_IT = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")
NUMERO_IT = re.compile(r"^-?(\d{1,3}(\.\d{3})+|\d+)(,\d+)?$")
GRASSETTO = Font(bold=True)
SFONDO_INTESTAZIONE = PatternFill("solid", fgColor="DDEBF7")


def in_numero(testo):
    """'1.234,56' -> 1234.56; lascia testo i codici tipo '00123'."""
    if testo is None:
        return None
    t = str(testo).strip()
    if not t:
        return None
    d = DATA_IT.match(t)
    if d:
        try:
            return datetime.datetime(int(d[3]), int(d[2]), int(d[1]))
        except ValueError:
            return t
    s = t.replace("€", "").replace("EUR", "").replace("\u00a0", "").replace(" ", "")
    percento = s.endswith("%")
    if percento:
        s = s[:-1]
    if s.startswith("+"):
        s = s[1:]
    if not NUMERO_IT.match(s):
        return t
    intero = s.lstrip("-").split(",")[0]
    if len(intero) > 1 and intero.startswith("0"):
        return t  # codice con zeri iniziali: resta testo
    valore = float(s.replace(".", "").replace(",", "."))
    if valore.is_integer() and "," not in s and not percento:
        valore = int(valore)
    return valore / 100 if percento else valore


def tabelle_della_pagina(pagina, da_ocr=False):
    tabelle = [] if da_ocr else pagina.find_tables().tables  # tabelle con bordi
    if not tabelle:
        tabelle = pagina.find_tables(strategy="text").tables  # senza bordi
    risultato = []
    for t in tabelle:
        righe = [r for r in t.extract() if any(c and str(c).strip() for c in r)]
        if len(righe) > 1 and t.col_count > 1:
            risultato.append(righe)
    return risultato


def scrivi_tabella(foglio, righe, riga_inizio):
    for i, riga in enumerate(righe):
        for j, cella in enumerate(riga):
            valore = in_numero(cella)
            c = foglio.cell(row=riga_inizio + i, column=j + 1, value=valore)
            if i == 0:
                c.font = GRASSETTO
                c.fill = SFONDO_INTESTAZIONE
            elif isinstance(valore, datetime.datetime):
                c.number_format = "DD/MM/YYYY"
            elif isinstance(valore, float) and str(cella).strip().endswith("%"):
                c.number_format = "0.00%"
            elif isinstance(valore, float):
                c.number_format = "#,##0.00"
    return riga_inizio + len(righe) + 1  # una riga vuota tra le tabelle


def larghezze(foglio):
    for colonna in foglio.columns:
        massimo = max((10 if isinstance(c.value, datetime.datetime) else len(str(c.value))
                       for c in colonna if c.value is not None), default=8)
        foglio.column_dimensions[get_column_letter(colonna[0].column)].width = min(max(massimo + 2, 8), 60)


def converti(pdf, ctx):
    doc = apri_come_pdf(pdf)
    wb = Workbook()
    wb.remove(wb.active)
    trovate = 0
    testi = []
    pagine_ocr = 0
    avviso_ocr = False
    for n, pagina in enumerate(doc, 1):
        ctx.controlla()
        da_ocr = False
        if e_scansione(pagina):
            if not ocr_disponibile():
                avviso_ocr = True
                continue
            ctx.log(f"   Pagina {n}: scansione, leggo il testo con l'OCR...")
            _doc_ocr, pagina, _ = ocr(pagina)  # _doc_ocr tiene viva la pagina
            da_ocr = True
            pagine_ocr += 1
        testi.append(pagina.get_text())
        tabelle = tabelle_della_pagina(pagina, da_ocr)
        if not tabelle:
            continue
        foglio = wb.create_sheet(f"Pagina {n}")
        riga = 1
        for t in tabelle:
            riga = scrivi_tabella(foglio, t, riga)
            trovate += 1
        larghezze(foglio)

    if avviso_ocr:
        ctx.log("   Alcune pagine sono scansioni ma l'OCR non è installato: rilancia l'installazione.")
    if not "".join(testi).strip():
        raise ValueError("nessun testo trovato in questo file")
    if trovate == 0:
        # Nessuna tabella: almeno il testo, una riga per riga del PDF
        foglio = wb.create_sheet("Testo")
        r = 1
        for testo in testi:
            for linea in testo.splitlines():
                if linea.strip():
                    foglio.cell(row=r, column=1, value=in_numero(linea))
                    r += 1
        larghezze(foglio)
        ctx.log("   Nessuna tabella trovata: ho copiato il testo nel foglio 'Testo'.")
    if pagine_ocr:
        ctx.log(f"   OCR usato su {pagine_ocr} pagine: controlla i valori, l'OCR può sbagliare qualche carattere.")

    out = nome_libero(pdf.parent, pdf.stem, ".xlsx")
    wb.save(out)
    ctx.log(f"   Creato: {out.name}  ({trovate} tabelle)")
    return out


def esegui(file, opzioni, ctx):
    creati = []
    for i, f in enumerate(file):
        ctx.controlla()
        ctx.log(f"Converto {f.name}")
        creati.append(converti(f, ctx))
        ctx.avanzamento(i + 1, len(file))
    return creati


STRUMENTO = Strumento(
    nome="PDF in Excel",
    descrizione="Porta le tabelle di PDF, scansioni e foto in un foglio Excel",
    estensioni=PDF | IMMAGINI,
    esegui=esegui,
    nota="Numeri, percentuali e date diventano valori veri, usabili nelle formule. "
         "Con scansioni e foto controlla gli importi.",
)
