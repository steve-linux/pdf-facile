"""Funzioni comuni a tutti gli strumenti: file, nomi, immagini."""
import io
import re
import shutil
from contextlib import contextmanager
from pathlib import Path

import pymupdf
from PIL import Image, ImageOps

from lingua import quante, t

try:  # foto HEIC degli iPhone, se il componente è installato
    from pillow_heif import register_heif_opener

    register_heif_opener()
except Exception:
    pass

PDF = {".pdf"}
IMMAGINI = {".jpg", ".jpeg", ".png", ".bmp", ".gif", ".tif", ".tiff", ".webp", ".heic", ".heif"}

A4_CORTO, A4_LUNGO = 595, 842  # punti
MARGINE = 20


class Annullato(Exception):
    """L'utente ha chiesto di fermare il lavoro."""


def chiave_naturale(p: Path):
    """Ordina 'file 2' prima di 'file 10'."""
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", p.name)]


def raccogli(percorsi, estensioni):
    """File con le estensioni volute; le cartelle vengono aperte (un livello)."""
    trovati = []
    for a in percorsi:
        p = Path(a)
        if p.is_dir():
            try:
                trovati += sorted((f for f in p.iterdir() if f.is_file() and f.suffix.lower() in estensioni),
                                  key=chiave_naturale)
            except OSError:  # cartella senza permesso di lettura
                continue
        elif p.is_file() and p.suffix.lower() in estensioni:
            trovati.append(p)
    visti, unici = set(), []
    for f in trovati:
        if f.resolve() not in visti:
            visti.add(f.resolve())
            unici.append(f)
    return unici


def nome_libero(cartella: Path, base: str, estensione: str) -> Path:
    """'base.ext', oppure 'base (2).ext' ecc. se esiste già."""
    out = cartella / f"{base}{estensione}"
    n = 2
    while out.exists():
        out = cartella / f"{base} ({n}){estensione}"
        n += 1
    return out


def cartella_libera(cartella: Path, base: str) -> Path:
    out = cartella / base
    n = 2
    while out.exists():
        out = cartella / f"{base} ({n})"
        n += 1
    out.mkdir(parents=True)
    return out


@contextmanager
def cartella_risultati(cartella: Path, base: str):
    """Cartella nuova per i risultati; se il lavoro si ferma a metà viene tolta."""
    out = cartella_libera(cartella, base)
    try:
        yield out
    except BaseException:
        shutil.rmtree(out, ignore_errors=True)
        raise


def apri_pdf(file: Path, protetto=False):
    """Apre un PDF; errore chiaro se protetto o danneggiato.

    protetto=True: accetta anche i file con password, ancora da sbloccare.
    """
    try:
        doc = pymupdf.open(file)
    except Exception:
        raise ValueError(t("file danneggiato o non è un PDF valido", "the file is damaged or is not a valid PDF"))
    if not protetto and doc.needs_pass and not doc.authenticate(""):
        raise ValueError(t("il file è protetto da password: usa prima lo strumento \"Togli password\"",
                           "the file is protected by a password: use the \"Remove password\" tool first"))
    return doc


def immagine_pronta(file: Path, numero=0):
    """(byte, larghezza, altezza) dell'immagine raddrizzata, pronta per il PDF.

    numero: quale pagina prendere, per i TIFF che ne contengono più di una.
    """
    with Image.open(file) as im:
        formato = im.format
        if numero:
            im.seek(numero)
        orientamento = im.getexif().get(0x0112, 1)
        if formato == "JPEG" and orientamento == 1 and im.mode in ("RGB", "L"):
            return file.read_bytes(), im.width, im.height  # nessuna ricompressione
        im = ImageOps.exif_transpose(im)
        if im.mode in ("RGBA", "LA", "P", "PA"):
            im = im.convert("RGBA")
            sfondo = Image.new("RGB", im.size, "white")
            sfondo.paste(im, mask=im.getchannel("A"))
            im = sfondo
        elif im.mode.startswith("I;16"):  # 16 bit per punto: porta i valori a 8 bit
            im = im.convert("I").point(lambda v: v / 257).convert("L")
        elif im.mode not in ("RGB", "L"):
            im = im.convert("RGB")
        buf = io.BytesIO()
        if formato in ("JPEG", "MPO", "HEIF", "WEBP"):
            im.save(buf, "JPEG", quality=92)
        else:  # screenshot, scansioni: senza perdita di qualità
            im.save(buf, "PNG")
        return buf.getvalue(), im.width, im.height


