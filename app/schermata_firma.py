"""La schermata di "Firma PDF": si prepara la firma e la si trascina dove serve."""
import datetime
import sys
import tkinter as tk
import traceback
from pathlib import Path
from tkinter import ttk

from comune import IMMAGINI, immagine_trasparente
from lingua import Doppia, mostra, quante, t
from schermata_foglio import SchermataFoglio
from stile import BLU, BLU_SCURO, FONT, GRIGIO, RIQUADRO_SOPRA, SFONDO
from strumenti.firma import COLORI, STILI, esegui, immagine

DISEGNA = Doppia("Disegna", "Draw")
SCRIVI = Doppia("Scrivi", "Type")
IMMAGINE = Doppia("Immagine", "Image")
LARGA, ALTA = 520, 210  # il foglio su cui si disegna
ROSSO = "#9b2c2c"


def esadecimale(colore):
    return "#" + "".join(f"{round(c * 255):02x}" for c in colore)


class Posto:
    """Una firma messa su una pagina. area: x0, y0, x1, y1 in parti della pagina."""

    def __init__(self, riquadro, firma, area):
        self.riquadro, self.firma, self.area = riquadro, firma, area
        self.disegno = None


class SchermataFirma(SchermataFoglio):
    NOTA = Doppia("Disegni la firma, la scrivi o usi un'immagine, poi la trascini al suo posto. È come firmare un foglio e "
                  "scansionarlo: non è una firma digitale certificata.",
                  "Draw your signature, type it or use an image, then drag it into place. It's like signing a sheet and "
                  "scanning it: it's not a certified digital signature.")
    ALTRI = Doppia("Firma altri PDF", "Sign other PDFs")
    CONTINUA = Doppia("Puoi continuare: aggiungi un'altra firma o spostane una.",
                      "You can keep going: add another signature or move one.")
    ABBANDONA = Doppia("Le firme non sono ancora salvate. Vuoi abbandonarle?", "The signatures aren't saved yet. Discard them?")

    def comandi(self, barra):
        # restano anche quando si passa ad altri PDF
        self.firme = getattr(self, "firme", [])  # quelle preparate: (descrizione per lo strumento, altezza / larghezza)
        self.posti = []
        self.scelto = None
        self.presa = None
        self.finestra = None
        self.nuova = ttk.Button(barra, text=t("Nuova firma...", "New signature..."), command=self.prepara)
        self.nuova.pack(side="left")
        self.sui_scelti = [
            ttk.Button(barra, text=t("Un'altra uguale", "Another copy"), command=self.ripeti),
            ttk.Button(barra, text=t("Su tutte le pagine", "On every page"), command=self.ovunque),
            ttk.Button(barra, text=t("Togli", "Remove"), command=self.togli)]
        for b in self.sui_scelti:
            b.pack(side="left", padx=(4, 0))

    def costruisci(self):
        super().costruisci()
        self.tela.bind("<Delete>", lambda e: self.togli())

    def aperti(self, documenti):
        if not self.posti:  # si comincia sempre da qui
            self.root.after_idle(self.comincia)
        if any(d.doc.get_sigflags() == 3 for d in documenti):
            self.root.after_idle(lambda: self.documenti and self.mostra_guida(
                t("Questo PDF ha già una firma digitale: nella copia non sarà più valida.",
                  "This PDF already has a digital signature: it won't be valid in the copy."), "#7a4a0b"))

    def comincia(self):
        if self.firme and self.documenti:
            self.metti(len(self.firme) - 1)
        else:
            self.prepara()

    def libera(self):
        if getattr(self, "finestra", None):
            self.finestra.destroy()
            self.finestra = None
        super().libera()

    # ------------------------------------------------------------ le firme sulla pagina
    def prepara(self):
        if self.finestra or not self.documenti or self.app.occupato():
            return
        self.finestra = FinestraFirma(self)

    def pronta(self, firma, rapporto):
        """La finestra ha una firma: finisce sulla pagina che si sta guardando."""
        self.firme.append((firma, rapporto))
        self.metti(len(self.firme) - 1)

    def area_nuova(self, quale, r):
        """In basso a destra, dove si firma di solito; un po' più in là se c'è già qualcosa."""
        firma, rapporto = self.firme[quale]
        larga, alta = r.documento.misure[r.n]
        w = .2 if firma.get("stile") == "Stampatello" else .3
        h = w * larga * rapporto / alta
        if h > .16:
            w, h = w * .16 / h, .16
        x, y = min(.62, 1 - w - .05), .78
        while any(p.riquadro is r and abs(p.area[0] - x) + abs(p.area[1] - y) < .03 for p in self.posti) and y > .1:
            y -= .07
        return [x, min(y, 1 - h), x + w, min(y, 1 - h) + h]

    def metti(self, quale, area=None):
        self.scelto = Posto(self.riquadro, quale, area or self.area_nuova(quale, self.riquadro))
        self.posti.append(self.scelto)
        self.cambiato()

    def cambiato(self):
        self.da_salvare = bool(self.posti)
        self.ridisegna()
        self.mostra_salva()

    def ripeti(self):
        if self.scelto and not self.app.occupato():
            x0, y0, x1, y1 = self.scelto.area
            su = -.08 if y0 > .1 else .08
            area = [x0, y0 + su, x1, y1 + su] if self.scelto.riquadro is self.riquadro else list(self.scelto.area)
            self.metti(self.scelto.firma, area)

    def ovunque(self):
        if not self.scelto or self.app.occupato():
            return
        p = self.scelto
        larga, alta = p.riquadro.documento.misure[p.riquadro.n]
        for r in self.riquadri:
            if any(q.riquadro is r and q.firma == p.firma for q in self.posti):
                continue
            w, h = r.documento.misure[r.n]
            x0, y0, x1, _ = p.area
            alto = (p.area[3] - y0) * (alta / larga) * (w / h)  # la firma non si schiaccia se la pagina è diversa
            self.posti.append(Posto(r, p.firma, [x0, min(y0, 1 - alto), x1, min(y0, 1 - alto) + alto]))
        self.cambiato()

    def togli(self):
        if self.scelto and not self.app.occupato():
            self.posti.remove(self.scelto)
            self.scelto = None
            self.cambiato()

    def vai(self, n):
        prima = self.qui
        super().vai(n)
        if self.qui != prima and self.scelto and self.scelto.riquadro is not self.riquadro:
            self.scelto = next((p for p in reversed(self.posti) if p.riquadro is self.riquadro), None)
            self.ridisegna()
            self.mostra_salva()

    # ------------------------------------------------------------ mouse
    def sotto(self, x, y):
        """(firma sotto il mouse, True se è sull'angolo che la ingrandisce)"""
        vicino_x, vicino_y = 12 / self.area[2], 12 / self.area[3]
        qui = [p for p in self.posti if p.riquadro is self.riquadro]
        if self.scelto in qui and abs(x - self.scelto.area[2]) < vicino_x and abs(y - self.scelto.area[3]) < vicino_y:
            return self.scelto, True
        for p in sorted(qui, key=lambda p: p is self.scelto, reverse=True):
            if p.area[0] <= x <= p.area[2] and p.area[1] <= y <= p.area[3]:
                return p, False
        return None, False

    def freccia(self, x, y):
        p, angolo = self.sotto(x, y)
        return "sizing" if angolo else "fleur" if p else ""

    def premuto(self, x, y):
        p, angolo = self.sotto(x, y)
        self.presa = (angolo, x, y, list(p.area)) if p else None
        if p is not self.scelto:
            self.scelto = p
            self.ridisegna()
            self.mostra_salva()

    def trascinato(self, x, y):
        if not self.presa:
            return
        angolo, x0, y0, a = self.presa
        if angolo:
            cresce = max((x - a[0]) / (a[2] - a[0]), (y - a[1]) / (a[3] - a[1]))
            cresce = min(max(cresce, .03 / (a[2] - a[0])), (1 - a[0]) / (a[2] - a[0]), (1 - a[1]) / (a[3] - a[1]))
            self.scelto.area = [a[0], a[1], a[0] + (a[2] - a[0]) * cresce, a[1] + (a[3] - a[1]) * cresce]
        else:
            dx, dy = min(max(x - x0, -a[0]), 1 - a[2]), min(max(y - y0, -a[1]), 1 - a[3])
            self.scelto.area = [a[0] + dx, a[1] + dy, a[2] + dx, a[3] + dy]
        self.da_salvare = True
        self.ridisegna()

    def lasciato(self, x, y):
        if self.presa and self.presa[3] != self.scelto.area:
            self.mostra_salva()
        self.presa = None

    def sopra_pagina(self):
        for p in self.posti:
            if p.riquadro is not self.riquadro:
                continue
            x0, y0, x1, y1 = self.sulla_tela(p.area)
            larga = max(round(x1 - x0), 4)
            if not p.disegno or p.disegno[0] != larga:
                p.disegno = larga, tk.PhotoImage(master=self.root, data=immagine(self.firme[p.firma][0], larga, 4000)[0])
            self.tela.create_image(x0, y0, image=p.disegno[1], anchor="nw", tags="segni")
            if p is self.scelto:
                self.tela.create_rectangle(x0 - 2, y0 - 2, x1 + 2, y1 + 2, outline=BLU, dash=(5, 3), tags="segni")
                self.tela.create_rectangle(x1 - 6, y1 - 6, x1 + 6, y1 + 6, fill=BLU, outline="#ffffff", width=2, tags="segni")

    # ------------------------------------------------------------ in basso
    def stato(self):
        for b in self.sui_scelti:
            b.configure(state="normal" if self.scelto else "disabled")
        n = len(self.posti)
        pagine = len({p.riquadro for p in self.posti})
        guida = (t("Trascina la firma al suo posto. Per ingrandirla tira l'angolo blu.",
                   "Drag the signature into place. To resize it, pull the blue corner.") if n
                 else t("Premi Nuova firma per prepararla.", "Press New signature to create one."))
        testo = (t(f"{n} {'firma' if n == 1 else 'firme'} su {pagine} {'pagina' if pagine == 1 else 'pagine'}",
                   f"{quante(n, 'signature')} on {quante(pagine, 'page')}") if n
                 else t("Nessuna firma, per ora", "No signatures yet"))
        return guida, testo, t("Salva una copia", "Save a copy"), bool(n)

    def da_fare(self, d):
        return any(p.riquadro.documento is d for p in self.posti)

    def esegui(self, d, ctx):
        return esegui([d.file], {"firme": [f for f, _ in self.firme], "posti": [
            {"firma": p.firma, "pagina": p.riquadro.n, "area": p.area}
            for p in self.posti if p.riquadro.documento is d]}, ctx)


