"""Salva le foto e le immagini contenute in un PDF, una per una, con la loro qualità originale."""
import hashlib
import io
import re

import pymupdf
from PIL import Image

from comune import PDF, apri_pdf, cartella_risultati
from lingua import Doppia, quante, t
from strumenti import Opzione, Strumento

SALTA = Doppia("Salta icone e fregi", "Skip icons and decorations")
TUTTE = Doppia("Salva anche le più piccole", "Save the small ones too")
PICCOLA = 100  # punti dell'immagine: se il lato corto ne ha meno è un'icona, una riga o uno sfondo ripetuto

GIRA = {  # come girare l'immagine per vederla come sulla pagina, dal verso dei suoi due lati
    (1, 0, 0, 1): None, (0, 1, -1, 0): Image.Transpose.ROTATE_270, (-1, 0, 0, -1): Image.Transpose.ROTATE_180,
    (0, -1, 1, 0): Image.Transpose.ROTATE_90, (-1, 0, 0, 1): Image.Transpose.FLIP_LEFT_RIGHT,
    (1, 0, 0, -1): Image.Transpose.FLIP_TOP_BOTTOM, (0, 1, 1, 0): Image.Transpose.TRANSPOSE,
    (0, -1, -1, 0): Image.Transpose.TRANSVERSE}
EXIF = {1: None, 2: Image.Transpose.FLIP_LEFT_RIGHT, 3: Image.Transpose.ROTATE_180, 4: Image.Transpose.FLIP_TOP_BOTTOM,
        5: Image.Transpose.TRANSPOSE, 6: Image.Transpose.ROTATE_270, 7: Image.Transpose.TRANSVERSE,
        8: Image.Transpose.ROTATE_90}


def _verso(m):
    """Da che parte è girata l'immagine. Se è storta di qualche grado conta il quarto di giro più vicino."""
    if abs(m.a) + abs(m.d) >= abs(m.b) + abs(m.c):
        return GIRA[1 if m.a >= 0 else -1, 0, 0, 1 if m.d >= 0 else -1]
    return GIRA[0, 1 if m.b >= 0 else -1, 1 if m.c >= 0 else -1, 0]


def _in_linea(pagina):
    """True se ci sono immagini scritte in mezzo ai comandi della pagina, senza un numero loro."""
    doc = pagina.parent
    return any(re.search(rb"\bBI\s.{,400}?\sID\s", doc.xref_stream(x) or b"", re.S)
               for x in {*pagina.get_contents(), *(f[0] for f in pagina.get_xobjects())})


def _sulla_pagina(pagina):
    """Le immagini della pagina, dall'alto in basso: (xref o None, verso, dati se non hanno un xref)."""
    trovate = []
    for i in pagina.get_image_info(hashes=False, xrefs=True):
        m = pymupdf.Matrix(i["transform"]) * pagina.rotation_matrix
        r = pymupdf.Rect(i["bbox"]) * pagina.rotation_matrix
        trovate.append([round(r.y0), round(r.x0), i["xref"], _verso(m), i["number"], min(i["width"], i["height"])])
    if not all(v[2] for v in trovate) and not _in_linea(pagina):  # le altre senza numero sono sfumature
        trovate = [v for v in trovate if v[2]]
    if not all(v[2] for v in trovate):
        dati = {b["number"]: b["image"] for b in pagina.get_text("dict", flags=pymupdf.TEXT_PRESERVE_IMAGES)["blocks"] if b["type"] == 1}
        for v in trovate:
            v[4] = dati.get(v[4]) if not v[2] else None
    return sorted(trovate, key=lambda v: v[:2])


def _originale(doc, xref):
    """I byte della foto com'erano, se un visualizzatore di immagini la mostra come il PDF."""
    if doc.xref_get_key(xref, "Filter")[1].strip("[]") != "/DCTDecode" or doc.xref_get_key(xref, "ImageMask")[1] == "true":
        return None
    if any(doc.xref_get_key(xref, c)[0] != "null" for c in ("SMask", "Mask", "Decode")):
        return None
    dati = doc.extract_image(xref)
    return dati["image"] if dati and dati["ext"] in ("jpeg", "jpg") and dati["colorspace"] in (1, 3) else None


def _disegnata(doc, xref):
    """L'immagine come la mostra il PDF, con le sue trasparenze."""
    pix = pymupdf.Pixmap(doc, xref)
    if pix.colorspace is None:  # una sagoma di un colore solo: si salva in nero
        return Image.frombytes("L", (pix.width, pix.height), pix.samples).point(lambda v: 255 - v)
    if pix.colorspace.n not in (1, 3) or "Sep" in pix.colorspace.name or "Dev" not in pix.colorspace.name and pix.colorspace.n == 1:
        pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
    im = pix.pil_image()
    tipo, maschera = doc.xref_get_key(xref, "SMask")
    if tipo == "xref":
        sfuma = pymupdf.Pixmap(doc, int(maschera.split()[0]))
        alfa = Image.frombytes("L", (sfuma.width, sfuma.height), sfuma.samples) if sfuma.n == 1 else None
        if alfa and alfa.getextrema()[0] < 255:
            im = im.convert("RGB")
            if alfa.size != im.size:  # la più piccola prende la misura dell'altra
                grande = max(im.size, alfa.size)
                im, alfa = im.resize(grande), alfa.resize(grande)
            im.putalpha(alfa)
    return im


