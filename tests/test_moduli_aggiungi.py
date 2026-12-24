"""Compila moduli e Aggiungi testo e foto: il lavoro, senza la finestra."""
import pymupdf
import pytest
from conftest import CtxProva
from PIL import Image

from strumenti import aggiungi, moduli

ROTAZIONI = pytest.mark.parametrize("rotazione", [0, 90, 180, 270])


# ---------------------------------------------------------------- moduli
def crea_modulo(f, rotazione=0):
    d = pymupdf.open()
    p = d.new_page()

    def campo(tipo, nome, area, **altro):
        w = pymupdf.Widget()
        w.field_type, w.field_name, w.rect = tipo, nome, pymupdf.Rect(area)
        for k, v in altro.items():
            setattr(w, k, v)
        p.add_widget(w)

    campo(7, "nome", (72, 72, 300, 92), field_label="Nome e cognome")
    campo(7, "note", (72, 100, 300, 160), field_flags=1 << 12)
    campo(7, "cf", (72, 170, 300, 190), text_maxlen=16)
    campo(2, "accetto", (72, 200, 90, 218))
    campo(3, "citta", (72, 230, 300, 250), choice_values=["Roma", "Milano"])
    campo(4, "paese", (320, 230, 400, 290), choice_values=[("it", "Italia"), ("fr", "Francia")])
    campo(7, "fisso", (320, 72, 500, 92), field_flags=1, field_value="non si tocca")
    campo(7, "nome", (72, 300, 300, 320))
    # un gruppo di scelte: PyMuPDF non lo sa creare, si montano due caselle sotto lo stesso campo
    campo(2, "a", (72, 260, 90, 278))
    campo(2, "b", (120, 260, 138, 278))
    figli = [w.xref for w in p.widgets() if w.field_name in "ab"]
    padre = d.get_new_xref()
    d.update_object(padre, f"<</FT/Btn/Ff {1 << 15}/T(sesso)/V/Off/Kids[{figli[0]} 0 R {figli[1]} 0 R]>>")
    for x, stato in zip(figli, ("Donna", "Uomo#20x")):
        acceso = d.xref_get_key(x, "AP/N/Yes")[1]
        spento = d.xref_get_key(x, "AP/N/Off")[1]
        d.xref_set_key(x, "AP", f"<</N<</{stato} {acceso}/Off {spento if spento != 'null' else acceso}>>>>")
        for chiave in ("T", "FT", "Ff", "V"):
            d.xref_set_key(x, chiave, "null")
        d.xref_set_key(x, "Parent", f"{padre} 0 R")
        d.xref_set_key(x, "AS", "/Off")
    p.set_rotation(rotazione)
    d.save(f)
    d.close()
    return f


def compila(f, **valori):
    creato, = moduli.STRUMENTO.esegui([f], {"valori": valori}, CtxProva())
    d = pymupdf.open(creato)
    return creato, d, moduli.campi(d)[1]


@ROTAZIONI
def test_campi(tmp_path, rotazione):
    with pymupdf.open(crea_modulo(tmp_path / "modulo.pdf", rotazione)) as d:
        campi, valori = moduli.campi(d)
        nome = campi[0]
        assert nome["etichetta"] == "Nome e cognome" and nome["tipo"] == "testo"
        r = pymupdf.Rect(72, 72, 300, 92) * d[0].rotation_matrix
        w, h = d[0].rect.width, d[0].rect.height
        assert nome["area"] == pytest.approx([r.x0 / w, r.y0 / h, r.x1 / w, r.y1 / h], abs=.01)
    assert "fisso" not in valori and set(valori) == {"nome", "note", "cf", "accetto", "citta", "paese", "sesso"}
    assert [c["stato"] for c in campi if c["tipo"] == "radio"] == ["Donna", "Uomo x"] or \
        [c["stato"] for c in campi if c["tipo"] == "radio"] == ["Donna", "Uomo#20x"]
    assert next(c for c in campi if c["nome"] == "paese")["scelte"] == [["it", "Italia"], ["fr", "Francia"]]


