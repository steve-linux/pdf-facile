"""La schermata di "Dividi / estrai pagine": si cliccano le pagine da tenere, o quelle da cui comincia un altro PDF,
oppure si dice quanto può pesare ogni PDF."""
import tkinter as tk
from tkinter import ttk

from comune import dimensione_leggibile, leggi_pagine, scrivi_pagine
from lingua import Doppia, mostra, quante, t
from schermata_pagine import SCRITTA, SPAZIO, SchermataPagine
from stile import BLU, BLU_SCURO, FONT, GRIGIO, RIQUADRO_SOPRA, SFONDO
from strumenti.dividi import esegui, leggi_peso

ESTRAI = Doppia("Estrai pagine", "Extract pages")
DIVIDI = Doppia("Dividi in più PDF", "Split the PDF")
PESO = Doppia("Per peso", "By size")
FASCE = ["#c3d9f3", "#f5dcbc"]  # lo sfondo dice quali pagine finiscono nello stesso PDF
TAGLIO = "#c05621"


class SchermataDividi(SchermataPagine):
    NOTA = Doppia("Vedrai tutte le pagine: cliccherai quelle da tenere, o quelle da cui deve cominciare un altro PDF. "
                  "L'originale non viene mai modificato.",
                  "You'll see every page and click the ones to keep, or the ones where another PDF should start. "
                  "The original is never changed.")
    ALTRI = Doppia("Lavora su altri PDF", "Work on other PDFs")
    CONTINUA = Doppia("Puoi continuare con lo stesso PDF: clicca un'altra pagina.",
                      "You can keep going with the same PDF: click another page.")
    CONTINUA_PESO = Doppia("Puoi dividere di nuovo lo stesso PDF: scrivi un altro peso.",
                           "You can split the same PDF again: enter a different size.")

    # ------------------------------------------------------------ comandi
    def comandi(self, barra):
        self.modo = ESTRAI
        self.ultima = None      # l'ultima pagina cliccata, per Maiusc + clic
        self.errore = self.errore_peso = ""
        self.scrivo = False     # il campo lo sta cambiando il programma, non l'utente
        self.pulsanti_modo = {}
        self.peso = tk.StringVar(master=self.root, value="10")
        self.peso.trace_add("write", lambda *_: self.mostra_salva())
        for modo in (ESTRAI, DIVIDI, PESO):
            b = tk.Button(barra, text=mostra(modo), font=(FONT, 10, "bold"), relief="flat", borderwidth=0, padx=10, pady=5,
                          highlightthickness=1, cursor="hand2", command=lambda m=modo: self.cambia_modo(m))
            b.pack(side="left")
            self.pulsanti_modo[modo] = b
        self.zona = tk.Frame(barra, bg=SFONDO)
        self.zona.pack(side="left", padx=(16, 0))
        self.quali = tk.StringVar(master=self.root)
        self.quali.trace_add("write", lambda *_: self.pagine_scritte())
        self.mostra_comandi()

    def mostra_comandi(self):
        self.CONTINUA = self.CONTINUA_PESO if self.modo == PESO else SchermataDividi.CONTINUA
        for modo, b in self.pulsanti_modo.items():
            acceso = modo == self.modo
            b.configure(bg=BLU if acceso else "#ffffff", fg="#ffffff" if acceso else BLU_SCURO,
                        activebackground=BLU_SCURO if acceso else RIQUADRO_SOPRA,
                        activeforeground="#ffffff" if acceso else BLU_SCURO,
                        highlightbackground=BLU)
        for w in self.zona.winfo_children():
            w.destroy()
        if self.modo == ESTRAI:
            tk.Label(self.zona, text=t("Pagine:", "Pages:"), font=(FONT, 9), bg=SFONDO, fg=GRIGIO).pack(side="left")
            self.campo = ttk.Entry(self.zona, textvariable=self.quali, width=14)
            self.campo.pack(side="left", padx=(6, 8))
            voci = [(t("Tutte", "All"), self.tutte), (t("Nessuna", "None"), self.nessuna)]
        elif self.modo == PESO:
            tk.Label(self.zona, text=t("Al massimo", "At most"), font=(FONT, 9), bg=SFONDO, fg=GRIGIO).pack(side="left")
            self.campo = ttk.Entry(self.zona, textvariable=self.peso, width=6, justify="right")
            self.campo.pack(side="left", padx=6)
            tk.Label(self.zona, text=t("MB per ogni PDF", "MB for each PDF"), font=(FONT, 9), bg=SFONDO, fg=GRIGIO).pack(side="left")
            voci = []
        else:
            voci = [(t("Un PDF per pagina", "One PDF per page"), self.taglia_tutto),
                    (t("Togli i tagli", "Remove the cuts"), self.togli_tagli)]
        for testo, comando in voci:
            ttk.Button(self.zona, text=testo, command=comando, width=len(testo) + 1).pack(side="left", padx=(0, 4))

    def cambia_modo(self, modo):
        if modo != self.modo and not self.app.occupato():
            self.modo = modo
            self.mostra_comandi()
            self.cambiato()

    def aperti(self, documenti):
        for d in documenti:
            d.scelte = []      # le pagine da tenere, nell'ordine in cui andranno nel nuovo PDF
            d.tagli = set()    # le pagine da cui comincia un altro PDF
        self.scrivi_campo()

    def cambiato(self):
        self.ridisegna()
        self.mostra_salva()

    # ------------------------------------------------------------ estrarre
    def pagine_scritte(self):
        """Il campo Pagine è stato cambiato a mano: vale per tutti i PDF aperti."""
        if self.scrivo:
            return
        self.errore, trovate = "", False
        for d in self.documenti:
            d.scelte = []
            if self.quali.get().strip():
                try:
                    d.scelte = leggi_pagine(self.quali.get(), len(d.misure))
                    trovate = True
                except ValueError as e:  # con più file, le pagine possono esserci solo in alcuni
                    self.errore = str(e)[0].upper() + str(e)[1:] + "."
        if trovate:
            self.errore = ""
        self.cambiato()

    def scrivi_campo(self):
        """Nel campo si vedono le pagine cliccate. Con più PDF, solo se sono le stesse in tutti."""
        testi = {scrivi_pagine(d.scelte) for d in self.documenti}
        self.errore = ""
        self.scrivo = True
        self.quali.set(testi.pop() if len(testi) == 1 else "")
        self.scrivo = False

    def scegli_pagine(self, d, pagine, tieni):
        in_ordine = d.scelte == sorted(d.scelte)
        if tieni:
            d.scelte += [n for n in pagine if n not in d.scelte]
            if in_ordine:  # altrimenti l'ordine l'ha scritto l'utente, e le nuove vanno in fondo
                d.scelte.sort()
        else:
            d.scelte = [n for n in d.scelte if n not in pagine]

    def tutte(self):
        for d in self.documenti:
            d.scelte = list(range(len(d.misure)))
        self.scrivi_campo()
        self.cambiato()

    def nessuna(self):
        for d in self.documenti:
            d.scelte = []
        self.scrivi_campo()
        self.cambiato()

    # ------------------------------------------------------------ dividere
    def taglia_tutto(self):
        for d in self.documenti:
            d.tagli = set(range(1, len(d.misure)))
        self.cambiato()

    def togli_tagli(self):
        for d in self.documenti:
            d.tagli = set()
        self.cambiato()

    def premi(self, r, evento):
        d = r.documento
        if self.modo == PESO:  # dove tagliare lo decide il peso
            return
        if self.modo == DIVIDI:
            if r.n:  # la prima comincia sempre un PDF
                d.tagli ^= {r.n}
        else:
            da = self.ultima.n if evento.state & 0x1 and self.ultima and self.ultima.documento is d else r.n
            self.scegli_pagine(d, range(min(da, r.n), max(da, r.n) + 1), da != r.n or r.n not in d.scelte)
            self.ultima = r
            self.scrivi_campo()
        self.cambiato()

    # ------------------------------------------------------------ quello che si vede e si salva
    def parte(self, r):
        """A quale dei nuovi PDF va la pagina, da 0."""
        return sum(1 for n in r.documento.tagli if n <= r.n)

    def scritta(self, r):
        if self.modo == ESTRAI:
            scelta = r.n in r.documento.scelte
            return str(r.n + 1), scelta, scelta
        if self.modo == PESO:
            return str(r.n + 1), False, False
        if r.documento.tagli and (r.n == 0 or r.n in r.documento.tagli):
            return f"PDF {self.parte(r) + 1}  ·  {r.n + 1}", True, False
        return str(r.n + 1), False, False

    def decora(self, r, nome, area):
        tela, lato = self.tela, self.lato
        if self.modo == ESTRAI:
            if r.n in r.documento.scelte:  # un segno di spunta nell'angolo
                g = max(lato // 14, 9)
                x, y = area[2] - g // 2, area[1] + g // 2
                tela.create_oval(x - g, y - g, x + g, y + g, fill=BLU, outline="#ffffff", width=2, tags=nome)
                tela.create_line(x - g * .45, y, x - g * .1, y + g * .4, x + g * .5, y - g * .4, fill="#ffffff",
                                 width=max(g // 4, 2), tags=nome)
            return
        if self.modo == PESO:
            return
        su, giu, meta = r.y - SPAZIO // 2 + 2, r.y + lato + SCRITTA, SPAZIO / 2
        if r.documento.tagli:
            fascia = tela.create_rectangle(r.x - meta, su, r.x + lato + meta, giu, width=0, tags=nome,
                                           fill=FASCE[self.parte(r) % 2])
            tela.tag_lower(fascia)
        if r.n in r.documento.tagli or (r is self.sopra and r.n):
            taglio = r.n in r.documento.tagli
            tela.create_line(r.x - meta, su, r.x - meta, giu, fill=TAGLIO, width=3 if taglio else 2,
                             dash=(6, 4), tags=(nome, "taglio"))
        tela.tag_raise("taglio")

    def stato(self):
        totale = len(self.riquadri)
        if self.modo == DIVIDI:
            pdf = sum(len(d.tagli) + 1 for d in self.documenti if d.tagli)
            return (t("Clicca la pagina da cui deve cominciare un altro PDF. Cliccala di nuovo per togliere il taglio.",
                      "Click the page where another PDF should start. Click it again to remove the cut."),
                    t(f"Otterrai {pdf} PDF", f"You'll get {pdf} PDFs") if pdf
                    else t(f"{totale} {'pagina' if totale == 1 else 'pagine'}, nessun taglio",
                           f"{quante(totale, 'page')}, no cuts"),
                    t(f"Crea {pdf} PDF", f"Create {pdf} PDFs") if pdf else t("Dividi", "Split"), bool(pdf))
        if self.modo == PESO:
            pesi = [d.file.stat().st_size for d in self.documenti if d.file.exists()]
            riassunto = t(f"{totale} {'pagina' if totale == 1 else 'pagine'}, {dimensione_leggibile(sum(pesi))}",
                          f"{quante(totale, 'page')}, {dimensione_leggibile(sum(pesi))}")
            try:
                massimo = leggi_peso(self.peso.get())
            except ValueError as e:
                self.errore_peso = str(e)[0].upper() + str(e)[1:] + "."
                return self.errore_peso, riassunto, t("Dividi", "Split"), False
            self.errore_peso = ""
            serve = any(p > massimo for p in pesi)
            guida = t("Ogni nuovo PDF avrà più pagine possibile senza superare il peso scelto: comodo per gli allegati delle email.",
                      "Each new PDF will have as many pages as possible without going over the size: handy for email attachments.") if serve \
                else t("Pesa già meno del limite: non serve dividerlo." if len(pesi) == 1 else "Pesano già meno del limite: non serve dividerli.",
                       "It's already under the limit: no need to split it." if len(pesi) == 1 else "They're already under the limit: no need to split them.")
            return guida, riassunto, t("Dividi", "Split"), serve
        scelte = sum(len(d.scelte) for d in self.documenti)
        nuovi = sum(1 for d in self.documenti if d.scelte)
        return (t("Clicca le pagine da tenere. Per toglierne solo qualcuna, premi Tutte e clicca quelle che non vuoi.",
                  "Click the pages to keep. To remove just a few, press All and click the ones you don't want."),
                t(f"{scelte} {'pagina scelta' if scelte == 1 else 'pagine scelte'} su {totale}",
                  f"{scelte} of {quante(totale, 'page')} chosen"),
                t(f"Crea {nuovi} PDF", f"Create {nuovi} PDFs") if nuovi > 1 else t("Crea il PDF", "Create the PDF"),
                bool(scelte))

    def mostra_salva(self):
        super().mostra_salva()
        if self.modo == ESTRAI and self.errore and not self.app.occupato():
            self.mostra_guida(self.errore, "#9b2c2c")
        elif self.modo == PESO and self.errore_peso and not self.app.occupato():
            self.mostra_guida(self.errore_peso, "#9b2c2c")

    def da_fare(self, d):
        if self.modo == PESO:
            return d.file.stat().st_size > leggi_peso(self.peso.get())
        return bool(d.tagli if self.modo == DIVIDI else d.scelte)

    def esegui(self, d, ctx):
        if self.modo == PESO:
            return esegui([d.file], {"peso": self.peso.get()}, ctx)
        return esegui([d.file], {"tagli": sorted(d.tagli)} if self.modo == DIVIDI else {"pagine": list(d.scelte)}, ctx)