class FinestraFirma(tk.Toplevel):
    """Dove si prepara la firma: disegnata, scritta o da un'immagine."""

    def __init__(self, schermata):
        super().__init__(schermata.root, bg=SFONDO, padx=18, pady=14)
        self.schermata = schermata
        self.withdraw()
        self.title(t("Nuova firma", "New signature"))
        self.resizable(False, False)
        self.transient(schermata.root)
        self.protocol("WM_DELETE_WINDOW", self.chiudi)
        self.bind("<Escape>", lambda e: self.chiudi())
        self.tratti = []         # punti in parti della larghezza del foglio
        self.file = None
        self.attesa = None
        self.testo = tk.StringVar(master=self)
        self.stile = tk.StringVar(master=self, value=next(iter(STILI)))
        self.colore = tk.StringVar(master=self, value=next(iter(COLORI)))
        self.carta = tk.BooleanVar(master=self, value=True)
        self.testo.trace_add("write", lambda *_: self.anteprime_presto())

        barra = tk.Frame(self, bg=SFONDO)
        barra.pack(anchor="w", pady=(0, 10))
        self.modi = {}
        for modo in (DISEGNA, SCRIVI, IMMAGINE):
            b = tk.Button(barra, text=mostra(modo), font=(FONT, 10, "bold"), relief="flat", borderwidth=0, padx=14, pady=5,
                          highlightthickness=1, cursor="hand2", command=lambda m=modo: self.cambia(m))
            b.pack(side="left")
            self.modi[modo] = b
        self.dentro = tk.Frame(self, bg=SFONDO, width=LARGA, height=ALTA + 50)
        self.dentro.pack()
        self.dentro.pack_propagate(False)
        self.colori = tk.Frame(self, bg=SFONDO)
        tk.Label(self.colori, text=t("Colore:", "Colour:"), font=(FONT, 9), bg=SFONDO, fg=GRIGIO).pack(side="left")
        for nome, colore in COLORI.items():
            tk.Radiobutton(self.colori, text=mostra(nome), value=nome, variable=self.colore, command=self.ricolora,
                           font=(FONT, 10, "bold"), bg=SFONDO, activebackground=SFONDO, fg=esadecimale(colore),
                           activeforeground=esadecimale(colore), highlightthickness=0).pack(side="left", padx=(8, 0))
        self.fondo = tk.Frame(self, bg=SFONDO)
        self.fondo.pack(side="bottom", fill="x", pady=(12, 0))
        self.errore = tk.Label(self.fondo, font=(FONT, 9), bg=SFONDO, fg=ROSSO, anchor="w", justify="left", wraplength=250)
        schermata.app.pulsante(self.fondo, t("Usa questa firma", "Use this signature"), self.usa).pack(side="right")
        ttk.Button(self.fondo, text=t("Annulla", "Cancel"), command=self.chiudi).pack(side="right", padx=8)
        self.errore.pack(side="left", fill="x", expand=True)
        self.cambia(DISEGNA)
        self.update_idletasks()
        padre = schermata.root
        self.geometry(f"+{padre.winfo_rootx() + max((padre.winfo_width() - self.winfo_reqwidth()) // 2, 0)}"
                      f"+{padre.winfo_rooty() + 70}")
        self.deiconify()
        self.lift()
        try:  # finché è aperta, il resto della finestra aspetta
            self.wait_visibility()
            self.grab_set()
        except tk.TclError:
            pass

    def chiudi(self):
        if self.attesa:
            self.after_cancel(self.attesa)
        self.schermata.finestra = None
        self.destroy()

    def cambia(self, modo):
        self.modo = modo
        for m, b in self.modi.items():
            acceso = m == modo
            b.configure(bg=BLU if acceso else "#ffffff", fg="#ffffff" if acceso else BLU_SCURO, highlightbackground=BLU,
                        activebackground=BLU_SCURO if acceso else RIQUADRO_SOPRA,
                        activeforeground="#ffffff" if acceso else BLU_SCURO)
        for w in self.dentro.winfo_children():
            w.destroy()
        self.errore.configure(text="")
        if modo == IMMAGINE:
            self.colori.pack_forget()
        else:
            self.colori.pack(anchor="w", pady=(8, 0), after=self.dentro)
        {DISEGNA: self.mostra_disegno, SCRIVI: self.mostra_scritta, IMMAGINE: self.mostra_immagine}[modo]()

    # ------------------------------------------------------------ disegnare
    def mostra_disegno(self):
        self.foglio = tk.Canvas(self.dentro, width=LARGA - 2, height=ALTA, bg="#ffffff", highlightthickness=1,
                                highlightbackground="#9aa5b4", cursor="pencil")
        self.foglio.pack()
        riga = tk.Frame(self.dentro, bg=SFONDO)
        riga.pack(fill="x", pady=(8, 0))
        tk.Label(riga, text=t("Firma tenendo premuto il tasto del mouse.", "Hold down the mouse button and sign."),
                 font=(FONT, 9), bg=SFONDO, fg=GRIGIO).pack(side="left")
        ttk.Button(riga, text=t("Cancella", "Clear"), command=self.pulisci).pack(side="right")
        self.foglio.bind("<Button-1>", lambda e: self.penna(e, True))
        self.foglio.bind("<B1-Motion>", lambda e: self.penna(e, False))
        self.ridisegna()

    def penna(self, evento, nuovo):
        x, y = min(max(evento.x, 0), LARGA), min(max(evento.y, 0), ALTA)
        if nuovo:
            self.tratti.append([])
            self.errore.configure(text="")
        elif not self.tratti:
            return
        tratto = self.tratti[-1]
        if not tratto or abs(tratto[-1][0] * LARGA - x) + abs(tratto[-1][1] * LARGA - y) >= 2:
            tratto.append([x / LARGA, y / LARGA])
            self.linea(tratto[-2:])

    def linea(self, punti):
        a, b = punti[0], punti[-1]
        self.foglio.create_line(a[0] * LARGA, a[1] * LARGA, b[0] * LARGA + (a == b), b[1] * LARGA, width=4,
                                capstyle="round", fill=esadecimale(COLORI[self.colore.get()]))

    def ridisegna(self):
        self.foglio.delete("all")
        self.foglio.create_line(40, ALTA * .75, LARGA - 40, ALTA * .75, fill="#cbd2db")
        for tratto in self.tratti:
            for i in range(max(len(tratto) - 1, 1)):
                self.linea(tratto[i:i + 2])

    def pulisci(self):
        self.tratti = []
        self.ridisegna()

    # ------------------------------------------------------------ scrivere
    def mostra_scritta(self):
        riga = tk.Frame(self.dentro, bg=SFONDO)
        riga.pack(fill="x")
        campo = ttk.Entry(riga, textvariable=self.testo, font=(FONT, 11))
        campo.pack(side="left", fill="x", expand=True)
        campo.bind("<Return>", lambda e: self.usa())
        ttk.Button(riga, text=t("Data di oggi", "Today's date"), command=self.oggi).pack(side="left", padx=(6, 0))
        tk.Label(self.dentro, text=t("Scrivi nome, iniziali o una data, poi scegli lo stile.",
                                     "Type a name, initials or a date, then choose the style."), font=(FONT, 9), bg=SFONDO,
                 fg=GRIGIO).pack(anchor="w", pady=(3, 4))
        self.stili = {}
        for nome in STILI:
            r = tk.Radiobutton(self.dentro, value=nome, variable=self.stile, text=mostra(nome), compound="left", anchor="w",
                               font=(FONT, 9), bg="#ffffff", activebackground=RIQUADRO_SOPRA, fg=GRIGIO,
                               highlightthickness=0, padx=6)
            r.pack(fill="both", expand=True, pady=1)
            self.stili[nome] = r
        campo.focus_set()
        self.anteprime()

    def oggi(self):
        self.testo.set(datetime.date.today().strftime(t("%d/%m/%Y", "%d %B %Y")))
        self.stile.set("Stampatello")

    def anteprime_presto(self):
        if self.attesa:
            self.after_cancel(self.attesa)
        self.attesa = self.after(150, self.anteprime)

    def anteprime(self):
        self.attesa = None
        if self.modo != SCRIVI:
            return
        self.immagini = {}  # vanno tenute vive
        for nome, r in self.stili.items():
            testo = self.testo.get().strip() or t("La tua firma", "Your signature")
            try:
                self.immagini[nome] = tk.PhotoImage(master=self, data=immagine(
                    {"tipo": "scritta", "testo": testo, "stile": nome, "colore": self.colore.get()}, 380, 30)[0])
                r.configure(image=self.immagini[nome], text="   " + mostra(nome), state="normal")
            except ValueError as e:  # in questo stile manca una lettera
                r.configure(image="", text=f"{mostra(nome)}: {e}", state="disabled")

    def ricolora(self):
        if self.modo == DISEGNA:
            self.ridisegna()
        else:
            self.anteprime()

    # ------------------------------------------------------------ immagine
    def mostra_immagine(self):
        riga = tk.Frame(self.dentro, bg=SFONDO)
        riga.pack(fill="x", pady=(0, 6))
        ttk.Button(riga, text=t("Scegli l'immagine...", "Choose the image..."), command=self.scegli_immagine).pack(side="left")
        ttk.Checkbutton(riga, text=t("Togli lo sfondo del foglio", "Remove the paper background"), variable=self.carta,
                        command=self.vedi_immagine).pack(side="left", padx=12)
        self.vista = tk.Label(self.dentro, bg="#ffffff", fg=GRIGIO, font=(FONT, 10), highlightthickness=1,
                              highlightbackground="#9aa5b4")
        self.vista.pack(fill="both", expand=True)
        self.vedi_immagine()

    def scegli_immagine(self):
        scelto = self.schermata.app.chiedi_file(t("Scegli l'immagine", "Choose the image"), [
            (t("Immagini", "Images"), " ".join(f"*{e}" for e in sorted(IMMAGINI))), (t("Tutti i file", "All files"), "*.*")])
        self.lift()
        if scelto:
            self.file = Path(scelto[0])
            try:  # se è già trasparente non c'è un foglio da togliere
                self.carta.set(immagine_trasparente(self.file).getchannel("A").getextrema()[0] > 250)
            except ValueError:
                pass
            self.vedi_immagine()

    def vedi_immagine(self):
        self.errore.configure(text="")
        self.vista.configure(image="", text=t("La foto di una firma su un foglio bianco, o il timbro della tua azienda.",
                                              "A photo of a signature on white paper, or your company stamp."))
        if self.file:
            try:
                self.foto = tk.PhotoImage(master=self, data=immagine(self.firma(), 420, 190)[0])
                self.vista.configure(image=self.foto)
            except ValueError as e:
                self.mostra_errore(e)

    # ------------------------------------------------------------ fine
    def firma(self):
        if self.modo == DISEGNA:
            return {"tipo": "disegno", "tratti": self.tratti, "colore": self.colore.get()}
        if self.modo == SCRIVI:
            return {"tipo": "scritta", "testo": self.testo.get(), "stile": self.stile.get(), "colore": self.colore.get()}
        if not self.file:
            raise ValueError(t("scegli prima un'immagine", "choose an image first"))
        return {"tipo": "immagine", "file": str(self.file), "carta": self.carta.get()}

    def mostra_errore(self, e):
        self.errore.configure(text=str(e)[0].upper() + str(e)[1:] + ".")

    def usa(self):
        try:
            firma = self.firma()
            rapporto = immagine(firma, 50)[1]
        except ValueError as e:
            return self.mostra_errore(e)
        except Exception as e:
            traceback.print_exc(file=sys.stderr)
            return self.mostra_errore(self.schermata.app.spiega(e))
        self.chiudi()
        self.schermata.pronta(firma, rapporto)
