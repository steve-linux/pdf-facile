"""Organizza, firma, filigrana, ritaglia, ripara e Markdown: il lavoro, senza la finestra."""
import re

import pymupdf
import pytest
from conftest import CtxProva
from PIL import Image, ImageDraw

import lingua
from strumenti import filigrana, firma, organizza, pdf_markdown, ripara, ritaglia
from strumenti.ritaglia import INTERA

ROTAZIONI = pytest.mark.parametrize("rotazione", [0, 90, 180, 270])
SCRITTA = {"tipo": "scritta", "testo": "Mario Rossi", "stile": "Corsivo", "colore": "Blu"}


def filigrana_con(**altre):
    return {**{o.chiave: o.predefinito for o in filigrana.STRUMENTO.opzioni}, **{"testo": "BOZZA", "logo": "", "pagine": ""},
            **altre}


def leggi(pdf):
    with pymupdf.open(pdf) as d:
        return [p.get_text().strip() for p in d]


def scuro(pagina, tieni=lambda r, g, b: min(r, g, b) < 200):
    """Il riquadro con i segni di quel colore, in parti della pagina come la si vede."""
    pix = pagina.get_pixmap(dpi=72, alpha=False)
    im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    punti = [(i % pix.width, i // pix.width) for i, c in enumerate(zip(*[iter(im.tobytes())] * 3)) if tieni(*c)]
    if not punti:
        return None
    xs, ys = zip(*punti)
    return min(xs) / pix.width, min(ys) / pix.height, max(xs) / pix.width, max(ys) / pix.height


@pytest.fixture
def pagina_strana(tmp_path):
    """Un foglio vuoto ruotato, con l'origine che non è nell'angolo."""
    def crea(rotazione):
        doc = pymupdf.open()
        p = doc.new_page(width=400, height=600)
        p.set_mediabox(pymupdf.Rect(50, 30, 450, 630))
        p.set_rotation(rotazione)
        doc.save(tmp_path / "strana.pdf")
        return tmp_path / "strana.pdf"
    return crea


# ---------------------------------------------------------------- organizza
def test_organizza_sposta_ed_elimina(crea_pdf, ctx):
    f = crea_pdf(pagine=5)
    [out] = organizza.esegui([f], {"pagine": [4, 0, 2]}, ctx)
    assert out.name == "prova (organizzato).pdf"
    assert [t[-1] for t in leggi(out)] == ["5", "1", "3"] and len(leggi(f)) == 5


# ---------------------------------------------------------------- ritaglia
@ROTAZIONI
def test_ritaglia_come_si_vede(pagina_strana, ctx, rotazione):
    f = pagina_strana(rotazione)
    with pymupdf.open(f) as d:  # un quadrato nel quarto in alto a sinistra di quello che si vede
        p = d[0]
        zona = pymupdf.Rect(0, 0, p.rect.width / 2, p.rect.height / 2) * p.derotation_matrix
        larga, alta = p.rect.width, p.rect.height
        p.set_rotation(0)
        p.draw_rect(zona, color=None, fill=(0, 0, 0))
        p.set_rotation(rotazione)
        d.saveIncr()
    [out] = ritaglia.esegui([f], {"riquadri": [[0, 0, .5, .5]]}, ctx)
    with pymupdf.open(out) as d:
        assert (round(d[0].rect.width), round(d[0].rect.height)) == (larga / 2, alta / 2)
        x0, y0, x1, y1 = scuro(d[0])
        assert x0 < .02 and y0 < .02 and x1 > .98 and y1 > .98


def test_ritaglia_solo_le_pagine_scelte(crea_pdf, ctx):
    [out] = ritaglia.esegui([crea_pdf()], {"riquadri": [INTERA, [.1, .1, .9, .9], INTERA]}, ctx)
    with pymupdf.open(out) as d:
        assert d[1].rect.width < d[0].rect.width == d[2].rect.width


def test_margini_bianchi(crea_pdf):
    with pymupdf.open(crea_pdf(pagine=1)) as d:
        x0, y0, x1, y1 = ritaglia.cornice(d[0])
        assert .05 < x0 < .13 and .05 < y0 < .13 and .3 < x1 < .7 and .11 < y1 < .2
        d.new_page()
        assert ritaglia.cornice(d[1]) is None  # pagina bianca


# ---------------------------------------------------------------- firma
@ROTAZIONI
def test_firma_dove_la_si_mette(pagina_strana, ctx, rotazione):
    area = [.5, .7, .8, .8]
    [out] = firma.esegui([pagina_strana(rotazione)], {
        "firme": [{"tipo": "scritta", "testo": "Mario Rossi", "stile": "Stampatello", "colore": "Nero"}],
        "posti": [{"firma": 0, "pagina": 0, "area": area}]}, ctx)
    assert out.name == "strana (firmato).pdf"
    with pymupdf.open(out) as d:
        x0, y0, x1, y1 = scuro(d[0])
        assert x0 >= .49 and y0 >= .69 and x1 <= .81 and y1 <= .81
        assert d[0].rotation == rotazione


def test_firme_disegnate_scritte_e_da_foto(tmp_path):
    from io import BytesIO

    foto = Image.new("RGB", (600, 300), (225, 222, 210))
    ImageDraw.Draw(foto).line((100, 200, 300, 80, 500, 200), fill=(20, 30, 120), width=10)
    foto.save(tmp_path / "foto.jpg")
    disegno = {"tipo": "disegno", "tratti": [[[.1, .1], [.3, .2], [.5, .1]], [[.6, .1]]], "colore": "Nero"}
    for f in (disegno, SCRITTA, {"tipo": "immagine", "file": str(tmp_path / "foto.jpg"), "carta": True}):
        dati, rapporto = firma.immagine(f, 300)
        im = Image.open(BytesIO(dati))
        assert im.mode == "RGBA" and im.getchannel("A").getextrema()[0] == 0 and 0 < rapporto < 1  # il foglio è trasparente


@pytest.mark.parametrize("quale, motivo", [
    ({"tipo": "disegno", "tratti": [], "colore": "Nero"}, "disegna prima"),
    ({**SCRITTA, "testo": "  "}, "scrivi il testo"), ({**SCRITTA, "testo": "Женя 中"}, "prova con Stampatello")])
def test_firma_che_manca(quale, motivo):
    with pytest.raises(ValueError, match=motivo):
        firma.immagine(quale, 300)


# ---------------------------------------------------------------- filigrana
@ROTAZIONI
def test_filigrana_dove_si_vuole(pagina_strana, ctx, rotazione):
    posizione = next(p for p in filigrana.POSIZIONI if str(p) == "In basso a destra")
    [out] = filigrana.esegui([pagina_strana(rotazione)], filigrana_con(
        posizione=posizione, direzione="Diritta", misura="Piccola", colore="Rosso", forza="Forte"), ctx)
    with pymupdf.open(out) as d:
        assert "BOZZA" in d[0].get_text()
        x0, y0, x1, y1 = scuro(d[0], lambda r, g, b: r > g + 40)
        assert x0 > .5 and y0 > .8 and x1 < 1 and y1 < 1 and (x1 - x0) * d[0].rect.width > (y1 - y0) * d[0].rect.height


def test_filigrana_con_logo_solo_su_alcune(crea_pdf, tmp_path, ctx):
    logo = Image.new("RGBA", (200, 100), (0, 0, 0, 0))
    ImageDraw.Draw(logo).ellipse((0, 0, 199, 99), fill=(200, 0, 0, 255))
    logo.save(tmp_path / "logo.png")
    [out] = filigrana.esegui([crea_pdf()], filigrana_con(testo="", logo=str(tmp_path / "logo.png"), pagine="2-"), ctx)
    with pymupdf.open(out) as d:
        assert [bool(scuro(p, lambda r, g, b: r > g + 20)) for p in d] == [False, True, True]


def test_filigrana_vuota(crea_pdf, ctx):
    with pytest.raises(ValueError, match="scrivi il testo"):
        filigrana.esegui([crea_pdf()], filigrana_con(testo=" "), ctx)


# ---------------------------------------------------------------- ripara
def test_ripara_file_tagliato(crea_pdf, tmp_path, ctx):
    dati = crea_pdf(pagine=6).read_bytes()
    rotto = tmp_path / "rotto.pdf"
    rotto.write_bytes(dati[:int(len(dati) * .8)])
    [out] = ripara.esegui([rotto], {}, ctx)
    assert out.name == "rotto (riparato).pdf" and rotto.read_bytes() == dati[:int(len(dati) * .8)]
    rimaste = [t for t in leggi(out) if t]
    assert rimaste and all(t.startswith("Questo è il testo") for t in rimaste)
    with pymupdf.open(out) as d:
        assert not d.is_repaired


def test_ripara_dice_se_era_sano(crea_pdf, ctx):
    [out] = ripara.esegui([crea_pdf()], {}, ctx)
    assert len(leggi(out)) == 3 and "non ho trovato danni" in " ".join(ctx.avvisi)


@pytest.mark.parametrize("dati, motivo", [(b"", "vuoto"), (b"ciao " * 500, "non ho trovato pagine"), (bytes(5000), "vuoto")])
def test_ripara_quello_che_non_si_puo(tmp_path, ctx, dati, motivo):
    f = tmp_path / "x.pdf"
    f.write_bytes(dati)
    with pytest.raises(ValueError, match=motivo):
        ripara.esegui([f], {}, ctx)
    assert list(tmp_path.iterdir()) == [f]


def test_ripara_non_toglie_la_password(crea_pdf, ctx):
    f = crea_pdf(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="Segreta1", owner_pw="Segreta1")
    with pytest.raises(ValueError, match="password"):
        ripara.esegui([f], {}, ctx)


# ---------------------------------------------------------------- Markdown
@pytest.fixture
def relazione(tmp_path):
    doc = pymupdf.open()
    p = doc.new_page()
    p.insert_text((72, 80), "Relazione annuale", fontsize=26)
    p.insert_text((72, 120), "Le vendite", fontsize=18)
    p.insert_text((72, 145), "Il testo normale con un asterisco * dentro.", fontsize=11)
    p.insert_text((72, 159), "Questa riga continua il paragrafo.", fontsize=11)
    for i, voce in enumerate(("primo punto", "secondo punto")):
        p.insert_text((72, 190 + i * 16), f"• {voce}", fontsize=11)
    for r in range(4):
        p.draw_line((72, 250 + r * 20), (372, 250 + r * 20))
    for c in range(3):
        p.draw_line((72 + c * 150, 250), (72 + c * 150, 310))
    for r, riga in enumerate((("Mese", "Totale"), ("Marzo", "120"), ("Aprile", "95"))):
        for c, cella in enumerate(riga):
            p.insert_text((78 + c * 150, 264 + r * 20), cella, fontsize=11)
    p.insert_text((72, 350), "Il nostro sito", fontsize=11)
    p.insert_link({"kind": pymupdf.LINK_URI, "from": pymupdf.Rect(70, 338, 145, 354), "uri": "https://example.com/"})
    doc.save(tmp_path / "relazione.pdf")
    return tmp_path / "relazione.pdf"


def in_markdown(f, ctx, immagini=pdf_markdown.SOLO_TESTO):
    [out] = pdf_markdown.esegui([f], {"immagini": immagini}, ctx)
    file = out / "prova.md" if out.is_dir() else out
    return out, file.read_text(encoding="utf-8")


def test_markdown(relazione, ctx):
    out, md = in_markdown(relazione, ctx)
    assert out.name == "relazione.md"
    assert md.startswith("# Relazione annuale\n\n## Le vendite\n\n")
    assert r"asterisco \* dentro. Questa riga continua il paragrafo." in md.replace("\n", " ")
    assert "- primo punto\n- secondo punto\n" in md
    assert re.search(r"\| Mese +\| Totale +\|\n\|[ :-]+\|[ :-]+\|\n\| Marzo +\| 120 +\|\n\| Aprile +\| 95 +\|", md)
    assert "[Il nostro sito](https://example.com/)" in md


def test_markdown_cerca_tabelle_solo_dove_serve(crea_pdf, relazione):
    """È la parte più lenta: su una pagina con sole cornici si salta."""
    with pymupdf.open(crea_pdf(pagine=1)) as d:
        for x in range(0, 300, 30):
            d[0].draw_rect((x, 200, x + 20, 220))
        assert not pdf_markdown._griglia(d[0])
    with pymupdf.open(relazione) as d:
        assert len(pdf_markdown._griglia(d[0])) == 7  # quattro righe e tre colonne


def test_markdown_da_foto(crea_scansione, tmp_path, ctx):
    pdf = tmp_path / "foto.pdf"
    with pymupdf.open(crea_scansione()) as im:
        pdf.write_bytes(im.convert_to_pdf())
    assert "Fattura numero 42" in in_markdown(pdf, ctx)[1]


def test_markdown_con_immagini(crea_pdf, tmp_path, ctx):
    f = crea_pdf(pagine=1)
    Image.new("RGB", (300, 200), "red").save(tmp_path / "rosso.png")
    with pymupdf.open(f) as d:
        d[0].insert_image((72, 200, 372, 400), filename=tmp_path / "rosso.png")
        d.saveIncr()
    out, md = in_markdown(f, ctx, pdf_markdown.CON_IMMAGINI)
    percorso = re.search(r"!\[[^]]*]\(<?([^)>]+)>?\)", md)[1].replace("%20", " ")
    assert (out / percorso).exists()


def test_messaggi_in_inglese(crea_pdf, tmp_path):
    lingua.imposta("en")
    f, c = crea_pdf(), CtxProva()
    nomi = [m.esegui([f], o, c)[0].name for m, o in (
        (organizza, {"pagine": [1]}), (ritaglia, {"riquadri": [[0, 0, .5, .5]] * 3}), (ripara, {}),
        (filigrana, filigrana_con()), (firma, {"firme": [SCRITTA], "posti": [{"firma": 0, "pagina": 0, "area": [0, 0, .3, .1]}]}))]
    assert nomi == [f"prova ({x}).pdf" for x in ("organized", "cropped", "repaired", "watermark", "signed")]
