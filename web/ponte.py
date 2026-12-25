"""Collega gli strumenti di PDF Facile alla pagina web.

Gira dentro il browser, in Pyodide, chiamato da site/app/motore.js. I file dell'utente stanno
in una cartella in memoria: non passano da nessun server.
"""
import gc
import importlib
import json
import logging
import re
import shutil
import sys
import types
import zipfile
from pathlib import Path

import pymupdf

# pdf2docx lo usa solo quando si avvia da riga di comando
sys.modules.setdefault("fire", types.SimpleNamespace(Fire=None))

import ocr  # noqa: E402
import lingua  # noqa: E402
from comune import IMMAGINI, Annullato, apri_come_pdf  # noqa: E402
from lingua import t  # noqa: E402

CON_OCR = {"pdf_word", "pdf_excel", "pdf_testo", "pdf_markdown", "ricercabile"}


def parla(scelta):
    """La lingua la decide la pagina."""
    lingua.imposta(scelta)


def testo_errore(errore):
    if isinstance(errore, MemoryError) or re.search("alloc|out of memory|malloc", str(errore), re.I):
        return t("il file è troppo grande per la memoria di questo dispositivo",
                 "the file is too large for this device's memory")
    # nella pagina le opzioni non stanno sempre a destra
    testo = str(errore) or type(errore).__name__
    return testo.replace("nelle opzioni a destra", "nelle opzioni").replace("in the options on the right", "in the options")


class Contesto:
    """Come quello della finestra (app.py), ma i messaggi vanno alla pagina."""

    def __init__(self, invia):
        self.invia = invia
        self.avvisi = []

    def log(self, testo):
        self.invia("log", testo)

    def avviso(self, testo):
        self.avvisi.append(testo)
        self.log(testo)

    def avanzamento(self, fatto, totale):
        self.invia("avanzamento", fatto / max(totale, 1))

    def controlla(self):
        """Per fermarsi la pagina chiude tutto il motore: qui non c'è niente da controllare."""


class AvanzamentoWord(logging.Handler):
    """pdf2docx dice a che pagina è solo nei suoi messaggi: prima le legge, poi le scrive."""

    def __init__(self, ctx):
        super().__init__(logging.INFO)
        self.ctx, self.scrive = ctx, 0

    def emit(self, record):
        testo = record.getMessage()
        if "[4/4]" in testo:
            self.scrive = 1
        m = re.search(r"\((\d+)/(\d+)\) Page", testo)
        if m:
            self.ctx.avanzamento(self.scrive + int(m[1]) / int(m[2]), 2)


def attiva_heic():
    import pillow_heif

    pillow_heif.register_heif_opener()


def pdf_del_testo(vuoto, letto, altezza):
    """PDF con il testo letto, invisibile, disposto come fa PyMuPDF nel programma per computer.

    Le tabelle si riconoscono dalla posizione delle parole: con quella scelta da Tesseract, che è un po'
    diversa, in Word uscivano righe doppie. vuoto: il PDF di Tesseract, di cui si tiene il carattere
    senza disegno (ogni lettera è larga mezza altezza); letto: le parole con i loro rettangoli, in punti
    dell'immagine; altezza: dell'immagine.
    """
    doc = pymupdf.open("pdf", vuoto)
    pagina = doc[0]
    scala = pagina.rect.height / altezza
    carattere = pagina.get_fonts()[0][4]
    comandi = ["BT", "3 Tr"]

    def scrivi(testo, x0, x1, riga):
        alta = (riga["y1"] - riga["y0"]) * scala
        larga = (x1 - x0) * scala / (len(testo.encode("utf-16-be")) / 2 * 0.5)
        if alta > 0 and larga > 0:
            comandi.append(f"/{carattere} {alta:.4f} Tf {larga / alta * 100:.4f} Tz "
                           f"1 0 0 1 {x0 * scala:.4f} {(altezza - riga['y1'] - 1) * scala:.4f} Tm "
                           f"<{testo.encode('utf-16-be').hex()}> Tj")

    for blocco in letto["blocks"]:
        for paragrafo in blocco.get("paragraphs") or []:
            for riga in paragrafo["lines"]:
                parole = [p for p in riga["words"] if p["text"].strip()]
                for i, p in enumerate(parole):
                    scrivi(p["text"].strip(), p["bbox"]["x0"], p["bbox"]["x1"], riga["bbox"])
                    # niente spazio tra due colonne: sono righe diverse
                    if i < len(parole) - 1 and (parole[i + 1]["bbox"]["x0"] - p["bbox"]["x1"]
                                                < riga["bbox"]["y1"] - riga["bbox"]["y0"]):
                        scrivi(" ", p["bbox"]["x1"], parole[i + 1]["bbox"]["x0"], riga["bbox"])
    comandi.append("ET")
    contenuto = pagina.get_contents()
    doc.update_stream(contenuto[0], "\n".join(comandi).encode())
    for altro in contenuto[1:]:
        doc.update_stream(altro, b" ")
    return doc.tobytes()


