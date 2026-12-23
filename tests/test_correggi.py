"""Correggi testo: il motore su PDF veri e la schermata guidata dal test."""
import re

import pymupdf
import pytest
from conftest import FONT
from PIL import Image, ImageChops

import caratteri
from strumenti.correggi_testo import Documento, NonSiPuo
from test_finestra import apri, finestra, leggi_scritte  # noqa: F401


@pytest.fixture
def documento(tmp_path):
    """Crea un PDF con la funzione data e lo apre."""
    aperti = []

    def crea(disegna, **salva):
        doc = pymupdf.open()
        disegna(doc.new_page())
        f = tmp_path / "prova.pdf"
        doc.save(f, **salva)
        aperti.append(Documento(f))
        return aperti[-1]
    yield crea
    for d in aperti:
        d.chiudi()


@pytest.fixture
def senza_caratteri_di_sistema(monkeypatch):
    monkeypatch.setattr(caratteri, "di_sistema", lambda: {})
    caratteri.installato.cache_clear()
    yield
    caratteri.installato.cache_clear()


def riga(d, contiene, n=0):
    return next(r for r in d.leggi(n)[0] if contiene in r.testo)


def cambia(d, vecchio, nuovo, n=0):
    r = riga(d, vecchio, n)
    return d.correggi(n, r, r.testo.replace(vecchio, nuovo))


def salvato(d):
    return pymupdf.open(d.salva())


def immagine(pagina):
    p = pagina.get_pixmap(dpi=100, alpha=False)
    return Image.frombytes("RGB", (p.width, p.height), p.samples)


def righe_vicine(p):
    p.insert_text((72, 100), "Il contratto parte il 12 marzo 2026 a Roma", fontsize=12, color=(0.8, 0, 0))
    p.insert_text((72, 111), "Àgjpq riga molto vicina sotto", fontsize=12)
    p.insert_text((72, 89), "Riga molto vicina sopra gjpqy", fontsize=12)


def test_il_testo_vecchio_non_c_e_piu(documento):
    d = documento(righe_vicine)
    originale = d.file.read_bytes()
    assert cambia(d, "12 marzo", "7 aprile") == []
    with salvato(d) as s:
        testo = s[0].get_text()
        assert "Il contratto parte il" in testo and "marzo" not in testo and "7 aprile" in testo.replace("\n", " ")
        assert "Àgjpq riga molto vicina sotto" in testo and "Riga molto vicina sopra gjpqy" in testo
        for x in range(1, s.xref_length()):  # nemmeno nascosto dentro il file
            if s.xref_is_stream(x):
                assert b"marzo" not in s.xref_stream(x) and "marzo".encode().hex().encode() not in s.xref_stream(x)
        nuova = [t for b in s[0].get_text("dict")["blocks"] for l in b["lines"] for t in l["spans"] if "7" in t["text"]][0]
        assert nuova["color"] == 0xCC0000 and nuova["size"] == pytest.approx(12, abs=0.1)
        assert nuova["origin"][1] == pytest.approx(100, abs=0.1)
    assert d.file.read_bytes() == originale


@pytest.mark.parametrize("rotazione", [0, 90, 180, 270])
def test_cambia_solo_la_riga_anche_se_ruotata(documento, rotazione):
    def disegna(p):
        righe_vicine(p)
        p.draw_rect(pymupdf.Rect(60, 70, 400, 130), fill=(1, 1, 0.8), color=(0, 0, 1), overlay=False)
        p.set_cropbox(pymupdf.Rect(20, 30, 500, 700))
        p.set_rotation(rotazione)
    d = documento(disegna)
    prima = immagine(d.doc[0])
    zona = riga(d, "marzo").rettangolo
    cambia(d, "marzo", "luglio")
    with salvato(d) as s:
        assert s[0].rotation == rotazione
        box = ImageChops.difference(prima, immagine(s[0])).getbbox()
        assert box, "non è cambiato niente"
        zona = (zona * s[0].rotation_matrix * pymupdf.Matrix(100 / 72, 100 / 72)) + (-3, -3, 3, 3)
        assert pymupdf.Rect(box) in zona


@pytest.mark.parametrize("giro", [90, 180, 270])
def test_testo_scritto_in_verticale(documento, giro):
    d = documento(lambda p: p.insert_text((300, 400), "Totale da pagare 100 euro", rotate=giro))
    r = riga(d, "Totale")
    cambia(d, "100", "2500")
    nuova = riga(d, "2500")
    assert nuova.direzione == r.direzione and nuova.testo == "Totale da pagare 2500 euro"
    assert nuova.x0 == pytest.approx(r.x0, abs=0.1) and nuova.base == pytest.approx(r.base, abs=0.1)


