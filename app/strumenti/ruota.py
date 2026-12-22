"""Ruota tutte le pagine o solo alcune."""
from comune import PDF, apri_pdf, leggi_pagine, nome_libero
from strumenti import Opzione, Strumento

ANGOLI = {
    "90° in senso orario": 90,
    "90° in senso antiorario": -90,
    "180° (capovolgi)": 180,
}


def esegui(file, opzioni, ctx):
    angolo = ANGOLI[opzioni["angolo"]]
    creati = []
    for i, f in enumerate(file):
        ctx.controlla()
        with apri_pdf(f) as doc:
            pagine = leggi_pagine(opzioni["pagine"], doc.page_count)
            for p in pagine:
                pagina = doc[p]
                pagina.set_rotation((pagina.rotation + angolo) % 360)
            out = nome_libero(f.parent, f"{f.stem} (ruotato)", ".pdf")
            doc.save(out, garbage=3, deflate=True)
        ctx.log(f"{f.name}: ruotate {len(pagine)} pagine -> {out.name}")
        creati.append(out)
        ctx.avanzamento(i + 1, len(file))
    return creati


STRUMENTO = Strumento(
    nome="Ruota pagine",
    descrizione="Raddrizza pagine storte o capovolte",
    estensioni=PDF,
    esegui=esegui,
    opzioni=[
        Opzione("angolo", "Rotazione", list(ANGOLI), "90° in senso orario"),
        Opzione("pagine", "Pagine", None, "", "Esempio: 2, 5-6   (vuoto = tutte)"),
    ],
)
