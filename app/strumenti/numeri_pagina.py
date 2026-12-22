"""Aggiunge i numeri di pagina in fondo a ogni pagina."""
import pymupdf

from comune import PDF, apri_pdf, nome_libero
from strumenti import Opzione, Strumento

POSIZIONI = {"In basso al centro": 1, "In basso a destra": 2, "In basso a sinistra": 0}
FORMATI = ["1, 2, 3...", "Pagina 1 di 10", "1 / 10"]


def testo(n, totale, formato):
    if formato == "Pagina 1 di 10":
        return f"Pagina {n} di {totale}"
    if formato == "1 / 10":
        return f"{n} / {totale}"
    return str(n)


def esegui(file, opzioni, ctx):
    allineamento = POSIZIONI[opzioni["posizione"]]
    creati = []
    for i, f in enumerate(file):
        ctx.controlla()
        with apri_pdf(f) as doc:
            totale = doc.page_count
            for n, pagina in enumerate(doc, 1):
                r = pagina.rect  # pagina come la si vede (rotazione compresa)
                margine = 28
                box = pymupdf.Rect(margine, r.height - margine - 14, r.width - margine, r.height - margine + 4)
                pagina.insert_textbox(box * pagina.derotation_matrix, testo(n, totale, opzioni["formato"]),
                                      fontsize=10, fontname="helv", align=allineamento,
                                      rotate=pagina.rotation, color=(0.2, 0.2, 0.2))
            out = nome_libero(f.parent, f"{f.stem} (numerato)", ".pdf")
            doc.save(out, garbage=3, deflate=True)
        ctx.log(f"{f.name}: numerate {totale} pagine -> {out.name}")
        creati.append(out)
        ctx.avanzamento(i + 1, len(file))
    return creati


STRUMENTO = Strumento(
    nome="Numeri di pagina",
    descrizione="Scrive il numero in fondo a ogni pagina",
    estensioni=PDF,
    esegui=esegui,
    opzioni=[
        Opzione("formato", "Formato", FORMATI, "Pagina 1 di 10"),
        Opzione("posizione", "Posizione", list(POSIZIONI), "In basso al centro"),
    ],
)
