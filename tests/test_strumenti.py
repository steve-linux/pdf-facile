"""Ogni strumento provato su file veri, creati al momento."""
import datetime

import docx
import openpyxl
import pymupdf
import pytest
from conftest import CtxProva
from PIL import Image

import strumenti
from comune import Annullato, leggi_pagine, scrivi_pagine
from ocr import ocr_disponibile
from strumenti import (comprimi, dividi, immagini_pdf, numeri_pagina, pdf_excel, pdf_immagini, pdf_testo,
                       pdf_word, proteggi, ricercabile, sblocca, unisci)

serve_ocr = pytest.mark.skipif(not ocr_disponibile(), reason="dati OCR non installati")


def predefinite(modulo, **altre):
    return {o.chiave: o.predefinito for o in modulo.STRUMENTO.opzioni} | altre


def leggi_testo(pdf):
    with pymupdf.open(pdf) as d:
        return [p.get_text() for p in d]


def test_elenco_completo():
    assert len(strumenti.tutti()) == len(strumenti.ORDINE)


# ---------------------------------------------------------------- unisci
def test_unisci_in_ordine(crea_pdf, crea_scansione, ctx):
    a, b, img = crea_pdf("a.pdf", 2), crea_pdf("b.pdf", 1), crea_scansione()
    [out] = unisci.esegui([b, img, a], {}, ctx)
    pagine = leggi_testo(out)
    assert len(pagine) == 4
    assert "pagina 1" in pagine[0] and "pagina 2" in pagine[3]


def test_unisci_dice_quale_file_non_va(crea_pdf, tmp_path, ctx):
    rotto = tmp_path / "rotto.pdf"
    rotto.write_bytes(b"non sono un pdf")
    with pytest.raises(ValueError, match="rotto.pdf"):
        unisci.esegui([crea_pdf(), rotto], {}, ctx)


# ---------------------------------------------------------------- immagini
def test_immagini_pdf_segnala_quelle_saltate(crea_scansione, tmp_path, ctx):
    rotta = tmp_path / "rotta.jpg"
    rotta.write_bytes(b"niente")
    [out] = immagini_pdf.esegui([crea_scansione(), rotta], {}, ctx)
    assert len(leggi_testo(out)) == 1
    assert any("rotta.jpg" in a for a in ctx.avvisi)


def test_tiff_con_piu_pagine(tmp_path, ctx):
    f = tmp_path / "fax.tif"
    pagine = [Image.new("RGB", (300, 400), c) for c in ("red", "green", "blue")]
    pagine[0].save(f, save_all=True, append_images=pagine[1:])
    [out] = immagini_pdf.esegui([f], {}, ctx)
    assert len(leggi_testo(out)) == 3


def test_png_trasparente_e_16_bit(tmp_path, ctx):
    a, b = tmp_path / "a.png", tmp_path / "b.png"
    Image.new("RGBA", (50, 80), (0, 0, 0, 0)).save(a)
    Image.new("I;16", (50, 80), 20000).save(b)
    [out] = immagini_pdf.esegui([a, b], {}, ctx)
    with pymupdf.open(out) as d:
        centro = [p.get_pixmap().pixel(297, 421)[0] for p in d]
    assert centro[0] == 255
    assert 60 < centro[1] < 100  # 20000 su 65535, circa 78 su 255


def test_pdf_in_immagini(crea_pdf, ctx):
    [cartella] = pdf_immagini.esegui([crea_pdf()], predefinite(pdf_immagini, pagine="1,3"), ctx)
    assert sorted(f.name for f in cartella.iterdir()) == ["prova - pagina 1.jpg", "prova - pagina 3.jpg"]