def test_compila_e_si_vede(tmp_path):
    f = crea_modulo(tmp_path / "modulo.pdf")
    prima = f.read_bytes()
    with pymupdf.open(f) as d:
        uomo = [c["stato"] for c in moduli.campi(d)[0] if c["tipo"] == "radio"][1]
    messi = {"nome": "Nicolò D’Àncona", "note": "prima riga\nseconda", "cf": "RSSMRA80A01H501UZZZ", "accetto": "Yes",
             "citta": "Milano", "paese": "fr", "sesso": uomo}
    creato, d, valori = compila(f, **messi)
    assert f.read_bytes() == prima and creato.name == "modulo (compilato).pdf"
    assert valori == {**messi, "cf": "RSSMRA80A01H501U"}
    pagina = d[0]
    assert len(pagina.search_for("Nicolò")) == 2, "i campi con lo stesso nome si riempiono insieme"
    assert pagina.search_for("Milano") and pagina.search_for("seconda") and pagina.search_for("non si tocca")
    accese = [w for w in pagina.widgets() if w.field_type == 5 and d.xref_get_key(w.xref, "AS")[1] != "/Off"]
    assert len(accese) == 1 and accese[0].rect.x0 == pytest.approx(120, abs=2)
    d.close()
    # si riapre e si cambia idea
    _, d, valori = compila(creato, sesso="Donna", accetto="", nome="")
    assert valori["sesso"] == "Donna" and valori["accetto"] == "" and valori["nome"] == "" and valori["citta"] == "Milano"
    assert not d[0].search_for("Nicolò")
    d.close()


@pytest.mark.parametrize("testo", ["Żółć Wałęsa", "Ștefan Țepeș", "Жук", "€ 1.250,00", "l’“uno” – due…"])
def test_lettere_di_altre_lingue(tmp_path, testo):
    f = crea_modulo(tmp_path / "modulo.pdf")
    _, d, valori = compila(f, nome=testo)
    assert valori["nome"] == testo
    pagina = d[0]
    # le lettere sono a metà del campo, intere e non più alte di lui
    pix = pagina.get_pixmap(clip=pymupdf.Rect(76, 60, 290, 104), dpi=144, colorspace=pymupdf.csGRAY)
    im = Image.frombytes("L", (pix.width, pix.height), pix.samples)
    alto, basso = im.point(lambda v: 255 if v < 128 else 0).getbbox()[1::2]
    assert alto >= 22 and basso <= 66 and basso - alto > 12, (alto, basso)
    d.close()


def test_pdf_senza_campi(crea_pdf):
    with pymupdf.open(crea_pdf()) as d:
        assert moduli.campi(d) == ([], {}) and not moduli.speciale(d) and not moduli.calcola(d)


# ---------------------------------------------------------------- aggiungi
def aggiunge(f, *posti):
    creato, = aggiungi.STRUMENTO.esegui([f], {"posti": [{"segno": s, "pagina": n, "area": a} for s, n, a in posti]}, CtxProva())
    return creato


def zona(pagina, area, margine=0):
    w, h = pagina.rect.width, pagina.rect.height
    r = pymupdf.Rect(area[0] * w, area[1] * h, area[2] * w, area[3] * h) + (-margine, -margine, margine, margine)
    pix = pagina.get_pixmap(clip=r, dpi=144)
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


@ROTAZIONI
def test_testo_dritto_al_suo_posto(crea_pdf, rotazione):
    segno = {"tipo": "testo", "testo": "Via Roma 12\n00100 Roma, città", "misura": 12, "colore": "Blu"}
    _, larga, alta = aggiungi.immagine(segno, 2)
    f = crea_pdf(rotazione=rotazione)
    with pymupdf.open(f) as d:
        w, h = d[0].rect.width, d[0].rect.height
    area = [.3, .4, .3 + larga / w, .4 + alta / h]
    creato = aggiunge(f, (segno, 1, area))
    with pymupdf.open(creato) as d:
        assert creato.name == "prova (con aggiunte).pdf"
        assert "Via Roma 12" in d[1].get_text() and "città" in d[1].get_text() and "Via" not in d[0].get_text()
        im = zona(d[1], area)
        assert im.getextrema()[0][0] < 60 and im.getextrema()[2][0] > 120  # blu
        parola = d[1].search_for("Via Roma")[0] * d[1].rotation_matrix
        assert parola.width > parola.height and parola.x0 == pytest.approx(.3 * w, abs=3)
    assert creato.stat().st_size < f.stat().st_size + 40_000


