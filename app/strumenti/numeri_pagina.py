"""Aggiunge i numeri di pagina in fondo a ogni pagina."""
import pymupdf

from comune import PDF, apri_pdf, nome_libero
from lingua import Doppia, quante, t
from strumenti import Opzione, Strumento

POSIZIONI = {
    Doppia("In basso al centro", "Bottom centre"): 1,
    Doppia("In basso a destra", "Bottom right"): 2,
    Doppia("In basso a sinistra", "Bottom left"): 0,
}
FORMATI = ["1, 2, 3...", Doppia("Pagina 1 di 10", "Page 1 of 10"), "1 / 10"]


def testo(n, totale, formato):
    if formato == "Pagina 1 di 10":
        return t(f"Pagina {n} di {totale}", f"Page {n} of {totale}")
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
            out = nome_libero(f.parent, t(f"{f.stem} (numerato)", f"{f.stem} (numbered)"), ".pdf")
            doc.save(out, garbage=3, deflate=True)
        ctx.log(t(f"{f.name}: numerate {totale} pagine -> {out.name}",
                  f"{f.name}: numbered {quante(totale, 'page')} -> {out.name}"))
        creati.append(out)
        ctx.avanzamento(i + 1, len(file))
    return creati


STRUMENTO = Strumento(
    nome=Doppia("Numeri di pagina", "Page numbers"),
    descrizione=Doppia("Scrive il numero in fondo a ogni pagina",
                       "Writes the number at the bottom of each page"),
    estensioni=PDF,
    esegui=esegui,
    opzioni=[
        Opzione("formato", Doppia("Formato", "Format"), FORMATI, "Pagina 1 di 10"),
        Opzione("posizione", Doppia("Posizione", "Position"), list(POSIZIONI), "In basso al centro"),
    ],
)