@pytest.mark.parametrize("modulo, extra", [(pdf_immagini, {}), (dividi, {"tagli": [1, 2]})])
def test_se_fermato_non_lascia_cartelle_a_meta(crea_pdf, tmp_path, modulo, extra):
    f = crea_pdf()
    with pytest.raises(Annullato):
        modulo.esegui([f], predefinite(modulo, **extra), CtxProva(ferma_dopo=2))
    assert [p.name for p in tmp_path.iterdir()] == ["prova.pdf"]


# ---------------------------------------------------------------- pagine
def test_scrivi_pagine():
    assert scrivi_pagine([0, 1, 2, 6]) == "1-3, 7" and scrivi_pagine([6, 0, 1]) == "7, 1-2" and scrivi_pagine([]) == ""
    for testo in ("1-3, 7", "10, 9, 1-4"):
        assert scrivi_pagine(leggi_pagine(testo, 12)) == testo


def test_estrai_nell_ordine_voluto(crea_pdf, ctx):
    [out] = dividi.esegui([crea_pdf(pagine=5)], {"pagine": [4, 1, 2]}, ctx)
    assert [t.split()[-1] for t in leggi_testo(out)] == ["5", "2", "3"]
    assert out.name == "prova (pagine 5, 2-3).pdf"
    [out] = dividi.esegui([crea_pdf(pagine=5)], {"pagine": [3]}, ctx)
    assert out.name == "prova (pagina 4).pdf"


def test_estrai_con_elenco_lunghissimo(crea_pdf, ctx):
    [out] = dividi.esegui([crea_pdf(pagine=200)], {"pagine": list(range(0, 200, 2))}, ctx)
    assert len(leggi_testo(out)) == 100 and len(out.name) < 80


def test_dividi_dove_si_taglia(crea_pdf, ctx):
    [cartella] = dividi.esegui([crea_pdf(pagine=6)], {"tagli": [5, 2]}, ctx)
    trovati = {f.name: [t.split()[-1] for t in leggi_testo(f)] for f in cartella.iterdir()}
    assert cartella.name == "prova - diviso" and trovati == {
        "prova - 1 (pagine 1-2).pdf": ["1", "2"], "prova - 2 (pagine 3-5).pdf": ["3", "4", "5"],
        "prova - 3 (pagina 6).pdf": ["6"]}


def test_dividi_una_per_pagina(crea_pdf, ctx):
    [cartella] = dividi.esegui([crea_pdf(pagine=10)], {"tagli": list(range(1, 10))}, ctx)
    nomi = sorted(f.name for f in cartella.iterdir())
    assert len(nomi) == 10 and nomi[0] == "prova - pagina 01.pdf" and nomi[9] == "prova - pagina 10.pdf"


@pytest.mark.parametrize("rotazione", [0, 90, 180, 270])
def test_numeri_in_basso_anche_se_ruotata(crea_pdf, ctx, rotazione):
    [out] = numeri_pagina.esegui([crea_pdf(rotazione=rotazione)], predefinite(numeri_pagina), ctx)
    with pymupdf.open(out) as d:
        for n, p in enumerate(d, 1):
            trovati = p.search_for(f"Pagina {n} di 3")
            assert trovati
            r = trovati[0] * p.rotation_matrix
            assert r.y0 > p.rect.height - 50 and abs((r.x0 + r.x1) / 2 - p.rect.width / 2) < 5


def test_numeri_con_contenuto_ridimensionato(tmp_path, ctx):
    """Alcuni programmi lasciano una scala attiva a fine pagina."""
    doc = pymupdf.open()
    p = doc.new_page()
    p.insert_text((72, 72), "ciao")
    xref = p.get_contents()[0]
    doc.update_stream(xref, b"0.24 0 0 0.24 0 0 cm\n" + doc.xref_stream(xref))
    f = tmp_path / "scala.pdf"
    doc.save(f)
    [out] = numeri_pagina.esegui([f], predefinite(numeri_pagina), ctx)
    with pymupdf.open(out) as d:
        r = d[0].search_for("Pagina 1 di 1")[0]
        assert r.y0 > 780 and r.height > 8


