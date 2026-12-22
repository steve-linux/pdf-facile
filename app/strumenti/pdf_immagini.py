"""Salva ogni pagina del PDF come immagine."""
from comune import PDF, apri_pdf, cartella_risultati, leggi_pagine
from strumenti import Opzione, Strumento

QUALITA = {"Normale (150 dpi)": 150, "Alta (300 dpi)": 300}
FORMATI = {"JPG (più leggero)": "jpg", "PNG (senza perdita)": "png"}


def esegui(file, opzioni, ctx):
    dpi = QUALITA[opzioni["qualita"]]
    estensione = FORMATI[opzioni["formato"]]
    creati = []
    for i, f in enumerate(file):
        ctx.controlla()
        with apri_pdf(f) as doc:
            pagine = leggi_pagine(opzioni["pagine"], doc.page_count)
            cifre = len(str(doc.page_count))
            with cartella_risultati(f.parent, f"{f.stem} - immagini") as cartella:
                for n, p in enumerate(pagine, 1):
                    ctx.controlla()
                    pix = doc[p].get_pixmap(dpi=dpi)
                    destinazione = cartella / f"{f.stem} - pagina {p + 1:0{cifre}d}.{estensione}"
                    if estensione == "jpg":
                        pix.save(destinazione, jpg_quality=90)
                    else:
                        pix.save(destinazione)
                    ctx.avanzamento(i + n / len(pagine), len(file))
        ctx.log(f"{f.name}: {len(pagine)} immagini nella cartella \"{cartella.name}\"")
        creati.append(cartella)
    return creati


STRUMENTO = Strumento(
    nome="PDF in immagini",
    descrizione="Salva ogni pagina come foto JPG o PNG",
    estensioni=PDF,
    esegui=esegui,
    opzioni=[
        Opzione("formato", "Formato", list(FORMATI), "JPG (più leggero)"),
        Opzione("qualita", "Qualità", list(QUALITA), "Normale (150 dpi)"),
        Opzione("pagine", "Pagine", None, "", "Esempio: 1-3   (vuoto = tutte)"),
    ],
)
