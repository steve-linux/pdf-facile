"""Rende ricercabili i PDF scansionati (testo OCR invisibile sopra l'immagine)."""
from comune import IMMAGINI, PDF, apri_come_pdf, nome_libero
from lingua import Doppia, quante, t
from ocr import aggiungi_testo_invisibile, e_scansione, ocr_disponibile
from strumenti import Strumento


def esegui(file, opzioni, ctx):
    if not ocr_disponibile():
        raise ValueError(t("l'OCR non è installato: rilancia l'installazione",
                           "OCR is not installed: run the installer again"))
    creati = []
    for i, f in enumerate(file):
        ctx.controlla()
        doc = apri_come_pdf(f)
        lette = 0
        for n, pagina in enumerate(doc, 1):
            ctx.controlla()
            if e_scansione(pagina):
                ctx.log(t(f"{f.name}: leggo la pagina {n} di {doc.page_count}...",
                          f"{f.name}: reading page {n} of {doc.page_count}..."))
                aggiungi_testo_invisibile(pagina)
                lette += 1
            ctx.avanzamento(i + n / doc.page_count, len(file))
        if not lette:
            ctx.log(t(f"{f.name}: ha già il testo, non serve l'OCR",
                      f"{f.name}: already has text, no OCR needed"))
            continue
        out = nome_libero(f.parent, t(f"{f.stem} (ricercabile)", f"{f.stem} (searchable)"), ".pdf")
        doc.save(out, garbage=3, deflate=True)
        ctx.log(t(f"   Creato {out.name} ({lette} pagine lette)",
                  f"   Created {out.name} ({quante(lette, 'page')} read)"))
        creati.append(out)
    return creati


STRUMENTO = Strumento(
    nome=Doppia("Rendi PDF ricercabile", "Make PDF searchable"),
    descrizione=Doppia("Nelle scansioni si potrà cercare e copiare il testo",
                       "Lets you search and copy the text in scans"),
    estensioni=PDF | IMMAGINI,
    esegui=esegui,
    nota=Doppia("Il PDF resta identico alla vista, ma con Ctrl+F si trovano le parole. "
                "Funziona anche con le foto.",
                "The PDF looks the same, but Ctrl+F finds the words. It works with photos too."),
)
