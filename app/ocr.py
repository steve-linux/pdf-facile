"""OCR in locale, condiviso dagli strumenti.

Usa il motore Tesseract incluso in PyMuPDF: servono solo i file della
lingua nella cartella "tessdata" accanto agli script.
"""
import os
import sys
from pathlib import Path

import pymupdf

try:  # serve per trovare e togliere le righe delle tabelle prima dell'OCR
    import cv2
    import numpy as np
except Exception:
    cv2 = None

TESSDATA = Path(__file__).resolve().parent / "tessdata"
DPI_OCR = 300
LINGUE = "ita+eng"


def ocr_disponibile():
    return (TESSDATA / "ita.traineddata").exists()


def e_scansione(pagina):
    """Pagina fatta solo di immagini, senza testo selezionabile."""
    return len(pagina.get_text().strip()) < 20 and bool(pagina.get_images())


def _sfondo(img, pagina):
    """Colore dello sfondo in ogni punto. Le immagini grandi sono stimate da
    sole: il bianco del foglio attorno non deve falsare i bordi di quelle scure.
    Quelle piccole no: certe scansioni sono salvate a strisce."""
    sfondo = cv2.medianBlur(img, 31)
    scala = img.shape[1] / pagina.rect.width
    for info in pagina.get_image_info():
        r = pymupdf.Rect(info["bbox"]) * pagina.rotation_matrix
        x0, y0 = max(0, round(r.x0 * scala)), max(0, round(r.y0 * scala))
        zona = img[y0:max(0, round(r.y1 * scala)), x0:max(0, round(r.x1 * scala))]
        if min(zona.shape) > 31 and zona.size > img.size * 0.1:
            sfondo[y0:y0 + zona.shape[0], x0:x0 + zona.shape[1]] = cv2.medianBlur(zona.copy(), 31)
    return sfondo


def _chiaro_su_scuro(img, sfondo, misura):
    """Zone con scritte chiare su fondo scuro (schermate, titoli su fascia
    colorata): lì l'immagine va invertita. Una carta in ombra ha invece
    scritte più scure dello sfondo e resta com'è."""
    piu_chiaro = cv2.blur(cv2.subtract(img, sfondo).astype(np.float32), (61, 61))
    piu_scuro = cv2.blur(cv2.subtract(sfondo, img).astype(np.float32), (61, 61))
    zone = ((sfondo < 128) & (piu_chiaro >= piu_scuro)).astype(np.uint8)
    return cv2.resize(zone, (misura[1], misura[0]), interpolation=cv2.INTER_NEAREST) > 0


def riconosci(pix):
    """Dall'immagine di una pagina a un PDF (byte) con il solo testo, invisibile e al suo posto.

    La versione web la sostituisce: lì Tesseract è un componente separato (vedi web/ponte.py).
    """
    return pix.pdfocr_tobytes(language=LINGUE, tessdata=str(TESSDATA))