@pytest.mark.parametrize("scritto, atteso", [("", [0, 1, 2, 3]), ("2-", [1, 2, 3]), ("-2", [0, 1]), ("3,1", [2, 0])])
def test_leggi_pagine(scritto, atteso):
    assert leggi_pagine(scritto, 4) == atteso


@pytest.mark.parametrize("scritto", ["0", "5", "3-2", "a", ",", "-"])
def test_leggi_pagine_sbagliate(scritto):
    with pytest.raises(ValueError):
        leggi_pagine(scritto, 4)


# ---------------------------------------------------------------- comprimi
def test_comprimi(tmp_path, ctx):
    import os
    im = Image.frombytes("RGB", (1500, 2000), os.urandom(9_000_000))
    img = tmp_path / "foto.jpg"
    im.save(img, quality=95)
    doc = pymupdf.open()
    doc.new_page().insert_image((0, 0, 595, 842), filename=img)
    f = tmp_path / "grande.pdf"
    doc.save(f)
    [out] = comprimi.esegui([f], predefinite(comprimi), ctx)
    assert out.stat().st_size < f.stat().st_size * 0.8


def test_comprimi_gia_leggero(crea_pdf, tmp_path, ctx):
    f = crea_pdf(garbage=4, deflate=True, clean=True, use_objstms=1)
    assert comprimi.esegui([f], predefinite(comprimi), ctx) == []
    assert len(list(tmp_path.iterdir())) == 1


# ---------------------------------------------------------------- word
def test_word(crea_pdf, ctx):
    [out] = pdf_word.esegui([crea_pdf()], {}, ctx)
    assert "testo della pagina 2" in "\n".join(p.text for p in docx.Document(out).paragraphs)


def test_word_pdf_con_restrizioni(crea_pdf, ctx):
    """Si apre senza password ma è cifrato (password solo del proprietario)."""
    f = crea_pdf(encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="segreta")
    [out] = pdf_word.esegui([f], {}, ctx)
    assert "pagina 1" in "\n".join(p.text for p in docx.Document(out).paragraphs)


def test_pdf_con_password(crea_pdf, ctx):
    f = crea_pdf(encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="x", user_pw="y")
    with pytest.raises(ValueError, match="password"):
        pdf_word.esegui([f], {}, ctx)


@serve_ocr
def test_word_da_foto(crea_scansione, ctx):
    [out] = pdf_word.esegui([crea_scansione()], {}, ctx)
    assert "Fattura numero 42" in "\n".join(p.text for p in docx.Document(out).paragraphs)


# ---------------------------------------------------------------- testo
def leggi_txt(f):
    assert f.suffix == ".txt"
    return f.read_text(encoding="utf-8-sig")


def test_testo_da_pdf_senza_ocr(crea_pdf, ctx, monkeypatch):
    monkeypatch.setattr(pdf_testo, "ocr", lambda pagina: pytest.fail("l'OCR non serve"))
    [out] = pdf_testo.esegui([crea_pdf()], {}, ctx)
    assert leggi_txt(out) == "\n\n".join(f"Questo è il testo della pagina {n}" for n in (1, 2, 3)) + "\n"
    assert out.read_bytes().startswith(b"\xef\xbb\xbf")  # Blocco note riconosce gli accenti


@pytest.mark.parametrize("rotazione", [0, 90, 180, 270])
def test_testo_celle_sulla_stessa_riga(tmp_path, ctx, rotazione):
    doc = pymupdf.open()
    p = doc.new_page()
    for i, (voce, importo) in enumerate([("Affitto", "1.200,50"), ("Totale", "1.300,00")]):
        p.insert_text((72, 100 + i * 20), voce)
        p.insert_text((250, 100 + i * 20), importo)
    p.set_rotation(rotazione)
    f = tmp_path / "conti.pdf"
    doc.save(f)
    [out] = pdf_testo.esegui([f], {}, ctx)
    assert leggi_txt(out) == "Affitto\t1.200,50\nTotale\t1.300,00\n"


