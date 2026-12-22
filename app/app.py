"""PDF Facile - strumenti PDF che restano sul tuo computer.

Copyright (C) 2026 gli autori di PDF Facile
Licenza: GNU AGPL v3 (vedi il file LICENSE).

Avvio: pythonw app.py [file o cartelle...]
I file passati (per esempio da "Invia a") vengono caricati nello strumento
che si sceglie.
"""
import os
import queue
import shutil
import subprocess
import sys
import threading
import traceback
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

sys.path.insert(0, str(Path(__file__).resolve().parent))

import linux  # noqa: E402
from comune import Annullato, chiave_naturale, raccogli  # noqa: E402
from stile import BLU, BLU_SCURO, FONT, FONT_FISSO, GRIGIO, RIQUADRO, RIQUADRO_SOPRA, SFONDO, SPENTO  # noqa: E402
import strumenti  # noqa: E402

try:  # trascinare i file da Esplora risorse dentro la finestra
    from tkinterdnd2 import DND_FILES, TkinterDnD
except Exception:
    TkinterDnD = None

ICONA = Path(__file__).resolve().parent / "icona.ico"

# esito: (sfondo, testo, simbolo)
ESITI = {
    "ok": ("#e3f6e8", "#1e6b36", "✓"),
    "avviso": ("#fff4d6", "#7a4a0b", "!"),
    "errore": ("#fde8e8", "#9b2c2c", "✕"),
    "neutro": ("#e8edf3", "#3d4a5c", "–"),
}


def quanti(n, singolare, plurale):
    return f"{n} {singolare if n == 1 else plurale}"


def spiega(errore):
    """Messaggio comprensibile per gli errori più comuni del sistema."""
    testo = str(errore)
    if isinstance(errore, PermissionError) or "ermission denied" in testo:
        return "non ho il permesso di leggere il file o di salvare in questa cartella"
    if getattr(errore, "errno", None) == 28 or "No space left" in testo:
        return "lo spazio sul disco è finito"
    if isinstance(errore, FileNotFoundError):
        return "il file non c'è più: è stato spostato o eliminato"
    return testo or type(errore).__name__


