"""La schermata di "Ritaglia PDF": un riquadro sulla pagina dice che cosa resta."""
import tkinter as tk
from tkinter import ttk

from lingua import Doppia, mostra, quante, t
from schermata_foglio import SchermataFoglio
from stile import BLU, FONT, GRIGIO, SFONDO
from strumenti.ritaglia import INTERA, MINIMO, cornice, cornice_comune, esegui

TUTTE = Doppia("Tutte le pagine", "All pages")
QUESTA = Doppia("Solo questa pagina", "Only this page")
FRECCE = {(0, 0): "fleur", (1, 0): "sb_h_double_arrow", (0, 1): "sb_v_double_arrow"}


class SchermataRitaglia(SchermataFoglio):
    NOTA = Doppia("Trascinerai un riquadro attorno a quello che vuoi tenere. L'originale non viene mai modificato.",
                  "You'll drag a box around what you want to keep. The original is never changed.")
    ALTRI = Doppia("Ritaglia altri PDF", "Crop other PDFs")
    CONTINUA = Doppia("La parte tolta non si vede più, ma resta dentro il file: per nascondere dati riservati non basta.",
                      "The part you removed is no longer visible, but it stays inside the file: "
                      "it's not enough to hide private data.")
    ABBANDONA = Doppia("Il ritaglio non è ancora salvato. Vuoi abbandonarlo?", "The crop isn't saved yet. Discard it?")

    def comandi(self, barra):
        ttk.Button(barra, text=t("Togli i margini bianchi", "Remove white margins"), command=self.da_soli).pack(side="left")
        tk.Label(barra, text=t("Vale per:", "Applies to:"), font=(FONT, 9), bg=SFONDO, fg=GRIGIO).pack(
            side="left", padx=(12, 6))
        self.vale = tk.StringVar(master=self.root, value=mostra(TUTTE))
        ttk.Combobox(barra, textvariable=self.vale, values=[mostra(TUTTE), mostra(QUESTA)], state="readonly",
                     width=17).pack(side="left")
        self.presa = None  # (dx, dy, dove, riquadro di prima) mentre si trascina

    def tieni(self, r):
        return getattr(r, "tieni", INTERA)

    def scelte(self):
        """Le pagine per cui vale quello che si fa."""
        return self.riquadri if self.vale.get() == mostra(TUTTE) else [self.riquadro]

    def imposta(self, area, riquadri=None):
        for r in riquadri or self.scelte():
            r.tieni = list(area)
        self.da_salvare = any(self.tieni(r) != INTERA for r in self.riquadri)
        self.ridisegna()

    # ------------------------------------------------------------ margini bianchi
    def da_soli(self):
        if self.app.occupato():
            return
        self.root.configure(cursor="watch")
        self.root.update_idletasks()
        try:
            riquadri = self.scelte()
            area = cornice_comune(self.cornice(r) for r in riquadri)
        finally:
            self.root.configure(cursor="")
        if area:
            self.imposta(area, riquadri)
        self.mostra_salva()
        if not area or area == INTERA:
            self.mostra_guida(t("Non ho trovato margini bianchi da togliere: trascina tu il riquadro.",
                                "I found no white margins to remove: drag the box yourself."), "#7a4a0b")

    @staticmethod
    def cornice(r):
        try:
            return cornice(r.documento.doc[r.n])
        except Exception:  # pagina rovinata
            return None

    # ------------------------------------------------------------ mouse
    def presa_in(self, x, y):
        """Che cosa c'è sotto il mouse: (-1/0/1, -1/0/1) = lati del riquadro, (0, 0) = dentro, None = fuori."""
        a = self.tieni(self.riquadro)
        vicino_x, vicino_y = 9 / self.area[2], 9 / self.area[3]
        if not (a[0] - vicino_x <= x <= a[2] + vicino_x and a[1] - vicino_y <= y <= a[3] + vicino_y):
            return None
        lato_x = -1 if abs(x - a[0]) < vicino_x else 1 if abs(x - a[2]) < vicino_x else 0
        lato_y = -1 if abs(y - a[1]) < vicino_y else 1 if abs(y - a[3]) < vicino_y else 0
        return lato_x, lato_y

    def freccia(self, x, y):
        presa = self.presa_in(x, y)
        if presa is None or (presa == (0, 0) and self.tieni(self.riquadro) == INTERA):
            return "crosshair"
        if presa[0] and presa[1]:
            return "sizing"
        return FRECCE[abs(presa[0]), abs(presa[1])]

    def premuto(self, x, y):
        presa = self.presa_in(x, y)
        if presa is None or (presa == (0, 0) and self.tieni(self.riquadro) == INTERA):
            presa = "nuovo"
        self.presa = presa, x, y, list(self.tieni(self.riquadro))

    def trascinato(self, x, y):
        presa, x0, y0, a = self.presa
        dentro = lambda v: min(max(v, 0), 1)  # noqa: E731
        if presa == "nuovo":
            nuova = [dentro(min(x0, x)), dentro(min(y0, y)), dentro(max(x0, x)), dentro(max(y0, y))]
            if nuova[2] - nuova[0] < MINIMO or nuova[3] - nuova[1] < MINIMO:
                return
        elif presa == (0, 0):
            dx = min(max(x - x0, -a[0]), 1 - a[2])
            dy = min(max(y - y0, -a[1]), 1 - a[3])
            nuova = [a[0] + dx, a[1] + dy, a[2] + dx, a[3] + dy]
        else:
            nuova = list(a)
            for asse, (verso, mosso) in enumerate(zip(presa, (x - x0, y - y0))):
                if verso < 0:
                    nuova[asse] = min(dentro(a[asse] + mosso), a[asse + 2] - MINIMO)
                elif verso > 0:
                    nuova[asse + 2] = max(dentro(a[asse + 2] + mosso), a[asse] + MINIMO)
        self.imposta(nuova)

    def lasciato(self, x, y):
        self.mostra_salva()

    def sopra_pagina(self):
        a = self.sulla_tela(self.tieni(self.riquadro))
        p = self.sulla_tela(INTERA)
        for fuori in ((p[0], p[1], p[2], a[1]), (p[0], a[3], p[2], p[3]), (p[0], a[1], a[0], a[3]), (a[2], a[1], p[2], a[3])):
            if fuori[2] > fuori[0] and fuori[3] > fuori[1]:
                self.tela.create_rectangle(*fuori, fill="#2d3748", stipple="gray50", width=0, tags="segni")
        self.tela.create_rectangle(*a, outline=BLU, width=2, tags="segni")
        for x in (a[0], (a[0] + a[2]) / 2, a[2]):
            for y in (a[1], (a[1] + a[3]) / 2, a[3]):
                if (x, y) != ((a[0] + a[2]) / 2, (a[1] + a[3]) / 2):
                    self.tela.create_rectangle(x - 5, y - 5, x + 5, y + 5, fill="#ffffff", outline=BLU, width=2, tags="segni")

    # ------------------------------------------------------------ in basso
    def stato(self):
        fatte = sum(1 for r in self.riquadri if self.tieni(r) != INTERA)
        totale = len(self.riquadri)
        return (t("Trascina i bordi del riquadro: quello che resta fuori non si vedrà più.",
                  "Drag the edges of the box: what's outside won't show."),
                t(f"{fatte} {'pagina ritagliata' if fatte == 1 else 'pagine ritagliate'} su {totale}",
                  f"{fatte} of {quante(totale, 'page')} cropped") if fatte
                else t(f"{totale} {'pagina' if totale == 1 else 'pagine'}, nessuna ritagliata",
                       f"{quante(totale, 'page')}, none cropped"),
                t("Salva una copia", "Save a copy"), bool(fatte))

    def azzera(self, padre):
        if any(self.tieni(r) != INTERA for r in self.scelte()):
            ttk.Button(padre, text=t("Rimetti com'era", "Put it back"), command=self.com_era).pack(side="left", padx=10)

    def com_era(self):
        self.imposta(INTERA)
        self.mostra_salva()

    def riquadri_di(self, d):
        return [self.tieni(r) for r in self.riquadri if r.documento is d]

    def da_fare(self, d):
        return any(a != INTERA for a in self.riquadri_di(d))

    def esegui(self, d, ctx):
        return esegui([d.file], {"riquadri": self.riquadri_di(d)}, ctx)
