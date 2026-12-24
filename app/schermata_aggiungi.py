"""La schermata di "Aggiungi testo e foto": si clicca dove scrivere, evidenziare o mettere una spunta."""
import tkinter as tk
from pathlib import Path
from tkinter import ttk

from comune import IMMAGINI
from lingua import Doppia, mostra, quante, t
from schermata_firma import esadecimale
from schermata_oggetti import Oggetto, SchermataOggetti
from stile import BLU, BLU_SCURO, FONT, RIQUADRO_SOPRA, SFONDO
from strumenti.aggiungi import COLORI, EVIDENZIATORI, INTERLINEA, esegui, immagine

TESTO, EVIDENZIA, SPUNTA, CROCE, IMMAGINE = "testo", "evidenzia", "spunta", "croce", "immagine"
MODI = {TESTO: Doppia("Testo", "Text"), EVIDENZIA: Doppia("Evidenzia", "Highlight"), SPUNTA: "✓", CROCE: "✕"}
GUIDE = {
    TESTO: Doppia("Clicca il punto della pagina dove vuoi scrivere.", "Click the spot on the page where you want to write."),
    EVIDENZIA: Doppia("Clicca una parola per evidenziarla, o trascina il mouse sul testo.",
                      "Click a word to highlight it, or drag the mouse over the text."),
    SPUNTA: Doppia("Clicca dove vuoi mettere la spunta.", "Click where you want the tick."),
    CROCE: Doppia("Clicca dove vuoi mettere la croce.", "Click where you want the cross.")}
TRASCINATO = 5
MISURE = 5, 200  # del testo, in punti


