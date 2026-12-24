"""La schermata di "Ruota pagine": tutte le pagine in piccolo, si cliccano quelle storte."""
import sys
import tkinter as tk
from tkinter import ttk

from lingua import Doppia, mostra, quante, t
from schermata_pagine import SchermataPagine
from stile import FONT, GRIGIO, SFONDO
from strumenti.ruota import ALCUNE, GRUPPI, TUTTE, esegui, scegli_pagine

SEGNO = {0: "", 90: "  ·  90° ↻", 180: "  ·  180°", 270: "  ·  90° ↺"}


class SchermataRuota(SchermataPagine):
    NOTA = Doppia("Vedrai tutte le pagine e cliccherai quelle da girare. L'originale non viene mai modificato.",
                  "You'll see every page and click the ones to turn. The original is never changed.")
    ALTRI = Doppia("Ruota altri PDF", "Rotate other PDFs")
    CONTINUA = Doppia("Puoi continuare: clicca un'altra pagina.", "You can keep going: click another page.")
    ABBANDONA = Doppia("Ci sono pagine girate non ancora salvate. Vuoi abbandonarle?",
                       "Some turned pages aren't saved yet. Discard them?")

    def comandi(self, barra):
        tk.Label(barra, text=t("Gira insieme:", "Turn together:"), font=(FONT, 9), bg=SFONDO, fg=GRIGIO).pack(side="left")
        self.gruppo = tk.StringVar(master=self.root, value=mostra(TUTTE))
        scelta = ttk.Combobox(barra, textvariable=self.gruppo, values=[mostra(g) for g in GRUPPI], state="readonly",
                              width=20)
        scelta.pack(side="left", padx=(6, 0))
        scelta.bind("<<ComboboxSelected>>", lambda e: self.gruppo_cambiato())
        self.quali = tk.StringVar(master=self.root)
        self.campo = ttk.Entry(barra, textvariable=self.quali, width=11)
        self.campo.bind("<Return>", lambda e: self.gira_insieme(90))
        self.a_sinistra = ttk.Button(barra, text=t("↺ A sinistra", "↺ Left"), command=lambda: self.gira_insieme(-90))
        self.a_sinistra.pack(side="left", padx=(6, 0))
        ttk.Button(barra, text=t("↻ A destra", "↻ Right"), command=lambda: self.gira_insieme(90)).pack(
            side="left", padx=4)

    def costruisci(self):
        super().costruisci()
        self.tela.bind("<Button-2>" if sys.platform == "darwin" else "<Button-3>", lambda e: self.clic(e, -90))

    def clic(self, evento, gradi=90):
        self.tela.focus_set()
        r = self.trova(evento)
        if r and not self.app.occupato():
            self.gira([r], gradi)

    def gira(self, riquadri, gradi):
        for r in riquadri:
            r.giro = (r.giro + gradi) % 360
            if r in self.visibili:
                self.disegna(r)
        self.da_salvare = any(r.giro for r in self.riquadri)
        self.mostra_salva()

    def gruppo_cambiato(self):
        if self.gruppo.get() == mostra(ALCUNE):
            self.campo.pack(side="left", padx=(6, 0), before=self.a_sinistra)
            self.campo.focus_set()
        else:
            self.campo.pack_forget()

    def gira_insieme(self, gradi):
        gruppo = next(g for g in GRUPPI if mostra(g) == self.gruppo.get())
        scelti, errore = [], None
        for d in self.documenti:
            try:
                pagine = set(scegli_pagine(gruppo, self.quali.get(), len(d.misure)))
            except ValueError as e:  # con più file, le pagine possono esserci solo in alcuni
                errore = e
                continue
            scelti += [r for r in self.riquadri if r.documento is d and r.n in pagine]
        if scelti:
            self.gira(scelti, gradi)
        elif errore:
            self.mostra_guida(str(errore)[0].upper() + str(errore)[1:] + ".", "#9b2c2c")

    def com_erano(self):
        for r in self.riquadri:
            r.giro = 0
        for r in self.visibili:
            self.disegna(r)
        self.da_salvare = False
        self.mostra_salva()

    # ------------------------------------------------------------ quello che si vede e si salva
    def scritta(self, r):
        return f"{r.n + 1}{SEGNO[r.giro]}", bool(r.giro), bool(r.giro)

    def stato(self):
        girate = sum(1 for r in self.riquadri if r.giro)
        if girate:
            testo = t(f"{girate} {'pagina girata' if girate == 1 else 'pagine girate'} su {len(self.riquadri)}",
                      f"{girate} of {quante(len(self.riquadri), 'page')} turned")
        else:
            testo = t(f"{len(self.riquadri)} {'pagina' if len(self.riquadri) == 1 else 'pagine'}, nessuna girata",
                      f"{quante(len(self.riquadri), 'page')}, none turned")
        return (t("Clicca le pagine storte: ogni clic le gira a destra di un quarto di giro (tasto destro: a sinistra).",
                  "Click the pages that are wrong: each click turns them a quarter turn to the right "
                  "(right-click: to the left)."),
                testo, t("Salva una copia", "Save a copy"), bool(girate))

    def azzera(self, padre):
        if self.da_salvare:
            ttk.Button(padre, text=t("Rimetti com'erano", "Put them back"), command=self.com_erano).pack(
                side="left", padx=10)

    def giri(self, d):
        return [r.giro for r in self.riquadri if r.documento is d]

    def da_fare(self, d):
        return any(self.giri(d))

    def esegui(self, d, ctx):
        return esegui([d.file], {"giri": self.giri(d)}, ctx)