def attiva_ocr(leggi):
    """leggi(immagine PGM, dpi) -> [PDF, JSON], quello che Tesseract ha letto."""
    import cv2
    import numpy

    ocr.cv2, ocr.np = cv2, numpy

    def riconosci(pix):
        vuoto, letto = leggi(pymupdf.Pixmap(pymupdf.csGRAY, pix).tobytes("pgm"), ocr.DPI_OCR)
        return pdf_del_testo(vuoto.to_bytes(), json.loads(letto), pix.height)

    ocr.riconosci = riconosci
    ocr.TESSDATA.mkdir(exist_ok=True)
    (ocr.TESSDATA / "ita.traineddata").touch()  # i dati veri li ha Tesseract
    ocr._font_testo = lambda: "/caratteri/LiberationSans-Regular.ttf"  # misure uguali ad Arial


def serve_ocr(chiave, percorso):
    """True se nel file c'è almeno una pagina da leggere con l'OCR."""
    percorso = Path(percorso)
    if chiave not in CON_OCR:
        return False
    if percorso.suffix.lower() in IMMAGINI:
        return True
    da_leggere = ocr.e_scansione
    if chiave in ("pdf_testo", "pdf_markdown"):
        da_leggere = importlib.import_module("strumenti.pdf_testo")._da_leggere
    try:
        with apri_come_pdf(percorso) as doc:
            return any(da_leggere(p) for p in doc)
    except Exception:  # lo spiegherà lo strumento
        return False


def pronto(percorso):
    """Una cartella di risultati diventa un file zip."""
    if not percorso.is_dir():
        return str(percorso)
    out = percorso.with_name(percorso.name + ".zip")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as z:  # PDF e immagini sono già compressi
        for f in sorted(percorso.iterdir()):
            z.write(f, f.name)
            f.unlink()
    percorso.rmdir()  # il nome resta libero se si lavora di nuovo sullo stesso PDF
    return str(out)


def esegui(chiave, percorsi, opzioni, invia):
    """{creati, avvisi, errore} per la pagina."""
    ctx = Contesto(invia)
    registro = logging.getLogger()
    registro.setLevel(logging.INFO)
    ascolta = AvanzamentoWord(ctx)
    if chiave == "pdf_word":
        registro.addHandler(ascolta)
    try:
        strumento = importlib.import_module(f"strumenti.{chiave}").STRUMENTO
        creati = strumento.esegui([Path(p) for p in percorsi], opzioni, ctx)
        return {"creati": [pronto(Path(c)) for c in creati], "avvisi": ctx.avvisi, "errore": None}
    except (Exception, Annullato) as e:
        logging.getLogger("ponte").debug("errore", exc_info=True)
        return {"creati": [], "avvisi": ctx.avvisi, "errore": testo_errore(e)}
    finally:
        registro.removeHandler(ascolta)
        gc.collect()


def pulisci(cartella):
    shutil.rmtree(cartella, ignore_errors=True)


class Correzione:
    """Lo strumento "Correggi testo" visto dalla pagina."""

    def __init__(self):
        self.documento = None

    def apri(self, percorso):
        from strumenti.correggi_testo import Documento

        self.chiudi()
        try:
            nuovo = Documento(Path(percorso))
            if not nuovo.doc.page_count:
                raise ValueError(t("il PDF non ha pagine", "the PDF has no pages"))
        except Exception as e:
            return {"errore": testo_errore(e)}
        self.documento = nuovo
        return {"errore": None, "pagine": nuovo.doc.page_count, "firmato": nuovo.firmato}

    def chiudi(self):
        if self.documento:
            self.documento.chiudi()
            self.documento = None

    def pagina(self, n, larghezza, massimo):
        """La pagina disegnata, larga 'larghezza' punti dello schermo, e dove stanno le parole."""
        pagina = self.documento.doc[n]
        scala = min(larghezza / pagina.rect.width, (massimo / abs(pagina.rect)) ** 0.5)
        pix = pagina.get_pixmap(matrix=pymupdf.Matrix(scala, scala), alpha=False)
        righe, invisibile, _ = self.documento.leggi(n)
        giro = pagina.rotation_matrix * pymupdf.Matrix(scala, scala)
        return {
            "larghezza": pix.width, "altezza": pix.height, "punti": pymupdf.Pixmap(pix, 1).samples,
            "righe": [{"testo": r.testo, "area": list(r.rettangolo * giro),
                       "parole": [{"testo": p.testo, "area": list(r.rettangolo_parola(i) * giro)}
                                  for i, p in enumerate(r.parole)]} for r in righe],
            "scansione": not righe and bool(invisibile or pagina.get_images()),
        }

    def correggi(self, n, indice, nuovo):
        from strumenti.correggi_testo import NonSiPuo

        riga = self.documento.leggi(n)[0][indice]
        try:
            avvisi = self.documento.correggi(n, riga, nuovo)
        except Exception as e:
            # il documento è tornato com'era, ma le righe sono state rilette: si ritrova quella di prima
            righe = self.documento.leggi(n)[0]
            indice = min(range(len(righe)), key=lambda i: abs(righe[i].x0 - riga.x0) + abs(righe[i].base - riga.base)
                         + 1000 * (righe[i].direzione != riga.direzione), default=None)
            return {"errore": str(e) if isinstance(e, NonSiPuo) else t("Non riesco a correggere questo testo.",
                                                                       "I can't edit this text."),
                    "indice": indice, "fatte": len(self.documento.fatte)}
        return {"errore": None, "avvisi": avvisi, "fatte": len(self.documento.fatte)}

    def annulla(self):
        n = self.documento.annulla()
        return {"pagina": n, "fatte": len(self.documento.fatte)}

    def salva(self):
        try:
            return {"errore": None, "creati": [str(self.documento.salva())]}
        except Exception as e:
            return {"errore": testo_errore(e), "creati": []}


