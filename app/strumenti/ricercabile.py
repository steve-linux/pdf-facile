"""Rende ricercabili i PDF scansionati (testo OCR invisibile sopra l'immagine)."""
from comune import IMMAGINI, PDF, apri_come_pdf, nome_libero
from ocr import aggiungi_testo_invisibile, e_scansione, ocr_disponibile
from strumenti import Strumento


def esegui(file, opzioni, ctx):
    if not ocr_disponibile():
        raise ValueError("l'OCR non è installato: rilancia l'installazione")
    creati = []
    for i, f in enumerate(file):
        ctx.controlla()
        doc = apri_come_pdf(f)
        lette = 0
        for n, pagina in enumerate(doc, 1):
            ctx.controlla()
            if e_scansione(pagina):
                ctx.log(f"{f.name}: leggo la pagina {n} di {doc.page_count}...")
                aggiungi_testo_invisibile(pagina)
                lette += 1
            ctx.avanzamento(i + n / doc.page_count, len(file))
        if not lette:
            ctx.log(f"{f.name}: ha già il testo, non serve l'OCR")
            continue
        out = nome_libero(f.parent, f"{f.stem} (ricercabile)", ".pdf")
        doc.save(out, garbage=3, deflate=True)
        ctx.log(f"   Creato {out.name} ({lette} pagine lette)")
        creati.append(out)
    return creati


STRUMENTO = Strumento(
    nome="Rendi PDF ricercabile",
    descrizione="Nelle scansioni si potrà cercare e copiare il testo",
    estensioni=PDF | IMMAGINI,
    esegui=esegui,
    nota="Il PDF resta identico alla vista, ma con Ctrl+F si trovano le parole. "
         "Funziona anche con le foto.",
)
