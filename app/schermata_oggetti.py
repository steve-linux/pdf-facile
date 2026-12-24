"""Base delle schermate dove si mettono cose sulla pagina e si spostano col mouse: Firma, Aggiungi e Oscura."""
from tkinter import ttk

from lingua import t
from schermata_foglio import SchermataFoglio
from stile import BLU
from strumenti.oscura import parole


class Oggetto:
    """Una cosa messa su una pagina. area: x0, y0, x1, y1 in parti della pagina."""

    def __init__(self, riquadro, area):
        self.riquadro, self.area = riquadro, area
        self.disegno = None  # come si vede adesso, per non rifarlo ogni volta


class SchermataOggetti(SchermataFoglio):
    """Chi la usa aggiunge: disegna_oggetto(), e cosa succede premendo dove non c'è niente."""

    def disegna_oggetto(self, p, x0, y0, x1, y1):
        """Disegna p sulla tela nel rettangolo dato, con tags="segni"."""

    def libero(self, p):
        """True se si può allargare senza tenere le proporzioni."""
        return False

    def cresciuto(self, p, prima, quanto):
        """Tirando l'angolo, p è diventato 'quanto' volte più grande di com'era all'inizio."""

    def comandi(self, barra):
        self.posti = []
        self.scelto = None
        self.presa = None

    def pulsante_togli(self, barra):
        self.b_togli = ttk.Button(barra, text=t("Togli", "Remove"), command=self.togli)
        self.b_togli.pack(side="left", padx=(4, 0))

    def costruisci(self):
        super().costruisci()
        self.tela.bind("<Delete>", lambda e: self.togli())

    def aperti(self, documenti):
        self.avvisa_se_firmato(documenti)

    # ------------------------------------------------------------ cose sulla pagina
    def qui_sopra(self):
        return [p for p in self.posti if p.riquadro is self.riquadro]

    def metti(self, p):
        self.posti.append(p)
        self.scelto = p
        self.cambiato()

    def cambiato(self):
        self.da_salvare = bool(self.posti)
        self.ridisegna()
        self.mostra_salva()

    def scegli_oggetto(self, p):
        if p is not self.scelto:
            self.scelto = p
            self.ridisegna()
            self.mostra_salva()

    def togli(self):
        if self.scelto and not self.app.occupato():
            self.posti.remove(self.scelto)
            self.scelto = None
            self.cambiato()

    def vai(self, n):
        prima = self.qui
        super().vai(n)
        if self.qui != prima and self.scelto and self.scelto.riquadro is not self.riquadro:
            self.scegli_oggetto(self.dopo_vai())

    def dopo_vai(self):
        """Che cosa resta scelto passando a un'altra pagina."""

    def parola_in(self, x, y):
        """L'area della parola sotto il mouse, o None."""
        r = self.riquadro
        if not hasattr(r, "parole"):
            try:
                r.parole = parole(r.documento.doc[r.n])
            except Exception:  # pagina rovinata
                r.parole = []
        return next((list(a) for a in r.parole if a[0] <= x <= a[2] and a[1] <= y <= a[3]), None)

    # ------------------------------------------------------------ mouse
    def sotto(self, x, y):
        """(oggetto sotto il mouse, True se è sull'angolo che lo ingrandisce)"""
        vicino_x, vicino_y = 12 / self.area[2], 12 / self.area[3]
        qui = self.qui_sopra()
        if self.scelto in qui and abs(x - self.scelto.area[2]) < vicino_x and abs(y - self.scelto.area[3]) < vicino_y:
            return self.scelto, True
        for p in sorted(reversed(qui), key=lambda p: p is self.scelto, reverse=True):
            if p.area[0] <= x <= p.area[2] and p.area[1] <= y <= p.area[3]:
                return p, False
        return None, False

    def freccia(self, x, y):
        p, angolo = self.sotto(x, y)
        return "sizing" if angolo else "fleur" if p else ""

    def premuto(self, x, y):
        p, angolo = self.sotto(x, y)
        self.presa = (angolo, x, y, list(p.area)) if p else None
        self.scegli_oggetto(p)

    def trascinato(self, x, y):
        if not self.presa:
            return
        angolo, x0, y0, a = self.presa
        p = self.scelto
        if angolo and self.libero(p):
            p.area = [a[0], a[1], min(max(x, a[0] + .008), 1), min(max(y, a[1] + .005), 1)]
        elif angolo:
            cresce = max((x - a[0]) / (a[2] - a[0]), (y - a[1]) / (a[3] - a[1]))
            cresce = min(max(cresce, min(.03 / (a[2] - a[0]), 1)), (1 - a[0]) / (a[2] - a[0]), (1 - a[1]) / (a[3] - a[1]))
            p.area = [a[0], a[1], a[0] + (a[2] - a[0]) * cresce, a[1] + (a[3] - a[1]) * cresce]
            self.cresciuto(p, a, cresce)
        else:
            dx, dy = min(max(x - x0, -a[0]), 1 - a[2]), min(max(y - y0, -a[1]), 1 - a[3])
            p.area = [a[0] + dx, a[1] + dy, a[2] + dx, a[3] + dy]
        self.da_salvare = True
        self.ridisegna()

    def lasciato(self, x, y):
        if self.presa and self.scelto and self.presa[3] != self.scelto.area:
            self.mostra_salva()
        self.presa = None

    def sopra_pagina(self):
        for p in self.qui_sopra():
            x0, y0, x1, y1 = self.sulla_tela(p.area)
            self.disegna_oggetto(p, x0, y0, x1, y1)
            if p is self.scelto:
                self.tela.create_rectangle(x0 - 2, y0 - 2, x1 + 2, y1 + 2, outline=BLU, dash=(5, 3), tags="segni")
                self.tela.create_rectangle(x1 - 6, y1 - 6, x1 + 6, y1 + 6, fill=BLU, outline="#ffffff", width=2, tags="segni")

    # ------------------------------------------------------------ salvare
    def da_fare(self, d):
        return any(p.riquadro.documento is d for p in self.posti)

    def su_quante(self):
        """'su 2 pagine'"""
        n = len({p.riquadro for p in self.posti})
        return t(f"su {n} {'pagina' if n == 1 else 'pagine'}", f"on {n} page{'' if n == 1 else 's'}")
