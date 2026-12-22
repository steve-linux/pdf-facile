"""PDF Facile - strumenti PDF che restano sul tuo computer.

Copyright (C) 2026 gli autori di PDF Facile
Licenza: GNU AGPL v3 (vedi il file LICENSE).

Avvio: pythonw app.py [file o cartelle...]
I file passati (per esempio da "Invia a") vengono caricati nello strumento
che si sceglie.
"""
import os
import queue
import sys
import threading
import traceback
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

sys.path.insert(0, str(Path(__file__).resolve().parent))

from comune import Annullato, chiave_naturale, raccogli  # noqa: E402
import strumenti  # noqa: E402

try:  # trascinare i file da Esplora risorse dentro la finestra
    from tkinterdnd2 import DND_FILES, TkinterDnD
except Exception:
    TkinterDnD = None

BLU = "#2b6cb0"
BLU_SCURO = "#1f4f85"
SFONDO = "#f4f6f9"
RIQUADRO = "#ffffff"
RIQUADRO_SOPRA = "#e8f0fb"
GRIGIO = "#5f6b7a"
FONT = "Segoe UI"


class Contesto:
    """Collega uno strumento (in un thread separato) alla finestra."""

    def __init__(self, coda, stop, base=0.0, peso=1.0):
        self.coda, self.stop, self.base, self.peso = coda, stop, base, peso

    def log(self, testo):
        self.coda.put(("log", testo))

    def avanzamento(self, fatto, totale):
        self.coda.put(("avanzamento", self.base + self.peso * fatto / max(totale, 1)))

    def controlla(self):
        if self.stop.is_set():
            raise Annullato()


