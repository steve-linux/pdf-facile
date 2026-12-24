"""La versione inglese."""
import datetime
import sys

import openpyxl
import pymupdf
import pytest

import lingua
import strumenti
from lingua import Doppia
from strumenti import numeri_pagina, pdf_excel
from strumenti.pdf_excel import GIORNO_PRIMA, MESE_PRIMA, in_numero, ordine_date


@pytest.fixture
def inglese():
    lingua.imposta("en")


def test_ogni_strumento_ha_le_due_lingue():
    for s in strumenti.tutti():
        testi = [s.nome, s.descrizione, s.nota, s.dopo]
        for o in s.opzioni:
            testi += [o.etichetta, o.aiuto]
            assert not o.scelte or o.predefinito in o.scelte
        for testo in filter(None, testi):
            assert isinstance(testo, Doppia) or testo == "Password", testo


def test_la_scelta_inglese_arriva_allo_strumento_come_quella_italiana(inglese):
    for s in strumenti.tutti():
        for o in s.opzioni:
            for scelta in o.scelte or []:
                assert o.valore(lingua.mostra(scelta)) == scelta


@pytest.mark.skipif(sys.platform == "win32", reason="su Windows la lingua non sta nelle variabili")
@pytest.mark.parametrize("ambiente, attesa", [
    ({"LANG": "it_IT.UTF-8"}, "it"), ({"LANG": "it_CH.UTF-8"}, "it"), ({"LANG": "en_US.UTF-8"}, "en"),
    ({"LANG": "de_DE.UTF-8"}, "en"), ({"LANG": "en_US.UTF-8", "LANGUAGE": "it:en"}, "it"),
    ({"LANG": "it_IT.UTF-8", "LC_ALL": "en_GB.UTF-8"}, "en"), ({"LANG": "C.UTF-8"}, "it"), ({}, "it")])
def test_lingua_del_sistema(monkeypatch, ambiente, attesa):
    for nome in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE"):
        monkeypatch.delenv(nome, raising=False)
    for nome, valore in ambiente.items():
        monkeypatch.setenv(nome, valore)
    assert lingua.del_sistema() == attesa


def test_scelta_rovinata_o_non_salvabile(monkeypatch, tmp_path):
    f = tmp_path / "lingua.txt"
    monkeypatch.setattr(lingua, "_file", lambda: f)
    f.write_bytes(b"\xff\xfe")
    assert lingua.iniziale() == lingua.del_sistema()
    (tmp_path / "file").write_text("")
    monkeypatch.setattr(lingua, "_file", lambda: tmp_path / "file" / "lingua.txt")
    lingua.imposta("en", ricorda=True)
    assert lingua.attuale() == "en"


@pytest.mark.parametrize("testo, atteso", [
    ("1,234.56", 1234.56), ("$1,234.56", 1234.56), ("£80.00", 80.0), ("12.5%", 0.125), ("1,234", 1234), ("-3.5", -3.5),
    ("1.234,56", 1234.56), ("12,50 €", 12.5), ("00123", "00123"), ("12,34,56", "12,34,56"), ("Total", "Total")])
def test_numeri_inglesi(inglese, testo, atteso):
    assert in_numero(testo) == atteso


def test_numeri_italiani_invariati():
    assert in_numero("1,234.56") == "1,234.56" and in_numero("$5") == "$5" and in_numero("1.234") == 1234


def test_date_inglesi(inglese):
    assert ordine_date("05/03/2026 and 25/03/2026") == GIORNO_PRIMA
    assert ordine_date("05/03/2026 and 03/25/2026") == MESE_PRIMA
    assert ordine_date("05/03/2026") is None and ordine_date("25/03/2026 03/25/2026") is None
    assert in_numero("03/05/2026", MESE_PRIMA) == datetime.datetime(2026, 3, 5)
    assert in_numero("03/05/2026", None) == "03/05/2026"


def test_excel_inglese(inglese, tmp_path, ctx):
    doc = pymupdf.open()
    p = doc.new_page()
    for r, riga in enumerate([("Date", "Amount"), ("03/05/2026", "1,250.00"), ("03/25/2026", "80.50")]):
        for c, testo in enumerate(riga):
            cella = pymupdf.Rect(72 + c * 150, 120 + r * 30, 222 + c * 150, 150 + r * 30)
            p.draw_rect(cella)
            p.insert_text((cella.x0 + 8, cella.y1 - 10), testo)
    doc.save(tmp_path / "bill.pdf")
    foglio = openpyxl.load_workbook(pdf_excel.STRUMENTO.esegui([tmp_path / "bill.pdf"], {}, ctx)[0]).active
    assert foglio.title == "Page 1"
    assert foglio["A2"].value == datetime.datetime(2026, 3, 5) and foglio["A2"].number_format == MESE_PRIMA
    assert foglio["B2"].value == 1250 and foglio["B3"].value == 80.5


def test_numeri_di_pagina_in_inglese(inglese, crea_pdf, ctx):
    opzioni = {o.chiave: str(o.predefinito) for o in numeri_pagina.STRUMENTO.opzioni}
    creato, = numeri_pagina.STRUMENTO.esegui([crea_pdf()], opzioni, ctx)
    assert creato.name == "prova (numbered).pdf"
    with pymupdf.open(creato) as doc:
        assert "Page 2 of 3" in doc[1].get_text()
