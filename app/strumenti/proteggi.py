"""Crea una copia del PDF che si apre solo con la password."""
import unicodedata

import pymupdf

from comune import PDF, apri_pdf, nome_libero
from lingua import Doppia, t
from strumenti import Opzione, Strumento

LUNGHEZZA_MASSIMA = 40  # limite di PyMuPDF


def esegui(file, opzioni, ctx):
    # stessa forma per le lettere accentate, comunque siano state scritte
    password = unicodedata.normalize("NFKC", opzioni["password"])
    if not password:
        raise ValueError(t("scrivi la password da mettere, nelle opzioni a destra",
                           "type the password to add, in the options on the right"))
    if password != unicodedata.normalize("NFKC", opzioni["ripeti"]):
        raise ValueError(t("le due password non sono uguali: riscrivile",
                           "the two passwords don't match: type them again"))
    if len(password) > LUNGHEZZA_MASSIMA:
        raise ValueError(t(f"la password è troppo lunga: al massimo {LUNGHEZZA_MASSIMA} caratteri",
                           f"the password is too long: {LUNGHEZZA_MASSIMA} characters at most"))
    creati = []
    for i, f in enumerate(file):
        ctx.controlla()
        with apri_pdf(f) as doc:
            out = nome_libero(f.parent, t(f"{f.stem} (protetto)", f"{f.stem} (protected)"), ".pdf")
            doc.save(out, encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw=password, owner_pw=password)
        ctx.log(t(f"{f.name}: creata la copia con password -> {out.name}",
                  f"{f.name}: created the copy with a password -> {out.name}"))
        creati.append(out)
        ctx.avanzamento(i + 1, len(file))
    return creati


STRUMENTO = Strumento(
    nome=Doppia("Metti password", "Add password"),
    descrizione=Doppia("Crea una copia del PDF che si apre solo con la password",
                       "Creates a copy of the PDF that only opens with the password"),
    estensioni=PDF,
    esegui=esegui,
    opzioni=[
        Opzione("password", "Password", segreto=True),
        Opzione("ripeti", Doppia("Ripeti la password", "Repeat the password"), segreto=True),
    ],
    nota=Doppia("Annota la password: se la dimentichi, la copia protetta non si può più aprire. "
                "Il file originale resta senza password.",
                "Write the password down: if you forget it, the protected copy can't be opened again. "
                "The original file stays without a password."),
)