def _pronta(doc, xref, dati, verso):
    """(byte, estensione) dell'immagine raddrizzata."""
    foto = _originale(doc, xref) if xref else dati
    if foto:
        im = Image.open(io.BytesIO(foto))
        era = im.format
        if era == "JPEG" and EXIF.get(im.getexif().get(0x0112, 1)) == verso:
            return foto, ".jpg"
        im.load()
    else:
        im, era = _disegnata(doc, xref), None
        era = "JPEG" if doc.xref_get_key(xref, "Filter")[1].strip("[]").endswith(("/DCTDecode", "/JPXDecode")) else "PNG"
    if verso is not None:
        im = im.transpose(verso)
    fuori = io.BytesIO()
    colori = {"icc_profile": im.info["icc_profile"]} if im.info.get("icc_profile") else {}
    if era == "JPEG" and im.mode in ("RGB", "L"):
        im.save(fuori, "JPEG", quality=95, subsampling=0, **colori)
        return fuori.getvalue(), ".jpg"
    if im.mode == "CMYK":
        im = im.convert("RGB")
    im.save(fuori, "PNG", **(colori if im.mode in ("RGB", "RGBA") else {}))
    return fuori.getvalue(), ".png"


def esegui(file, opzioni, ctx):
    minimo = PICCOLA if opzioni["piccole"] == SALTA else 0
    creati = []
    for i, f in enumerate(file):
        ctx.controlla()
        with apri_pdf(f) as doc:
            cifre = len(str(doc.page_count))
            viste, uguali, salvate, saltate, rovinate = set(), set(), 0, set(), 0
            with cartella_risultati(f.parent, t(f"{f.stem} - immagini estratte", f"{f.stem} - extracted images")) as cartella:
                for pagina in doc:
                    ctx.controlla()
                    sua = 0
                    for *_, xref, verso, dati, lato in _sulla_pagina(pagina):
                        chi = xref or hashlib.sha256(dati or b"").digest()
                        if chi in viste or not (xref or dati):  # un logo ripetuto in ogni pagina si salva una volta
                            continue
                        if lato < minimo:
                            saltate.add(chi)
                            continue
                        viste.add(chi)
                        try:
                            byte, estensione = _pronta(doc, xref, dati, verso)
                        except Exception:
                            rovinate += 1
                            continue
                        impronta = hashlib.sha256(byte).digest()
                        if impronta in uguali:
                            continue
                        uguali.add(impronta)
                        sua += 1
                        salvate += 1
                        nome = f"{f.stem} - {t('pagina', 'page')} {pagina.number + 1:0{cifre}d} - {sua}{estensione}"
                        (cartella / nome).write_bytes(byte)
                    pymupdf.TOOLS.store_shrink(100)  # le immagini grandi non devono restare in memoria
                    ctx.avanzamento(i + (pagina.number + 1) / doc.page_count, len(file))
                if not salvate:
                    if rovinate:
                        raise ValueError(t("le immagini di questo PDF sono rovinate: non riesco a leggerle",
                                           "the images in this PDF are damaged: I can't read them"))
                    if saltate:
                        raise ValueError(t(f"in questo PDF ci sono solo immagini piccole. Per salvarle scegli \"{TUTTE}\"",
                                           f"this PDF only has small images. To save them choose \"{TUTTE.inglese}\""))
                    raise ValueError(t("in questo PDF non ci sono immagini. Per salvare le pagine intere usa \"PDF in immagini\"",
                                       "there are no images in this PDF. To save whole pages use \"PDF to images\""))
        testo = t(f"{f.name}: {salvate} {'immagine' if salvate == 1 else 'immagini'} nella cartella \"{cartella.name}\"",
                  f"{f.name}: {quante(salvate, 'image')} in the folder \"{cartella.name}\"")
        if saltate:
            testo += t(f" ({len(saltate)} {'piccola saltata' if len(saltate) == 1 else 'piccole saltate'})", f" ({len(saltate)} small skipped)")
        ctx.log(testo)
        if rovinate:
            ctx.avviso(t(f"{f.name}: {rovinate} {'immagine rovinata' if rovinate == 1 else 'immagini rovinate'}, non {'salvata' if rovinate == 1 else 'salvate'}",
                         f"{f.name}: {quante(rovinate, 'damaged image')} not saved"))
        creati.append(cartella)
    return creati


STRUMENTO = Strumento(
    nome=Doppia("Estrai immagini", "Extract images"),
    descrizione=Doppia("Salva le foto contenute nel PDF, una per una", "Saves the photos inside the PDF, one by one"),
    estensioni=PDF,
    esegui=esegui,
    opzioni=[Opzione("piccole", Doppia("Immagini piccole", "Small images"), [SALTA, TUTTE], SALTA)],
    nota=Doppia("Le foto vengono salvate con la qualità che hanno nel PDF. Per avere le pagine intere usa \"PDF in immagini\".",
                "Photos are saved with the quality they have in the PDF. To get whole pages use \"PDF to images\"."),
)
