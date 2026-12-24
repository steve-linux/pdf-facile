"""Ruota le pagine di un PDF, ognuna nel suo verso."""
from comune import PDF, apri_pdf, leggi_pagine, nome_libero
from lingua import Doppia, quante, t
from strumenti import Strumento

TUTTE = Doppia("Tutte le pagine", "All pages")
PARI = Doppia("Solo le pagine pari", "Even pages only")
DISPARI = Doppia("Solo le pagine dispari", "Odd pages only")
ALCUNE = Doppia("Queste pagine:", "These pages:")
GRUPPI = [TUTTE, PARI, DISPARI, ALCUNE]


def scegli_pagine(gruppo, testo, totale):
    """Gli indici, da 0, delle pagine da girare insieme."""
    if gruppo == PARI:
        return list(range(1, totale, 2))
    if gruppo == DISPARI:
        return list(range(0, totale, 2))
    if gruppo == ALCUNE and not testo.strip():
        raise ValueError(t("scrivi quali pagine girare (esempio: 2, 5-6)",
                           "write which pages to turn (example: 2, 5-6)"))
    return leggi_pagine(testo if gruppo == ALCUNE else "", totale)


def esegui(file, opzioni, ctx):
    """opzioni["giri"]: per ogni pagina i gradi da aggiungere, in senso orario."""
    giri = opzioni["giri"]
    creati = []
    for i, f in enumerate(file):
        ctx.controlla()
        with apri_pdf(f) as doc:
            girate = 0
            for n, gradi in enumerate(giri):
                if gradi % 360:
                    pagina = doc[n]
                    pagina.set_rotation((pagina.rotation + gradi) % 360)
                    girate += 1
            out = nome_libero(f.parent, t(f"{f.stem} (ruotato)", f"{f.stem} (rotated)"), ".pdf")
            doc.save(out, garbage=3, deflate=True)
        ctx.log(t(f"{f.name}: ruotate {girate} pagine -> {out.name}",
                  f"{f.name}: rotated {quante(girate, 'page')} -> {out.name}"))
        creati.append(out)
        ctx.avanzamento(i + 1, len(file))
    return creati


def schermata(app, padre, iniziali):
    from schermata_ruota import SchermataRuota

    return SchermataRuota(app, padre, iniziali)


STRUMENTO = Strumento(
    nome=Doppia("Ruota pagine", "Rotate pages"),
    descrizione=Doppia("Raddrizza pagine storte o capovolte", "Fixes pages that are sideways or upside down"),
    estensioni=PDF,
    esegui=esegui,
    schermata=schermata,
)
