"""La schermata di "Compila moduli": si clicca un campo e si scrive."""
import tkinter as tk
from tkinter import ttk

from lingua import Doppia, quante, t
from schermata_foglio import SchermataFoglio
from stile import BLU, FONT, GRIGIO, SFONDO
from strumenti.moduli import calcola, campi, esegui, riempi, speciale

ATTESA = 250  # millisecondi dopo l'ultima lettera


class SchermataModuli(SchermataFoglio):
    LARGA = True
    NOTA = Doppia("Cliccherai i campi del modulo e li riempirai. Il risultato si può riaprire e correggere. "
                  "L'originale non viene mai modificato.",
                  "You'll click the form's fields and fill them in. You can reopen the result and change it. "
                  "The original is never changed.")
    ALTRI = Doppia("Compila altri PDF", "Fill in other PDFs")
    CONTINUA = Doppia("Puoi continuare: clicca un altro campo.", "You can keep going: click another field.")
    ABBANDONA = Doppia("Quello che hai scritto non è ancora salvato. Vuoi abbandonarlo?",
                       "What you wrote isn't saved yet. Discard it?")

    def comandi(self, barra):
        self.campo = None     # quello che si sta riempiendo: (riquadro, campo)
        self.scrittura = None

    def costruisci(self):
        super().costruisci()
        self.pannello = tk.Frame(self.fondo, bg=SFONDO, height=52)
        self.pannello.pack_propagate(False)

    def aperti(self, documenti):
        for d in documenti:
            d.campi, d.valori = campi(d.doc)
            d.prima = dict(d.valori)
        if any(d.campi for d in documenti):
            self.pannello.pack(fill="x", pady=(0, 6), before=self.guida)
            self.root.after(1, self.comincia)  # quando la pagina è già disegnata
        # dopo comincia(), che passando a un'altra pagina riscriverebbe la guida
        self.avvisa_se_firmato(documenti)
        if any(d.campi and calcola(d.doc) for d in documenti):
            self.avvisa(t("Questo modulo farebbe dei calcoli da solo, ma qui no: i totali vanno scritti a mano.",
                          "This form would do some sums by itself, but not here: type in the totals yourself."))

    def comincia(self):
        """Si parte dal primo campo da scrivere."""
        if not self.campo:
            primo = next(iter(self.da_scrivere()), None)
            if primo:
                self.scegli_campo(*primo)

    def da_scrivere(self):
        return [(r, c) for r in self.riquadri for c in self.campi_di(r) if c["tipo"] in ("testo", "scelta")]

    def libera(self):
        if getattr(self, "scrittura", None):
            self.root.after_cancel(self.scrittura)
        self.campo = self.scrittura = None
        super().libera()

    @staticmethod
    def campi_di(r):
        return [c for c in r.documento.campi if c["pagina"] == r.n]

    # ------------------------------------------------------------ riempire
    def scrivi(self, r, c, valore):
        d = r.documento
        if d.valori[c["nome"]] == valore:
            return
        d.valori[c["nome"]] = valore
        riempi(d.doc, {c["nome"]: valore}, sorted({x["pagina"] for x in d.campi if x["nome"] == c["nome"]}))
        self.da_salvare = any(self.cambiati(d) for d in self.documenti)
        self.disponi()
        self.mostra_salva()

    def cambiati(self, d):
        return {n: v for n, v in d.valori.items() if v != d.prima[n]}

    def scrivi_presto(self, *_):
        if self.scrittura:
            self.root.after_cancel(self.scrittura)
        self.scrittura = self.root.after(ATTESA, self.scrivi_ora)

    def scrivi_ora(self):
        """Quello che c'è nella casella va nel campo."""
        if self.scrittura:
            self.root.after_cancel(self.scrittura)
            self.scrittura = None
        if self.campo and not self.app.occupato():
            r, c = self.campo
            valore = self.leggi_casella()
            if c["tipo"] == "scelta":
                valore = next((v for v, scritta in c["scelte"] if scritta == valore), valore)
            self.scrivi(r, c, valore)

    def scegli_campo(self, r, c):
        """Mostra in basso la casella per riempire il campo c della pagina r; None = nessuno."""
        self.scrivi_ora()
        self.campo = (r, c) if c else None
        for w in self.pannello.winfo_children():
            w.destroy()
        if r is not self.riquadro:
            self.vai(self.riquadri.index(r))
        if c:
            self.mostra_casella(r, c)
            self.porta_in_vista(c["area"])
        self.ridisegna()

    def mostra_casella(self, r, c):
        valore = r.documento.valori[c["nome"]]
        giro = tk.Frame(self.pannello, bg=SFONDO)
        giro.pack(side="right", padx=(10, 0))
        ttk.Button(giro, text=t("Avanti", "Next"), command=lambda: self.passa(1)).pack(side="right")
        ttk.Button(giro, text=t("Indietro", "Back"), command=lambda: self.passa(-1)).pack(side="right", padx=4)
        nome = c["etichetta"] if len(c["etichetta"]) < 60 else c["etichetta"][:58] + "..."
        tk.Label(self.pannello, text=nome or t("Scrivi qui", "Type here"), font=(FONT, 9), bg=SFONDO, fg=GRIGIO).pack(
            side="left", padx=(0, 8))
        if c["tipo"] == "testo" and c["righe"]:
            casella = tk.Text(self.pannello, height=2, width=20, font=(FONT, 11), relief="flat", highlightthickness=1,
                              highlightbackground="#9aa5b4", highlightcolor=BLU, padx=6, pady=3, undo=True, wrap="word")
            casella.insert("1.0", valore)
            casella.edit_modified(False)

            def cambiata(evento):
                if casella.edit_modified():
                    casella.edit_modified(False)
                    self.scrivi_presto()

            casella.bind("<<Modified>>", cambiata)
            self.leggi_casella = lambda: casella.get("1.0", "end-1c")
        else:
            testo = tk.StringVar(master=self.root, value=valore)
            if c["tipo"] == "scelta":
                testo.set(next((scritta for v, scritta in c["scelte"] if v == valore), valore))
                casella = ttk.Combobox(self.pannello, textvariable=testo, values=[s for _, s in c["scelte"]],
                                       font=(FONT, 11), state="normal" if c["libera"] else "readonly")
            else:
                casella = ttk.Entry(self.pannello, textvariable=testo, font=(FONT, 11), show="•" if c["segreto"] else "")

                def misura(*_):
                    if c["massimo"] and len(testo.get()) > c["massimo"]:
                        testo.set(testo.get()[:c["massimo"]])

                testo.trace_add("write", misura)
                casella.icursor("end")
            testo.trace_add("write", self.scrivi_presto)
            casella.bind("<Return>", lambda e: self.passa(1))
            self.leggi_casella = testo.get
        casella.pack(side="left", fill="both" if isinstance(casella, tk.Text) else "x", expand=True)
        for tasto, verso in (("<Tab>", 1), ("<Shift-Tab>", -1), ("<ISO_Left_Tab>", -1)):
            try:
                casella.bind(tasto, lambda e, v=verso: self.passa(v))
            except tk.TclError:  # il terzo esiste solo su Linux
                pass
        self.casella = casella
        casella.focus_set()

    def passa(self, verso):
        """Al campo da scrivere dopo, o prima, anche in un'altra pagina."""
        tutti = self.da_scrivere()
        ora = next(i for i, (r, c) in enumerate(tutti) if r is self.campo[0] and c is self.campo[1])
        self.scegli_campo(*tutti[(ora + verso) % len(tutti)])
        return "break"

    def vai(self, n):
        prima = self.qui
        super().vai(n)
        if self.qui != prima and self.campo and self.campo[0] is not self.riquadro:
            self.scegli_campo(self.riquadro, None)

    # ------------------------------------------------------------ mouse
    def sotto(self, x, y):
        aria_x, aria_y = 3 / self.area[2], 3 / self.area[3]
        return next((c for c in self.campi_di(self.riquadro) if c["area"][0] - aria_x <= x <= c["area"][2] + aria_x
                     and c["area"][1] - aria_y <= y <= c["area"][3] + aria_y), None)

    def freccia(self, x, y):
        c = self.sotto(x, y)
        return "" if not c else "hand2" if c["tipo"] in ("spunta", "radio", "scelta") else "xterm"

    def premuto(self, x, y):
        c = self.sotto(x, y)
        r = self.riquadro
        if c and c["tipo"] in ("spunta", "radio"):
            self.scegli_campo(r, None)
            acceso = r.documento.valori[c["nome"]] == c["stato"]
            if not acceso or c["tipo"] == "spunta":
                self.scrivi(r, c, "" if acceso else c["stato"])
                acceso = not acceso
            tk.Label(self.pannello, text=("☑ " if acceso else "☐ ") + c["etichetta"], font=(FONT, 11), bg=SFONDO, fg=GRIGIO).pack(side="left")
        elif not self.campo or c is not self.campo[1]:
            self.scegli_campo(r, c)

    def sopra_pagina(self):
        for c in self.campi_di(self.riquadro):
            x0, y0, x1, y1 = self.sulla_tela(c["area"])
            attivo = self.campo and self.campo[1] is c
            self.tela.create_rectangle(x0 - 1, y0 - 1, x1 + 1, y1 + 1, outline="#dd6b20" if attivo else "#7fa8d6",
                                       width=3 if attivo else 1, tags="segni")

    # ------------------------------------------------------------ in basso
    def stato(self):
        if not any(d.campi for d in self.documenti):
            chiuso = any(speciale(d.doc) for d in self.documenti)
            return (t("Questo modulo è di un tipo speciale che si compila solo con Adobe Reader.",
                      "This is a special type of form that can only be filled in with Adobe Reader.") if chiuso else
                    t("Questo PDF non ha campi da riempire, ma puoi scriverci sopra.",
                      "This PDF has no fields to fill in, but you can write on it."), "", t("Salva una copia", "Save a copy"), False)
        n = sum(len(self.cambiati(d)) for d in self.documenti)
        return (t("Clicca un campo azzurro e scrivi. Con il tasto Tab passi al campo dopo.",
                  "Click a blue field and type. Press Tab to go to the next one."),
                t(f"{n} {'campo cambiato' if n == 1 else 'campi cambiati'}", f"{quante(n, 'field')} changed") if n
                else t("Niente di scritto, per ora", "Nothing typed yet"), t("Salva una copia", "Save a copy"), bool(n))

    def azzera(self, padre):
        if not any(d.campi or speciale(d.doc) for d in self.documenti):
            ttk.Button(padre, text=t("Scrivi sopra la pagina", "Write on the page"), command=self.scrivi_sopra).pack(side="left")

    def scrivi_sopra(self):
        """Senza campi si usa "Aggiungi testo e foto", con gli stessi PDF."""
        app = self.app
        file = [d.file for d in self.documenti]
        self.libera()
        app.schermata = None
        app.iniziali = file
        app.apri_strumento(next(s for s in app.strumenti if s.nome == "Aggiungi testo e foto"))

    def salva(self, documenti=None):
        self.scrivi_ora()
        super().salva(documenti)

    def da_fare(self, d):
        return bool(self.cambiati(d))

    def esegui(self, d, ctx):
        return esegui([d.file], {"valori": self.cambiati(d)}, ctx)
