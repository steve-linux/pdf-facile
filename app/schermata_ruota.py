"""La schermata di "Ruota pagine": tutte le pagine in piccolo, si cliccano quelle storte."""
import sys
import tkinter as tk
import traceback
from collections import OrderedDict
from tkinter import messagebox, ttk

from PIL import Image

from comune import PDF, raccogli
from lingua import mostra, quante, t
from stile import BLU, BLU_SCURO, FONT, GRIGIO, SFONDO, SPENTO
from strumenti.ruota import ALCUNE, GRUPPI, TUTTE, Pagine, esegui, scegli_pagine

LATI = [90, 130, 180, 250, 360]  # grandezza delle miniature
SPAZIO = 16
SCRITTA = 24                     # sotto ogni miniatura: il numero di pagina
TITOLO = 30                      # sopra le pagine di ogni file, se sono più di uno
IN_MEMORIA = 300                 # miniature tenute pronte: con migliaia di pagine la memoria non basta
GIRA = {90: Image.Transpose.ROTATE_270, 180: Image.Transpose.ROTATE_180, 270: Image.Transpose.ROTATE_90}
SEGNO = {0: "", 90: "  ·  90° ↻", 180: "  ·  180°", 270: "  ·  90° ↺"}


class CtxMuto:
    """Il salvataggio è breve: niente messaggi né Ferma."""

    def log(self, testo):
        pass

    avviso = log

    def avanzamento(self, fatto, totale):
        pass

    def controlla(self):
        pass


class Riquadro:
    """Una pagina nella griglia."""

    def __init__(self, documento, n):
        self.documento, self.n = documento, n
        self.giro = 0       # gradi da aggiungere, in senso orario
        self.x = self.y = 0
        self.immagine = None


