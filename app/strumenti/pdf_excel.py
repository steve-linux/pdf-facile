"""Estrae le tabelle da PDF (e foto di documenti) e le salva in Excel.

Ogni pagina con tabelle diventa un foglio. Numeri italiani (1.234,56 / 15% /
10 EUR) e date (31/12/2026) diventano numeri e date veri. Con il programma in
inglese si leggono anche i numeri inglesi (1,234.56). Le scansioni passano
dall'OCR.
"""
import datetime
import re

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from comune import IMMAGINI, PDF, apri_come_pdf, nome_libero
from lingua import Doppia, attuale, quante, t
from ocr import e_scansione, ocr, ocr_disponibile
from strumenti import Strumento

DATA = re.compile(r"(?<![\d/])(\d{1,2})/(\d{1,2})/(\d{4})(?![\d/])")
NUMERO_IT = re.compile(r"^-?(\d{1,3}(\.\d{3})+|\d+)(,\d+)?$")
NUMERO_EN = re.compile(r"^-?(\d{1,3}(,\d{3})+|\d+)(\.\d+)?$")
GIORNO_PRIMA, MESE_PRIMA = "DD/MM/YYYY", "MM/DD/YYYY"
GRASSETTO = Font(bold=True)
SFONDO_INTESTAZIONE = PatternFill("solid", fgColor="DDEBF7")


def ordine_date(testo):
    """Se nelle date viene prima il giorno o il mese. None se dalla pagina non si capisce.

    Nei documenti in inglese 03/04/2026 può essere il 3 aprile o il 4 marzo: lo dicono le altre date."""
    if attuale() == "it":
        return GIORNO_PRIMA
    date = [(int(d[1]), int(d[2])) for d in DATA.finditer(testo)]
    giorno, mese = any(a > 12 for a, _ in date), any(b > 12 for _, b in date)
    if giorno == mese:
        return None
    return GIORNO_PRIMA if giorno else MESE_PRIMA


def in_numero(testo, date=GIORNO_PRIMA):
    """'1.234,56' -> 1234.56; lascia testo i codici tipo '00123'. date: vedi ordine_date."""
    if testo is None:
        return None
    testo = ILLEGAL_CHARACTERS_RE.sub("", str(testo)).strip()
    if not testo:
        return None
    d = DATA.fullmatch(testo)
    if d:
        if date is None:
            return testo
        giorno, mese = (d[1], d[2]) if date == GIORNO_PRIMA else (d[2], d[1])
        try:
            return datetime.datetime(int(d[3]), int(mese), int(giorno))
        except ValueError:
            return testo
    inglese = attuale() == "en"
    s = re.sub("€|EUR|[$£]|USD|GBP" if inglese else "€|EUR", "", testo).replace("\u00a0", " ").strip()
    # spazi ammessi solo dopo il segno e prima di %: "10 20" sono due numeri, non 1020
    s = re.sub(r"^([+-])\s+", r"\1", s)
    s = re.sub(r"\s+%$", "%", s)
    percento = s.endswith("%")
    if percento:
        s = s[:-1]
    if s.startswith("+"):
        s = s[1:]
    if inglese and NUMERO_EN.match(s):
        migliaia, decimali = ",", "."
    elif NUMERO_IT.match(s):
        migliaia, decimali = ".", ","
    else:
        return testo
    intero = s.lstrip("-").split(decimali)[0]
    if len(intero) > 1 and intero.startswith("0"):
        return testo  # codice con zeri iniziali: resta testo
    if sum(c.isdigit() for c in s) > 15:
        return testo  # Excel tiene solo 15 cifre: numeri di carta e simili restano testo
    valore = float(s.replace(migliaia, "").replace(decimali, "."))
    if valore.is_integer() and decimali not in s and not percento:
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
            risultato.append(senza_colonne_vuote(righe))
    return risultato


def senza_colonne_vuote(righe):
    piene = [any(c and str(c).strip() for c in colonna) for colonna in zip(*righe)]
    return [[c for c, piena in zip(r, piene) if piena] for r in righe]


def scrivi_cella(foglio, riga, colonna, valore):
    c = foglio.cell(row=riga, column=colonna, value=valore)
    if isinstance(valore, str):
        c.data_type = "s"  # un testo che inizia con "=" non deve diventare una formula
    return c


