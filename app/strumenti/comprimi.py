"""Riduce il peso dei PDF abbassando la risoluzione delle immagini, e se si vuole toglie i colori."""
import io
import re

import pymupdf

from comune import PDF, apri_pdf, dimensione_leggibile, nome_libero
from lingua import Doppia, t
from strumenti import Opzione, Strumento

LIVELLI = {  # etichetta: (dpi delle immagini, qualità JPEG)
    Doppia("Leggera (qualità alta)", "Light (high quality)"): (200, 85),
    Doppia("Media (consigliata)", "Medium (recommended)"): (150, 75),
    Doppia("Forte (file più piccolo)", "Strong (smaller file)"): (100, 60),
}
A_COLORI = Doppia("Lascia i colori", "Keep the colours")
GRIGIO = Doppia("Bianco e nero", "Black and white")
COLORE = re.compile(rb"(?<![\w.#/-])((?:[\d.]+\s+){2,3}[\d.]+)\s+(rg|RG|k|K)(?!\w)")


def _in_grigio(m):
    """Un colore scritto in un disegno, come "1 0 0 rg", diventa il grigio con la stessa luce."""
    v = [float(x) for x in m[1].split()]
    if len(v) != {b"rg": 3, b"k": 4}[m[2].lower()]:
        return m[0]
    if len(v) == 4:
        v = [1 - min(c + v[3], 1) for c in v[:3]]
    return f"{.3 * v[0] + .59 * v[1] + .11 * v[2]:.3f} {'g' if m[2].islower() else 'G'}".encode()


def _campi_in_grigio(doc):
    """I campi dei moduli, che MuPDF lascia a colori."""
    for pagina in doc:
        for w in pagina.widgets() or ():
            aspetto = doc.xref_get_key(w.xref, "DA")
            if aspetto[0] == "string":
                doc.xref_set_key(w.xref, "DA", pymupdf.get_pdf_str(COLORE.sub(_in_grigio, aspetto[1].encode()).decode()))
            for chiave in ("BG", "BC"):
                tipo, valore = doc.xref_get_key(w.xref, f"MK/{chiave}")
                v = valore.strip("[] ").split()
                if tipo == "array" and len(v) in (3, 4):
                    grigio = COLORE.sub(_in_grigio, f"{' '.join(v)} {'rg' if len(v) == 3 else 'k'}".encode()).split()[0]
                    doc.xref_set_key(w.xref, f"MK/{chiave}", f"[{grigio.decode()}]")
            for x in map(int, re.findall(r"(\d+) 0 R", doc.xref_get_key(w.xref, "AP")[1])):
                for y in [x] if doc.xref_is_stream(x) else map(int, re.findall(r"(\d+) 0 R", doc.xref_object(x))):
                    if doc.xref_is_stream(y):
                        doc.update_stream(y, COLORE.sub(_in_grigio, doc.xref_stream(y)))


def _una_per_una(doc, dpi, qualita):
    """Come rewrite_images, che però rovina i PDF con sfumature e motivi: spariscono, oppure si ferma con un errore."""
    grandi = {}  # quanto si vede grande ogni immagine, in pollici
    for pagina in doc:
        for i in pagina.get_image_info(xrefs=True):
            m = pymupdf.Matrix(i["transform"])
            larga = abs(pymupdf.Point(m.a, m.b)) / 72
            grandi[i["xref"]] = max(grandi.get(i["xref"], 0), larga)
    for xref, larga in grandi.items():
        if not xref or not larga or doc.xref_get_key(xref, "ImageMask")[1] == "true" or \
                doc.xref_get_key(xref, "BitsPerComponent")[1] != "8" or doc.xref_get_key(xref, "Mask")[0] != "null":
            continue
        try:
            pix = pymupdf.Pixmap(doc, xref)
            if pix.alpha or not pix.colorspace or pix.colorspace.n not in (1, 3):
                pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.Pixmap(pix, 0) if pix.alpha else pix)
            im = pix.pil_image()
        except Exception:  # un'immagine rovinata resta com'è
            continue
        if im.width / larga > dpi + 10:
            im = im.resize([max(round(v * dpi * larga / im.width), 1) for v in im.size])
        dati = io.BytesIO()
        im.save(dati, "JPEG", quality=qualita)
        dati = dati.getvalue()
        if len(dati) >= len(doc.xref_stream_raw(xref)):
            continue
        doc.update_stream(xref, dati, compress=False)
        for chiave, valore in (("Filter", "/DCTDecode"), ("DecodeParms", "null"), ("Decode", "null"), ("Width", im.width),
                               ("Height", im.height), ("ColorSpace", "/DeviceRGB" if im.mode == "RGB" else "/DeviceGray")):
            doc.xref_set_key(xref, chiave, str(valore))