class SchermataRuota:
    def __init__(self, app, padre, iniziali):
        self.app, self.root = app, app.root
        self.documenti = []
        self.riquadri = []
        self.lato = 180
        self.pronte = OrderedDict()  # riquadro -> miniatura diritta, della grandezza giusta
        self.visibili = {}           # riquadri disegnati adesso
        self.sopra = None
        self.da_salvare = False
        self.attesa = self.lavoro = None

        # prima il fondo: se la finestra è piccola si accorcia la griglia, non i pulsanti
        self.fondo = tk.Frame(padre, bg=SFONDO)
        self.fondo.pack(side="bottom", fill="x", padx=24, pady=(8, 14))
        self.corpo = tk.Frame(padre, bg=SFONDO)
        self.corpo.pack(fill="both", expand=True, padx=24)
        self.mostra_inizio()
        if iniziali:
            self.apri(iniziali)

    # ------------------------------------------------------------ apertura
    def pulisci(self):
        for zona in (self.corpo, self.fondo):
            for w in zona.winfo_children():
                w.destroy()

    def mostra_inizio(self):
        self.pulisci()
        riquadro = tk.Frame(self.corpo, bg="#ffffff", highlightbackground="#d5dbe3", highlightthickness=1)
        riquadro.pack(fill="both", expand=True)
        dentro = tk.Frame(riquadro, bg="#ffffff")
        dentro.place(relx=0.5, rely=0.45, anchor="center")
        tk.Label(dentro, text=t("Trascina qui un PDF, oppure", "Drag a PDF here, or"), font=(FONT, 12), bg="#ffffff",
                 fg=GRIGIO).pack(pady=(0, 10))
        self.app.pulsante(dentro, t("Scegli il PDF...", "Choose the PDF..."), self.scegli).pack()
        tk.Label(self.fondo, text=t("Vedrai tutte le pagine e cliccherai quelle da girare. L'originale non viene mai "
                                    "modificato.", "You'll see every page and click the ones to turn. The original is "
                                    "never changed."), font=(FONT, 9), bg=SFONDO, fg=GRIGIO).pack(anchor="w")

    def scegli(self):
        scelti = self.app.chiedi_file(t("Scegli i PDF", "Choose the PDFs"),
                                      [("PDF", "*.pdf"), (t("Tutti i file", "All files"), "*.*")], piu_di_uno=True)
        if scelti:
            self.apri(scelti)

    def apri(self, percorsi):
        nome = mostra(self.app.strumento.nome)
        trovati = raccogli(percorsi, PDF)
        if not trovati:
            messagebox.showinfo(nome, t("Qui serve un file PDF.", "You need a PDF file here."))
            return
        # quelli già salvati lasciano il posto ai nuovi
        ricomincia = self.app.stato == "finito" and not self.da_salvare
        presenti = set() if ricomincia else {d.file.resolve() for d in self.documenti}
        nuovi, errori = [], []
        self.root.configure(cursor="watch")
        self.root.update_idletasks()
        for f in trovati:
            if f.resolve() in presenti:
                continue
            try:
                nuovi.append(Pagine(f))
            except Exception as e:
                errori.append(t(f"Non riesco ad aprire {f.name}: {self.app.spiega(e)}",
                                f"I can't open {f.name}: {self.app.spiega(e)}"))
        self.root.configure(cursor="")
        if nuovi:
            if ricomincia:
                self.libera()
            if not self.documenti:
                self.costruisci()
            primo = len(self.riquadri)
            self.documenti += nuovi
            self.riquadri += [Riquadro(d, n) for d in nuovi for n in range(len(d.misure))]
            self.disponi()
            if primo:  # si vedono subito le pagine appena aggiunte
                self.mostra_riquadro(self.riquadri[primo])
            self.mostra_salva()
        if errori:
            messagebox.showinfo(nome, "\n\n".join(errori))

    def libera(self):
        for lavoro in (self.attesa, self.lavoro):
            if lavoro:
                self.root.after_cancel(lavoro)
        self.attesa = self.lavoro = None
        for d in self.documenti:
            d.chiudi()
        self.documenti, self.riquadri = [], []
        self.pronte.clear()
        self.visibili = {}
        self.sopra = None
        self.da_salvare = False

    def conferma_abbandono(self):
        return not self.da_salvare or messagebox.askyesno(
            mostra(self.app.strumento.nome),
            t("Ci sono pagine girate non ancora salvate. Vuoi abbandonarle?",
              "Some turned pages aren't saved yet. Discard them?"))

    def chiudi(self):
        """Chiamata prima di lasciare la schermata. False = l'utente vuole restare."""
        if not self.conferma_abbandono():
            return False
        self.libera()
        return True

    def svuota(self):
        if self.conferma_abbandono():
            self.libera()
            self.app.stato = "pronto"
            self.mostra_inizio()

    # ------------------------------------------------------------ griglia
    def costruisci(self):
        self.pulisci()
        barra = tk.Frame(self.corpo, bg=SFONDO)
        barra.pack(fill="x", pady=(0, 6))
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
        ttk.Button(barra, text="+", width=3, command=lambda: self.ingrandisci(1)).pack(side="right")
        ttk.Button(barra, text="−", width=3, command=lambda: self.ingrandisci(-1)).pack(side="right", padx=4)

        cornice = tk.Frame(self.corpo, bg=SFONDO)
        cornice.pack(fill="both", expand=True)
        self.tela = tk.Canvas(cornice, bg="#dde3ea", highlightthickness=0, width=200, height=120, yscrollincrement=1)
        su_giu = ttk.Scrollbar(cornice, orient="vertical", command=self.tela.yview)
        su_giu.pack(side="right", fill="y")
        self.tela.pack(side="left", fill="both", expand=True)

        def spostata(*dove):
            su_giu.set(*dove)
            self.aggiorna_presto()

        self.tela.configure(yscrollcommand=spostata)
        self.tela.bind("<Configure>", lambda e: self.disponi())
        self.tela.bind("<Motion>", self.passa_sopra)
        self.tela.bind("<Leave>", lambda e: self.evidenzia(None))
        self.tela.bind("<Button-1>", lambda e: self.clic(e, 90))
        # due clic veloci sono due giri
        self.tela.bind("<Button-2>" if sys.platform == "darwin" else "<Button-3>", lambda e: self.clic(e, -90))
        self.tela.bind("<MouseWheel>", lambda e: self.rotella(e, -1 if e.delta > 0 else 1))
        self.tela.bind("<Button-4>", lambda e: self.rotella(e, -1))  # Linux
        self.tela.bind("<Button-5>", lambda e: self.rotella(e, 1))
        for tasto, quanto in (("<Prior>", -1), ("<Next>", 1)):
            self.tela.bind(tasto, lambda e, q=quanto: self.tela.yview_scroll(q, "pages"))
        self.tela.bind("<Home>", lambda e: self.tela.yview_moveto(0))
        self.tela.bind("<End>", lambda e: self.tela.yview_moveto(1))
        self.tela.focus_set()

        self.guida = tk.Label(self.fondo, font=(FONT, 10, "bold"), bg=SFONDO, anchor="w", justify="left")
        self.guida.pack(fill="x")
        self.guida.bind("<Configure>", lambda e: e.widget.configure(wraplength=max(e.width - 8, 200)))
        self.app.azioni = tk.Frame(self.fondo, bg=SFONDO)
        self.app.azioni.pack(fill="x", pady=(8, 0))
        self.root.update_idletasks()

    def disponi(self):
        """Dà un posto a ogni pagina. Si disegnano solo quelle che si vedono."""
        if not self.documenti:
            return
        larga = max(self.tela.winfo_width(), 200)
        passo = self.lato + SPAZIO
        colonne = max((larga - SPAZIO) // passo, 1)
        margine = (larga - colonne * passo + SPAZIO) // 2
        # chi stava in alto resta in alto anche se cambiano le colonne
        in_alto = next((r for r in self.riquadri if r.y and r.y + self.lato > self.tela.canvasy(0)), None)
        self.tela.delete("all")
        self.visibili = {}
        self.sopra = None
        y, i = SPAZIO, 0
        for d in self.documenti:
            if len(self.documenti) > 1:
                self.tela.create_text(margine, y + 4, text=d.file.name, anchor="nw", font=(FONT, 10, "bold"),
                                      fill="#1a202c")
                y += TITOLO
            for n in range(len(d.misure)):
                r = self.riquadri[i]
                r.x, r.y = margine + n % colonne * passo, y + n // colonne * (passo + SCRITTA)
                i += 1
            y += (len(d.misure) + colonne - 1) // colonne * (passo + SCRITTA)
        self.tela.configure(scrollregion=(0, 0, larga, max(y, self.tela.winfo_height())))
        if in_alto:
            self.mostra_riquadro(in_alto)
        self.aggiorna_presto()

    def mostra_riquadro(self, r):
        alta = float(self.tela.cget("scrollregion").split()[3])
        self.tela.yview_moveto(max(r.y - SPAZIO - TITOLO * (r.n == 0 and len(self.documenti) > 1), 0) / alta)

    def aggiorna_presto(self):
        if not self.attesa and self.documenti:
            self.attesa = self.root.after(15, self.aggiorna)

    def aggiorna(self):
        """Disegna i riquadri entrati nella parte visibile e toglie quelli usciti."""
        self.attesa = None
        su = self.tela.canvasy(0)
        giu = su + self.tela.winfo_height()
        ora = {r: None for r in self.riquadri if r.y < giu and r.y + self.lato + SCRITTA > su}
        for r in self.visibili:
            if r not in ora:
                self.tela.delete(self.nome(r))
                r.immagine = None
        for r in ora:
            if r not in self.visibili:
                self.disegna(r)
        self.visibili = ora
        if not self.lavoro:
            self.lavoro = self.root.after(1, self.prepara_una)

    def prepara_una(self):
        """Una miniatura alla volta, così la finestra risponde anche con le pagine lente."""
        self.lavoro = None
        r = next((r for r in self.visibili if r not in self.pronte), None)
        if r is None:
            return
        pix = r.documento.miniatura(r.n, self.lato - 8)
        self.pronte[r] = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        while len(self.pronte) > IN_MEMORIA:
            self.pronte.popitem(last=False)
        self.disegna(r)
        self.lavoro = self.root.after(1, self.prepara_una)

    def nome(self, r):
        return f"p{id(r)}"

    def disegna(self, r):
        nome = self.nome(r)
        self.tela.delete(nome)
        larga, alta = r.documento.misure[r.n]
        if r.giro % 180:
            larga, alta = alta, larga
        scala = (self.lato - 8) / max(larga, alta)
        cx, cy = r.x + self.lato / 2, r.y + self.lato / 2
        mx, my = larga * scala / 2 + 1, alta * scala / 2 + 1
        miniatura = self.pronte.get(r)
        self.tela.create_rectangle(cx - mx, cy - my, cx + mx, cy + my, fill="#ffffff", outline="#9aa5b4", tags=nome)
        if miniatura:
            self.pronte.move_to_end(r)
            if r.giro:
                miniatura = miniatura.transpose(GIRA[r.giro])
            dati = b"P6 %d %d 255\n" % miniatura.size + miniatura.tobytes()
            r.immagine = tk.PhotoImage(master=self.root, data=dati)  # va tenuta viva
            self.tela.create_image(cx, cy, image=r.immagine, tags=nome)
        if r.giro or r is self.sopra:
            self.tela.create_rectangle(cx - mx - 1, cy - my - 1, cx + mx + 1, cy + my + 1, outline=BLU,
                                       width=3 if r.giro else 1, tags=nome)
        self.tela.create_text(cx, r.y + self.lato + 3, text=f"{r.n + 1}{SEGNO[r.giro]}", anchor="n", tags=nome,
                              font=(FONT, 10, "bold" if r.giro else "normal"), fill=BLU_SCURO if r.giro else GRIGIO)

    def ingrandisci(self, verso):
        i = LATI.index(self.lato) + verso
        if 0 <= i < len(LATI):
            self.lato = LATI[i]
            self.pronte.clear()
            self.disponi()

    def rotella(self, evento, verso):
        if evento.state & 0x4:  # Ctrl
            self.ingrandisci(-verso)
        elif self.tela.yview() != (0.0, 1.0):
            self.tela.yview_scroll(verso * 80, "units")

    # ------------------------------------------------------------ girare
    def trova(self, evento):
        x, y = self.tela.canvasx(evento.x), self.tela.canvasy(evento.y)
        return next((r for r in self.visibili
                     if r.x <= x <= r.x + self.lato and r.y <= y <= r.y + self.lato + SCRITTA), None)

    def evidenzia(self, r):
        if r is not self.sopra:
            prima, self.sopra = self.sopra, r
            for uno in (prima, r):
                if uno in self.visibili:
                    self.disegna(uno)
            self.tela.configure(cursor="hand2" if r else "")

    def passa_sopra(self, evento):
        self.evidenzia(self.trova(evento))

    def clic(self, evento, gradi):
        self.tela.focus_set()
        r = self.trova(evento)
        if r:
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

    # ------------------------------------------------------------ parte in basso
    def mostra_guida(self, testo, colore=BLU_SCURO):
        self.guida.configure(text=testo, fg=colore)

    def mostra_salva(self):
        app = self.app
        app.stato = "pronto"
        app.nuova_zona()
        self.mostra_guida(t("Clicca le pagine storte: ogni clic le gira a destra di un quarto di giro "
                            "(tasto destro: a sinistra).",
                            "Click the pages that are wrong: each click turns them a quarter turn to the right "
                            "(right-click: to the left)."))
        girate = sum(1 for r in self.riquadri if r.giro)
        if girate:
            testo = t(f"{girate} {'pagina girata' if girate == 1 else 'pagine girate'} su {len(self.riquadri)}",
                      f"{girate} of {quante(len(self.riquadri), 'page')} turned")
        else:
            testo = t(f"{len(self.riquadri)} {'pagina' if len(self.riquadri) == 1 else 'pagine'}, nessuna girata",
                      f"{quante(len(self.riquadri), 'page')}, none turned")
        tk.Label(app.azioni, text=testo, font=(FONT, 10), bg=SFONDO, fg=GRIGIO).pack(side="left")
        if girate:
            ttk.Button(app.azioni, text=t("Rimetti com'erano", "Put them back"), command=self.com_erano).pack(
                side="left", padx=10)
        self.pulsante_salva = app.pulsante(app.azioni, t("Salva una copia", "Save a copy"), self.salva)
        self.pulsante_salva.pack(side="right")
        ttk.Button(app.azioni, text=t("Aggiungi PDF...", "Add PDFs..."), command=self.scegli).pack(
            side="right", padx=(4, 12))
        ttk.Button(app.azioni, text=t("Svuota", "Clear"), command=self.svuota).pack(side="right")
        if not girate:
            self.pulsante_salva.configure(state="disabled", bg=SPENTO, cursor="arrow")

    def salva(self, documenti=None):
        """documenti: solo questi, quando si riprova; gli altri sono già salvati."""
        self.root.configure(cursor="watch")
        self.pulsante_salva.configure(text=t("Salvo...", "Saving..."), state="disabled")
        self.root.update_idletasks()
        creati, errori, falliti = [], [], []
        for d in documenti or self.documenti:
            giri = [r.giro for r in self.riquadri if r.documento is d]
            if not any(giri):
                continue
            try:
                creati += esegui([d.file], {"giri": giri}, CtxMuto())
            except Exception as e:
                traceback.print_exc(file=sys.stderr)
                errori.append(f"{d.file.name}: {self.app.spiega(e)}")
                falliti.append(d)
        self.root.configure(cursor="")
        self.app.creati = creati
        riprova = (t("Riprova", "Try again"), lambda: self.salva_di_nuovo(falliti))
        dove = self.app.salvato(self.app.descrivi(creati)) if creati else ""
        if errori:
            self.app.mostra_finito("avviso" if creati else "errore",
                                   t("Non tutto è stato salvato", "Not everything was saved") if creati
                                   else t("Copia non salvata", "Copy not saved"),
                                   "\n".join(errori + [dove] * bool(dove)), altri=riprova)
            return
        self.da_salvare = False
        self.mostra_guida(t("Puoi continuare: clicca un'altra pagina.", "You can keep going: click another page."))
        self.app.mostra_finito("ok", t("Fatto!", "Done!"), dove,
                               altri=(t("Ruota altri PDF", "Rotate other PDFs"), self.scegli))

    def salva_di_nuovo(self, documenti):
        self.mostra_salva()
        self.salva(documenti)
