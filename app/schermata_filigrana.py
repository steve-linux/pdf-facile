"""La schermata di "Filigrana": le scelte a destra, la pagina come verrà a sinistra."""
import sys
import tkinter as tk
import traceback
from pathlib import Path
from tkinter import ttk

from comune import IMMAGINI
from lingua import Doppia, mostra, t
from schermata_foglio import SchermataFoglio
from stile import FONT, GRIGIO, SFONDO
from strumenti.filigrana import anteprima, esegui

ACCANTO = {"misura", "forza"}  # stanno a destra della scelta precedente
CORTI = {"direzione", "colore"} | ACCANTO


class SchermataFiligrana(SchermataFoglio):
    NOTA = Doppia("Vedrai subito come viene. Si possono aprire più PDF insieme. L'originale non viene mai modificato.",
                  "You'll see the result right away. You can open several PDFs together. The original is never changed.")
    ALTRI = Doppia("Metti la filigrana ad altri PDF", "Watermark other PDFs")
    CONTINUA = Doppia("Puoi cambiare le scelte e salvare un'altra copia.", "You can change the choices and save another copy.")
    ABBANDONA = Doppia("La filigrana non è ancora salvata. Vuoi abbandonarla?", "The watermark isn't saved yet. Discard it?")

    def comandi(self, barra):
        """Le scelte stanno tutte a destra."""

    def fianco(self, padre):
        prima = {k: v.get() for k, v in getattr(self, "valori", {}).items()}  # restano anche con altri PDF
        self.valori, self.errore = {}, ""
        padre.columnconfigure((0, 1), weight=1, uniform="scelte")
        riga = 0
        for o in self.app.strumento.opzioni:
            colonna = int(o.chiave in ACCANTO)
            quante_colonne = 1 if o.chiave in CORTI else 2
            if not colonna:
                riga += 2
            dove = {"column": colonna, "columnspan": quante_colonne, "sticky": "ew", "padx": (6 if colonna else 0, 0)}
            tk.Label(padre, text=mostra(o.etichetta), font=(FONT, 9), bg=SFONDO, fg=GRIGIO, anchor="w").grid(
                row=riga, pady=(5, 0), **dove)
            valore = tk.StringVar(master=self.root, value=prima.get(o.chiave, mostra(o.predefinito)))
            self.valori[o.chiave] = valore
            if o.immagine:
                campo = tk.Frame(padre, bg=SFONDO)
                self.nome_logo = ttk.Button(campo, command=self.scegli_logo, width=22)
                self.nome_logo.pack(side="left", fill="x", expand=True)
                self.via_logo = ttk.Button(campo, text="✕", width=3, command=lambda: valore.set(""))
            elif o.scelte:
                campo = ttk.Combobox(padre, textvariable=valore, values=[mostra(s) for s in o.scelte], state="readonly",
                                     width=12)
            else:
                campo = ttk.Entry(padre, textvariable=valore, width=14)
            campo.grid(row=riga + 1, **dove)
            valore.trace_add("write", lambda *_: self.cambiato())
        self.mostra_logo()
        return True

    def scegli_logo(self):
        scelto = self.app.chiedi_file(t("Scegli l'immagine", "Choose the image"), [
            (t("Immagini", "Images"), " ".join(f"*{e}" for e in sorted(IMMAGINI))), (t("Tutti i file", "All files"), "*.*")])
        if scelto:
            self.valori["logo"].set(str(scelto[0]))

    def mostra_logo(self):
        logo = self.valori["logo"].get()
        nome = Path(logo).name
        self.nome_logo.configure(text=(nome if len(nome) < 26 else nome[:22] + "...") if logo
                                 else t("Scegli l'immagine...", "Choose the image..."))
        if logo:
            self.via_logo.pack(side="left", padx=(4, 0))
        else:
            self.via_logo.pack_forget()

    def cambiato(self):
        if self.app.occupato():
            return
        self.mostra_logo()
        self.da_salvare = True
        self.disegna_presto(200)

    def opzioni(self):
        return {o.chiave: o.valore(self.valori[o.chiave].get()) for o in self.app.strumento.opzioni}

    def disegno(self, r, lato):
        self.errore = ""
        try:
            return anteprima(r.documento.doc, r.n, lato, self.opzioni())
        except ValueError as e:
            self.errore = str(e)[0].upper() + str(e)[1:] + "."
        except Exception:
            traceback.print_exc(file=sys.stderr)
        return super().disegno(r, lato)

    def disponi(self):
        super().disponi()
        if self.riquadri and (self.app.stato != "finito" or self.da_salvare):
            self.mostra_salva()

    def stato(self):
        n = len(self.documenti)
        return (self.errore or t("Scegli a destra come deve essere: la pagina mostra il risultato.",
                                 "Choose how it should look on the right: the page shows the result."),
                f"{n} PDF" if n > 1 else self.documenti[0].file.name,
                t(f"Salva {n} copie", f"Save {n} copies") if n > 1 else t("Salva una copia", "Save a copy"), not self.errore)

    def mostra_salva(self):
        super().mostra_salva()
        if self.errore and not self.app.occupato():
            self.mostra_guida(self.errore, "#9b2c2c")

    def da_fare(self, d):
        return True

    def esegui(self, d, ctx):
        return esegui([d.file], self.opzioni(), ctx)