def test_testo_non_sovrascrive(crea_pdf, tmp_path, ctx):
    (tmp_path / "prova.txt").write_text("appunti miei")
    [out] = pdf_testo.esegui([crea_pdf()], {}, ctx)
    assert out.name == "prova (2).txt"
    assert (tmp_path / "prova.txt").read_text() == "appunti miei"


def test_testo_pagina_vuota(tmp_path, ctx):
    doc = pymupdf.open()
    doc.new_page()
    f = tmp_path / "vuoto.pdf"
    doc.save(f)
    with pytest.raises(ValueError, match="non ho trovato testo"):
        pdf_testo.esegui([f], {}, ctx)
    assert not (tmp_path / "vuoto.txt").exists()


def test_testo_senza_ocr_installato(crea_pdf, crea_scansione, tmp_path, ctx, monkeypatch):
    monkeypatch.setattr(pdf_testo, "ocr_disponibile", lambda: False)
    img = crea_scansione()
    with pytest.raises(ValueError, match="OCR"):
        pdf_testo.esegui([img], {}, ctx)
    [misto] = unisci.esegui([crea_pdf(pagine=1), img], {}, ctx)
    [out] = pdf_testo.esegui([misto], {}, ctx)
    assert "pagina 1" in leggi_txt(out)
    assert any("pagine 2 non lette" in a for a in ctx.avvisi)


@serve_ocr
def test_testo_da_foto_e_pdf_misto(crea_pdf, crea_scansione, ctx):
    img = crea_scansione()
    [out] = pdf_testo.esegui([img], {}, ctx)
    assert "Fattura numero 42" in leggi_txt(out)
    [misto] = unisci.esegui([crea_pdf(pagine=1), img], {}, ctx)
    [out] = pdf_testo.esegui([misto], {}, ctx)
    testo = leggi_txt(out)
    assert testo.index("testo della pagina 1") < testo.index("Fattura numero 42")


def test_testo_parole_ocr_sempre_separate():
    """L'OCR può dare parole che quasi si toccano: lo spazio va messo comunque."""
    pagina = pymupdf.open().new_page()
    pagina.insert_text((72, 100), "numero")
    pagina.insert_text((72 + pymupdf.get_text_length("numero"), 100), "42", fontname="tibo")
    assert pdf_testo._testo(pagina, da_ocr=True) == "numero 42"
    assert pdf_testo._testo(pagina) == "numero42"


@serve_ocr
@pytest.mark.parametrize("sfondo, colore", [("#2b2b2b", "#d0d0d0"), ("black", "white"), ("#14326e", "white")])
def test_testo_da_schermata_scura(crea_scansione, ctx, sfondo, colore):
    """Scritte chiare su fondo scuro, con un pulsante chiaro in mezzo."""
    f = crea_scansione(sfondo=sfondo, colore=colore)
    pulsante = Image.open(crea_scansione("pulsante.png", righe=("Conferma ordine",))).crop((60, 140, 1000, 320))
    with Image.open(f) as im:
        im.paste(pulsante, (60, 700))
        im.save(f)
    [out] = pdf_testo.esegui([f], {}, ctx)
    testo = leggi_txt(out)
    for frase in ("Fattura numero 42", "Totale da pagare entro marzo", "Conferma ordine"):
        assert frase in testo


@serve_ocr
@pytest.mark.parametrize("rotazione", [0, 90, 270])
def test_testo_schermata_scura_in_pagina_ruotata(crea_scansione, tmp_path, ctx, rotazione):
    doc = pymupdf.open()
    p = doc.new_page()
    p.insert_image((150, 60, 450, 480), filename=crea_scansione(sfondo="black", colore="white"), rotate=rotazione)
    p.set_rotation(rotazione)
    f = tmp_path / "ruotata.pdf"
    doc.save(f)
    [out] = pdf_testo.esegui([f], {}, ctx)
    assert "Fattura numero 42" in leggi_txt(out)


