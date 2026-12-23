"""La schermata di "Correggi testo": la pagina, il testo da riscrivere e Salva una copia."""
import sys
import tkinter as tk
import traceback
from pathlib import Path
from tkinter import messagebox, ttk

import pymupdf

from comune import PDF, raccogli
from lingua import mostra, quante, t
from stile import BLU, BLU_SCURO, FONT, GRIGIO, SFONDO, SPENTO
from strumenti.correggi_testo import Documento, NonSiPuo

INGRANDIMENTI = [0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 2.5, 3.0, 4.0]


def aiuto():
    return t("Clicca la parola da correggere.", "Click the word to change.")


class SchermataCorreggi:
    def __init__(self, app, padre, iniziali):
        self.app, self.root = app, app.root
        self.documento = None
        self.numero = 0          # pagina mostrata, da 0
        self.scala = 1.0
        self.adatta = True       # la pagina segue la larghezza della finestra
        self.righe = []
        self.scelta = None       # riga che si sta riscrivendo
        self.sopra = None
        self.da_salvare = False
        self.attesa = None

        # prima il fondo: se la finestra è piccola si accorcia la pagina, non i pulsanti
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
        tk.Label(self.fondo, text=t("Va bene per piccole correzioni: una data, un nome, un importo. L'originale non viene "
                                    "mai modificato.", "Good for small changes: a date, a name, an amount. The original "
                                    "is never changed."), font=(FONT, 9), bg=SFONDO, fg=GRIGIO).pack(anchor="w")

    def scegli(self):
        scelti = self.app.chiedi_file(t("Scegli il PDF", "Choose the PDF"),
                                      [("PDF", "*.pdf"), (t("Tutti i file", "All files"), "*.*")])
        if scelti:
            self.apri(scelti)

    def apri(self, percorsi):
        nome = mostra(self.app.strumento.nome)
        trovati = raccogli(percorsi, PDF)
        if not trovati:
            messagebox.showinfo(nome, t("Qui serve un file PDF.", "You need a PDF file here."))
            return
        if not self.conferma_abbandono():
            return
        try:
            nuovo = Documento(trovati[0])
            if not nuovo.doc.page_count:
                raise ValueError(t("il PDF non ha pagine", "the PDF has no pages"))
        except Exception as e:
            messagebox.showinfo(nome, t(f"Non riesco ad aprire {trovati[0].name}: {e}",
                                        f"I can't open {trovati[0].name}: {e}"))
            return
        if self.documento:
            self.documento.chiudi()
        self.documento = nuovo
        self.numero, self.scala, self.adatta, self.da_salvare = 0, 1.0, True, False
        self.costruisci()
        if nuovo.firmato:
            self.avvisa(t("Questo PDF ha una firma digitale: nella copia corretta la firma non sarà più valida.",
                          "This PDF is digitally signed: the signature won't be valid in the edited copy."))
        elif len(trovati) > 1:
            self.avvisa(t(f"Si corregge un PDF alla volta: ho aperto {trovati[0].name}.",
                          f"You can edit one PDF at a time: I opened {trovati[0].name}."))

    def conferma_abbandono(self):
        return not self.da_salvare or messagebox.askyesno(
            mostra(self.app.strumento.nome),
            t("Ci sono correzioni non ancora salvate. Vuoi abbandonarle?",
              "Some changes aren't saved yet. Discard them?"))

    def chiudi(self):
        """Chiamata prima di lasciare la schermata. False = l'utente vuole restare."""
        if not self.conferma_abbandono():
            return False
        if self.attesa:
            self.root.after_cancel(self.attesa)
            self.attesa = None
        if self.documento:
            self.documento.chiudi()
            self.documento = None
        return True

    # ------------------------------------------------------------ pagina
    def costruisci(self):
        self.pulisci()
        barra = tk.Frame(self.corpo, bg=SFONDO)
        barra.pack(fill="x", pady=(0, 6))
        self.indietro = ttk.Button(barra, text="◀", width=3, command=lambda: self.vai(self.numero - 1))
        self.dove = tk.Label(barra, font=(FONT, 10), bg=SFONDO)
        self.avanti = ttk.Button(barra, text="▶", width=3, command=lambda: self.vai(self.numero + 1))
        if self.documento.doc.page_count > 1:
            self.indietro.pack(side="left")
            self.dove.pack(side="left", padx=8)
            self.avanti.pack(side="left", padx=(0, 16))
        ttk.Button(barra, text="−", width=3, command=lambda: self.ingrandisci(-1)).pack(side="left")
        ttk.Button(barra, text="+", width=3, command=lambda: self.ingrandisci(1)).pack(side="left", padx=4)
        ttk.Button(barra, text=t("Altro PDF...", "Other PDF..."), command=self.scegli).pack(side="right")
        tk.Label(barra, text=self.documento.file.name, font=(FONT, 9), bg=SFONDO, fg=GRIGIO, anchor="e").pack(
            side="right", padx=8, fill="x", expand=True)

        cornice = tk.Frame(self.corpo, bg=SFONDO)
        cornice.pack(fill="both", expand=True)
        cornice.rowconfigure(0, weight=1)
        cornice.columnconfigure(0, weight=1)
        self.tela = tk.Canvas(cornice, bg="#aab4c0", highlightthickness=0, width=200, height=120)
        su_giu = ttk.Scrollbar(cornice, orient="vertical", command=self.tela.yview)
        self.lati = ttk.Scrollbar(cornice, orient="horizontal", command=self.tela.xview)
        self.tela.configure(yscrollcommand=su_giu.set, xscrollcommand=self.lati.set)
        self.tela.grid(row=0, column=0, sticky="nsew")
        su_giu.grid(row=0, column=1, sticky="ns")
        self.tela.bind("<Configure>", self.ridimensionata)
        self.tela.bind("<Motion>", self.passa_sopra)
        self.tela.bind("<Leave>", lambda e: self.evidenzia(None))
        self.tela.bind("<Button-1>", self.clic)
        self.tela.bind("<MouseWheel>", lambda e: self.rotella(e, -1 if e.delta > 0 else 1))
        self.tela.bind("<Button-4>", lambda e: self.rotella(e, -1))  # Linux
        self.tela.bind("<Button-5>", lambda e: self.rotella(e, 1))

        self.pannello = tk.Frame(self.fondo, bg=SFONDO)
        self.pannello.pack(fill="x")
        self.app.azioni = tk.Frame(self.fondo, bg=SFONDO)
        self.app.azioni.pack(fill="x", pady=(8, 0))
        self.mostra_guida(aiuto())
        self.mostra_salva()
        self.root.update_idletasks()
        self.disegna()

    def ridimensionata(self, evento):
        if self.adatta and self.documento:
            if self.attesa:
                self.root.after_cancel(self.attesa)
            self.attesa = self.root.after(120, self.disegna)

    def disegna(self):
        self.attesa = None
        doc = self.documento.doc
        pagina = doc[self.numero]
        if self.adatta:
            self.scala = min(max((self.tela.winfo_width() - 24) / pagina.rect.width, 0.3), 2.0)
        # le pagine enormi (manifesti, disegni) non devono riempire la memoria
        self.scala = min(self.scala, 6000 / max(pagina.rect.width, pagina.rect.height))
        immagine = pagina.get_pixmap(matrix=pymupdf.Matrix(self.scala, self.scala), alpha=False)
        self.immagine = tk.PhotoImage(master=self.root, data=immagine.tobytes("ppm"))  # va tenuta viva
        self.bordo_x = max((self.tela.winfo_width() - immagine.width) // 2, 12)
        self.tela.delete("all")
        self.tela.create_image(self.bordo_x, 10, image=self.immagine, anchor="nw")
        self.tela.configure(scrollregion=(0, 0, max(self.tela.winfo_width(), immagine.width + 24), immagine.height + 20))
        if immagine.width + 24 > self.tela.winfo_width() + 1:
            self.lati.grid(row=1, column=0, sticky="ew")
        else:
            self.lati.grid_remove()
        self.sulla_tela = pagina.rotation_matrix * pymupdf.Matrix(self.scala, 0, 0, self.scala, self.bordo_x, 10)
        self.righe, self.invisibile, self.inclinato = self.documento.leggi(self.numero)
        self.sopra = None
        totale = doc.page_count
        self.dove.configure(text=t(f"Pagina {self.numero + 1} di {totale}", f"Page {self.numero + 1} of {totale}"))
        self.indietro.configure(state="normal" if self.numero else "disabled")
        self.avanti.configure(state="normal" if self.numero < totale - 1 else "disabled")
        if self.scelta:
            self.segna_scelta()
        elif not self.righe:
            self.mostra_guida(t("Questa pagina è una scansione o un'immagine: qui il testo non si può correggere. "
                                "Puoi usare \"PDF in Word\".",
                                "This page is a scan or an image: its text can't be edited here. "
                                "You can use \"PDF to Word\".") if self.invisibile or pagina.get_images()
                              else t("In questa pagina non c'è testo da correggere.",
                                     "There is no text to edit on this page."))

    def vai(self, n):
        if 0 <= n < self.documento.doc.page_count and n != self.numero:
            self.numero = n
            self.lascia_riga()
            self.disegna()
            self.tela.yview_moveto(0)

    def ingrandisci(self, verso):
        possibili = [z for z in INGRANDIMENTI if (z - self.scala) * verso > 0.01]
        if possibili:
            self.adatta = False
            self.scala = possibili[0] if verso > 0 else possibili[-1]
            self.disegna()

    def rotella(self, evento, verso):
        if evento.state & 0x4:  # Ctrl
            self.ingrandisci(-verso)
        elif self.tela.yview() != (0.0, 1.0):
            self.tela.yview_scroll(verso * 2, "units")

    # ------------------------------------------------------------ scelta del testo
    def trova(self, evento):
        """(riga, numero della parola) sotto il mouse."""
        punto = pymupdf.Point(self.tela.canvasx(evento.x), self.tela.canvasy(evento.y)) * ~self.sulla_tela
        for riga in self.righe:
            if punto in riga.rettangolo + (-1, -1, 1, 1):
                def distanza(i):
                    r = riga.rettangolo_parola(i)
                    return max(r.x0 - punto.x, punto.x - r.x1, 0) + max(r.y0 - punto.y, punto.y - r.y1, 0)
                return riga, min(range(len(riga.parole)), key=distanza)
        return None, None

    def contorno(self, riga, etichetta, colore, spessore):
        self.tela.delete(etichetta)
        if riga:
            r = riga.rettangolo * self.sulla_tela
            self.tela.create_rectangle(r.x0 - 2, r.y0 - 1, r.x1 + 2, r.y1 + 1, outline=colore, width=spessore,
                                       tags=etichetta)

    def evidenzia(self, riga):
        if riga is not self.sopra:
            self.sopra = riga
            self.contorno(riga if riga is not self.scelta else None, "sopra", BLU, 1)
            self.tela.configure(cursor="hand2" if riga else "")

    def passa_sopra(self, evento):
        self.evidenzia(self.trova(evento)[0])

    def segna_scelta(self):
        self.contorno(self.scelta, "scelta", "#dd6b20", 2)

    def clic(self, evento):
        riga, parola = self.trova(evento)
        if riga is None:
            if self.righe and not self.scelta:
                self.mostra_guida(t("Qui non c'è testo che si può correggere: potrebbe essere un'immagine, "
                                    "un modulo o una scritta inclinata. ",
                                    "There is no text you can edit here: it could be an image, "
                                    "a form or slanted text. ") + aiuto())
            return
        if self.scelta and riga is not self.scelta and self.campo.get().strip() != self.scelta.testo:
            self.applica()  # la correzione lasciata a metà non va persa
            if self.scelta:  # non è riuscita: si resta lì
                return
            riga, parola = self.trova(evento)
            if riga is None:
                return
        self.scegli_riga(riga, parola)

    def scegli_riga(self, riga, parola):
        self.scelta = riga
        self.segna_scelta()
        self.evidenzia(None)
        self.svuota_pannello()
        tk.Label(self.pannello, text=t("Riscrivi il testo e premi Correggi:", "Rewrite the text and press Replace:"),
                 font=(FONT, 10, "bold"), bg=SFONDO).pack(anchor="w")
        fila = tk.Frame(self.pannello, bg=SFONDO)
        fila.pack(fill="x", pady=(2, 0))
        self.campo = tk.StringVar(master=self.root, value=riga.testo)
        self.scritto = tk.Entry(fila, textvariable=self.campo, font=(FONT, 12), relief="solid", borderwidth=1)
        ttk.Button(fila, text=t("Lascia com'era", "Leave as it was"), command=self.lascia_riga).pack(side="right")
        self.app.pulsante(fila, t("Correggi", "Replace"), self.applica).pack(side="right", padx=6)
        self.scritto.pack(side="left", fill="x", expand=True, ipady=3)
        self.scritto.bind("<Return>", lambda e: self.applica())
        self.scritto.bind("<Escape>", lambda e: self.lascia_riga())
        self.messaggio = tk.Label(self.pannello, font=(FONT, 9), bg=SFONDO, fg="#9b2c2c", anchor="w", justify="left")
        # la parola cliccata è già selezionata: basta scrivere quella nuova
        inizio = sum(len(p.testo) + 1 for p in riga.parole[:parola])
        fine = inizio + len(riga.parole[parola].testo)
        self.scritto.focus_set()
        self.scritto.selection_range(inizio, fine)
        self.scritto.icursor(fine)
        self.scritto.xview(max(inizio - 10, 0))
        if self.documento_salvato():
            self.mostra_salva()

    def lascia_riga(self):
        self.scelta = None
        self.tela.delete("scelta")
        self.mostra_guida(aiuto())

    def applica(self):
        riga = self.scelta
        if riga is None:
            return
        nuovo = self.campo.get()
        self.root.configure(cursor="watch")
        self.root.update_idletasks()
        try:
            prima = len(self.documento.fatte)
            avvisi = self.documento.correggi(self.numero, riga, nuovo)
        except Exception as e:
            if not isinstance(e, NonSiPuo):
                traceback.print_exc(file=sys.stderr)
            testo = str(e) if isinstance(e, NonSiPuo) else t("Non riesco a correggere questo testo.",
                                                             "I can't edit this text.")
            self.righe = self.documento.leggi(self.numero)[0]
            # il documento è tornato com'era, ma le righe sono state rilette
            self.scelta = min(self.righe, key=lambda r: abs(r.x0 - riga.x0) + abs(r.base - riga.base)
                              + 1000 * (r.direzione != riga.direzione), default=None)
            self.messaggio.configure(text=testo)
            self.messaggio.pack(fill="x", pady=(3, 0))
            return
        finally:
            self.root.configure(cursor="")
        self.scelta = None
        if len(self.documento.fatte) > prima:
            self.da_salvare = True
            self.disegna()
            self.mostra_salva()
        else:
            self.tela.delete("scelta")
        self.mostra_guida(" ".join([t("Corretto.", "Replaced.")] * (len(self.documento.fatte) > prima) + avvisi
                                   + [t("Puoi cliccare un'altra parola.", "You can click another word.")
                                      if avvisi or self.da_salvare else aiuto()]))

    def annulla(self):
        self.numero = self.documento.annulla()
        self.da_salvare = bool(self.documento.fatte)
        self.scelta = None
        self.mostra_guida(t("Ultima correzione annullata. ", "Last change undone. ") + aiuto())
        self.disegna()
        self.mostra_salva()

    # ------------------------------------------------------------ parte in basso
    def svuota_pannello(self):
        for w in self.pannello.winfo_children():
            w.destroy()

    def mostra_guida(self, testo, colore=BLU_SCURO):
        self.svuota_pannello()
        self.guida = tk.Label(self.pannello, text=testo, font=(FONT, 10, "bold"), bg=SFONDO, fg=colore, anchor="w",
                              justify="left")
        self.guida.pack(fill="x")
        self.guida.bind("<Configure>", lambda e: e.widget.configure(wraplength=max(e.width - 8, 200)))

    def avvisa(self, testo):
        self.mostra_guida(f"{testo} {aiuto()}", "#7a4a0b")

    def documento_salvato(self):
        return self.app.stato == "finito"

    def mostra_salva(self):
        app = self.app
        app.stato = "pronto"
        app.nuova_zona()
        n = len(self.documento.fatte)
        if not n:
            testo = t("Nessuna correzione, per ora.", "No changes yet.")
        else:
            testo = t(f"{n} {'correzione' if n == 1 else 'correzioni'}", quante(n, "change"))
            testo += "" if self.da_salvare else t(" (già salvate)", " (already saved)")
        tk.Label(app.azioni, text=testo, font=(FONT, 10), bg=SFONDO, fg=GRIGIO).pack(side="left")
        if n:
            ttk.Button(app.azioni, text=t("Annulla l'ultima", "Undo last"), command=self.annulla).pack(
                side="left", padx=10)
        self.pulsante_salva = app.pulsante(app.azioni, t("Salva una copia", "Save a copy"), self.salva)
        self.pulsante_salva.pack(side="right")
        if not self.da_salvare:
            self.pulsante_salva.configure(state="disabled", bg=SPENTO, cursor="arrow")

    def salva(self):
        if self.scelta and self.campo.get().strip() != self.scelta.testo:
            self.applica()
            if self.scelta:
                return
        self.lascia_riga()
        self.root.configure(cursor="watch")
        self.pulsante_salva.configure(text=t("Salvo...", "Saving..."), state="disabled")
        self.root.update_idletasks()
        try:
            creato = self.documento.salva()
        except Exception as e:
            traceback.print_exc(file=sys.stderr)
            self.app.creati = []
            self.app.mostra_finito("errore", t("Copia non salvata", "Copy not saved"), self.app.spiega(e),
                                   altri=(t("Riprova", "Try again"), self.salva_di_nuovo))
            return
        finally:
            self.root.configure(cursor="")
        self.da_salvare = False
        self.app.creati = [Path(creato)]
        self.mostra_guida(t("Puoi continuare a correggere: clicca un'altra parola.",
                            "You can keep editing: click another word."))
        self.app.mostra_finito("ok", t("Fatto!", "Done!"), self.app.salvato(self.app.descrivi(self.app.creati)),
                               altri=(t("Correggi un altro PDF", "Edit another PDF"), self.scegli))

    def salva_di_nuovo(self):
        self.mostra_salva()
        self.salva()