def test_evidenziatore_lascia_leggere(crea_pdf):
    area = [.1, .1, .6, .13]
    creato = aggiunge(crea_pdf(), ({"tipo": "evidenzia", "colore": "Giallo"}, 0, area))
    with pymupdf.open(creato) as d:
        colori = {c for _, c in zona(d[0], area).getcolors(100000)}
        assert (0, 0, 0) in colori, "le lettere devono restare nere"
        assert any(r > 250 and g > 230 and b < 60 for r, g, b in colori)
        assert d[0].get_text() == "Questo è il testo della pagina 1\n"


@pytest.mark.parametrize("tipo", ["spunta", "croce"])
def test_segni(crea_pdf, tipo):
    creato = aggiunge(crea_pdf(), ({"tipo": tipo, "colore": "Nero"}, 0, [.5, .5, .52, .5 + .02 * 595 / 842]))
    with pymupdf.open(creato) as d:
        assert zona(d[0], [.5, .5, .52, .515]).convert("L").getextrema()[0] < 60


def test_immagini(crea_pdf, tmp_path):
    foto, logo = tmp_path / "foto.jpg", tmp_path / "logo.png"
    Image.effect_noise((900, 600), 60).convert("RGB").save(foto, quality=80)
    Image.new("RGBA", (100, 100), (255, 0, 0, 0)).save(logo)
    f = crea_pdf()
    creato = aggiunge(f, ({"tipo": "immagine", "file": str(foto)}, 0, [.2, .4, .6, .4 + .4 * 595 / 842 * 2 / 3]),
                      ({"tipo": "immagine", "file": str(logo)}, 0, [.1, .1, .3, .2]))
    assert creato.stat().st_size < f.stat().st_size + foto.stat().st_size + 30_000
    with pymupdf.open(creato) as d:
        assert len(zona(d[0], [.3, .45, .5, .5]).getcolors(100000)) > 20
        assert "pagina 1" in d[0].get_text() and zona(d[0], [.1, .16, .3, .2]).getextrema()[1][0] == 255


def test_testo_vuoto(crea_pdf):
    with pytest.raises(ValueError, match="scrivi il testo"):
        aggiunge(crea_pdf(), ({"tipo": "testo", "testo": " \n", "misura": 12, "colore": "Nero"}, 0, [0, 0, 1, 1]))


def test_scelte_scritte_nel_campo_padre(tmp_path):
    """Certi programmi le mettono lì, una per elenco: PyMuPDF le legge vuote."""
    f = tmp_path / "padre.pdf"
    with pymupdf.open() as d:
        w = pymupdf.Widget()
        w.field_type, w.field_name, w.rect = pymupdf.PDF_WIDGET_TYPE_LISTBOX, "pianeta", pymupdf.Rect(72, 72, 200, 150)
        w.choice_values, w.field_value = ["Terra", "Marte"], "Terra"
        pagina = d.new_page()
        pagina.add_widget(w)
        x = next(pagina.widgets()).xref
        padre = d.get_new_xref()
        d.update_object(padre, f"<</FT/Ch/T(pianeta)/V(Terra)/Opt[[(Terra)][(Marte)]]/Kids[{x} 0 R]>>")
        for chiave in ("T", "V", "Opt"):
            d.xref_set_key(x, chiave, "null")
        d.xref_set_key(x, "Parent", f"{padre} 0 R")
        d.save(f)
    with pymupdf.open(f) as d:
        trovati, valori = moduli.campi(d)
        assert [c["scelte"] for c in trovati] == [[["Terra", "Terra"], ["Marte", "Marte"]]] and valori == {"pianeta": "Terra"}
        moduli.riempi(d, {"pianeta": "Marte"})
        assert moduli.campi(d)[1] == {"pianeta": "Marte"}
        assert "Marte" in d[0].get_text() and "Terra" in d[0].get_text()