def test_allineamenti(documento):
    def disegna(p):
        f = pymupdf.Font("helv")
        for i, t in enumerate(("1.250,00", "80,00", "31.330,00")):
            p.insert_text((400 - f.text_length(t, 11), 200 + i * 20), t)
        p.insert_text(((p.rect.width - f.text_length("Titolo al centro", 20)) / 2, 80), "Titolo al centro", fontsize=20)
        p.insert_text((72, 300), "Nome: Anna")
        p.insert_text((72, 320), "Via: Roma")
    d = documento(disegna)
    centro = riga(d, "Titolo").x0 + riga(d, "Titolo").x1
    cambia(d, "80,00", "1.180,50")
    cambia(d, "al centro", "molto più lungo")
    cambia(d, "Anna", "Maria Antonietta")
    assert riga(d, "1.180,50").x1 == pytest.approx(400, abs=0.2)
    assert riga(d, "Titolo").x0 + riga(d, "Titolo").x1 == pytest.approx(centro, abs=0.5)
    assert riga(d, "Maria Antonietta").x0 == pytest.approx(72, abs=0.2)


def test_colonne_senza_bordi(documento):
    def disegna(p):
        for i, (a, b) in enumerate((("Tinteggiatura", "1.250,00"), ("Pulizia finale", "80,00"), ("Totale", "1.330,00"))):
            p.insert_text((72, 100 + i * 20), a)
            p.insert_text((150, 100 + i * 20), b)
    d = documento(disegna)
    cambia(d, "Pulizia finale", "Pulizia")
    assert riga(d, "Pulizia").testo == "Pulizia" and riga(d, "80,00").x0 == pytest.approx(150, abs=0.2)


def test_il_resto_della_riga_non_si_sposta(documento):
    d = documento(righe_vicine)
    fine = riga(d, "marzo").parole[-1].x0
    cambia(d, "marzo", "marxo")
    assert riga(d, "marxo").parole[-1].x0 == pytest.approx(fine, abs=0.1)
    cambia(d, "contratto", "patto")
    assert riga(d, "patto").testo == "Il patto parte il 12 marxo 2026 a Roma"


def test_numero_di_pagina_a_destra(documento):
    def disegna(p):
        p.insert_text((72, 100), "Una riga qualunque che arriva fino in fondo, o quasi, al margine del foglio")
        p.insert_text((505, 800), "1/1")
    d = documento(disegna)
    fine = riga(d, "1/1").x1
    assert cambia(d, "1/1", "pagina 1 di 20") == []
    assert riga(d, "di 20").x1 == pytest.approx(fine, abs=0.2)


def test_troppo_lungo(documento):
    def disegna(p):
        for x in (72, 172, 272):
            p.draw_line((x, 90), (x, 110))
        p.insert_text((76, 104), "Penne blu")
        p.insert_text((176, 104), "Quaderni")
    d = documento(disegna)
    with pytest.raises(NonSiPuo, match="troppo lungo"):
        cambia(d, "Penne blu", "Penne blu a sfera con cappuccio e ricambi")
    assert riga(d, "Penne").testo == "Penne blu" and not d.fatte
    avvisi = cambia(d, "Penne blu", "Penne blu a sfera xyz w")
    assert "più piccolo" in avvisi[0] and riga(d, "sfera").x1 < 172


def test_annulla(documento):
    d = documento(righe_vicine)
    prima = immagine(d.doc[0])
    cambia(d, "marzo", "luglio")
    cambia(d, "Roma", "Milano")
    assert d.annulla() == 0
    assert "luglio 2026 a Roma" in riga(d, "luglio").testo
    d.annulla()
    assert ImageChops.difference(prima, immagine(d.doc[0])).getbbox() is None
    cambia(d, "marzo", "maggio")
    with salvato(d) as s:
        assert "maggio" in s[0].get_text() and "luglio" not in s[0].get_text()


def test_togliere_parole(documento):
    d = documento(righe_vicine)
    cambia(d, " a Roma", "")
    assert riga(d, "contratto").testo == "Il contratto parte il 12 marzo 2026"
    r = riga(d, "sopra")
    d.correggi(0, r, "  ")
    assert not [r for r in d.leggi(0)[0] if "sopra" in r.testo]


def test_restano_collegamenti_e_moduli(documento):
    def disegna(p):
        righe_vicine(p)
        p.insert_link({"kind": pymupdf.LINK_URI, "from": pymupdf.Rect(70, 88, 300, 104), "uri": "https://example.org"})
        w = pymupdf.Widget()
        w.rect, w.field_type, w.field_name = pymupdf.Rect(72, 200, 200, 220), pymupdf.PDF_WIDGET_TYPE_TEXT, "campo"
        w.field_value = "scritto nel modulo"
        p.add_widget(w)
    d = documento(disegna)
    assert not [r for r in d.leggi(0)[0] if "modulo" in r.testo]
    cambia(d, "marzo", "luglio")
    with salvato(d) as s:
        assert [c["uri"] for c in s[0].get_links()] == ["https://example.org"]
        assert [w.field_value for w in s[0].widgets()] == ["scritto nel modulo"]


