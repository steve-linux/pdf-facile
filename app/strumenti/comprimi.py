"""Riduce il peso dei PDF abbassando la risoluzione delle immagini."""
from comune import PDF, apri_pdf, dimensione_leggibile, nome_libero
from lingua import Doppia, t
from strumenti import Opzione, Strumento

LIVELLI = {  # etichetta: (dpi delle immagini, qualità JPEG)
    Doppia("Leggera (qualità alta)", "Light (high quality)"): (200, 85),
    Doppia("Media (consigliata)", "Medium (recommended)"): (150, 75),
    Doppia("Forte (file più piccolo)", "Strong (smaller file)"): (100, 60),
}


def esegui(file, opzioni, ctx):
    dpi, qualita = LIVELLI[opzioni["livello"]]
    creati = []
    for i, f in enumerate(file):
        ctx.controlla()
        ctx.log(t(f"Comprimo {f.name}...", f"Compressing {f.name}..."))
        prima = f.stat().st_size
        with apri_pdf(f) as doc:
            doc.rewrite_images(dpi_threshold=dpi + 10, dpi_target=dpi, quality=qualita,
                               lossy=True, lossless=True, bitonal=True, color=True, gray=True)
            out = nome_libero(f.parent, t(f"{f.stem} (compresso)", f"{f.stem} (compressed)"), ".pdf")
            doc.save(out, garbage=4, deflate=True, clean=True)
        dopo = out.stat().st_size
        if dopo >= prima:
            out.unlink()
            ctx.log(t(f"   {f.name} è già leggero ({dimensione_leggibile(prima)}): non serve comprimerlo",
                      f"   {f.name} is already small ({dimensione_leggibile(prima)}): no need to compress it"))
        else:
            risparmio = 100 - dopo * 100 // prima
            ctx.log(f"   {dimensione_leggibile(prima)} -> {dimensione_leggibile(dopo)} (-{risparmio}%)")
            creati.append(out)
        ctx.avanzamento(i + 1, len(file))
    return creati


STRUMENTO = Strumento(
    nome=Doppia("Comprimi PDF", "Compress PDF"),
    descrizione=Doppia("Rende i PDF più leggeri, per esempio da mandare via email",
                       "Makes PDFs smaller, for example to send them by email"),
    estensioni=PDF,
    esegui=esegui,
    opzioni=[Opzione("livello", Doppia("Compressione", "Compression"), list(LIVELLI), "Media (consigliata)")],
    nota=Doppia("Funziona soprattutto con PDF scansionati o pieni di foto. L'originale non viene toccato.",
                "Works best with scanned PDFs or PDFs full of photos. The original is not changed."),
)
