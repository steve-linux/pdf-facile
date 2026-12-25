"""Elenco degli strumenti.

Per aggiungere uno strumento: creare un file in questa cartella che
definisce STRUMENTO = Strumento(...) e aggiungerlo a ORDINE qui sotto.
Nomi, descrizioni, scelte e note vanno scritti nelle due lingue con Doppia (vedi lingua.py).
"""
import importlib
from dataclasses import dataclass, field
from typing import Callable

from lingua import mostra


@dataclass
class Opzione:
    chiave: str
    etichetta: str
    scelte: list = None          # elenco = menu a tendina; None = campo di testo
    predefinito: str = ""
    aiuto: str = ""
    segreto: bool = False        # password: a schermo si vedono solo pallini
    immagine: bool = False       # si sceglie un'immagine: il valore è il suo percorso

    def __post_init__(self):
        if self.scelte:  # la scelta predefinita è una di quelle dell'elenco, con la sua traduzione
            self.predefinito = next(s for s in self.scelte if s == self.predefinito)

    def valore(self, a_schermo):
        """La scelta come la vuole lo strumento, da quella che si legge nella finestra."""
        return next((str(s) for s in self.scelte or [] if mostra(s) == a_schermo), a_schermo)


@dataclass
class Strumento:
    nome: str
    descrizione: str
    estensioni: set
    esegui: Callable             # esegui(file, opzioni, ctx) -> lista dei file creati
    ordinabile: bool = False     # True = l'ordine dei file conta (mostra Su/Giu)
    minimo_file: int = 1
    opzioni: list = field(default_factory=list)
    nota: str = ""               # suggerimento mostrato sotto le opzioni
    dopo: str = ""               # cosa fare con il risultato, mostrato a lavoro riuscito
    schermata: Callable = None   # per chi non usa elenco + Avvia: schermata(app, padre, file)


ORDINE = [  # nella finestra stanno a quattro a quattro: ogni riga è un gruppo
    "unisci", "dividi", "organizza", "ruota",
    "pdf_word", "pdf_excel", "pdf_testo", "pdf_markdown",
    "correggi_testo", "aggiungi", "moduli", "firma",
    "immagini_pdf", "pdf_immagini", "estrai_immagini", "filigrana",
    "ritaglia", "uniforma", "piu_per_foglio", "numeri_pagina",
    "comprimi", "ricercabile", "ripara", "oscura",
    "pulisci", "proteggi", "sblocca",
]


def tutti():
    return [importlib.import_module(f"strumenti.{nome}").STRUMENTO for nome in ORDINE]
