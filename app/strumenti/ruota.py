"""Ruota tutte le pagine o solo alcune."""
from comune import PDF, apri_pdf, leggi_pagine, nome_libero
from lingua import Doppia, quante, t
from strumenti import Opzione, Strumento

ANGOLI = {
    Doppia("90° in senso orario", "90° clockwise"): 90,
    Doppia("90° in senso antiorario", "90° anticlockwise"): -90,
    Doppia("180° (capovolgi)", "180° (upside down)"): 180,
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
            out = nome_libero(f.parent, t(f"{f.stem} (ruotato)", f"{f.stem} (rotated)"), ".pdf")
            doc.save(out, garbage=3, deflate=True)
        ctx.log(t(f"{f.name}: ruotate {len(pagine)} pagine -> {out.name}",
                  f"{f.name}: rotated {quante(len(pagine), 'page')} -> {out.name}"))
        creati.append(out)
        ctx.avanzamento(i + 1, len(file))
    return creati


STRUMENTO = Strumento(
    nome=Doppia("Ruota pagine", "Rotate pages"),
    descrizione=Doppia("Raddrizza pagine storte o capovolte", "Fixes pages that are sideways or upside down"),
    estensioni=PDF,
    esegui=esegui,
    opzioni=[
        Opzione("angolo", Doppia("Rotazione", "Rotation"), list(ANGOLI), "90° in senso orario"),
        Opzione("pagine", Doppia("Pagine", "Pages"), None, "",
                Doppia("Esempio: 2, 5-6   (vuoto = tutte)", "Example: 2, 5-6   (empty = all)")),
    ],
)