@pytest.mark.skipif(FONT is None, reason="nessun carattere di sistema")
def test_carattere_ridotto_senza_tabella(documento, senza_caratteri_di_sistema):
    """I programmi mettono nel PDF solo le lettere usate: quelle si riusano, le altre si cercano altrove."""
    def disegna(p):
        p.insert_font("F9", fontfile=str(FONT))
        p.insert_text((72, 100), "Consegna il 12 marzo", fontname="F9")
        p.parent.subset_fonts()
    d = documento(disegna)
    nome = riga(d, "marzo").parole[0].principale.stile[0]
    assert cambia(d, "12", "21") == []
    assert riga(d, "21").parole[2].principale.stile[0].replace(" ", "") == nome.replace(" ", "")
    avvisi = cambia(d, "marzo", "WXYZ")
    assert bool(avvisi) != ("Arial" in nome)  # per Arial ce n'è uno uguale già incluso
    # corretto due volte: le parole restano intere
    cambia(d, "WXYZ", "giugno")
    assert riga(d, "giugno").testo == "Consegna il 21 giugno"


def crea_otf(file):
    """Un carattere OpenType (CFF) in cui ogni lettera è un rettangolo pieno."""
    from fontTools.fontBuilder import FontBuilder
    from fontTools.pens.t2CharStringPen import T2CharStringPen

    lettere = {ord(c): f"uni{ord(c):04X}" for c in "0123456789Romaz, "}
    nomi = [".notdef", *lettere.values()]
    disegni = {}
    for nome in nomi:
        penna = T2CharStringPen(600, None)
        if nome != "uni0020":
            penna.moveTo((50, 0))
            for punto in ((550, 0), (550, 700), (50, 700)):
                penna.lineTo(punto)
            penna.closePath()
        disegni[nome] = penna.getCharString()
    f = FontBuilder(1000, isTTF=False)
    f.setupGlyphOrder(nomi)
    f.setupCharacterMap(lettere)
    f.setupCFF("Prova-Bold", {"FullName": "Prova Bold"}, disegni, {})
    f.setupHorizontalMetrics({n: (600, 0) for n in nomi})
    f.setupHorizontalHeader(ascent=800, descent=-200)
    f.setupNameTable({"familyName": "Prova", "styleName": "Bold"})
    f.setupOS2(sTypoAscender=800, sTypoDescender=-200, usWinAscent=800, usWinDescent=200)
    f.setupPost()
    f.save(file)


def test_lettera_svuotata_nel_carattere_opentype(documento, tmp_path, senza_caratteri_di_sistema):
    """Il 9 non è usato nel PDF: nel carattere ridotto c'è ancora, ma senza disegno. Non deve sparire."""
    crea_otf(tmp_path / "prova.otf")

    def disegna(p):
        p.insert_font("F9", fontfile=str(tmp_path / "prova.otf"))
        p.insert_text((72, 100), "Roma, 12 marzo 2025", fontname="F9", fontsize=20)
        p.parent.subset_fonts()
    d = documento(disegna)
    assert d.doc[0].get_fonts()[0][1] in ("otf", "cff")
    assert cambia(d, "12", "15") == []  # il 5 c'è: si usa il carattere originale
    assert "simile" in cambia(d, "15", "19")[0]
    r = riga(d, "19")
    zona = r.rettangolo_parola(1)
    meta = (zona.x0 + zona.x1) / 2
    with salvato(d) as s:
        assert "19" in s[0].get_text()
        for x0, x1 in ((zona.x0, meta), (meta, zona.x1)):  # l'1 e il 9 si vedono tutti e due
            assert not s[0].get_pixmap(clip=(x0, zona.y0, x1, zona.y1), dpi=150).is_unicolor


@pytest.mark.skipif(FONT is None, reason="nessun carattere di sistema")
def test_carattere_del_computer_alleggerito(documento):
    d = documento(lambda p: (p.insert_font("F9", fontfile=str(FONT)), p.insert_text((72, 100), "Ciao", fontname="F9"),
                             p.parent.subset_fonts()))
    assert cambia(d, "Ciao", "Però ŁWXYZ") == []
    vista = immagine(d.doc[0])
    with salvato(d) as s:
        assert ImageChops.difference(vista, immagine(s[0])).getbbox() is None
        assert "Però ŁWXYZ" in s[0].get_text()  # con uno spazio normale, o la ricerca non lo trova
    assert next(d.file.parent.glob("*(corretto)*")).stat().st_size < 100_000