class App:
    def __init__(self, root, iniziali):
        self.root = root
        self.strumenti = strumenti.tutti()
        self.iniziali = [Path(p) for p in iniziali]
        self.strumento = None
        self.file = []
        self.coda = queue.Queue()
        self.stop = threading.Event()
        self.lavoro = None
        self.creati = []
        self.trascinato = None

        root.title("PDF Facile")
        root.geometry("900x640")
        root.minsize(760, 560)
        root.configure(bg=SFONDO)
        stile = ttk.Style()
        try:
            stile.theme_use("vista")
        except tk.TclError:
            pass

        self.contenitore = tk.Frame(root, bg=SFONDO)
        self.contenitore.pack(fill="both", expand=True)
        if TkinterDnD is not None:
            root.drop_target_register(DND_FILES)
            root.dnd_bind("<<Drop>>", self.file_trascinati)
        self.mostra_home()
        self.root.after(100, self.leggi_coda)

    # ------------------------------------------------------------------ home
    def svuota(self):
        for w in self.contenitore.winfo_children():
            w.destroy()

    def mostra_home(self):
        if self.lavoro and self.lavoro.is_alive():
            return
        self.strumento = None
        self.svuota()
        c = self.contenitore
        tk.Label(c, text="PDF Facile", font=(FONT, 20, "bold"), bg=SFONDO, fg="#1a202c").pack(
            anchor="w", padx=24, pady=(20, 0))
        tk.Label(c, text="Scegli cosa vuoi fare. Tutto resta sul tuo computer, niente viene caricato su internet.",
                 font=(FONT, 10), bg=SFONDO, fg=GRIGIO).pack(anchor="w", padx=24, pady=(2, 10))
        if self.iniziali:
            n = len(self.iniziali)
            tk.Label(c, text=f"Hai aperto {n} {'file' if n == 1 else 'file/cartelle'}: "
                             f"clicca lo strumento da usare.",
                     font=(FONT, 10, "bold"), bg="#fff8db", fg="#744210", padx=10, pady=6).pack(
                fill="x", padx=24, pady=(0, 10))

        griglia = tk.Frame(c, bg=SFONDO)
        griglia.pack(fill="both", expand=True, padx=18, pady=(0, 18))
        colonne = 3
        for i in range(colonne):
            griglia.columnconfigure(i, weight=1, uniform="col")
        for i, s in enumerate(self.strumenti):
            self.riquadro(griglia, s).grid(row=i // colonne, column=i % colonne, sticky="nsew", padx=6, pady=6)

    def riquadro(self, padre, s):
        f = tk.Frame(padre, bg=RIQUADRO, highlightbackground="#d5dbe3", highlightthickness=1, cursor="hand2")
        nome = tk.Label(f, text=s.nome, font=(FONT, 12, "bold"), bg=RIQUADRO, fg=BLU_SCURO, anchor="w")
        desc = tk.Label(f, text=s.descrizione, font=(FONT, 9), bg=RIQUADRO, fg=GRIGIO,
                        anchor="w", justify="left", wraplength=240)
        nome.pack(fill="x", padx=14, pady=(12, 2))
        desc.pack(fill="x", padx=14, pady=(0, 12))
        parti = (f, nome, desc)

        def colore(c):
            for w in parti:
                w.configure(bg=c)

        for w in parti:
            w.bind("<Enter>", lambda e: colore(RIQUADRO_SOPRA))
            w.bind("<Leave>", lambda e: colore(RIQUADRO))
            w.bind("<Button-1>", lambda e, s=s: self.apri_strumento(s))
        return f

    # ------------------------------------------------------------ strumento
    def apri_strumento(self, s):
        self.strumento = s
        self.file = []
        self.creati = []
        self.svuota()
        c = self.contenitore

        testa = tk.Frame(c, bg=SFONDO)
        testa.pack(fill="x", padx=20, pady=(14, 4))
        ttk.Button(testa, text="← Tutti gli strumenti", command=self.mostra_home).pack(side="left")
        tk.Label(c, text=s.nome, font=(FONT, 18, "bold"), bg=SFONDO, fg="#1a202c").pack(anchor="w", padx=24)
        tk.Label(c, text=s.descrizione, font=(FONT, 10), bg=SFONDO, fg=GRIGIO).pack(anchor="w", padx=24, pady=(0, 8))

        corpo = tk.Frame(c, bg=SFONDO)
        corpo.pack(fill="both", expand=True, padx=24)

        # opzioni
        destra = tk.Frame(corpo, bg=SFONDO, width=290)
        destra.pack(side="right", fill="y", padx=(18, 0))
        destra.pack_propagate(False)
        self.valori = {}
        if s.opzioni:
            tk.Label(destra, text="Opzioni", font=(FONT, 10, "bold"), bg=SFONDO).pack(anchor="w")
        for o in s.opzioni:
            tk.Label(destra, text=o.etichetta, font=(FONT, 9), bg=SFONDO, fg=GRIGIO).pack(anchor="w", pady=(8, 1))
            var = tk.StringVar(value=o.predefinito)
            if o.scelte:
                ttk.Combobox(destra, textvariable=var, values=o.scelte, state="readonly").pack(fill="x")
            else:
                ttk.Entry(destra, textvariable=var).pack(fill="x")
            if o.aiuto:
                tk.Label(destra, text=o.aiuto, font=(FONT, 8), bg=SFONDO, fg=GRIGIO,
                         wraplength=280, justify="left").pack(anchor="w")
            self.valori[o.chiave] = var
        if s.ordinabile:
            nota = "L'ordine dell'elenco è l'ordine nel risultato: trascina le righe o usa ▲ ▼."
            tk.Label(destra, text=nota, font=(FONT, 9), bg=SFONDO, fg=GRIGIO, wraplength=280,
                     justify="left").pack(anchor="w", pady=(14, 0))
        if s.nota:
            tk.Label(destra, text=s.nota, font=(FONT, 9), bg=SFONDO, fg=GRIGIO, wraplength=280,
                     justify="left").pack(anchor="w", pady=(10, 0))
        tk.Label(destra, text="I risultati vengono salvati accanto ai file originali, "
                              "che non vengono mai modificati.",
                 font=(FONT, 9), bg=SFONDO, fg=GRIGIO, wraplength=280, justify="left").pack(anchor="w", pady=(10, 0))

        # elenco file
        sinistra = tk.Frame(corpo, bg=SFONDO)
        sinistra.pack(side="left", fill="both", expand=True)
        trascina = "Trascina qui i file" if TkinterDnD else "Aggiungi i file"
        tk.Label(sinistra, text=f"File  ({trascina}, oppure usa i pulsanti)",
                 font=(FONT, 10, "bold"), bg=SFONDO).pack(anchor="w")
        riquadro_lista = tk.Frame(sinistra, bg=SFONDO)
        riquadro_lista.pack(fill="both", expand=True, pady=4)
        self.lista = tk.Listbox(riquadro_lista, font=(FONT, 10), activestyle="none", exportselection=False,
                                selectbackground=BLU, highlightthickness=1, highlightcolor=BLU, relief="flat")
        barra = ttk.Scrollbar(riquadro_lista, orient="vertical", command=self.lista.yview)
        self.lista.configure(yscrollcommand=barra.set)
        self.lista.pack(side="left", fill="both", expand=True)
        barra.pack(side="left", fill="y")
        self.lista.bind("<Delete>", lambda e: self.rimuovi())
        if s.ordinabile:
            self.lista.bind("<Button-1>", self.inizio_trascina)
            self.lista.bind("<B1-Motion>", self.trascina_riga)

        pulsanti = tk.Frame(sinistra, bg=SFONDO)
        pulsanti.pack(fill="x")
        ttk.Button(pulsanti, text="Aggiungi file...", command=self.scegli_file).pack(side="left")
        ttk.Button(pulsanti, text="Aggiungi cartella...", command=self.scegli_cartella).pack(side="left", padx=4)
        ttk.Button(pulsanti, text="Rimuovi", command=self.rimuovi).pack(side="left")
        ttk.Button(pulsanti, text="Svuota", command=self.svuota_lista).pack(side="left", padx=4)
        if s.ordinabile:
            ordine = tk.Frame(sinistra, bg=SFONDO)
            ordine.pack(fill="x", pady=(4, 0))
            tk.Label(ordine, text="Ordine:", font=(FONT, 9), bg=SFONDO, fg=GRIGIO).pack(side="left")
            ttk.Button(ordine, text="▲ Su", command=lambda: self.sposta(-1)).pack(side="left", padx=(6, 0))
            ttk.Button(ordine, text="▼ Giù", command=lambda: self.sposta(1)).pack(side="left", padx=4)
            ttk.Button(ordine, text="Ordina per nome", command=self.ordina).pack(side="left")

        # avanzamento, messaggi, azioni
        fondo = tk.Frame(c, bg=SFONDO)
        fondo.pack(fill="x", padx=24, pady=(10, 16))
        self.registro = tk.Text(fondo, height=6, font=("Consolas", 9), relief="flat", bg="#ffffff",
                                fg="#2d3748", state="disabled", wrap="word")
        self.registro.pack(fill="x")
        riga = tk.Frame(fondo, bg=SFONDO)
        riga.pack(fill="x", pady=(8, 0))
        self.barra = ttk.Progressbar(riga, maximum=1.0)
        self.barra.pack(side="left", fill="x", expand=True)
        self.pulsante_cartella = ttk.Button(riga, text="Apri cartella", command=self.apri_cartella,
                                            state="disabled")
        self.pulsante_cartella.pack(side="left", padx=(10, 0))
        self.pulsante_avvia = tk.Button(riga, text="Avvia", font=(FONT, 11, "bold"), bg=BLU, fg="white",
                                        activebackground=BLU_SCURO, activeforeground="white", relief="flat",
                                        padx=26, pady=4, cursor="hand2", command=self.avvia_o_ferma)
        self.pulsante_avvia.pack(side="left", padx=(10, 0))

        if self.iniziali:
            self.aggiungi(self.iniziali)
            self.iniziali = []
        self.aggiorna()

    # ------------------------------------------------------------ elenco file
    def aggiungi(self, percorsi):
        s = self.strumento
        nuovi = raccogli(percorsi, s.estensioni)
        if s.ordinabile and len(percorsi) > 1:
            nuovi.sort(key=chiave_naturale)
        presenti = {f.resolve() for f in self.file}
        aggiunti = [f for f in nuovi if f.resolve() not in presenti]
        self.file += aggiunti
        ignorati = [Path(p).name for p in percorsi
                    if Path(p).is_file() and Path(p).suffix.lower() not in s.estensioni]
        if ignorati:
            self.scrivi(f"Ignorati (tipo di file non adatto a questo strumento): {', '.join(ignorati)}")
        self.aggiorna()

    def aggiorna(self, seleziona=None):
        self.lista.delete(0, "end")
        for i, f in enumerate(self.file, 1):
            self.lista.insert("end", f"  {i}.  {f.name}" if self.strumento.ordinabile else f"  {f.name}")
        if seleziona is not None and self.file:
            self.lista.selection_set(seleziona)
            self.lista.see(seleziona)

    def selezionato(self):
        sel = self.lista.curselection()
        return sel[0] if sel else None

    def sposta(self, direzione):
        i = self.selezionato()
        if i is None:
            return
        j = i + direzione
        if 0 <= j < len(self.file):
            self.file[i], self.file[j] = self.file[j], self.file[i]
            self.aggiorna(seleziona=j)

    def rimuovi(self):
        i = self.selezionato()
        if i is not None:
            del self.file[i]
            self.aggiorna(seleziona=min(i, len(self.file) - 1) if self.file else None)

    def svuota_lista(self):
        self.file = []
        self.aggiorna()

    def ordina(self):
        self.file.sort(key=chiave_naturale)
        self.aggiorna()

    def inizio_trascina(self, evento):
        self.trascinato = self.lista.nearest(evento.y)

    def trascina_riga(self, evento):
        if self.trascinato is None or not self.file:
            return
        j = self.lista.nearest(evento.y)
        if j != self.trascinato:
            self.file.insert(j, self.file.pop(self.trascinato))
            self.trascinato = j
            self.aggiorna(seleziona=j)

    def tipi_file(self):
        estensioni = " ".join(f"*{e}" for e in sorted(self.strumento.estensioni))
        return [("File adatti", estensioni), ("Tutti i file", "*.*")]

    def scegli_file(self):
        scelti = filedialog.askopenfilenames(title="Scegli i file", filetypes=self.tipi_file())
        if scelti:
            self.aggiungi(list(scelti))

    def scegli_cartella(self):
        cartella = filedialog.askdirectory(title="Scegli una cartella")
        if cartella:
            self.aggiungi([cartella])

    def file_trascinati(self, evento):
        percorsi = list(self.root.tk.splitlist(evento.data))
        if self.strumento is None:
            self.iniziali = [Path(p) for p in percorsi]
            self.mostra_home()
        elif not (self.lavoro and self.lavoro.is_alive()):
            self.aggiungi(percorsi)

    # ----------------------------------------------------------------- lavoro
    def scrivi(self, testo):
        self.registro.configure(state="normal")
        self.registro.insert("end", testo + "\n")
        self.registro.see("end")
        self.registro.configure(state="disabled")

    def avvia_o_ferma(self):
        if self.lavoro and self.lavoro.is_alive():
            self.stop.set()
            self.pulsante_avvia.configure(text="Fermo...", state="disabled")
            return
        s = self.strumento
        if len(self.file) < s.minimo_file:
            messagebox.showinfo(s.nome, "Aggiungi almeno un file." if s.minimo_file == 1
                                else f"Servono almeno {s.minimo_file} file.")
            return
        opzioni = {k: v.get() for k, v in self.valori.items()}
        self.stop.clear()
        self.creati = []
        self.barra["value"] = 0
        self.pulsante_cartella.configure(state="disabled")
        self.pulsante_avvia.configure(text="Ferma", bg="#c53030", activebackground="#9b2c2c")
        self.registro.configure(state="normal")
        self.registro.delete("1.0", "end")
        self.registro.configure(state="disabled")
        self.lavoro = threading.Thread(target=self.esegui, args=(s, list(self.file), opzioni), daemon=True)
        self.lavoro.start()

    def esegui(self, s, file, opzioni):
        """Nel thread: gli strumenti che uniscono lavorano su tutto l'elenco,
        gli altri un file alla volta (un errore non ferma gli altri)."""
        creati, errori = [], 0
        try:
            if s.ordinabile:
                creati += s.esegui(file, opzioni, Contesto(self.coda, self.stop))
            else:
                for i, f in enumerate(file):
                    ctx = Contesto(self.coda, self.stop, i / len(file), 1 / len(file))
                    try:
                        creati += s.esegui([f], opzioni, ctx)
                    except Annullato:
                        raise
                    except Exception as e:
                        errori += 1
                        self.coda.put(("log", f"ERRORE con {f.name}: {e}"))
            self.coda.put(("fine", (creati, errori, False)))
        except Annullato:
            self.coda.put(("fine", (creati, errori, True)))
        except Exception as e:
            self.coda.put(("log", f"ERRORE: {e}"))
            traceback.print_exc()
            self.coda.put(("fine", (creati, errori + 1, False)))

    def leggi_coda(self):
        try:
            while True:
                tipo, dato = self.coda.get_nowait()
                if self.strumento is None:
                    continue
                if tipo == "log":
                    self.scrivi(dato)
                elif tipo == "avanzamento":
                    self.barra["value"] = dato
                elif tipo == "fine":
                    self.lavoro_finito(*dato)
        except queue.Empty:
            pass
        self.root.after(100, self.leggi_coda)

    def lavoro_finito(self, creati, errori, annullato):
        self.creati = creati
        self.pulsante_avvia.configure(text="Avvia", state="normal", bg=BLU, activebackground=BLU_SCURO)
        if annullato:
            self.scrivi("Fermato.")
        else:
            self.barra["value"] = 1.0
            if creati and not errori:
                self.scrivi("Fatto!")
            elif creati:
                self.scrivi(f"Finito, ma con {errori} errori (vedi sopra).")
            elif not errori:
                self.scrivi("Nessun file da creare.")
        if creati:
            self.pulsante_cartella.configure(state="normal")

    def apri_cartella(self):
        if not self.creati:
            return
        primo = Path(self.creati[0])
        cartella = primo if primo.is_dir() else primo.parent
        try:
            os.startfile(cartella)  # Windows
        except AttributeError:
            messagebox.showinfo("PDF Facile", f"I file sono in:\n{cartella}")


def main():
    # Avviato senza console (pythonw): messaggi tecnici ed errori in un file
    if sys.stdout is None or sys.stderr is None:
        try:
            registro = open(Path(__file__).resolve().parent / "registro.txt", "w", encoding="utf-8")
        except OSError:
            registro = open(os.devnull, "w")
        sys.stdout = sys.stderr = registro
    import logging
    logging.getLogger().setLevel(logging.WARNING)  # pdf2docx è molto chiacchierone
    root =TkinterDnD.Tk() if TkinterDnD is not None else tk.Tk()
    App(root, sys.argv[1:])
    root.mainloop()


if __name__ == "__main__":
    main()
