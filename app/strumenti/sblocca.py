"""Crea una copia senza password di un PDF, se la password è quella giusta."""
import unicodedata

import pymupdf

from comune import PDF, apri_pdf, nome_libero
from lingua import Doppia, t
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
                ctx.log(t(f"{f.name}: non ha nessuna password", f"{f.name}: has no password"))
            else:
                if not password:
                    raise ValueError(t("scrivi la password del file, nelle opzioni a destra",
                                       "type the file's password, in the options on the right"))
                esito = autentica(doc, password)
                if not esito:
                    raise ValueError(t("la password non è giusta (attenzione a maiuscole e minuscole)",
                                       "the password is wrong (check upper and lower case)"))
                if not chiede_password and not esito & PROPRIETARIO:
                    raise ValueError(t("per togliere le limitazioni serve la password del proprietario",
                                       "to remove the restrictions you need the owner password"))
                out = nome_libero(f.parent, t(f"{f.stem} (senza password)", f"{f.stem} (no password)"), ".pdf")
                doc.save(out, encryption=pymupdf.PDF_ENCRYPT_NONE)
                ctx.log(t(f"{f.name}: creata la copia senza password -> {out.name}",
                          f"{f.name}: created the copy without a password -> {out.name}"))
                creati.append(out)
        ctx.avanzamento(i + 1, len(file))
    return creati


STRUMENTO = Strumento(
    nome=Doppia("Togli password", "Remove password"),
    descrizione=Doppia("Crea una copia senza password, se conosci quella giusta",
                       "Creates a copy without the password, if you know it"),
    estensioni=PDF,
    esegui=esegui,
    opzioni=[Opzione("password", Doppia("Password del file", "File password"), segreto=True)],
    nota=Doppia("Serve la password giusta: il programma non può indovinarla. "
                "Se aggiungi più file, devono avere tutti la stessa password.",
                "You need the right password: the program can't guess it. "
                "If you add several files, they must all have the same password."),
)
