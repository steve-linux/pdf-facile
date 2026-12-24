"""Base delle schermate che mostrano una pagina per volta: Filigrana, Ritaglia PDF, Compila moduli e quelle di
schermata_oggetti.py.

Aprire, salvare e il fondo della finestra sono quelli di schermata_pagine.py; cambia la parte in mezzo.
"""
import tkinter as tk
from tkinter import ttk

import pymupdf

from lingua import t
from schermata_pagine import SchermataPagine
from stile import FONT, GRIGIO, SFONDO

BORDO = 12
MASSIMO = 5000  # punti: le pagine molto ingrandite non devono riempire la memoria


class SchermataFoglio(SchermataPagine):
    """Chi la usa aggiunge: comandi(barra), fianco(padre), sopra_pagina() e cosa fa il mouse."""

    LARGA = False  # True: all'inizio la pagina è larga quanto la finestra, per leggerla e scriverci

    def fianco(self, padre):
        """Un eventuale pannello a destra della pagina."""

    def sopra_pagina(self):
        """Disegna i segni sopra la pagina, con tags="segni"."""

    def premuto(self, x, y):
        """Il mouse è stato premuto nel punto x, y: parti della pagina, da 0 a 1 (anche fuori, se sta fuori)."""

    def trascinato(self, x, y):
        pass

    def lasciato(self, x, y):
        pass

    def freccia(self, x, y):
        """La forma del puntatore in quel punto."""
        return ""

    def disegno(self, r, lato):
        return r.documento.miniatura(r.n, lato)

    # ------------------------------------------------------------ costruzione
    def costruisci(self):
        self.pulisci()
        self.qui = 0          # quale dei riquadri si vede
        self.ingrandita = None if self.LARGA else 1   # 1 = la pagina intera sta nella finestra
        self.area = None      # dove sta la pagina sulla tela: x, y, larga, alta
        a_lato = tk.Frame(self.corpo, bg=SFONDO)
        if self.fianco(a_lato):
            a_lato.pack(side="right", fill="y", padx=(16, 0))
        barra = tk.Frame(self.corpo, bg=SFONDO)
        barra.pack(fill="x", pady=(0, 6))
        self.indietro = ttk.Button(barra, text="◀", width=3, command=lambda: self.vai(self.qui - 1))
        self.quale = tk.Label(barra, font=(FONT, 9), bg=SFONDO, fg=GRIGIO)
        self.avanti = ttk.Button(barra, text="▶", width=3, command=lambda: self.vai(self.qui + 1))
        self.giro_pagine = (self.indietro, self.quale, self.avanti)
        self.zoom = tk.Frame(barra, bg=SFONDO)
        self.zoom.pack(side="right")
        ttk.Button(self.zoom, text="−", width=3, command=lambda: self.ingrandisci(-1)).pack(side="left", padx=4)
        ttk.Button(self.zoom, text="+", width=3, command=lambda: self.ingrandisci(1)).pack(side="left")
        self.zona = tk.Frame(barra, bg=SFONDO)
        self.zona.pack(side="left")
        self.comandi(self.zona)

        cornice = tk.Frame(self.corpo, bg=SFONDO)
        cornice.pack(fill="both", expand=True)
        cornice.rowconfigure(0, weight=1)
        cornice.columnconfigure(0, weight=1)
        self.tela = tk.Canvas(cornice, bg="#aab4c0", highlightthickness=0, width=200, height=120)
        self.su_giu = ttk.Scrollbar(cornice, orient="vertical", command=self.tela.yview)
        self.lati = ttk.Scrollbar(cornice, orient="horizontal", command=self.tela.xview)
        self.tela.configure(yscrollcommand=self.su_giu.set, xscrollcommand=self.lati.set)
        self.tela.grid(row=0, column=0, sticky="nsew")
        self.tela.bind("<Configure>", lambda e: self.disegna_presto(100))
        self.tela.bind("<Button-1>", self.clic)
        self.tela.bind("<B1-Motion>", lambda e: self.tieni_premuto(e, self.trascinato))
        self.tela.bind("<ButtonRelease-1>", lambda e: self.tieni_premuto(e, self.lasciato, fine=True))
        self.tela.bind("<Motion>", self.passa_sopra)
        self.tela.bind("<MouseWheel>", lambda e: self.rotella(e, -1 if e.delta > 0 else 1))
        self.tela.bind("<Button-4>", lambda e: self.rotella(e, -1))  # Linux
        self.tela.bind("<Button-5>", lambda e: self.rotella(e, 1))
        self.tela.bind("<Prior>", lambda e: self.vai(self.qui - 1))
        self.tela.bind("<Next>", lambda e: self.vai(self.qui + 1))
        self.giu = False
        self.costruisci_fondo()

    def avvisa(self, testo):
        """Qualcosa da sapere appena aperto il PDF, al posto della guida."""
        # after e non after_idle: disponi() lo eseguirebbe prima di mostra_salva(), che riscrive la guida
        self.root.after(1, lambda: self.documenti and self.mostra_guida(testo, "#7a4a0b"))

    def avvisa_se_firmato(self, documenti):
        if any(d.doc.get_sigflags() == 3 for d in documenti):
            self.avvisa(t("Questo PDF ha già una firma digitale: nella copia non sarà più valida.",
                          "This PDF already has a digital signature: it won't be valid in the copy."))

    # ------------------------------------------------------------ pagina
    @property
    def riquadro(self):
        return self.riquadri[self.qui]

    def vai(self, n):
        if 0 <= n < len(self.riquadri) and n != self.qui and not self.app.occupato():
            self.qui = n
            self.disponi()
            self.tela.yview_moveto(0)
            self.mostra_salva()

    def mostra_riquadro(self, r):
        self.vai(self.riquadri.index(r))

    def disegna_presto(self, attesa=1):
        if self.attesa:
            self.root.after_cancel(self.attesa)
        self.attesa = self.root.after(attesa, self.disponi)

    def disponi(self):
        """Disegna la pagina scelta e quello che ci sta sopra."""
        if self.attesa:
            self.root.after_cancel(self.attesa)
            self.attesa = None
        if not self.riquadri:
            return
        self.root.update_idletasks()
        r = self.riquadro
        larga, alta = r.documento.misure[r.n]
        spazio = max(self.tela.winfo_width() - 2 * BORDO, 60), max(self.tela.winfo_height() - 2 * BORDO, 60)
        intera = min(spazio[0] / larga, spazio[1] / alta)
        if self.ingrandita is None:
            self.ingrandita = min(max((spazio[0] - 16) / larga / intera, 1), 2.6)
        scala = intera * self.ingrandita
        lato = min(max(larga, alta) * scala, MASSIMO)
        pix = self.disegno(r, lato)
        if pix.n != 3:
            pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
        self.immagine = tk.PhotoImage(master=self.root, data=pix.tobytes("ppm"))  # va tenuta viva
        x = max((self.tela.winfo_width() - pix.width) // 2, BORDO)
        y = max((self.tela.winfo_height() - pix.height) // 2, BORDO)
        self.area = x, y, pix.width, pix.height
        self.tela.delete("all")
        self.tela.create_image(x, y, image=self.immagine, anchor="nw")
        self.tela.configure(scrollregion=(0, 0, max(self.tela.winfo_width(), pix.width + 2 * BORDO),
                                          max(self.tela.winfo_height(), pix.height + 2 * BORDO)))
        for barra, serve, posto in ((self.lati, pix.width > spazio[0] + 1, {"row": 1, "column": 0, "sticky": "ew"}),
                                    (self.su_giu, pix.height > spazio[1] + 1, {"row": 0, "column": 1, "sticky": "ns"})):
            if serve and self.ingrandita > 1:
                barra.grid(**posto)
            else:
                barra.grid_remove()
        self.scrivi_quale()
        self.sopra_pagina()

    def scrivi_quale(self):
        totale = len(self.riquadri)
        if totale > 1 and not self.quale.winfo_manager():
            for w in self.giro_pagine:
                w.pack(side="left", before=self.zona, padx=(0, 6))
        self.quale.configure(text=t(f"Pagina {self.qui + 1} di {totale}", f"Page {self.qui + 1} of {totale}"))
        self.indietro.configure(state="normal" if self.qui else "disabled")
        self.avanti.configure(state="normal" if self.qui < totale - 1 else "disabled")

    def porta_in_vista(self, area):
        """Scorre la pagina finché l'area si vede."""
        x0, y0, x1, y1 = self.sulla_tela(area)
        _, _, larga, alta = (float(v) for v in self.tela.cget("scrollregion").split())
        for a, b, tutta, vista, sposta, ora in (
                (x0, x1, larga, self.tela.winfo_width(), self.tela.xview_moveto, self.tela.canvasx(0)),
                (y0, y1, alta, self.tela.winfo_height(), self.tela.yview_moveto, self.tela.canvasy(0))):
            if a < ora + 10 or b > ora + vista - 10:
                sposta(max((a + b) / 2 - vista / 2, 0) / tutta)

    def ridisegna(self):
        self.tela.delete("segni")
        self.sopra_pagina()

    def ingrandisci(self, verso):
        nuova = min(max(self.ingrandita * (1.35 if verso > 0 else 1 / 1.35), 1), 6)
        if abs(nuova - self.ingrandita) > .01:
            self.ingrandita = nuova
            self.disponi()

    def rotella(self, evento, verso):
        if evento.state & 0x4:  # Ctrl
            self.ingrandisci(-verso)
        elif self.tela.yview() != (0.0, 1.0):
            self.tela.yview_scroll(verso * 2, "units")
        else:
            self.vai(self.qui + verso)

    # ------------------------------------------------------------ mouse
    def punto(self, evento):
        x, y, larga, alta = self.area
        return (self.tela.canvasx(evento.x) - x) / larga, (self.tela.canvasy(evento.y) - y) / alta

    def sulla_tela(self, area):
        x, y, larga, alta = self.area
        return x + area[0] * larga, y + area[1] * alta, x + area[2] * larga, y + area[3] * alta

    def clic(self, evento):
        self.tela.focus_set()
        if self.area and not self.app.occupato():
            self.giu = True
            self.premuto(*self.punto(evento))

    def tieni_premuto(self, evento, cosa, fine=False):
        if self.giu and self.area and not self.app.occupato():
            cosa(*self.punto(evento))
        if fine:
            self.giu = False

    def passa_sopra(self, evento):
        if self.area:
            self.tela.configure(cursor=self.freccia(*self.punto(evento)))
