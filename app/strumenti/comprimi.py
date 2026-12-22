"""Riduce il peso dei PDF abbassando la risoluzione delle immagini."""
from comune import PDF, apri_pdf, dimensione_leggibile, nome_libero
from strumenti import Opzione, Strumento

LIVELLI = {  # etichetta: (dpi delle immagini, qualità JPEG)
    "Leggera (qualità alta)": (200, 85),
    "Media (consigliata)": (150, 75),
    "Forte (file più piccolo)": (100, 60),
}


def esegui(file, opzioni, ctx):
    dpi, qualita = LIVELLI[opzioni["livello"]]
    creati = []
    for i, f in enumerate(file):
        ctx.controlla()
        ctx.log(f"Comprimo {f.name}...")
        prima = f.stat().st_size
        with apri_pdf(f) as doc:
            doc.rewrite_images(dpi_threshold=dpi + 10, dpi_target=dpi, quality=qualita,
                               lossy=True, lossless=True, bitonal=True, color=True, gray=True)
            out = nome_libero(f.parent, f"{f.stem} (compresso)", ".pdf")
            doc.save(out, garbage=4, deflate=True, clean=True)
        dopo = out.stat().st_size
        if dopo >= prima:
            out.unlink()
            ctx.log(f"   {f.name} è già leggero ({dimensione_leggibile(prima)}): non serve comprimerlo")
        else:
            risparmio = 100 - dopo * 100 // prima
            ctx.log(f"   {dimensione_leggibile(prima)} -> {dimensione_leggibile(dopo)} (-{risparmio}%)")
            creati.append(out)
        ctx.avanzamento(i + 1, len(file))
    return creati


STRUMENTO = Strumento(
    nome="Comprimi PDF",
    descrizione="Rende i PDF più leggeri, per esempio da mandare via email",
    estensioni=PDF,
    esegui=esegui,
    opzioni=[Opzione("livello", "Compressione", list(LIVELLI), "Media (consigliata)")],
    nota="Funziona soprattutto con PDF scansionati o pieni di foto. L'originale non viene toccato.",
)
