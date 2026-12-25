"""La schermata di "Oscura dati riservati": si coprono parole e zone, e nella copia non ci sono più."""
import tkinter as tk
from tkinter import ttk

from lingua import Doppia, quante, t
from schermata_oggetti import Oggetto, SchermataOggetti
from stile import FONT, GRIGIO, SFONDO
from strumenti.oscura import cerca, esegui

TRASCINATO = 5  # punti dello schermo: meno è un clic
AVVISO = "#7a4a0b"


class SchermataOscura(SchermataOggetti):
    LARGA = True
    NOTA = Doppia("Coprirai di nero nomi, numeri e firme. Nella copia vengono cancellati davvero, non solo coperti. "
                  "L'originale non viene mai modificato.",
                  "You'll black out names, numbers and signatures. In the copy they're really deleted, not just covered. "
                  "The original is never changed.")
    ALTRI = Doppia("Oscura altri PDF", "Redact other PDFs")
    CONTINUA = Doppia("Quello che hai coperto nella copia non c'è più. Prima di mandarla ricontrollala: lo stesso dato può "
                      "essere scritto anche altrove.",
                      "What you covered is gone from the copy. Check it before sending it: the same data may be written "
                      "elsewhere too.")
    ABBANDONA = Doppia("Quello che hai coperto non è ancora salvato. Vuoi abbandonarlo?",
                       "What you covered isn't saved yet. Discard it?")

    def comandi(self, barra):
        super().comandi(barra)
        self.nuova = None  # (x, y) dove è cominciato un riquadro nuovo
        self.testo = tk.StringVar(master=self.root)
        tk.Label(barra, text=t("Cerca:", "Find:"), font=(FONT, 9), bg=SFONDO, fg=GRIGIO).pack(side="left")
        campo = ttk.Entry(barra, textvariable=self.testo, width=22)
        campo.pack(side="left", padx=(6, 4))
        campo.bind("<Return>", lambda e: self.copri_tutte())
        ttk.Button(barra, text=t("Copri ovunque", "Cover everywhere"), command=self.copri_tutte).pack(side="left")
        self.pulsante_togli(barra)

    def copri_tutte(self):
        """Copre il testo cercato in tutte le pagine di tutti i PDF aperti."""
        if self.app.occupato() or not self.testo.get().strip():
            return
        self.root.configure(cursor="watch")
        self.root.update_idletasks()
        trovate, nuovi = 0, []
        try:
            for r in self.riquadri:
                try:
                    aree = cerca(r.documento.doc[r.n], self.testo.get())
                except Exception:  # pagina rovinata
                    continue
                trovate += len(aree)
                gia = [p.area for p in self.posti if p.riquadro is r]
                nuovi += [Oggetto(r, a) for a in aree if a not in gia]
        finally:
            self.root.configure(cursor="")
        self.posti += nuovi
        self.scelto = None
        if nuovi and not any(p.riquadro is self.riquadro for p in nuovi):
            self.vai(self.riquadri.index(nuovi[0].riquadro))
        self.cambiato()
        if nuovi and nuovi[0].riquadro is self.riquadro:
            self.porta_in_vista(nuovi[0].area)
        if not trovate:
            self.mostra_guida(t("Non l'ho trovato. Nelle scansioni non si può cercare: copri le zone trascinando il mouse.",
                                "I couldn't find it. You can't search in scans: cover the areas by dragging the mouse."), AVVISO)
        elif nuovi:
            self.mostra_guida(t(f"Coperto in {len(nuovi)} {'punto' if len(nuovi) == 1 else 'punti'}. Sfoglia le pagine per "
                                "controllare: per togliere un riquadro cliccalo e premi Togli.",
                                f"Covered in {quante(len(nuovi), 'place')}. Look through the pages to check: to remove a box, "
                                "click it and press Remove."))

    # ------------------------------------------------------------ mouse
    def libero(self, p):
        return True

    def freccia(self, x, y):
        return super().freccia(x, y) or "crosshair"

    def premuto(self, x, y):
        super().premuto(x, y)
        if not self.presa and 0 <= x <= 1 and 0 <= y <= 1:
            self.nuova = x, y

    def trascinato(self, x, y):
        if not self.nuova:
            return super().trascinato(x, y)
        x0, y0 = self.nuova
        x, y = min(max(x, 0), 1), min(max(y, 0), 1)
        area = [min(x0, x), min(y0, y), max(x0, x), max(y0, y)]
        if self.scelto:
            self.scelto.area = area
            self.ridisegna()
        elif abs(x - x0) * self.area[2] > TRASCINATO and abs(y - y0) * self.area[3] > TRASCINATO:
            self.metti(Oggetto(self.riquadro, area))

    def lasciato(self, x, y):
        if self.nuova and not self.scelto:
            area = self.parola_in(*self.nuova)
            if area:
                self.metti(Oggetto(self.riquadro, area))
        self.nuova = None
        super().lasciato(x, y)

    def disegna_oggetto(self, p, x0, y0, x1, y1):
        # un po' trasparente: si deve capire che cosa si sta coprendo
        self.tela.create_rectangle(x0, y0, x1, y1, fill="#000000", stipple="gray50", outline="#000000", width=2, tags="segni")

    # ------------------------------------------------------------ in basso
    def stato(self):
        self.b_togli.configure(state="normal" if self.scelto else "disabled")
        n = len(self.posti)
        return (t("Clicca una parola per coprirla, o trascina un riquadro. Per coprire un nome in tutte le pagine, cercalo in alto.",
                  "Click a word to cover it, or drag a box. To cover a name on every page, search for it at the top."),
                t(f"{n} {'riquadro' if n == 1 else 'riquadri'} ", f"{quante(n, 'box').replace('boxs', 'boxes')} ")
                + self.su_quante() if n else t("Niente di coperto, per ora", "Nothing covered yet"),
                t("Salva una copia", "Save a copy"), bool(n))

    def azzera(self, padre):
        if len(self.posti) > 1:
            ttk.Button(padre, text=t("Togli tutti", "Remove all"), command=self.togli_tutti).pack(side="left", padx=10)

    def togli_tutti(self):
        self.posti, self.scelto = [], None
        self.cambiato()

    def esegui(self, d, ctx):
        return esegui([d.file], {"posti": [{"pagina": p.riquadro.n, "area": p.area}
                                           for p in self.posti if p.riquadro.documento is d]}, ctx)