def test_lettere_impossibili(documento):
    d = documento(righe_vicine)
    with pytest.raises(NonSiPuo, match="carattere adatto"):
        cambia(d, "marzo", "\U00013000")


def test_scansione_ricercabile_non_si_tocca(documento):
    d = documento(lambda p: p.insert_text((72, 100), "letto con OCR", render_mode=3))
    righe, invisibile, _ = d.leggi(0)
    assert righe == [] and invisibile


def test_non_sovrascrive(documento):
    d = documento(righe_vicine)
    cambia(d, "marzo", "luglio")
    assert [d.salva().name, d.salva().name] == ["prova (corretto).pdf", "prova (corretto) (2).pdf"]


def test_nomi_dei_caratteri():
    uguali = ["ABCDEF+Arial-BoldMT", "Arial,Bold", "Arial Bold"]
    assert len({caratteri.chiave(n) for n in uguali}) == 1
    assert caratteri.chiave("TimesNewRomanPSMT") == caratteri.chiave("TimesNewRoman") == "timesnewroman"
    assert caratteri.chiave("TimesNewRomanPS-BoldItalicMT") == "timesnewromanbolditalic"


# ---------------------------------------------------------------- schermata
class Clic:
    state = 0

    def __init__(self, s, vecchio):
        r = riga(s.documento, vecchio, s.numero)
        i = [p.testo for p in r.parole].index(vecchio)
        q = r.rettangolo_parola(i) * s.sulla_tela
        self.x, self.y = (q.x0 + q.x1) / 2, (q.y0 + q.y1) / 2


def scrivi_al_posto(s, vecchio, nuovo):
    s.clic(Clic(s, vecchio))
    assert s.scritto.selection_get() == vecchio
    s.scritto.delete("sel.first", "sel.last")
    s.scritto.insert("insert", nuovo)


def apri_correggi(a, f):
    a.iniziali = [f]
    apri(a, "Correggi testo")
    return a.schermata


@pytest.mark.parametrize("rotazione", [0, 90])
def test_clic_riscrivi_salva(finestra, crea_pdf, rotazione):  # noqa: F811
    s = apri_correggi(finestra, crea_pdf(rotazione=rotazione))
    assert str(s.pulsante_salva.cget("state")) == "disabled"
    s.vai(1)
    scrivi_al_posto(s, "testo", "contenuto")
    s.applica()
    assert "1 correzione" in leggi_scritte(finestra.azioni) and s.da_salvare
    scrivi_al_posto(s, "2", "due")  # lasciata a metà: Salva la comprende
    s.salva()
    assert "Fatto!" in leggi_scritte(finestra.azioni) and not s.da_salvare
    with pymupdf.open(finestra.creati[0]) as d:
        assert re.sub(r"\s+", " ", d[1].get_text()).strip().startswith("Questo è il")
        assert "contenuto" in d[1].get_text() and "due" in d[1].get_text() and "testo" in d[0].get_text()
    s.annulla()
    assert "2" in riga(s.documento, "contenuto", 1).testo


def test_uscire_senza_salvare_chiede(finestra, crea_pdf, monkeypatch):  # noqa: F811
    import schermata_correggi

    risposte = [False, True]
    monkeypatch.setattr(schermata_correggi.messagebox, "askyesno", lambda *a: risposte.pop(0))
    s = apri_correggi(finestra, crea_pdf())
    scrivi_al_posto(s, "testo", "contenuto")
    s.applica()
    finestra.mostra_home()
    assert finestra.schermata is s
    finestra.mostra_home()
    assert finestra.schermata is None and finestra.strumento is None and not risposte


def test_errori_della_schermata(finestra, crea_pdf, crea_scansione, tmp_path):  # noqa: F811
    from comune import aggiungi_immagine

    rotto = tmp_path / "rotto.pdf"
    rotto.write_bytes(b"x")
    s = apri_correggi(finestra, rotto)
    assert "rotto.pdf" in finestra.avvisi_mostrati[0] and s.documento is None
    doc = pymupdf.open()
    aggiungi_immagine(doc, crea_scansione())
    doc.save(tmp_path / "scansione.pdf")
    s.apri([tmp_path / "scansione.pdf"])
    assert "scansione" in s.guida.cget("text")
    s.apri([crea_pdf()])
    scrivi_al_posto(s, "testo", "x" * 200)
    s.applica()
    assert "troppo lungo" in s.messaggio.cget("text") and s.scelta and not s.da_salvare
    s.lascia_riga()
    assert s.scelta is None