correzione = Correzione()


class Rotazione:
    """Gli strumenti che mostrano le pagine, visti dalla pagina web: i PDF aperti, per disegnarli."""

    def __init__(self):
        self.aperti = {}

    def apri(self, percorso):
        from miniature import Pagine

        try:
            self.aperti[percorso] = Pagine(Path(percorso))
        except Exception as e:
            return {"errore": testo_errore(e)}
        pagine = self.aperti[percorso]
        return {"errore": None, "percorso": percorso, "misure": [list(m) for m in pagine.misure],
                "firmato": pagine.doc.get_sigflags() == 3}

    def miniatura(self, percorso, n, lato):
        dati = self.aperti[percorso].miniatura(n, lato).tobytes("jpeg", jpg_quality=80)
        pymupdf.TOOLS.store_shrink(100)  # le immagini grandi delle scansioni non devono restare in memoria
        return dati

    def cornice(self, percorso, n):
        """Per "Ritaglia PDF": quello che resta togliendo i margini bianchi, vuoto se la pagina è vuota."""
        from strumenti.ritaglia import cornice

        try:
            return cornice(self.aperti[percorso].doc[n]) or []
        except Exception:  # pagina rovinata
            return []

    def bianca(self, percorso, n):
        """Per "Organizza pagine": True se sulla pagina non c'è niente."""
        from strumenti.organizza import bianca

        return bianca(self.aperti[percorso].doc[n])

    def anteprima(self, percorso, n, lato, opzioni):
        """La pagina con la filigrana."""
        from strumenti.filigrana import anteprima

        try:
            pix = anteprima(self.aperti[percorso].doc, n, lato, opzioni)
            return {"errore": None, "dati": pix.tobytes("jpeg", jpg_quality=85)}
        except Exception as e:
            return {"errore": testo_errore(e)}

    def firma(self, firma, larga, alta):
        """La firma da sola, trasparente."""
        from strumenti.firma import immagine

        try:
            dati, rapporto = immagine(firma, larga, alta)
            return {"errore": None, "dati": dati, "rapporto": rapporto}
        except Exception as e:
            return {"errore": testo_errore(e)}

    def parole(self, percorso, n):
        """Per "Oscura" e "Aggiungi": dove sono le parole della pagina."""
        from strumenti.oscura import parole

        try:
            return parole(self.aperti[percorso].doc[n])
        except Exception:  # pagina rovinata
            return []

    def cerca(self, percorso, testo):
        """Per "Oscura": dove si trova il testo, in tutte le pagine."""
        from strumenti.oscura import cerca

        trovate = []
        for n in range(len(self.aperti[percorso].doc)):
            try:
                trovate += [{"pagina": n, "area": a} for a in cerca(self.aperti[percorso].doc[n], testo)]
            except Exception:  # pagina rovinata
                continue
        return trovate

    def segno(self, segno, scala):
        """Per "Aggiungi": il segno da solo, trasparente, e quanto è grande in punti."""
        from strumenti.aggiungi import immagine

        try:
            dati, larga, alta = immagine(segno, scala)
            return {"errore": None, "dati": dati, "larga": larga, "alta": alta}
        except Exception as e:
            return {"errore": testo_errore(e)}

    def campi(self, percorso):
        """Per "Compila moduli": i campi e quello che c'è già scritto."""
        from strumenti import moduli

        doc = self.aperti[percorso].doc
        campi, valori = moduli.campi(doc)
        return {"campi": campi, "valori": valori, "speciale": moduli.speciale(doc), "calcola": moduli.calcola(doc)}

    def riempi(self, percorso, valori, pagine):
        """Scrive nella copia aperta, per vedere come viene."""
        from strumenti.moduli import riempi

        try:
            riempi(self.aperti[percorso].doc, valori, pagine)
            return {"errore": None}
        except Exception as e:
            return {"errore": testo_errore(e)}

    def scegli(self, gruppo, testo, totale):
        from strumenti.ruota import scegli_pagine

        try:
            return {"errore": None, "pagine": scegli_pagine(gruppo, testo, totale)}
        except ValueError as e:
            return {"errore": str(e), "pagine": []}

    def chiudi(self):
        """Lascia i PDF aperti e ne restituisce i percorsi."""
        percorsi = list(self.aperti)
        for p in self.aperti.values():
            p.chiudi()
        self.aperti.clear()
        return percorsi


rotazione = Rotazione()