class SchermataAggiungi(SchermataOggetti):
    LARGA = True
    NOTA = Doppia("Potrai scrivere sulla pagina, evidenziare, mettere spunte e immagini: va bene anche per i moduli senza "
                  "campi. L'originale non viene mai modificato.",
                  "You can write on the page, highlight, add ticks and images: it also works for forms without fields. "
                  "The original is never changed.")
    ALTRI = Doppia("Lavora su altri PDF", "Work on other PDFs")
    CONTINUA = Doppia("Puoi continuare: aggiungi altro o sposta quello che c'è.",
                      "You can keep going: add something else or move what's there.")
    ABBANDONA = Doppia("Le aggiunte non sono ancora salvate. Vuoi abbandonarle?", "The additions aren't saved yet. Discard them?")

    def comandi(self, barra):
        super().comandi(barra)
        self.nuova = None
        self.modo = TESTO
        self.misura = 12        # le ultime scelte valgono per le cose nuove
        self.colori = {TESTO: "Nero", EVIDENZIA: "Giallo"}
        self.lato_segno = 13    # punti
        self.b_modi = {}
        for modo, nome in MODI.items():
            b = tk.Button(barra, text=mostra(nome), font=(FONT, 10, "bold"), relief="flat", borderwidth=0, padx=10, pady=3,
                          highlightthickness=1, cursor="hand2", command=lambda m=modo: self.cambia_modo(m))
            b.pack(side="left")
            self.b_modi[modo] = b
        ttk.Button(barra, text=t("Immagine...", "Image..."), command=self.scegli_immagine).pack(side="left", padx=(8, 0))
        self.pulsante_togli(barra)

    def costruisci(self):
        super().costruisci()
        # sopra la guida: il testo da scrivere e i colori
        self.pannello = tk.Frame(self.fondo, bg=SFONDO, height=52)
        self.pannello.pack(fill="x", pady=(0, 6), before=self.guida)
        self.pannello.pack_propagate(False)
        self.scrive = None      # l'oggetto che si sta scrivendo nel pannello
        self.cambia_modo(TESTO)

    def cambia_modo(self, modo):
        if self.app.occupato():
            return
        self.modo = modo
        for m, b in self.b_modi.items():
            acceso = m == modo
            b.configure(bg=BLU if acceso else "#ffffff", fg="#ffffff" if acceso else BLU_SCURO, highlightbackground=BLU,
                        activebackground=BLU_SCURO if acceso else RIQUADRO_SOPRA,
                        activeforeground="#ffffff" if acceso else BLU_SCURO)
        self.scegli_oggetto(None)
        self.mostra_pannello()
        if self.documenti:
            self.mostra_salva()

    # ------------------------------------------------------------ pannello
    def mostra_pannello(self):
        """I comandi per la cosa scelta, o per la prossima da mettere."""
        for w in self.pannello.winfo_children():
            w.destroy()
        self.scrive = None
        p = self.scelto
        tipo = p.segno["tipo"] if p else self.modo
        if tipo == IMMAGINE:
            return
        tavolozza = EVIDENZIATORI if tipo == EVIDENZIA else COLORI
        colori = tk.Frame(self.pannello, bg=SFONDO)
        colori.pack(side="right", padx=(12, 0))
        ora = p.segno["colore"] if p else self.colori[EVIDENZIA if tipo == EVIDENZIA else TESTO]
        for nome, colore in tavolozza.items():
            tk.Button(colori, bg=esadecimale(colore), activebackground=esadecimale(colore), width=2, borderwidth=0,
                      relief="flat", highlightthickness=3, cursor="hand2",
                      highlightbackground=BLU if nome == ora else SFONDO,
                      command=lambda n=nome: self.cambia_colore(n)).pack(side="left", padx=1)
        if tipo != TESTO:
            return
        grandezza = tk.Frame(self.pannello, bg=SFONDO)
        grandezza.pack(side="right", padx=(12, 0))
        ttk.Button(grandezza, text="A−", width=4, command=lambda: self.cambia_misura(-1)).pack(side="left")
        ttk.Button(grandezza, text="A+", width=4, command=lambda: self.cambia_misura(1)).pack(side="left", padx=(4, 0))
        if p:
            self.scrive = p
            self.casella = tk.Text(self.pannello, height=2, width=20, font=(FONT, 11), relief="flat", highlightthickness=1,
                                   highlightbackground="#9aa5b4", highlightcolor=BLU, padx=6, pady=3, undo=True, wrap="none")
            self.casella.insert("1.0", p.segno["testo"])
            self.casella.pack(side="left", fill="both", expand=True)
            self.casella.edit_modified(False)
            self.casella.bind("<<Modified>>", lambda e: self.scritto())
            self.casella.bind("<Escape>", lambda e: self.scegli_oggetto(None))
            self.casella.focus_set()

    def scritto(self):
        if self.scrive and self.casella.edit_modified():
            self.casella.edit_modified(False)
            self.scrive.segno["testo"] = self.casella.get("1.0", "end-1c")
            self.rifai(self.scrive)

    def rifai(self, p):
        """Il segno è cambiato: si ridisegna, e il testo prende lo spazio che gli serve."""
        p.disegno = None
        if p.segno["tipo"] == TESTO:
            larga, alta = p.riquadro.documento.misure[p.riquadro.n]
            w, h = self.misure_testo(p.segno)
            p.area[2:] = [p.area[0] + w / larga, p.area[1] + h / alta]
        self.da_salvare = True
        self.ridisegna()
        self.aggiorna_salva()

    @staticmethod
    def misure_testo(segno):
        """Larghezza e altezza in punti della pagina."""
        if not segno["testo"].strip():
            return segno["misura"] * .6, segno["misura"] * INTERLINEA
        return immagine(segno, .1)[1:]

    def cambia_colore(self, nome):
        if self.app.occupato():
            return
        tipo = self.scelto.segno["tipo"] if self.scelto else self.modo
        self.colori[EVIDENZIA if tipo == EVIDENZIA else TESTO] = nome
        if self.scelto:
            self.scelto.segno["colore"] = nome
            self.rifai(self.scelto)
        self.mostra_pannello()

    def cambia_misura(self, verso):
        if self.app.occupato():
            return
        ora = self.scelto.segno["misura"] if self.scelto else self.misura
        self.misura = min(max(round(ora) + verso * (1 if ora < 24 else 4), MISURE[0]), MISURE[1])
        if self.scelto:
            self.scelto.segno["misura"] = self.misura
            self.rifai(self.scelto)

    # ------------------------------------------------------------ cose sulla pagina
    def nuovo(self, segno, area):
        p = Oggetto(self.riquadro, list(area))
        p.segno = segno
        self.metti(p)
        self.mostra_pannello()

    def scegli_oggetto(self, p):
        prima = self.scelto
        if p is prima:
            return
        if prima in self.posti and prima.segno["tipo"] == TESTO and not prima.segno["testo"].strip():
            self.posti.remove(prima)  # lasciato vuoto
            self.da_salvare = bool(self.posti)
        super().scegli_oggetto(p)
        self.mostra_pannello()

    def togli(self):
        super().togli()
        self.mostra_pannello()

    def scegli_immagine(self):
        if self.app.occupato():
            return
        scelto = self.app.chiedi_file(t("Scegli l'immagine", "Choose the image"), [
            (t("Immagini", "Images"), " ".join(f"*{e}" for e in sorted(IMMAGINI))), (t("Tutti i file", "All files"), "*.*")])
        if scelto:
            self.metti_immagine(Path(scelto[0]))

    def metti_immagine(self, file):
        segno = {"tipo": IMMAGINE, "file": str(file)}
        try:
            _, w, h = immagine(segno, 20)
        except Exception as e:
            testo = self.app.spiega(e)
            self.mostra_guida(testo[0].upper() + testo[1:] + ".", "#9b2c2c")
            return
        larga, alta = self.riquadro.documento.misure[self.riquadro.n]
        parte = min(.35, .35 * (alta * w) / (larga * h))  # al massimo un terzo della pagina
        alto = parte * larga * h / w / alta
        self.scegli_oggetto(None)
        self.nuovo(segno, [.5 - parte / 2, .5 - alto / 2, .5 + parte / 2, .5 + alto / 2])
        self.porta_in_vista(self.scelto.area)

    def libero(self, p):
        return p.segno["tipo"] == EVIDENZIA

    def cresciuto(self, p, prima, quanto):
        larga, alta = p.riquadro.documento.misure[p.riquadro.n]
        if p.segno["tipo"] == TESTO:
            _, h = self.misure_testo({**p.segno, "misura": 10})
            p.segno["misura"] = self.misura = min(max((p.area[3] - p.area[1]) * alta / h * 10, MISURE[0]), MISURE[1])
            self.rifai(p)
        elif p.segno["tipo"] in (SPUNTA, CROCE):
            self.lato_segno = (p.area[2] - p.area[0]) * larga

    # ------------------------------------------------------------ mouse
    def freccia(self, x, y):
        return super().freccia(x, y) or ("xterm" if self.modo == TESTO else "crosshair")

    def premuto(self, x, y):
        super().premuto(x, y)
        if not self.presa and 0 <= x <= 1 and 0 <= y <= 1:
            self.nuova = x, y

    def trascinato(self, x, y):
        if not self.nuova:
            return super().trascinato(x, y)
        if self.modo != EVIDENZIA:
            return
        x0, y0 = self.nuova
        x, y = min(max(x, 0), 1), min(max(y, 0), 1)
        area = [min(x0, x), min(y0, y), max(x0, x), max(y0, y)]
        if self.scelto:
            self.scelto.area = area
            self.ridisegna()
        elif abs(x - x0) * self.area[2] > TRASCINATO and abs(y - y0) * self.area[3] > 2:
            self.nuovo({"tipo": EVIDENZIA, "colore": self.colori[EVIDENZIA]}, area)

    def lasciato(self, x, y):
        nuova, self.nuova = self.nuova, None
        super().lasciato(x, y)
        if not nuova or self.scelto:
            return
        x, y = nuova
        larga, alta = self.riquadro.documento.misure[self.riquadro.n]
        if self.modo == TESTO:
            segno = {"tipo": TESTO, "testo": "", "misura": self.misura, "colore": self.colori[TESTO]}
            w, h = self.misure_testo(segno)
            y = min(max(y - h / alta / 2, 0), 1 - h / alta)
            self.nuovo(segno, [x, y, x + w / larga, y + h / alta])
        elif self.modo == EVIDENZIA:
            area = self.parola_in(x, y)
            if area:
                self.nuovo({"tipo": EVIDENZIA, "colore": self.colori[EVIDENZIA]}, area)
        else:
            w, h = self.lato_segno / larga, self.lato_segno / alta
            x, y = min(max(x - w / 2, 0), 1 - w), min(max(y - h / 2, 0), 1 - h)
            self.nuovo({"tipo": self.modo, "colore": self.colori[TESTO]}, [x, y, x + w, y + h])

    def disegna_oggetto(self, p, x0, y0, x1, y1):
        tipo = p.segno["tipo"]
        if tipo == EVIDENZIA:
            # la tela non sa mescolare i colori: a righe si legge quello che c'è sotto
            self.tela.create_rectangle(x0, y0, x1, y1, fill=esadecimale(EVIDENZIATORI[p.segno["colore"]]), stipple="gray50",
                                       outline=esadecimale(EVIDENZIATORI[p.segno["colore"]]), tags="segni")
            return
        if tipo == TESTO and not p.segno["testo"].strip():
            self.tela.create_line(x0 + 1, y0, x0 + 1, y1, fill=BLU, width=2, tags="segni")
            return
        larga = max(round(x1 - x0), 4)
        if not p.disegno or p.disegno[0] != larga:
            scala = {TESTO: self.area[2] / self.riquadro.documento.misure[self.riquadro.n][0], IMMAGINE: larga}.get(tipo, larga / 100)
            p.disegno = larga, tk.PhotoImage(master=self.root, data=immagine(p.segno, scala)[0])
        self.tela.create_image(x0, y0, image=p.disegno[1], anchor="nw", tags="segni")

    # ------------------------------------------------------------ in basso
    def pieni(self):
        return [p for p in self.posti if p.segno["tipo"] != TESTO or p.segno["testo"].strip()]

    def stato(self):
        self.b_togli.configure(state="normal" if self.scelto else "disabled")
        n = len(self.pieni())
        if self.scelto and self.scelto.segno["tipo"] == TESTO:
            guida = t("Scrivi nella casella qui sopra. Trascina il testo per spostarlo, tira l'angolo blu per ingrandirlo.",
                      "Type in the box above. Drag the text to move it, pull the blue corner to resize it.")
        elif self.scelto and self.scelto.segno["tipo"] == IMMAGINE:
            guida = t("Trascina l'immagine al suo posto. Per ingrandirla tira l'angolo blu.",
                      "Drag the image into place. To resize it, pull the blue corner.")
        else:
            guida = mostra(GUIDE[self.modo])
        return (guida, t(f"{n} {'aggiunta' if n == 1 else 'aggiunte'} ", f"{quante(n, 'item')} ") + self.su_quante() if n
                else t("Niente di aggiunto, per ora", "Nothing added yet"), t("Salva una copia", "Save a copy"), bool(n))

    def aggiorna_salva(self):
        """Mentre si scrive: rifare tutto il fondo a ogni lettera lo farebbe tremolare."""
        if self.app.stato != "pronto" or bool(self.pieni()) != (str(self.pulsante_salva.cget("state")) == "normal"):
            self.mostra_salva()

    def da_fare(self, d):
        return any(p.riquadro.documento is d for p in self.pieni())

    def esegui(self, d, ctx):
        return esegui([d.file], {"posti": [{"segno": p.segno, "pagina": p.riquadro.n, "area": p.area}
                                           for p in self.pieni() if p.riquadro.documento is d]}, ctx)
