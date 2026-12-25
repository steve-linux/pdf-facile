"""Controlla che nel pacchetto ci sia davvero tutto, usando i suoi componenti.

Le prove automatiche mettono prova_pacchetto.exe nella cartella installata e lo
avviano: prova_pacchetto.exe CARTELLA [--senza-rete]
"""
import socket
import sys
from pathlib import Path

import docx
import openpyxl
import pymupdf
from PIL import Image

import ocr
import strumenti
from comune import apri_pdf
from strumenti.correggi_testo import Documento
from strumenti.firma import STILI
from strumenti.ripara import esegui as ripara


class Ctx:
    def __init__(self):
        self.avvisi = []

    def log(self, testo):
        print("   ", testo)

    def avviso(self, testo):
        self.avvisi.append(testo)

    def avanzamento(self, fatto, totale):
        pass

    def controlla(self):
        pass


def usa(nome, *file, **scelte):
    """Usa uno strumento (opzioni predefinite, salvo scelte); restituisce il primo file creato."""
    print(f"- {nome}: {', '.join(f.name for f in file)}", flush=True)
    s = strumenti.importlib.import_module(f"strumenti.{nome}").STRUMENTO
    ctx = Ctx()
    creati = s.esegui(list(file), {o.chiave: o.predefinito for o in s.opzioni} | scelte, ctx)
    assert creati and not ctx.avvisi, ctx.avvisi or "nessun file creato"
    return Path(creati[0])


def rete_bloccata():
    try:
        socket.create_connection(("github.com", 443), timeout=5).close()
    except OSError:
        return True
    return False


def main():
    cartella = Path(sys.argv[1])
    cartella.mkdir(parents=True, exist_ok=True)
    assert getattr(sys, "frozen", False), "va provato il pacchetto, non i sorgenti"
    if "--senza-rete" in sys.argv:
        assert rete_bloccata(), "la rete doveva essere bloccata"
        print("Rete bloccata: il resto funziona senza internet")

    print(f"{len(strumenti.tutti())} strumenti presenti")
    assert ocr.cv2 is not None, "manca OpenCV"
    for lingua in ("ita", "eng"):
        assert (ocr.TESSDATA / f"{lingua}.traineddata").exists(), f"mancano i dati OCR: {lingua}"

    # un PDF con una tabella e la sua "scansione"
    doc = pymupdf.open()
    pagina = doc.new_page()
    pagina.insert_text((72, 80), "Fattura numero 42 da pagare entro marzo", fontsize=16)
    for r, riga in enumerate([("Voce", "Importo"), ("Carta", "120"), ("Penne", "35")]):
        for c, testo in enumerate(riga):
            cella = pymupdf.Rect(72 + c * 150, 120 + r * 30, 222 + c * 150, 150 + r * 30)
            pagina.draw_rect(cella)
            pagina.insert_text((cella.x0 + 8, cella.y1 - 10), testo, fontsize=14)
    pdf = cartella / "tabella.pdf"
    doc.save(pdf)
    scansione = cartella / "scansione.png"
    pagina.get_pixmap(dpi=200).save(scansione)
    heic = cartella / "foto.heic"
    with Image.open(scansione) as im:
        im.convert("RGB").save(heic)

    word = docx.Document(usa("pdf_word", scansione))
    testo = "\n".join(p.text for p in word.paragraphs)
    assert "Fattura" in testo and "marzo" in testo, f"OCR non riuscito: {testo!r}"

    foglio = openpyxl.load_workbook(usa("pdf_excel", pdf)).active
    valori = [v for riga in foglio.iter_rows(values_only=True) for v in riga]
    assert 120 in valori and 35 in valori, valori

    unito = usa("unisci", pdf, heic)
    with apri_pdf(unito) as d:
        assert len(d) == 2

    with apri_pdf(usa("ricercabile", usa("immagini_pdf", scansione))) as d:
        assert d[0].search_for("Fattura"), "testo non trovato nel PDF ricercabile"

    testo = usa("pdf_testo", scansione).read_text(encoding="utf-8-sig")
    assert "Fattura" in testo, testo

    protetto = usa("proteggi", pdf, password="prova", ripeti="prova")
    with pymupdf.open(protetto) as d:
        assert d.needs_pass
    with apri_pdf(usa("sblocca", protetto, password="prova")) as d:
        assert "Fattura" in d[0].get_text()

    with apri_pdf(usa("organizza", unito, pagine=[1])) as d:
        assert len(d) == 1
    with apri_pdf(usa("ritaglia", pdf, riquadri=[[0, 0, 1, .5]])) as d:
        assert d[0].rect.height < 500
    with apri_pdf(usa("filigrana", pdf)) as d:
        assert "BOZZA" in d[0].get_text()
    with apri_pdf(usa("oscura", pdf, posti=[{"pagina": 0, "area": [0, 0, 1, 1]}])) as d:
        assert not d[0].get_text().strip(), d[0].get_text()
    segno = {"tipo": "testo", "testo": "Aggiunto", "misura": 12, "colore": "Nero"}
    with apri_pdf(usa("aggiungi", pdf, posti=[{"segno": segno, "pagina": 0, "area": [.1, .9, .3, .92]}])) as d:
        assert "Aggiunto" in d[0].get_text()
    modulo = cartella / "modulo.pdf"
    with pymupdf.open() as d:
        campo = pymupdf.Widget()
        campo.field_type, campo.field_name, campo.rect = pymupdf.PDF_WIDGET_TYPE_TEXT, "nome", pymupdf.Rect(72, 72, 300, 92)
        d.new_page().add_widget(campo)
        d.save(modulo)
    with apri_pdf(usa("moduli", modulo, valori={"nome": "Mario Rossi"})) as d:
        assert next(d[0].widgets()).field_value == "Mario Rossi"
    for stile in STILI:  # ognuno ha il suo carattere
        firma = {"tipo": "scritta", "testo": "Mario Rossi", "stile": stile, "colore": "Blu"}
        usa("firma", pdf, firme=[firma], posti=[{"firma": 0, "pagina": 0, "area": [.6, .8, .9, .9]}])
    testo = usa("pdf_markdown", pdf).read_text(encoding="utf-8")
    assert "| Carta" in testo, testo
    rotto = cartella / "rotto.pdf"
    rotto.write_bytes(b"xx" + unito.read_bytes()[:-200])
    ctx = Ctx()  # qui gli avvisi ci devono essere
    with apri_pdf(ripara([rotto], {}, ctx)[0]) as d:
        assert len(d) == 2

    print("- correggi_testo: tabella.pdf", flush=True)
    d = Documento(pdf)
    riga = next(r for r in d.leggi(0)[0] if "marzo" in r.testo)
    d.correggi(0, riga, riga.testo.replace("marzo", "aprile"))
    with apri_pdf(d.salva()) as corretto:
        testo = corretto[0].get_text()
        assert "aprile" in testo and "marzo" not in testo, testo
    d.chiudi()

    from tkinterdnd2 import TkinterDnD
    TkinterDnD.Tk().destroy()  # trascinare i file nella finestra
    print("Pacchetto completo")


if __name__ == "__main__":
    main()
