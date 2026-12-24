"""La schermata di "Organizza pagine": si trascinano le pagine dove si vuole e si eliminano quelle che non servono."""
from tkinter import ttk

from comune import Annullato, scrivi_pagine
from lingua import Doppia, quante, t
from schermata_pagine import SCRITTA, SPAZIO, CtxSchermata, SchermataPagine
from stile import BLU
from strumenti.organizza import bianca, esegui

POSTO = "#c05621"


class SchermataOrganizza(SchermataPagine):
    NOTA = Doppia("Vedrai tutte le pagine: potrai trascinarle in un altro ordine ed eliminare quelle che non servono. "
                  "L'originale non viene mai modificato.",
                  "You'll see every page: you can drag them into another order and delete the ones you don't need. "
                  "The original is never changed.")
    ALTRI = Doppia("Organizza altri PDF", "Organize other PDFs")
    CONTINUA = Doppia("Puoi continuare a spostare ed eliminare pagine.", "You can keep moving and deleting pages.")
    ABBANDONA = Doppia("Le modifiche alle pagine non sono ancora salvate. Vuoi abbandonarle?",
                       "The changes to the pages aren't saved yet. Discard them?")

    # ------------------------------------------------------------ comandi
    def comandi(self, barra):
        self.scelti = []        # riquadri selezionati
        self.ultimo = None      # per Maiusc + clic
        self.passi = []         # gli ordini di prima, per Annulla
        self.premuto = None     # (riquadro, x, y) mentre il tasto del mouse è giù
        self.trascina = False
        self.trascinata = None  # la pagina trascinata, se non era tra quelle scelte
        self.sposta = False     # premuto Sposta: il prossimo clic dice dove
        self.dove = None        # (documento, posto) indicato dal mouse
        self.scorre = None
        self.pulsanti = [
            ttk.Button(barra, text="◀", width=3, command=lambda: self.passo(-1)),
            ttk.Button(barra, text="▶", width=3, command=lambda: self.passo(1)),
            ttk.Button(barra, text=t("Sposta...", "Move..."), command=self.scegli_posto),
            ttk.Button(barra, text=t("Elimina", "Delete"), command=self.elimina),
            ttk.Button(barra, text=t("Deseleziona", "Deselect"), command=self.deseleziona)]
        for b in self.pulsanti:
            b.pack(side="left", padx=(0, 4))
        # sempre acceso: non serve scegliere le pagine
        ttk.Button(barra, text=t("Togli le bianche", "Remove blank pages"), command=self.togli_bianche).pack(side="left", padx=(12, 0))

    def costruisci(self):
        super().costruisci()
        self.tela.bind("<B1-Motion>", self.trascinato)
        self.tela.bind("<ButtonRelease-1>", self.lasciato)
        self.tela.bind("<Delete>", lambda e: self.elimina())
        self.tela.bind("<Escape>", lambda e: self.deseleziona())

    def ordine(self, d):
        return [r for r in self.riquadri if r.documento is d]

    def metti_ordine(self, d, ordine):
        """Le pagine di d diventano queste; quelle degli altri file restano dove sono."""
        self.riquadri = [r for altro in self.documenti for r in (ordine if altro is d else self.ordine(altro))]

    # ------------------------------------------------------------ scegliere
    def clic(self, evento):
        self.tela.focus_set()
        if self.app.occupato():
            return
        if self.sposta:
            self.indica(evento)
            self.posa()
            return
        r = self.trova(evento)
        self.premuto = (r, evento.x, evento.y, bool(evento.state & 0x1)) if r else None

    def lasciato(self, evento):
        premuto, self.premuto = self.premuto, None
        if self.trascina:
            self.trascina = False
            self.posa()
        elif premuto:
            self.scegli_riquadro(premuto[0], premuto[3])

    def scegli_riquadro(self, r, maiusc=False):
        ordine = self.ordine(r.documento)
        if maiusc and self.ultimo in ordine:
            a, b = sorted((ordine.index(self.ultimo), ordine.index(r)))
            self.scelti += [q for q in ordine[a:b + 1] if q not in self.scelti]
        elif r in self.scelti:
            self.scelti.remove(r)
        else:
            self.scelti.append(r)
        self.ultimo = r
        self.cambiato()

    def deseleziona(self):
        self.scelti, self.sposta = [], False
        self.indicato(None)
        self.cambiato()

    def cambiato(self):
        self.ridisegna()
        self.mostra_salva()

    # ------------------------------------------------------------ spostare ed eliminare
    def fatto(self, d, ordine):
        if ordine == self.ordine(d):
            return
        self.passi.append(list(self.riquadri))
        self.metti_ordine(d, ordine)
        self.segna_modifiche()
        self.disponi()

    def segna_modifiche(self):
        self.da_salvare = any(self.da_fare(d) for d in self.documenti)
        self.mostra_salva()

    def annulla(self):
        if self.passi and not self.app.occupato():
            prima = self.passi.pop()
            # i file aperti dopo quel passo restano
            presenti = {r.documento for r in prima}
            self.riquadri = [r for d in self.documenti
                             for r in ([p for p in prima if p.documento is d] if d in presenti else self.ordine(d))]
            self.scelti = [r for r in self.scelti if r in self.riquadri]
            self.segna_modifiche()
            self.disponi()

    def passo(self, verso):
        """Le pagine scelte vanno indietro o avanti di un posto."""
        if self.app.occupato():
            return
        for d in {r.documento for r in self.scelti}:
            ordine = self.ordine(d)
            posti = range(len(ordine)) if verso < 0 else range(len(ordine) - 1, -1, -1)
            for i in posti:
                j = i + verso
                if ordine[i] in self.scelti and 0 <= j < len(ordine) and ordine[j] not in self.scelti:
                    ordine[i], ordine[j] = ordine[j], ordine[i]
            self.fatto(d, ordine)

    def elimina(self):
        if self.app.occupato() or not self.scelti:
            return
        for d in list(dict.fromkeys(r.documento for r in self.scelti)):
            resta = [r for r in self.ordine(d) if r not in self.scelti]
            if not resta:
                self.mostra_guida(t("In ogni PDF deve restare almeno una pagina.",
                                    "At least one page must stay in each PDF."), "#9b2c2c")
                return
        for d in list(dict.fromkeys(r.documento for r in self.scelti)):
            self.fatto(d, [r for r in self.ordine(d) if r not in self.scelti])
        self.scelti, self.sposta = [], False
        self.cambiato()

    def togli_bianche(self):
        """Cerca le pagine bianche e le toglie. Con Annulla tornano."""
        app = self.app
        if app.occupato():
            return
        app.stop.clear()
        app.mostra_lavoro()
        ctx = CtxSchermata(app, 0, 1)
        trovate = {}
        try:
            for i, r in enumerate(self.riquadri):
                ctx.controlla()
                if bianca(r.documento.doc[r.n]):
                    trovate.setdefault(r.documento, []).append(r)
                ctx.avanzamento(i + 1, len(self.riquadri))
        except Annullato:
            if app.schermata is None:  # intanto la finestra è stata chiusa
                return
            trovate = None
        app.stato = "pronto"
        if not trovate:
            self.mostra_salva()
            if trovate is not None:
                self.mostra_guida(t("Non ho trovato pagine bianche.", "I found no blank pages."))
            return
        tutte = [d for d, sue in trovate.items() if len(sue) == len(self.ordine(d))]
        dette, tolte = [], 0
        for d, sue in trovate.items():
            if d not in tutte:
                quali = scrivi_pagine(sorted(self.posto(r) for r in sue))
                dette.append(quali if len(self.documenti) == 1 else f"{d.file.name}: {quali}")
                tolte += len(sue)
        for d, sue in trovate.items():
            if d not in tutte:
                self.fatto(d, [r for r in self.ordine(d) if r not in sue])
        self.scelti = [r for r in self.scelti if r in self.riquadri]
        self.sposta = False
        self.cambiato()
        if tolte:
            self.mostra_guida(t(f"{'Tolta 1 pagina bianca' if tolte == 1 else f'Tolte {tolte} pagine bianche'} ({'; '.join(dette)}). "
                                "Se ne serve qualcuna, premi Annulla.",
                                f"Removed {quante(tolte, 'blank page')} ({'; '.join(dette)}). If you need any of them, press Undo."))
        else:
            self.mostra_guida(t("Le pagine sono tutte bianche: non ne ho tolta nessuna.", "Every page is blank: I didn't remove any."))

    def scegli_posto(self):
        if self.scelti and not self.app.occupato():
            self.sposta = not self.sposta
            self.indicato(None)
            self.mostra_salva()

    def indica(self, evento):
        """Segna il posto sotto il mouse: prima o dopo la pagina più vicina."""
        x, y = self.tela.canvasx(evento.x), self.tela.canvasy(evento.y)
        solo = self.premuto[0].documento if self.trascina else None
        vicini = [r for r in self.visibili if solo in (None, r.documento)]
        if not vicini:
            return self.indicato(None)

        def lontano(r):
            fuori = max(r.y - y, y - r.y - self.lato - SCRITTA, 0)
            return fuori, abs(x - r.x - self.lato / 2)

        r = min(vicini, key=lontano)
        ordine = self.ordine(r.documento)
        dopo = x > r.x + self.lato / 2
        self.indicato((r.documento, ordine.index(r) + dopo), r, dopo)

    def indicato(self, dove, r=None, dopo=False):
        self.dove = dove
        self.tela.delete("posto")
        if dove:
            x = r.x + (self.lato + SPAZIO / 2 if dopo else -SPAZIO / 2)
            self.tela.create_line(x, r.y - 2, x, r.y + self.lato + SCRITTA, fill=POSTO, width=4, tags="posto")

    def posa(self):
        if self.dove:
            d, posto = self.dove
            vanno = [r for r in ([self.trascinata] if self.trascinata else self.scelti) if r.documento is d]
            ordine = self.ordine(d)
            vanno = [r for r in ordine if r in vanno]
            prima = [r for r in ordine[:posto] if r not in vanno]
            dopo = [r for r in ordine[posto:] if r not in vanno]
            if vanno:
                self.fatto(d, prima + vanno + dopo)
        self.trascinata = None
        self.sposta = False
        self.indicato(None)
        self.tela.configure(cursor="")
        self.mostra_salva()

    def trascinato(self, evento):
        if not self.premuto or self.app.occupato():
            return
        r, x, y, _ = self.premuto
        if not self.trascina:
            if abs(evento.x - x) + abs(evento.y - y) < 8:
                return
            self.trascina = True
            self.trascinata = None if r in self.scelti else r
            self.tela.configure(cursor="fleur")
        self.mouse = evento
        self.indica(evento)
        if not self.scorre:
            self.scorri()

    def scorri(self):
        """Vicino ai bordi la griglia scorre da sola mentre si trascina."""
        self.scorre = None
        if not self.trascina or not self.documenti:
            return
        alta = self.tela.winfo_height()
        verso = -1 if self.mouse.y < 40 else 1 if self.mouse.y > alta - 40 else 0
        if verso and self.tela.yview() != (0.0, 1.0):
            self.tela.yview_scroll(verso * 18, "units")
            self.aggiorna()
            self.indica(self.mouse)
        self.scorre = self.root.after(30, self.scorri)

    def passa_sopra(self, evento):
        super().passa_sopra(evento)
        if self.sposta:
            self.indica(evento)

    def libera(self):
        if getattr(self, "scorre", None):
            self.root.after_cancel(self.scorre)
            self.scorre = None
        super().libera()

    # ------------------------------------------------------------ quello che si vede e si salva
    def posto(self, r):
        return self.posti.get(r, 0)

    def disponi(self):
        self.posti = {}
        for d in self.documenti:
            self.posti.update({r: i for i, r in enumerate(self.ordine(d))})
        super().disponi()

    def scritta(self, r):
        posto = self.posto(r)
        scelto = r in self.scelti
        era = t(f"  (era {r.n + 1})", f"  (was {r.n + 1})") if r.n != posto else ""
        return f"{posto + 1}{era}", scelto, scelto

    def decora(self, r, nome, area):
        if r in self.scelti:
            g = max(self.lato // 14, 9)
            x, y = area[2] - g // 2, area[1] + g // 2
            self.tela.create_oval(x - g, y - g, x + g, y + g, fill=BLU, outline="#ffffff", width=2, tags=nome)
            self.tela.create_line(x - g * .45, y, x - g * .1, y + g * .4, x + g * .5, y - g * .4, fill="#ffffff",
                                  width=max(g // 4, 2), tags=nome)
        self.tela.tag_raise("posto")

    def tolte(self):
        return sum(len(d.misure) for d in self.documenti) - len(self.riquadri)

    def stato(self):
        n = len(self.scelti)
        for b in self.pulsanti:
            b.configure(state="normal" if n else "disabled")
        if self.sposta:
            guida = t("Clicca il punto dove mettere le pagine scelte: la riga arancione mostra dove andranno.",
                      "Click where the chosen pages should go: the orange line shows the spot.")
        elif n:
            guida = t("Trascina la pagina scelta, oppure usa i pulsanti in alto." if n == 1
                      else f"{n} pagine scelte: trascinale, oppure usa i pulsanti in alto.",
                      f"{quante(n, 'page')} chosen: drag {'it' if n == 1 else 'them'}, or use the buttons at the top.")
        else:
            guida = t("Trascina una pagina dove vuoi metterla. Per eliminarne qualcuna, cliccale e premi Elimina.",
                      "Drag a page to where you want it. To delete some, click them and press Delete.")
        tolte = self.tolte()
        testo = t(f"{len(self.riquadri)} {'pagina' if len(self.riquadri) == 1 else 'pagine'}",
                  quante(len(self.riquadri), "page"))
        if tolte:
            testo += t(f", {tolte} {'eliminata' if tolte == 1 else 'eliminate'}", f", {tolte} deleted")
        return guida, testo, t("Salva una copia", "Save a copy"), any(self.da_fare(d) for d in self.documenti)

    def azzera(self, padre):
        if self.passi:
            ttk.Button(padre, text=t("Annulla", "Undo"), command=self.annulla).pack(side="left", padx=10)

    def da_fare(self, d):
        return [r.n for r in self.ordine(d)] != list(range(len(d.misure)))

    def esegui(self, d, ctx):
        return esegui([d.file], {"pagine": [r.n for r in self.ordine(d)]}, ctx)