def aggiungi_immagine(doc, file: Path):
    """Aggiunge una pagina A4 (verticale o orizzontale) con l'immagine.

    I TIFF con più pagine (fax, scansioni) diventano altrettante pagine.
    """
    with Image.open(file) as im:
        quante = getattr(im, "n_frames", 1) if im.format == "TIFF" else 1
    for numero in range(quante):
        dati, w, h = immagine_pronta(file, numero)
        larg, alt = (A4_LUNGO, A4_CORTO) if w > h else (A4_CORTO, A4_LUNGO)
        pagina = doc.new_page(width=larg, height=alt)
        area = pymupdf.Rect(MARGINE, MARGINE, larg - MARGINE, alt - MARGINE)
        pagina.insert_image(area, stream=dati, keep_proportion=True)


def apri_come_pdf(file: Path):
    """PDF aperto; un'immagine diventa un PDF di una pagina."""
    if file.suffix.lower() in IMMAGINI:
        doc = pymupdf.open()
        aggiungi_immagine(doc, file)
        return doc
    return apri_pdf(file)


def leggi_pagine(testo: str, totale: int):
    """'1-3, 7, 10-' -> [0, 1, 2, 6, 9, ...] (indici da 0). Vuoto = tutte."""
    testo = (testo or "").replace(" ", "").replace(";", ",")
    if not testo:
        return list(range(totale))
    pagine = []
    for parte in testo.split(","):
        if not parte:
            continue
        m = re.fullmatch(r"(\d*)-(\d*)", parte)
        if m and parte != "-":
            inizio = int(m[1]) if m[1] else 1
            fine = int(m[2]) if m[2] else totale
        elif parte.isdigit():
            inizio = fine = int(parte)
        else:
            raise ValueError(t(f"'{parte}' non è un numero di pagina valido (esempio: 1-3, 7)",
                               f"'{parte}' is not a valid page number (example: 1-3, 7)"))
        if inizio < 1 or fine > totale or inizio > fine:
            raise ValueError(t(f"pagine {parte} fuori dal documento (ha {totale} pagine)",
                               f"not in the document: {parte} (it has {quante(totale, 'page')})"))
        pagine += [p for p in range(inizio - 1, fine) if p not in pagine]
    if not pagine:
        raise ValueError(t(f"'{testo}' non indica nessuna pagina (esempio: 1-3, 7)",
                           f"'{testo}' doesn't match any page (example: 1-3, 7)"))
    return pagine


def scrivi_pagine(pagine):
    """Il contrario di leggi_pagine: [0, 1, 2, 6] -> '1-3, 7'."""
    tratti = []
    for p in pagine:
        if tratti and p == tratti[-1][1] + 1:
            tratti[-1][1] = p
        else:
            tratti.append([p, p])
    return ", ".join(f"{a + 1}" if a == b else f"{a + 1}-{b + 1}" for a, b in tratti)


def dimensione_leggibile(byte: int) -> str:
    for unita in ("byte", "KB", "MB", "GB"):
        if byte < 1024 or unita == "GB":
            if unita == "byte":
                return t(f"{byte:.0f} byte", quante(byte, "byte"))
            return f"{byte:.1f} {unita}".replace(".", t(",", "."))
        byte /= 1024


def metti_sopra(pagina, area, segno, sotto=False, riempi=False):
    """Mette la prima pagina del PDF 'segno' nel rettangolo area della pagina, come la si vede.
    riempi: la allarga fino a riempire l'area, anche se le proporzioni sono diverse.

    La pagina si raddrizza un momento: se è ruotata, PyMuPDF sbaglia posto quando il foglio
    non comincia dal punto zero (succede con i PDF ritagliati da altri programmi).
    """
    giro = pagina.rotation
    area = pymupdf.Rect(area) * pagina.derotation_matrix
    pagina.set_rotation(0)
    try:
        pagina.show_pdf_page(area, segno, 0, rotate=giro, overlay=not sotto, keep_proportion=not riempi)
    finally:
        pagina.set_rotation(giro)


def immagine_trasparente(file: Path, massimo=1600):
    """L'immagine raddrizzata, con la sua trasparenza: per i loghi e le firme."""
    try:
        with Image.open(file) as im:
            im = ImageOps.exif_transpose(im)
            if im.mode.startswith("I;16"):
                im = im.convert("I").point(lambda v: v / 257).convert("L")
            im = im.convert("RGBA")
    except Exception:
        raise ValueError(t(f"non riesco a leggere l'immagine {Path(file).name}",
                           f"I can't read the image {Path(file).name}"))
    im.thumbnail((massimo, massimo))
    return im