# ---------------------------------------------------------------- excel
@pytest.mark.parametrize("scritto, atteso", [
    ("1.234,56", 1234.56), ("-12", -12), ("15%", 0.15), ("10 EUR", 10), ("€ 1.500,00", 1500.0),
    ("- 5,50 €", -5.5), ("31/12/2026", datetime.datetime(2026, 12, 31)), ("00123", "00123"), ("", None),
    ("10 20 30", "10 20 30"),                        # tre numeri, non 102030
    ("2025 2026", "2025 2026"),
    ("1234567890123456", "1234567890123456"),        # Excel perderebbe le ultime cifre
])
def test_in_numero(scritto, atteso):
    assert pdf_excel.in_numero(scritto) == atteso


def test_excel_tabella(tmp_path, ctx):
    doc = pymupdf.open()
    p = doc.new_page()
    righe = [("Voce", "Importo"), ("Affitto", "1.200,50"), ("=1+1", "15%")]
    for i in range(4):
        p.draw_line((72, 72 + i * 24), (372, 72 + i * 24))
    for x in (72, 222, 372):
        p.draw_line((x, 72), (x, 144))
    for i, r in enumerate(righe):
        for j, t in enumerate(r):
            p.insert_text((78 + j * 150, 88 + i * 24), t)
    f = tmp_path / "tab.pdf"
    doc.save(f)
    [out] = pdf_excel.esegui([f], {}, ctx)
    foglio = openpyxl.load_workbook(out)["Pagina 1"]
    assert foglio["B2"].value == 1200.5
    assert foglio["B3"].value == 0.15
    assert foglio["A3"].value == "=1+1" and foglio["A3"].data_type == "s"  # testo, non formula


def test_excel_senza_tabelle_e_caratteri_strani(crea_pdf, ctx, monkeypatch):
    f = crea_pdf(pagine=1)
    vero = pymupdf.Page.get_text
    monkeypatch.setattr(pymupdf.Page, "get_text",
                        lambda self, *a, **k: "ciao\x02mondo\n" if not a and not k else vero(self, *a, **k))
    [out] = pdf_excel.esegui([f], {}, ctx)
    assert openpyxl.load_workbook(out)["Testo"]["A1"].value == "ciaomondo"


# ---------------------------------------------------------------- ricercabile

def test_ricercabile_con_il_testo_non_chiede_l_ocr(crea_pdf, ctx, monkeypatch):
    # la versione web scarica l'OCR solo se c'è una scansione da leggere
    monkeypatch.setattr(ricercabile, "ocr_disponibile", lambda: False)
    assert ricercabile.esegui([crea_pdf()], {}, ctx) == []
    assert "ha già il testo" in ctx.messaggi[-1]


def test_ricercabile_senza_ocr_lo_dice(crea_scansione, ctx, monkeypatch):
    monkeypatch.setattr(ricercabile, "ocr_disponibile", lambda: False)
    with pytest.raises(ValueError, match="OCR non è installato"):
        ricercabile.esegui([crea_scansione()], {}, ctx)

@serve_ocr
@pytest.mark.parametrize("rotazione", [0, 90])
def test_ricercabile(crea_scansione, tmp_path, ctx, rotazione):
    img = crea_scansione(righe=("Fattura numero 42", "Perché la città è bella"))
    doc = pymupdf.open()
    p = doc.new_page()
    p.insert_image(p.rect, filename=img, rotate=rotazione)
    p.set_rotation(rotazione)
    f = tmp_path / "scan.pdf"
    doc.save(f)
    [out] = ricercabile.esegui([f], {}, ctx)
    trovato = leggi_testo(out)[0]
    assert "Fattura numero 42" in trovato and "Perché la città è bella" in trovato
    assert out.stat().st_size < f.stat().st_size + 150_000  # il font non va incluso tutto


