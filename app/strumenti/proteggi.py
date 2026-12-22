"""Crea una copia del PDF che si apre solo con la password."""
import unicodedata

import pymupdf

from comune import PDF, apri_pdf, nome_libero
from strumenti import Opzione, Strumento

LUNGHEZZA_MASSIMA = 40  # limite di PyMuPDF


def esegui(file, opzioni, ctx):
    # stessa forma per le lettere accentate, comunque siano state scritte
    password = unicodedata.normalize("NFKC", opzioni["password"])
    if not password:
        raise ValueError("scrivi la password da mettere, nelle opzioni a destra")
    if password != unicodedata.normalize("NFKC", opzioni["ripeti"]):
        raise ValueError("le due password non sono uguali: riscrivile")
    if len(password) > LUNGHEZZA_MASSIMA:
        raise ValueError(f"la password è troppo lunga: al massimo {LUNGHEZZA_MASSIMA} caratteri")
    creati = []
    for i, f in enumerate(file):
        ctx.controlla()
        with apri_pdf(f) as doc:
            out = nome_libero(f.parent, f"{f.stem} (protetto)", ".pdf")
            doc.save(out, encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw=password, owner_pw=password)
        ctx.log(f"{f.name}: creata la copia con password -> {out.name}")
        creati.append(out)
        ctx.avanzamento(i + 1, len(file))
    return creati


STRUMENTO = Strumento(
    nome="Metti password",
    descrizione="Crea una copia del PDF che si apre solo con la password",
    estensioni=PDF,
    esegui=esegui,
    opzioni=[
        Opzione("password", "Password", segreto=True),
        Opzione("ripeti", "Ripeti la password", segreto=True),
    ],
    nota="Annota la password: se la dimentichi, la copia protetta non si può più aprire. "
         "Il file originale resta senza password.",
)
