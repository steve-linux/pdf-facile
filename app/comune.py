"""Funzioni comuni a tutti gli strumenti: file, nomi, immagini."""
import io
import re
from pathlib import Path

import pymupdf
from PIL import Image, ImageOps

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
            trovati += sorted((f for f in p.iterdir() if f.is_file() and f.suffix.lower() in estensioni),
                              key=chiave_naturale)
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


def apri_pdf(file: Path):
    """Apre un PDF; errore chiaro se protetto o danneggiato."""
    try:
        doc = pymupdf.open(file)
    except Exception:
        raise ValueError("file danneggiato o non è un PDF valido")
    if doc.needs_pass and not doc.authenticate(""):
        raise ValueError("il file è protetto da password")
    return doc


def immagine_pronta(file: Path):
    """(byte, larghezza, altezza) dell'immagine raddrizzata, pronta per il PDF."""
    with Image.open(file) as im:
        formato = im.format
        orientamento = im.getexif().get(0x0112, 1)
        if formato == "JPEG" and orientamento == 1 and im.mode in ("RGB", "L"):
            return file.read_bytes(), im.width, im.height  # nessuna ricompressione
        im = ImageOps.exif_transpose(im)
        if im.mode in ("RGBA", "LA", "P", "PA"):
            im = im.convert("RGBA")
            sfondo = Image.new("RGB", im.size, "white")
            sfondo.paste(im, mask=im.getchannel("A"))
            im = sfondo
        elif im.mode not in ("RGB", "L"):
            im = im.convert("RGB")
        buf = io.BytesIO()
        if formato in ("JPEG", "MPO", "HEIF", "WEBP"):
            im.save(buf, "JPEG", quality=92)
        else:  # screenshot, scansioni: senza perdita di qualità
            im.save(buf, "PNG")
        return buf.getvalue(), im.width, im.height


def aggiungi_immagine(doc, file: Path):
    """Aggiunge una pagina A4 (verticale o orizzontale) con l'immagine."""
    dati, w, h = immagine_pronta(file)
    larg, alt = (A4_LUNGO, A4_CORTO) if w > h else (A4_CORTO, A4_LUNGO)
    pagina = doc.new_page(width=larg, height=alt)
    area = pymupdf.Rect(MARGINE, MARGINE, larg - MARGINE, alt - MARGINE)
    pagina.insert_image(area, stream=dati, keep_proportion=True)
    return pagina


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
        if m:
            inizio = int(m[1]) if m[1] else 1
            fine = int(m[2]) if m[2] else totale
        elif parte.isdigit():
            inizio = fine = int(parte)
        else:
            raise ValueError(f"'{parte}' non è un numero di pagina valido (esempio: 1-3, 7)")
        if inizio < 1 or fine > totale or inizio > fine:
            raise ValueError(f"pagine {parte} fuori dal documento (ha {totale} pagine)")
        pagine += [p for p in range(inizio - 1, fine) if p not in pagine]
    return pagine


def dimensione_leggibile(byte: int) -> str:
    for unita in ("byte", "KB", "MB", "GB"):
        if byte < 1024 or unita == "GB":
            return f"{byte:.0f} {unita}" if unita == "byte" else f"{byte:.1f} {unita}".replace(".", ",")
        byte /= 1024