# ---------------------------------------------------------------- password
AES = pymupdf.PDF_ENCRYPT_AES_256


@pytest.mark.parametrize("password", ["Segreta1", "perché è così €", " con spazi ", "x" * 40])
def test_metti_e_togli_password(crea_pdf, ctx, password):
    f = crea_pdf()
    originale = f.read_bytes()
    [protetto] = proteggi.esegui([f], {"password": password, "ripeti": password}, ctx)
    with pymupdf.open(protetto) as d:
        assert d.needs_pass and "256-bit AES" in (d.authenticate(password) and d.metadata["encryption"])
    byte_protetti = protetto.read_bytes()
    [libero] = sblocca.esegui([protetto], {"password": password}, ctx)
    with pymupdf.open(libero) as d:
        assert not d.needs_pass and not d.metadata["encryption"]
    assert leggi_testo(libero) == leggi_testo(f)
    assert f.read_bytes() == originale and protetto.read_bytes() == byte_protetti
    assert not any(password in m for m in ctx.messaggi + ctx.avvisi)


@pytest.mark.parametrize("password, ripeti, motivo", [
    ("", "", "scrivi la password"),
    ("Segreta1", "Segreta2", "non sono uguali"),
    ("Segreta1" * 6, "Segreta1" * 6, "troppo lunga"),
])
def test_password_da_mettere_non_valida(crea_pdf, tmp_path, ctx, password, ripeti, motivo):
    with pytest.raises(ValueError, match=motivo) as errore:
        proteggi.esegui([crea_pdf()], {"password": password, "ripeti": ripeti}, ctx)
    assert "Segreta" not in str(errore.value)
    assert len(list(tmp_path.iterdir())) == 1


def test_accenti_scritti_in_due_modi(crea_pdf, ctx):
    """'è' può essere un carattere solo o 'e' più accento: la password è la stessa."""
    composta, scomposta = "caff\u00e8", "caffe\u0300"
    [out] = proteggi.esegui([crea_pdf()], {"password": scomposta, "ripeti": composta}, ctx)
    assert sblocca.esegui([out], {"password": composta}, ctx)
    assert sblocca.esegui([out], {"password": scomposta}, ctx)


@pytest.mark.parametrize("password, motivo", [("", "scrivi la password"), ("Sbagliata9", "non è giusta")])
def test_togli_password_senza_quella_giusta(crea_pdf, tmp_path, ctx, password, motivo):
    f = crea_pdf(encryption=AES, user_pw="giusta", owner_pw="altra")
    with pytest.raises(ValueError, match=motivo) as errore:
        sblocca.esegui([f], {"password": password}, ctx)
    assert "Sbagliata9" not in str(errore.value)
    assert len(list(tmp_path.iterdir())) == 1


def test_togli_password_a_file_che_non_ne_ha(crea_pdf, tmp_path, ctx):
    assert sblocca.esegui([crea_pdf()], {"password": "x"}, ctx) == []
    assert len(list(tmp_path.iterdir())) == 1


def test_togli_limitazioni_solo_con_password_del_proprietario(crea_pdf, ctx):
    f = crea_pdf(encryption=AES, owner_pw="capo")
    with pytest.raises(ValueError):
        sblocca.esegui([f], {"password": "altra"}, ctx)
    [out] = sblocca.esegui([f], {"password": "capo"}, ctx)
    with pymupdf.open(out) as d:
        assert not d.metadata["encryption"]


def test_file_gia_protetto_indica_lo_strumento_giusto(crea_pdf, ctx):
    f = crea_pdf(encryption=AES, user_pw="y", owner_pw="x")
    with pytest.raises(ValueError, match="Togli password"):
        proteggi.esegui([f], {"password": "a", "ripeti": "a"}, ctx)