def ocr(pagina):
    """OCR di una pagina (anche foto fatte col telefono).

    Restituisce (doc, pagina_ocr, segmenti): pagina_ocr contiene il testo
    riconosciuto (invisibile, nelle posizioni originali); segmenti è la
    lista delle righe delle tabelle trovate, come (x0, y0, x1, y1) in punti.
    """
    pix = pagina.get_pixmap(dpi=DPI_OCR, colorspace=pymupdf.csGRAY)
    segmenti = []
    if cv2 is not None:
        img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.h, pix.stride)[:, :pix.w].copy()
        # Uniforma la luce (foto col telefono, ombre, fogli ingialliti):
        # divide l'immagine per il suo sfondo stimato, così la carta diventa bianca
        piccola = cv2.resize(img, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA)
        piccolo_sfondo = _sfondo(piccola, pagina)
        sfondo = cv2.resize(piccolo_sfondo, (img.shape[1], img.shape[0]))
        chiaro_su_scuro = _chiaro_su_scuro(piccola, piccolo_sfondo, img.shape)
        negativo = cv2.divide(255 - img, 255 - sfondo, scale=255)
        img = np.where(chiaro_su_scuro, negativo, cv2.divide(img, sfondo, scale=255))
        bn = cv2.adaptiveThreshold(img, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 25, 15)
        k = DPI_OCR // 2  # solo righe lunghe almeno ~1,3 cm: non tocca le lettere grandi
        orizz = cv2.morphologyEx(bn, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (k, 1)))
        vert = cv2.morphologyEx(bn, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, k)))
        scala = 72 / DPI_OCR
        for maschera, orizzontale in ((orizz, True), (vert, False)):
            contorni, _ = cv2.findContours(maschera, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            for c in contorni:
                x, y, w, h = cv2.boundingRect(c)
                if orizzontale:
                    yc = (y + h / 2) * scala
                    segmenti.append((x * scala, yc, (x + w) * scala, yc))
                else:
                    xc = (x + w / 2) * scala
                    segmenti.append((xc, y * scala, xc, (y + h) * scala))
        img[cv2.dilate(cv2.bitwise_or(orizz, vert), np.ones((3, 3), np.uint8)) > 0] = 255
        pix = pymupdf.Pixmap(pymupdf.csGRAY, pix.w, pix.h, img.tobytes(), False)
    pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
    pix.set_dpi(DPI_OCR, DPI_OCR)
    doc = pymupdf.open("pdf", riconosci(pix))
    return doc, doc[0], segmenti


def _righe_di_tabella(segmenti, tolleranza=3):
    """Tiene solo le righe che formano una griglia (incrociano almeno 3 righe
    dell'altro verso): scarta bordi della foto, cornici e righe isolate."""
    orizz = [s for s in segmenti if s[1] == s[3]]
    vert = [s for s in segmenti if s[0] == s[2]]

    def incrocia(o, v):
        return (o[0] - tolleranza <= v[0] <= o[2] + tolleranza
                and v[1] - tolleranza <= o[1] <= v[3] + tolleranza)

    # ripete finché stabile: una riga resta solo se incrocia righe che restano
    while True:
        nuove_o = [o for o in orizz if sum(incrocia(o, v) for v in vert) >= 3]
        nuove_v = [v for v in vert if sum(incrocia(o, v) for o in nuove_o) >= 3]
        if len(nuove_o) == len(orizz) and len(nuove_v) == len(vert):
            return orizz + vert
        orizz, vert = nuove_o, nuove_v


def sembra_testo(testo):
    """Scarta i 'disegni' letti come lettere (righe, macchie, venature)."""
    t = testo.strip()
    utili = sum(c.isalnum() for c in t)
    return utili >= 1 and utili / len(t) >= 0.4


def _font_testo():
    """Arial su Windows (ha l'euro e le accentate), altrimenti Helvetica."""
    windir = os.environ.get("WINDIR", r"C:\Windows")
    candidati = [Path(windir) / "Fonts" / n for n in ("arial.ttf", "calibri.ttf")]
    candidati.append(Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
    for f in candidati:
        if f.exists():
            return str(f)
    if sys.platform.startswith("linux"):  # ogni distribuzione li tiene in una cartella diversa
        from caratteri import di_sistema

        for nome in ("dejavusans", "liberationsans", "arial", "notosans"):
            if nome in di_sistema():
                return str(di_sistema()[nome])
    return None


def _font():
    """Restituisce (file del font o None, oggetto Font per misurare il testo)."""
    file_font = _font_testo()
    return file_font, (pymupdf.Font(fontfile=file_font) if file_font else pymupdf.Font("helv"))


def pezzi_di_testo(pagina_ocr, misura):
    """Raggruppa le parole riconosciute in frasi/celle.

    Restituisce una lista di (origine, testo, dimensione) già adattati
    alla larghezza originale.
    """
    righe = []
    for blocco in pagina_ocr.get_text("dict")["blocks"]:
        for linea in blocco.get("lines", []):
            parole = sorted((sp for sp in linea["spans"] if sembra_testo(sp["text"])),
                            key=lambda sp: sp["bbox"][0])
            if parole:
                righe.append(parole)
    if not righe:
        return []
    # dimensione tipica del testo della pagina: scarta le "scritte" enormi (macchie)
    tutte = sorted(sp["size"] for r in righe for sp in r)
    tipica = tutte[len(tutte) // 2]
    risultato = []
    for parole in righe:
        dim = sorted(sp["size"] for sp in parole)[len(parole) // 2]
        if dim > tipica * 3:
            continue
        dim = max(4, min(dim, 40))
        # Le parole vicine formano una frase; uno spazio grande separa due colonne
        pezzi = [[parole[0]]]
        for prec, sp in zip(parole, parole[1:]):
            if sp["bbox"][0] - prec["bbox"][2] > dim * 1.2:
                pezzi.append([sp])
            else:
                pezzi[-1].append(sp)
        for pezzo in pezzi:
            testo = " ".join(sp["text"].strip() for sp in pezzo)
            larghezza = pezzo[-1]["bbox"][2] - pezzo[0]["bbox"][0]
            d = dim
            occupata = misura.text_length(testo, fontsize=d)
            if occupata > larghezza > 0:  # rimpicciolisce per restare nello spazio originale
                d = max(4, d * larghezza / occupata)
            risultato.append((pezzo[0]["origin"], testo, d))
    return risultato


def pagina_come_testo(doc_dest, pagina):
    """Aggiunge a doc_dest una copia della pagina scansionata fatta di testo
    vero (e righe delle tabelle), così i convertitori la possono leggere."""
    _doc_ocr, pagina_ocr, segmenti = ocr(pagina)
    nuova = doc_dest.new_page(width=pagina_ocr.rect.width, height=pagina_ocr.rect.height)
    file_font, misura = _font()
    nome_font = "helv"
    if file_font:
        nuova.insert_font(fontname="F0", fontfile=file_font)
        nome_font = "F0"
    for origine, testo, dim in pezzi_di_testo(pagina_ocr, misura):
        nuova.insert_text(origine, testo, fontsize=dim, fontname=nome_font)
    for x0, y0, x1, y1 in _righe_di_tabella(segmenti):
        nuova.draw_line((x0, y0), (x1, y1), width=0.75)
    return nuova


def _in_latin1(testo):
    try:
        testo.encode("latin-1")
        return True
    except UnicodeEncodeError:
        return False


def aggiungi_testo_invisibile(pagina):
    """Rende ricercabile una pagina scansionata: aggiunge il testo OCR
    invisibile sopra l'immagine, nelle stesse posizioni."""
    _doc_ocr, pagina_ocr, _ = ocr(pagina)
    file_font, misura = _font()
    font_inserito = False
    # l'OCR lavora sulla pagina come la si vede: riporta le coordinate
    # nel sistema della pagina se è ruotata
    sx = pagina.rect.width / pagina_ocr.rect.width
    sy = pagina.rect.height / pagina_ocr.rect.height
    n = 0
    for origine, testo, dim in pezzi_di_testo(pagina_ocr, misura):
        # Con Arial gli spazi diventano "spazi unificatori" e cercare due parole di
        # seguito può non trovarle: Arial serve solo per i caratteri che Helvetica non ha
        nome_font = "helv"
        if file_font and not _in_latin1(testo):
            if not font_inserito:
                pagina.insert_font(fontname="F0", fontfile=file_font)
                font_inserito = True
            nome_font = "F0"
        o = pymupdf.Point(origine)
        punto = pymupdf.Point(o.x * sx, o.y * sy) * pagina.derotation_matrix
        pagina.insert_text(punto, testo, fontsize=dim * sx, fontname=nome_font,
                           render_mode=3, rotate=pagina.rotation)
        n += 1
    return n
