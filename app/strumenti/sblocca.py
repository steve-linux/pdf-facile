"""Crea una copia senza password di un PDF, se la password è quella giusta."""
import unicodedata

import pymupdf

from comune import PDF, apri_pdf, nome_libero
from strumenti import Opzione, Strumento

PROPRIETARIO = 4  # risposta di authenticate: password del proprietario


def autentica(doc, password):
    """Prova la password com'è scritta, poi con gli accenti nella forma standard."""
    return doc.authenticate(password) or doc.authenticate(unicodedata.normalize("NFKC", password))


def esegui(file, opzioni, ctx):
    password = opzioni["password"]
    creati = []
    for i, f in enumerate(file):
        ctx.controlla()
        with apri_pdf(f, protetto=True) as doc:
            chiede_password = bool(doc.needs_pass)
            if not chiede_password and not doc.metadata.get("encryption"):
                ctx.log(f"{f.name}: non ha nessuna password")
            else:
                if not password:
                    raise ValueError("scrivi la password del file, nelle opzioni a destra")
                esito = autentica(doc, password)
                if not esito:
                    raise ValueError("la password non è giusta (attenzione a maiuscole e minuscole)")
                if not chiede_password and not esito & PROPRIETARIO:
                    raise ValueError("per togliere le limitazioni serve la password del proprietario")
                out = nome_libero(f.parent, f"{f.stem} (senza password)", ".pdf")
                doc.save(out, encryption=pymupdf.PDF_ENCRYPT_NONE)
                ctx.log(f"{f.name}: creata la copia senza password -> {out.name}")
                creati.append(out)
        ctx.avanzamento(i + 1, len(file))
    return creati


STRUMENTO = Strumento(
    nome="Togli password",
    descrizione="Crea una copia senza password, se conosci quella giusta",
    estensioni=PDF,
    esegui=esegui,
    opzioni=[Opzione("password", "Password del file", segreto=True)],
    nota="Serve la password giusta: il programma non può indovinarla. "
         "Se aggiungi più file, devono avere tutti la stessa password.",
)