def apri(percorso):
    """Apre un file o una cartella col programma predefinito. False se non riesce."""
    try:
        if hasattr(os, "startfile"):  # Windows
            os.startfile(percorso)
            return True
        comando = "open" if sys.platform == "darwin" else "xdg-open"
        if not shutil.which(comando):
            return False
        subprocess.Popen([comando, str(percorso)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True, env=linux.ambiente())
        return True
    except OSError:
        return False


class Contesto:
    """Collega uno strumento (in un thread separato) alla finestra."""

    def __init__(self, coda, stop, base=0.0, peso=1.0):
        self.coda, self.stop, self.base, self.peso = coda, stop, base, peso
        self.avvisi = []

    def log(self, testo):
        self.coda.put(("log", testo))

    def avviso(self, testo):
        """Qualcosa è andato storto senza fermare il lavoro: va detto anche alla fine."""
        self.avvisi.append(testo)
        self.log(testo)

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
        self.schermata = None  # per gli strumenti che ne hanno una propria
        self.file = []
        self.coda = queue.Queue()
        self.stop = threading.Event()
        self.lavoro = None
        self.creati = []
        self.stato = "pronto"  # "pronto" -> "lavoro" -> "finito"
        self.da_sostituire = False
        self.trascinato = None

        root.title("PDF Facile")
        root.geometry("900x640")
        root.minsize(860, 600)
        root.configure(bg=SFONDO)
        stile = ttk.Style()
        for tema in ("vista", "clam"):  # Windows, Linux
            if tema in stile.theme_names():
                stile.theme_use(tema)
                break

        self.contenitore = tk.Frame(root, bg=SFONDO)
        self.contenitore.pack(fill="both", expand=True)
        if TkinterDnD is not None:
            root.drop_target_register(DND_FILES)
            root.dnd_bind("<<Drop>>", self.file_trascinati)
        root.protocol("WM_DELETE_WINDOW", self.chiudi)
        self.mostra_home()
        self.root.after(100, self.leggi_coda)

    def occupato(self):
        return self.stato == "lavoro"

    def chiudi(self):
        if self.occupato() and not messagebox.askyesno(
                "PDF Facile", "Il lavoro non è ancora finito. Vuoi chiudere lo stesso?"):
            return
        if self.lascia_schermata():
            self.root.destroy()

    def lascia_schermata(self):
        """Chiude la schermata propria di uno strumento. False se l'utente vuole restare."""
        if self.schermata is not None:
            if not self.schermata.chiudi():
                return False
            self.schermata = None
        return True

    # ------------------------------------------------------------------ home
    def svuota(self):
        for w in self.contenitore.winfo_children():
            w.destroy()

    def mostra_home(self):
        if self.occupato() or not self.lascia_schermata():
            return
        self.strumento = None
        self.svuota()
        c = self.contenitore
        tk.Label(c, text="PDF Facile", font=(FONT, 20, "bold"), bg=SFONDO, fg="#1a202c").pack(
            anchor="w", padx=24, pady=(20, 0))
        tk.Label(c, text="Scegli cosa vuoi fare. Tutto resta sul tuo computer, niente viene caricato su internet.",
                 font=(FONT, 10), bg=SFONDO, fg=GRIGIO).pack(anchor="w", padx=24, pady=(2, 10))
        self.mostra_menu(c)
        if self.iniziali:
            n = len(self.iniziali)
            tk.Label(c, text=f"Hai aperto {n} {'file' if n == 1 else 'file/cartelle'}: "
                             f"clicca lo strumento da usare.",
                     font=(FONT, 10, "bold"), bg="#fff8db", fg="#744210", padx=10, pady=6).pack(
                fill="x", padx=24, pady=(0, 10))

        griglia = tk.Frame(c, bg=SFONDO)
        griglia.pack(fill="both", expand=True, padx=18, pady=(0, 12))
        colonne = 3
        for i in range(colonne):
            griglia.columnconfigure(i, weight=1, uniform="col")
        for i, s in enumerate(self.strumenti):
            self.riquadro(griglia, s).grid(row=i // colonne, column=i % colonne, sticky="nsew", padx=6, pady=4)

    def mostra_menu(self, padre):
        """Solo nell'AppImage per Linux: in alto a destra, per avere il programma nel menu delle applicazioni."""
        stato = linux.stato_menu()
        if stato is None:
            return
        testo = {"assente": "Aggiungi al menu delle applicazioni", "presente": "Togli dal menu delle applicazioni",
                 "altra": "Metti questa versione nel menu"}[stato]
        ttk.Button(padre, text=testo, command=lambda: self.cambia_menu(stato)).place(relx=1, x=-24, y=26, anchor="ne")

    def cambia_menu(self, stato):
        if stato == "presente" and not messagebox.askyesno(
                "PDF Facile", "Vuoi togliere PDF Facile dal menu delle applicazioni? I tuoi documenti non vengono toccati."):
            return
        try:
            if stato == "presente":
                linux.togli_dal_menu()
                testo = "PDF Facile non è più nel menu delle applicazioni."
            else:
                linux.aggiungi_al_menu(ICONA)
                testo = ("Fatto! Da adesso trovi PDF Facile nel menu delle applicazioni.\n\n"
                         "Il file che hai scaricato non serve più: puoi cancellarlo.")
        except OSError as e:
            traceback.print_exc()
            testo = f"Non ci sono riuscito: {spiega(e)}"
        messagebox.showinfo("PDF Facile", testo)
        self.mostra_home()

    def riquadro(self, padre, s):
        f = tk.Frame(padre, bg=RIQUADRO, highlightbackground="#d5dbe3", highlightthickness=1, cursor="hand2")
        nome = tk.Label(f, text=s.nome, font=(FONT, 12, "bold"), bg=RIQUADRO, fg=BLU_SCURO, anchor="w")
        desc = tk.Label(f, text=s.descrizione, font=(FONT, 9), bg=RIQUADRO, fg=GRIGIO,
                        anchor="w", justify="left", wraplength=225)
        nome.pack(fill="x", padx=14, pady=(7, 1))
        desc.pack(fill="x", padx=14, pady=(0, 7))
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
        self.stato = "pronto"
        self.da_sostituire = False
        self.svuota()
        c = self.contenitore

        testa = tk.Frame(c, bg=SFONDO)
        testa.pack(fill="x", padx=20, pady=(14, 4))
        indietro = ttk.Button(testa, text="← Tutti gli strumenti", command=self.mostra_home)
        indietro.pack(side="left")
        tk.Label(c, text=s.nome, font=(FONT, 18, "bold"), bg=SFONDO, fg="#1a202c").pack(anchor="w", padx=24)
        tk.Label(c, text=s.descrizione, font=(FONT, 10), bg=SFONDO, fg=GRIGIO).pack(anchor="w", padx=24, pady=(0, 8))
        if s.schermata:
            iniziali, self.iniziali = self.iniziali, []
            self.comandi = []
            self.schermata = s.schermata(self, c, iniziali)
            return

        # prima il fondo: se la finestra è piccola si accorcia l'elenco, non i pulsanti
        fondo = tk.Frame(c, bg=SFONDO)
        fondo.pack(side="bottom", fill="x", padx=24, pady=(10, 16))
        corpo = tk.Frame(c, bg=SFONDO)
        corpo.pack(fill="both", expand=True, padx=24)

        # opzioni
        destra = tk.Frame(corpo, bg=SFONDO, width=290)
        destra.pack(side="right", fill="y", padx=(18, 0))
        destra.pack_propagate(False)
        self.valori = {}
        opzioni, segreti = [], []
        if s.opzioni:
            tk.Label(destra, text="Opzioni", font=(FONT, 10, "bold"), bg=SFONDO).pack(anchor="w")
        for o in s.opzioni:
            tk.Label(destra, text=o.etichetta, font=(FONT, 9), bg=SFONDO, fg=GRIGIO).pack(anchor="w", pady=(8, 1))
            var = tk.StringVar(value=o.predefinito)
            if o.scelte:
                campo = ttk.Combobox(destra, textvariable=var, values=o.scelte, state="readonly")
            else:
                campo = ttk.Entry(destra, textvariable=var)
                campo.bind("<Return>", lambda e: self.avvia())
                if o.segreto:
                    campo.configure(show="•")
                    segreti.append(campo)
            campo.pack(fill="x")
            opzioni.append(campo)
            var.trace_add("write", lambda *_: self.torna_pronto())
            if o.aiuto:
                tk.Label(destra, text=o.aiuto, font=(FONT, 8), bg=SFONDO, fg=GRIGIO,
                         wraplength=280, justify="left").pack(anchor="w")
            self.valori[o.chiave] = var
        if segreti:
            self.mostra_segreti = tk.BooleanVar(value=False)

            def scopri():
                for campo in segreti:
                    campo.configure(show="" if self.mostra_segreti.get() else "•")

            ttk.Checkbutton(destra, text="Mostra password", variable=self.mostra_segreti,
                            command=scopri).pack(anchor="w", pady=(6, 0))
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
                                selectbackground=BLU, selectforeground="white", highlightthickness=1,
                                highlightcolor=BLU, relief="flat")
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

        # durante il lavoro questi comandi sono spenti (stato da ripristinare alla fine)
        self.comandi = [(w, "normal") for w in (indietro, *pulsanti.winfo_children())]
        if s.ordinabile:
            self.comandi += [(w, "normal") for w in ordine.winfo_children() if isinstance(w, ttk.Button)]
        self.comandi += [(w, str(w.cget("state"))) for w in opzioni]

        # in fondo: messaggi, poi una zona che cambia con lo stato (vedi mostra_*)
        self.registro = tk.Text(fondo, height=4, font=(FONT_FISSO, 9), relief="flat", bg="#ffffff",
                                fg="#2d3748", state="disabled", wrap="word", padx=8, pady=4)
        self.azioni = tk.Frame(fondo, bg=SFONDO)
        self.azioni.pack(fill="x", pady=(8, 0))
        self.mostra_pronto()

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
        if not nuovi:
            messagebox.showinfo(s.nome, "Qui non ci sono file adatti a questo strumento.\n\n"
                                        f"Tipi accettati: {', '.join(sorted(e[1:].upper() for e in s.estensioni))}")
            return
        if self.da_sostituire:  # i file di prima sono già stati fatti: si ricomincia con i nuovi
            self.file = []
        presenti = {f.resolve() for f in self.file}
        aggiunti = [f for f in nuovi if f.resolve() not in presenti]
        self.file += aggiunti
        self.aggiorna()
        ignorati = [Path(p).name for p in percorsi
                    if Path(p).is_file() and Path(p).suffix.lower() not in s.estensioni]
        if ignorati:
            self.scrivi(f"Ignorati (tipo di file non adatto a questo strumento): {', '.join(ignorati)}")

    def aggiorna(self, seleziona=None):
        self.lista.delete(0, "end")
        for i, f in enumerate(self.file, 1):
            self.lista.insert("end", f"  {i}.  {f.name}" if self.strumento.ordinabile else f"  {f.name}")
        if seleziona is not None and self.file:
            self.lista.selection_set(seleziona)
            self.lista.see(seleziona)
        self.torna_pronto()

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
        if self.occupato():
            return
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
        if self.trascinato is None or not self.file or self.occupato():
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
        scelti = self.chiedi_file("Scegli i file", self.tipi_file(), piu_di_uno=True)
        if scelti:
            self.aggiungi(list(scelti))

    def scegli_cartella(self):
        titolo = "Scegli una cartella"
        scelta = linux.scegli(self.root, titolo, cartella=True) if linux.QUI else None
        if scelta is None:
            scelta = [c for c in [filedialog.askdirectory(title=titolo)] if c]
        if scelta:
            self.aggiungi(scelta)

    def chiedi_file(self, titolo, tipi, piu_di_uno=False):
        """Elenco dei file scelti, vuoto se si annulla."""
        if linux.QUI:
            scelti = linux.scegli(self.root, titolo, tipi, piu_di_uno=piu_di_uno)
            if scelti is not None:
                return scelti
            tipi = linux.con_maiuscole(tipi)
        if piu_di_uno:
            return list(filedialog.askopenfilenames(title=titolo, filetypes=tipi))
        return [f for f in [filedialog.askopenfilename(title=titolo, filetypes=tipi)] if f]

    def file_trascinati(self, evento):
        percorsi = list(self.root.tk.splitlist(evento.data))
        if self.strumento is None:
            self.iniziali = [Path(p) for p in percorsi]
            self.mostra_home()
        elif self.schermata is not None:
            self.schermata.apri(percorsi)
        elif not self.occupato():
            self.aggiungi(percorsi)

    # ----------------------------------------------------------------- lavoro
    def scrivi(self, testo):
        if not self.registro.winfo_ismapped():
            self.registro.pack(fill="x", before=self.azioni)
        self.registro.configure(state="normal")
        self.registro.insert("end", testo + "\n")
        self.registro.see("end")
        self.registro.configure(state="disabled")

    def pulisci_registro(self):
        self.registro.configure(state="normal")
        self.registro.delete("1.0", "end")
        self.registro.configure(state="disabled")
        self.registro.pack_forget()

    def nuova_zona(self):
        for w in self.azioni.winfo_children():
            w.destroy()

    def pulsante(self, padre, testo, comando, colore=BLU, scuro=BLU_SCURO):
        return tk.Button(padre, text=testo, font=(FONT, 11, "bold"), bg=colore, fg="white",
                         activebackground=scuro, activeforeground="white", disabledforeground="white",
                         relief="flat", borderwidth=0, highlightthickness=0, padx=26, pady=6, cursor="hand2",
                         command=comando)

    def torna_pronto(self):
        """L'utente ha cambiato file od opzioni: si può avviare (di nuovo)."""
        if self.occupato():
            return
        if self.stato == "finito":
            self.pulisci_registro()
        self.mostra_pronto()

    def mostra_pronto(self):
        """Prima del lavoro: cosa manca, e Avvia acceso solo quando serve davvero."""
        self.stato = "pronto"
        self.da_sostituire = False
        self.nuova_zona()
        mancano = self.strumento.minimo_file - len(self.file)
        if mancano <= 0:
            guida = f"{quanti(len(self.file), 'file pronto', 'file pronti')}: premi Avvia."
        elif self.file:
            guida = f"Aggiungi ancora {quanti(mancano, 'file', 'file')} per iniziare."
        elif self.strumento.minimo_file == 1:
            guida = "Per iniziare aggiungi almeno un file."
        else:
            guida = f"Per iniziare aggiungi almeno {self.strumento.minimo_file} file."
        self.guida = tk.Label(self.azioni, text=guida, font=(FONT, 10), bg=SFONDO, fg=GRIGIO, anchor="w")
        self.guida.pack(side="left", fill="x", expand=True)
        self.pulsante_avvia = self.pulsante(self.azioni, "Avvia", self.avvia)
        self.pulsante_avvia.pack(side="right")
        if mancano > 0:
            self.pulsante_avvia.configure(state="disabled", bg=SPENTO, cursor="arrow")

    def mostra_lavoro(self):
        self.stato = "lavoro"
        self.nuova_zona()
        self.pulsante_ferma = self.pulsante(self.azioni, "Ferma", self.ferma, "#c53030", "#9b2c2c")
        self.pulsante_ferma.pack(side="right", padx=(12, 0))
        self.guida = tk.Label(self.azioni, text="Sto lavorando, attendi...", font=(FONT, 10, "bold"),
                              bg=SFONDO, fg=BLU_SCURO, anchor="w")
        self.guida.pack(fill="x")
        # finché non si sa a che punto si è, la barra scorre: si vede che il programma è vivo
        self.barra = ttk.Progressbar(self.azioni, maximum=1.0, mode="indeterminate")
        self.barra.pack(fill="x", pady=(2, 0))
        self.barra.start(15)
        for w, _ in self.comandi:
            w.configure(state="disabled")

    def mostra_finito(self, esito, titolo, dettaglio, riprova=False, altri=None):
        """A lavoro finito: niente Avvia, solo com'è andata e cosa si può fare adesso."""
        self.stato = "finito"
        self.nuova_zona()
        for w, stato in self.comandi:
            w.configure(state=stato)
        sfondo, colore, simbolo = ESITI[esito]
        self.esito = esito
        riquadro = tk.Frame(self.azioni, bg=sfondo, highlightbackground=colore, highlightthickness=1)
        riquadro.pack(fill="x")
        tk.Label(riquadro, text=simbolo, font=(FONT, 22, "bold"), bg=sfondo, fg=colore, width=2).pack(
            side="left", padx=(8, 0), pady=8)
        testi = tk.Frame(riquadro, bg=sfondo)
        testi.pack(side="left", fill="both", expand=True, padx=(4, 12), pady=8)
        self.titolo_esito = tk.Label(testi, text=titolo, font=(FONT, 13, "bold"), bg=sfondo, fg=colore, anchor="w")
        self.titolo_esito.pack(fill="x")
        self.dettaglio_esito = tk.Label(testi, text=dettaglio, font=(FONT, 9), bg=sfondo, fg="#2d3748",
                                        anchor="w", justify="left")
        self.dettaglio_esito.pack(fill="x")
        self.dettaglio_esito.bind("<Configure>", lambda e: e.widget.configure(wraplength=max(e.width - 8, 200)))
        riga = tk.Frame(testi, bg=sfondo)
        riga.pack(fill="x", pady=(6, 0))
        voci = []
        if len(self.creati) == 1 and Path(self.creati[0]).is_file():
            voci.append(("Apri il file", self.apri_file))
        if self.creati:
            voci.append(("Apri la cartella", self.apri_cartella))
        if riprova:
            voci.append(("Riprova", self.avvia))
        voci.append(altri or ("Lavora su altri file", self.svuota_lista))
        for testo, comando in voci:
            ttk.Button(riga, text=testo, command=comando).pack(side="left", padx=(0, 6))

    def ferma(self):
        self.stop.set()
        self.guida.configure(text="Mi fermo appena finisco questo passaggio...")
        self.pulsante_ferma.configure(text="Fermo...", state="disabled", bg=SPENTO, cursor="arrow")

    def avvia(self):
        s = self.strumento
        if self.occupato() or len(self.file) < s.minimo_file:
            return
        opzioni = {k: v.get() for k, v in self.valori.items()}
        self.stop.clear()
        self.creati = []
        self.pulisci_registro()
        self.mostra_lavoro()
        self.lavoro = threading.Thread(target=self.esegui, args=(s, list(self.file), opzioni), daemon=True)
        self.lavoro.start()

    def esegui(self, s, file, opzioni):
        """Nel thread: gli strumenti che uniscono lavorano su tutto l'elenco,
        gli altri un file alla volta (un errore non ferma gli altri)."""
        creati, errori, avvisi = [], [], []
        annullato = False
        try:
            if s.ordinabile:
                ctx = Contesto(self.coda, self.stop)
                avvisi = ctx.avvisi
                creati += s.esegui(file, opzioni, ctx)
            else:
                for i, f in enumerate(file):
                    if len(file) > 1:
                        self.coda.put(("guida", f"Sto lavorando sul file {i + 1} di {len(file)}..."))
                    ctx = Contesto(self.coda, self.stop, i / len(file), 1 / len(file))
                    try:
                        creati += s.esegui([f], opzioni, ctx)
                    except Annullato:
                        raise
                    except Exception as e:
                        traceback.print_exc()
                        errori.append(f"{f.name}: {spiega(e)}")
                        self.coda.put(("log", f"ERRORE con {errori[-1]}"))
                        ctx.avanzamento(1, 1)
                    avvisi += ctx.avvisi
        except Annullato:
            annullato = True
        except Exception as e:
            traceback.print_exc()
            errori.append(spiega(e))
            self.coda.put(("log", f"ERRORE: {errori[-1]}"))
        self.coda.put(("fine", (creati, errori, avvisi, annullato)))

    def leggi_coda(self):
        try:
            while True:
                tipo, dato = self.coda.get_nowait()
                if tipo == "log":
                    self.scrivi(dato)
                elif tipo == "guida":
                    if not self.stop.is_set():
                        self.guida.configure(text=dato)
                elif tipo == "avanzamento":
                    if str(self.barra.cget("mode")) == "indeterminate":
                        self.barra.stop()
                        self.barra.configure(mode="determinate")
                    self.barra["value"] = dato
                elif tipo == "fine":
                    self.lavoro_finito(*dato)
        except queue.Empty:
            pass
        finally:  # anche dopo un imprevisto la finestra deve continuare ad aggiornarsi
            self.root.after(100, self.leggi_coda)

    def lavoro_finito(self, creati, errori, avvisi, annullato):
        self.creati = creati
        dove = self.descrivi(creati)
        problemi = errori + avvisi
        # nel riquadro solo il primo problema: gli altri sono nei messaggi sopra
        problema = problemi[0] if problemi else ""
        if len(problemi) > 1:
            problema += f"  (e altri {len(problemi) - 1}, vedi sopra)"
        if annullato:
            self.mostra_finito("neutro", "Operazione fermata",
                               f"Prima di fermarmi ho creato: {dove}" if creati else "Non è stato creato nessun file.",
                               riprova=True)
        elif errori and not creati:
            self.mostra_finito("errore", "Operazione non riuscita", problema, riprova=True)
        elif problemi:
            titolo = (f"Finito, ma {quanti(len(errori), 'file non è riuscito', 'file non sono riusciti')}"
                      if errori else "Finito, con qualche avviso")
            self.mostra_finito("avviso", titolo, "\n".join(t for t in (problema, f"Salvato: {dove}" if dove else "") if t))
        elif creati:
            self.mostra_finito("ok", "Fatto!", f"Salvato: {dove}")
            self.da_sostituire = not self.strumento.ordinabile
        else:
            self.mostra_finito("neutro", "Finito: non c'era niente da cambiare",
                               "I file vanno già bene così, non ne ho creati di nuovi.")
            self.da_sostituire = not self.strumento.ordinabile

    spiega = staticmethod(spiega)

    @staticmethod
    def descrivi(creati):
        """'Contratto.docx, nella cartella Documenti'"""
        if not creati:
            return ""
        primo = Path(creati[0])
        if len(creati) == 1:
            nome = f"la cartella \"{primo.name}\"" if primo.is_dir() else primo.name
            return f"{nome}, in {primo.parent}"
        cartelle = {Path(c).parent for c in creati}
        cosa = f"{len(creati)} {'cartelle' if primo.is_dir() else 'file'}"
        return f"{cosa}, in {primo.parent}" if len(cartelle) == 1 else f"{cosa}, accanto agli originali"

    def apri_file(self):
        self.apri_o_avvisa(Path(self.creati[0]))

    def apri_cartella(self):
        primo = Path(self.creati[0])
        self.apri_o_avvisa(primo if len(self.creati) == 1 and primo.is_dir() else primo.parent)

    def apri_o_avvisa(self, percorso):
        if not percorso.exists():
            messagebox.showinfo("PDF Facile", f"Non c'è più: è stato spostato o eliminato.\n{percorso}")
        elif not apri(percorso):
            messagebox.showinfo("PDF Facile", f"Non riesco ad aprirlo da qui. Si trova in:\n{percorso}")


def metti_icona(root):
    """Icona del programma nella finestra e nella barra delle applicazioni."""
    try:
        if sys.platform == "win32":
            root.iconbitmap(default=str(ICONA))
        else:
            from PIL import Image, ImageTk

            root.icona = ImageTk.PhotoImage(Image.open(ICONA), master=root)  # va tenuta viva
            root.iconphoto(True, root.icona)
    except Exception:  # senza icona il programma funziona lo stesso
        traceback.print_exc()


def crea_finestra():
    # su Linux il nome serve a collegare la finestra alla voce nel menu e alla sua icona
    nome = {"className": linux.NOME} if linux.QUI else {}
    if TkinterDnD is not None:
        try:
            return TkinterDnD.Tk(**nome)
        except Exception:  # componente presente ma non utilizzabile: si va avanti senza trascinamento
            traceback.print_exc()
            globals()["TkinterDnD"] = None
    return tk.Tk(**nome)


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
    if sys.platform == "win32":  # senza, la barra delle applicazioni mostra l'icona di Python
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("PDFFacile.PDFFacile")
    root = crea_finestra()
    if linux.QUI:
        linux.in_italiano(root)
    metti_icona(root)
    App(root, [os.path.abspath(p) for p in sys.argv[1:]])
    root.mainloop()


if __name__ == "__main__":
    main()
