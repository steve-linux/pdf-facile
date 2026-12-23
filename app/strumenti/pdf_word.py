"""Converte PDF (e foto di documenti) in Word. Le scansioni passano dall'OCR."""
import os
import tempfile
from pathlib import Path

import pymupdf
from pdf2docx import Converter

from comune import IMMAGINI, PDF, apri_come_pdf, nome_libero
from lingua import Doppia, t
from ocr import e_scansione, ocr_disponibile, pagina_come_testo
from strumenti import Strumento


def prepara(f, ctx):
    """Restituisce (pdf da convertire, file temporaneo o None, pagine con OCR)."""
    doc = apri_come_pdf(f)
    scansionate = [i for i, p in enumerate(doc) if e_scansione(p)]
    if not scansionate and f.suffix.lower() == ".pdf":
        return f, None, 0
    if scansionate and not ocr_disponibile():
        ctx.avviso(t(f"{f.name}: ci sono pagine scansionate ma l'OCR non è installato, rilancia l'installazione.",
                     f"{f.name}: some pages are scans but OCR is not installed, run the installer again."))
        scansionate = []
    nuovo = pymupdf.open()
    for i, pagina in enumerate(doc):
        ctx.controlla()
        if i in scansionate:
            ctx.log(t(f"   Pagina {i + 1}: scansione, leggo il testo con l'OCR...",
                      f"   Page {i + 1}: scan, reading the text with OCR..."))
            pagina_come_testo(nuovo, pagina)
        else:
            nuovo.insert_pdf(doc, from_page=i, to_page=i)
    fd, tmp = tempfile.mkstemp(suffix=".pdf")
    os.close(fd)
    nuovo.save(tmp, garbage=3, deflate=True)
    return Path(tmp), Path(tmp), len(scansionate)


def esegui(file, opzioni, ctx):
    creati = []
    for i, f in enumerate(file):
        ctx.controlla()
        ctx.log(t(f"Converto {f.name}", f"Converting {f.name}"))
        tmp = None
        try:
            sorgente, tmp, pagine_ocr = prepara(f, ctx)
            out = nome_libero(f.parent, f.stem, ".docx")
            c = Converter(str(sorgente))
            c.convert(str(out))
            c.close()
            ctx.log(t(f"   Creato {out.name}", f"   Created {out.name}"))
            if pagine_ocr:
                ctx.log(t("   Rileggi il testo: l'OCR può sbagliare qualche carattere.",
                          "   Check the text: OCR can get some characters wrong."))
            creati.append(out)
        finally:
            if tmp is not None:
                try:
                    tmp.unlink()
                except OSError:
                    pass
        ctx.avanzamento(i + 1, len(file))
    return creati


STRUMENTO = Strumento(
    nome=Doppia("PDF in Word", "PDF to Word"),
    descrizione=Doppia("Trasforma PDF, scansioni e foto in documenti Word modificabili",
                       "Turns PDFs, scans and photos into editable Word documents"),
    estensioni=PDF | IMMAGINI,
    esegui=esegui,
    nota=Doppia("Scansioni e foto vengono lette con l'OCR: si ottiene il testo, "
                "senza loghi e timbri. Rileggi sempre il risultato.",
                "Scans and photos are read with OCR: you get the text, "
                "without logos and stamps. Always check the result."),
)