def _con_motivi(doc):
    return any("/PatternType" in doc.xref_object(x, compressed=True) for x in range(1, doc.xref_length()))


def _riduci(f, grigio, dpi, qualita, out):
    doc = apri_pdf(f)
    try:
        if grigio:
            # Dopo recolor bisogna salvare e riaprire: garbage=4 scambierebbe tra loro i caratteri delle pagine, e
            # rewrite_images rovinerebbe le foto
            doc.recolor(1)
            doc = _riaperto(doc)
            _campi_in_grigio(doc)
        if grigio or _con_motivi(doc):
            _una_per_una(doc, dpi, qualita)
            doc = _riaperto(doc)
        else:
            doc.rewrite_images(dpi_threshold=dpi + 10, dpi_target=dpi, quality=qualita,
                               lossy=True, lossless=True, bitonal=True, color=True, gray=True)
        doc.save(out, garbage=4, deflate=True, clean=True)
    finally:
        doc.close()


def _riaperto(doc):
    with doc:
        return pymupdf.open("pdf", doc.tobytes(garbage=1))


def esegui(file, opzioni, ctx):
    dpi, qualita = LIVELLI[opzioni["livello"]]
    grigio = opzioni["colori"] == GRIGIO
    creati = []
    for i, f in enumerate(file):
        ctx.controlla()
        ctx.log(t(f"Comprimo {f.name}...", f"Compressing {f.name}..."))
        prima = f.stat().st_size
        nome = t(f"{f.stem} (bianco e nero)", f"{f.stem} (black and white)") if grigio else \
            t(f"{f.stem} (compresso)", f"{f.stem} (compressed)")
        out = nome_libero(f.parent, nome, ".pdf")
        _riduci(f, grigio, dpi, qualita, out)
        dopo = out.stat().st_size
        if dopo < prima:
            risparmio = 100 - dopo * 100 // prima
            ctx.log(f"   {dimensione_leggibile(prima)} -> {dimensione_leggibile(dopo)} (-{risparmio}%)")
            creati.append(out)
        elif grigio:  # il file serve lo stesso, per com'è fatto e non per quanto pesa
            ctx.log(t(f"   {f.name} adesso è in bianco e nero, ma era già leggero ({dimensione_leggibile(prima)})",
                      f"   {f.name} is now black and white, but it was already small ({dimensione_leggibile(prima)})"))
            creati.append(out)
        else:
            out.unlink()
            ctx.log(t(f"   {f.name} è già leggero ({dimensione_leggibile(prima)}): non serve comprimerlo",
                      f"   {f.name} is already small ({dimensione_leggibile(prima)}): no need to compress it"))
        ctx.avanzamento(i + 1, len(file))
    return creati


STRUMENTO = Strumento(
    nome=Doppia("Comprimi PDF", "Compress PDF"),
    descrizione=Doppia("Rende i PDF più leggeri, per mandarli via email",
                       "Makes PDFs smaller, to send them by email"),
    estensioni=PDF,
    esegui=esegui,
    opzioni=[Opzione("livello", Doppia("Compressione", "Compression"), list(LIVELLI), "Media (consigliata)"),
             Opzione("colori", Doppia("Colori", "Colours"), [A_COLORI, GRIGIO], A_COLORI,
                     Doppia("In bianco e nero le foto diventano in toni di grigio.", "In black and white, photos become shades of grey."))],
    nota=Doppia("Funziona soprattutto con PDF scansionati o pieni di foto. L'originale non viene toccato.",
                "Works best with scanned PDFs or PDFs full of photos. The original is not changed."),
)
