"""Ruota le pagine di un PDF, ognuna nel suo verso."""
import pymupdf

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


class Pagine:
    """Le pagine di un PDF da mostrare in piccolo. Il file non viene mai modificato."""

    def __init__(self, file):
        self.file = file
        self.doc = apri_pdf(file)
        if not self.doc.page_count:
            self.doc.close()
            raise ValueError(t("il PDF non ha pagine", "the PDF has no pages"))
        self.misure = [self._misura(n) for n in range(self.doc.page_count)]

    def _misura(self, n):
        try:
            r = self.doc[n].rect
            if r.width > 0 and r.height > 0:
                return r.width, r.height
        except Exception:  # pagina rovinata: resta un foglio bianco
            pass
        return 595, 842

    def miniatura(self, n, lato):
        """La pagina n disegnata in un quadrato di 'lato' punti dello schermo."""
        larga, alta = self.misure[n]
        scala = lato / max(larga, alta)
        try:
            return self.doc[n].get_pixmap(matrix=pymupdf.Matrix(scala, scala), alpha=False)
        except Exception:
            bianca = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, max(round(larga * scala), 1),
                                                                 max(round(alta * scala), 1)), False)
            bianca.clear_with(255)
            return bianca

    def chiudi(self):
        self.doc.close()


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