def scrivi_tabella(foglio, righe, riga_inizio, date):
    for i, riga in enumerate(righe):
        for j, cella in enumerate(riga):
            valore = in_numero(cella, date)
            c = scrivi_cella(foglio, riga_inizio + i, j + 1, valore)
            if i == 0:
                c.font = GRASSETTO
                c.fill = SFONDO_INTESTAZIONE
            elif isinstance(valore, datetime.datetime):
                c.number_format = date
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
    avviso_ocr = date_dubbie = False
    for n, pagina in enumerate(doc, 1):
        ctx.controlla()
        da_ocr = False
        if e_scansione(pagina):
            if not ocr_disponibile():
                avviso_ocr = True
                continue
            ctx.log(t(f"   Pagina {n}: scansione, leggo il testo con l'OCR...",
                      f"   Page {n}: scan, reading the text with OCR..."))
            _doc_ocr, pagina, _ = ocr(pagina)  # _doc_ocr tiene viva la pagina
            da_ocr = True
            pagine_ocr += 1
        testi.append(pagina.get_text())
        date = ordine_date(testi[-1])
        date_dubbie = date_dubbie or date is None and bool(DATA.search(testi[-1]))
        tabelle = tabelle_della_pagina(pagina, da_ocr)
        if not tabelle:
            continue
        foglio = wb.create_sheet(t(f"Pagina {n}", f"Page {n}"))
        riga = 1
        for tabella in tabelle:
            riga = scrivi_tabella(foglio, tabella, riga, date)
            trovate += 1
        larghezze(foglio)

    if avviso_ocr:
        ctx.avviso(t(f"{pdf.name}: alcune pagine sono scansioni ma l'OCR non è installato, rilancia l'installazione.",
                     f"{pdf.name}: some pages are scans but OCR is not installed, run the installer again."))
    if not "".join(testi).strip():
        raise ValueError(t("nessun testo trovato in questo file", "no text found in this file"))
    if trovate == 0:
        # Nessuna tabella: almeno il testo, una riga per riga del PDF
        foglio = wb.create_sheet(t("Testo", "Text"))
        r = 1
        for testo in testi:
            for linea in testo.splitlines():
                if linea.strip():
                    scrivi_cella(foglio, r, 1, in_numero(linea, ordine_date(testo)))
                    r += 1
        larghezze(foglio)
        ctx.log(t("   Nessuna tabella trovata: ho copiato il testo nel foglio 'Testo'.",
                  "   No tables found: I copied the text to the 'Text' sheet."))
    if pagine_ocr:
        ctx.log(t(f"   OCR usato su {pagine_ocr} pagine: controlla i valori, l'OCR può sbagliare qualche carattere.",
                  f"   OCR used on {quante(pagine_ocr, 'page')}: check the values, OCR can get some characters wrong."))
    if date_dubbie:  # solo in inglese
        ctx.log("   Some dates could be day/month or month/day: I left them as text.")

    out = nome_libero(pdf.parent, pdf.stem, ".xlsx")
    wb.save(out)
    ctx.log(t(f"   Creato: {out.name}  ({trovate} tabelle)", f"   Created: {out.name}  ({quante(trovate, 'table')})"))
    return out


def esegui(file, opzioni, ctx):
    creati = []
    for i, f in enumerate(file):
        ctx.controlla()
        ctx.log(t(f"Converto {f.name}", f"Converting {f.name}"))
        creati.append(converti(f, ctx))
        ctx.avanzamento(i + 1, len(file))
    return creati


STRUMENTO = Strumento(
    nome=Doppia("PDF in Excel", "PDF to Excel"),
    descrizione=Doppia("Porta le tabelle di PDF, scansioni e foto in un foglio Excel",
                       "Moves tables from PDFs, scans and photos into an Excel sheet"),
    estensioni=PDF | IMMAGINI,
    esegui=esegui,
    nota=Doppia("Numeri, percentuali e date diventano valori veri, usabili nelle formule. "
                "Con scansioni e foto controlla gli importi.",
                "Numbers, percentages and dates become real values you can use in formulas. "
                "With scans and photos, check the amounts."),
)
