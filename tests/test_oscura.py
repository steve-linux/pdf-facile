"""Oscura dati riservati: quello che è coperto non deve più essere nel file, in nessuna forma."""
import io

import pymupdf
import pytest
from conftest import CtxProva
from PIL import Image, ImageDraw

from strumenti import oscura

ROTAZIONI = pytest.mark.parametrize("rotazione", [0, 90, 180, 270])


def tutto(pdf):
    """Ogni oggetto e ogni contenuto del file, decompressi."""
    pezzi = [pdf.read_bytes()]
    with pymupdf.open(pdf) as d:
        for x in range(1, d.xref_length()):
            pezzi.append(d.xref_object(x).encode("utf-8", "replace"))
            if d.xref_is_stream(x):
                pezzi.append(d.xref_stream(x) or b"")
    return b"\n".join(pezzi)


def salva(doc, tmp_path):
    f = tmp_path / "prova.pdf"
    doc.save(f)
    doc.close()
    return f


def copri(f, *posti, ctx=None):
    """posti: (pagina, area) con l'area in parti della pagina."""
    creato, = oscura.STRUMENTO.esegui([f], {"posti": [{"pagina": n, "area": list(a)} for n, a in posti]}, ctx or CtxProva())
    return creato


def parti(r, pagina):
    w, h = pagina.rect.width, pagina.rect.height
    return [r[0] / w, r[1] / h, r[2] / w, r[3] / h]


def nero(pagina, area):
    """True se nell'area c'è solo nero."""
    w, h = pagina.rect.width, pagina.rect.height
    r = pymupdf.Rect(area[0] * w, area[1] * h, area[2] * w, area[3] * h) + (1, 1, -1, -1)
    pix = pagina.get_pixmap(clip=r, colorspace=pymupdf.csGRAY, dpi=144)
    return max(pix.samples) < 10


@ROTAZIONI
@pytest.mark.parametrize("ritagliata", [False, True])
def test_solo_la_parola_scelta(tmp_path, rotazione, ritagliata):
    d = pymupdf.open()
    p = d.new_page()
    for i in range(5):  # righe attaccate: quelle vicine devono restare
        p.insert_text((120, 200 + i * 12), f"riga{i} Segreto{i} fine{i}", fontsize=12)
    if ritagliata:
        p.set_cropbox((60, 100, 500, 700))
    p.set_rotation(rotazione)
    area, = oscura.cerca(p, "segreto2")
    creato = copri(salva(d, tmp_path), (0, area))
    with pymupdf.open(creato) as d:
        testo = d[0].get_text().split()
        assert len(testo) == 14 and "Segreto2" not in testo and "Segreto1" in testo and "Segreto3" in testo
        assert nero(d[0], area) and d[0].rotation == rotazione


def test_ricerca(tmp_path):
    d = pymupdf.open()
    p = d.new_page()
    p.insert_text((72, 100), "Nicolò Rossi, condanna di Anna")
    p.insert_text((72, 130), "IBAN IT60 X054 2811 1010 e Nicolò")
    p.insert_text((72, 150), "Rossi")
    assert len(oscura.cerca(p, "nicolo")) == 2
    assert len(oscura.cerca(p, "NICOLO  rossi")) == 3  # la seconda volta è a cavallo di due righe
    assert len(oscura.cerca(p, "anna")) == 1
    assert len(oscura.cerca(p, "IT60X0542811")) == 1
    assert oscura.cerca(p, "  ") == [] and oscura.cerca(p, "Verdi") == []
    assert len(oscura.parole(p)) == 13


def test_scansione_ricercabile(tmp_path):
    """Testo invisibile sopra un'immagine: devono sparire tutti e due, solo dove si copre."""
    im = Image.new("RGB", (1240, 1754), "white")
    penna = ImageDraw.Draw(im)
    for y in (300, 900):
        for x in range(150, 900, 30):
            penna.rectangle((x, y, x + 14, y + 60), fill="black")
    b = io.BytesIO()
    im.save(b, "JPEG", quality=85)
    d = pymupdf.open()
    p = d.new_page(width=595, height=842)
    p.insert_image(p.rect, stream=b.getvalue())
    p.insert_text((72, 170), "Codice segreto", fontsize=24, render_mode=3)
    p.insert_text((72, 458), "Resta qui", fontsize=24, render_mode=3)
    ctx = CtxProva()
    area = [.1, .15, .8, .23]
    creato = copri(salva(d, tmp_path), (0, area), ctx=ctx)
    assert not ctx.avvisi
    with pymupdf.open(creato) as d:
        assert d[0].get_text().split() == ["Resta", "qui"]
        (xref, *_, filtro, _), = d[0].get_images(full=True)
        assert filtro == "DCTDecode"  # non è diventata enorme
        foto = Image.open(io.BytesIO(d.extract_image(xref)["image"])).convert("L")
        assert foto.crop((140, 290, 900, 370)).getextrema()[0] > 200, "sotto il nero si vede ancora"
        assert foto.crop((140, 890, 900, 970)).getextrema()[0] < 50
        assert nero(d[0], area)


def test_firma_trasparente(tmp_path):
    """Il disegno sta nella trasparenza dell'immagine: va cancellata anche quella."""
    im = Image.new("RGBA", (400, 200), (0, 0, 0, 0))
    ImageDraw.Draw(im).line((10, 10, 390, 190), fill=(0, 0, 0, 255), width=12)
    b = io.BytesIO()
    im.save(b, "PNG")
    d = pymupdf.open()
    d.new_page().insert_image(pymupdf.Rect(100, 100, 300, 200), stream=b.getvalue())
    creato = copri(salva(d, tmp_path), (0, [.1, .1, 200 / 595, .3]))
    with pymupdf.open(creato) as d:
        maschera = pymupdf.Pixmap(d, d[0].get_images()[0][1])
        im = Image.frombytes("L", (maschera.width, maschera.height), maschera.samples)
        assert len(set(im.crop((0, 0, 195, 200)).tobytes())) == 1 and len(set(im.crop((210, 0, 400, 200)).tobytes())) > 1


def test_disegno_a_meta_la_pagina_diventa_immagine(tmp_path):
    d = pymupdf.open()
    p = d.new_page()
    p.insert_text((72, 60), "TITOLO")
    p.draw_bezier((80, 110), (100, 60), (120, 200), (400, 150))
    ctx = CtxProva()
    creato = copri(salva(d, tmp_path), (0, [.1, .1, .3, .3]), ctx=ctx)
    assert "la pagina 1 è diventata un'immagine" in ctx.avvisi[0]
    with pymupdf.open(creato) as d:
        assert not d[0].get_drawings() and not d[0].get_text() and len(d[0].get_images()) == 1
        assert nero(d[0], [.1, .1, .3, .3])
        assert d[0].get_pixmap(clip=(60, 40, 150, 70)).color_count() > 1  # il resto si vede


def test_testo_in_un_motivo(tmp_path):
    """Testo dentro un riempimento ripetuto: PyMuPDF non lo legge, ma si vede."""
    d = pymupdf.open()
    p = d.new_page()
    p.insert_text((1, 1), " ")
    carattere = p.get_fonts()[0][0]
    x = d.get_new_xref()
    d.update_object(x, "<</Type/Pattern/PatternType 1/PaintType 1/TilingType 1/BBox[0 0 100 50]/XStep 100/YStep 50"
                       f"/Resources<</Font<</F {carattere} 0 R>>>>>>")
    d.update_stream(x, b"BT /F 12 Tf 5 20 Td (NASCOSTO) Tj ET")
    d.xref_set_key(p.xref, "Resources", f"<</Pattern<</P1 {x} 0 R>>>>")
    d.update_stream(p.get_contents()[0], b"/Pattern cs /P1 scn 72 600 200 100 re f")
    creato = copri(salva(d, tmp_path), (0, [.1, .15, .3, .3]))
    assert b"NASCOSTO" not in tutto(creato)


def test_tabelle_e_sfondi_restano(tmp_path):
    d = pymupdf.open()
    p = d.new_page()
    p.draw_rect((50, 50, 550, 400), fill=(.9, .9, 1), color=None)
    for y in range(100, 220, 20):
        p.draw_line((60, y), (400, y))
        p.insert_text((70, y + 14), f"Voce {y}")
        p.insert_text((250, y + 14), f"Importo {y}")
    ctx = CtxProva()
    area = [240 / 595, 105 / 842, 390 / 595, 175 / 842]
    creato = copri(salva(d, tmp_path), (0, area), ctx=ctx)
    assert not ctx.avvisi, "la pagina non doveva diventare un'immagine"
    with pymupdf.open(creato) as d:
        testo = d[0].get_text()
        assert testo.count("Voce") == 6 and testo.count("Importo") == 2


def test_niente_copie_nascoste(tmp_path):
    """Proprietà, segnalibri, commenti, campi, allegati, collegamenti e testo alternativo."""
    d = pymupdf.open()
    p = d.new_page()
    p.insert_text((72, 100), "Mario SEGRETO")
    x = p.get_contents()[-1]
    d.update_stream(x, b"/Span <</ActualText (SEGRETO \\(1\\)) /Alt (SEGRETO)>> BDC\n" + d.xref_stream(x) + b"\nEMC")
    p.add_freetext_annot(pymupdf.Rect(72, 200, 300, 230), "SEGRETO")
    a = p.add_highlight_annot(pymupdf.Rect(72, 85, 200, 105))
    a.set_info(content="SEGRETO")
    p.add_text_annot((400, 700), "SEGRETO in un commento lontano")
    a = p.add_text_annot((72, 350), "SEGRETO")
    a.set_flags(2)
    a.update()
    w = pymupdf.Widget()
    w.field_type, w.field_name, w.field_value, w.rect = 7, "nome", "SEGRETO", pymupdf.Rect(72, 250, 200, 270)
    p.add_widget(w)
    p.insert_link({"kind": pymupdf.LINK_URI, "from": pymupdf.Rect(72, 300, 200, 320), "uri": "https://esempio.it/SEGRETO"})
    d.new_page().insert_text((72, 100), "Seconda pagina")
    d.set_metadata({"title": "Contratto SEGRETO", "author": "SEGRETO"})
    d.set_xml_metadata("<x>SEGRETO</x>")
    d.embfile_add("SEGRETO.txt", b"SEGRETO")
    d.set_toc([[1, "Contratto di Mario SEGRETO", 1], [1, "Seconda", 2]])
    s = d.get_new_xref()
    d.update_object(s, "<</Type/StructTreeRoot/K<</S/P/ActualText(SEGRETO)>>>>")
    d.xref_set_key(d.pdf_catalog(), "StructTreeRoot", f"{s} 0 R")
    f = salva(d, tmp_path)
    assert b"SEGRETO" in tutto(f)
    creato = copri(f, (0, [.1, .09, .6, .45]))
    assert b"SEGRETO" not in tutto(creato)
    with pymupdf.open(creato) as d:
        assert not d[0].get_text().strip() and "Seconda pagina" in d[1].get_text()
        assert [v[1:] for v in d.get_toc()] == [["Contratto di █████ ███████", 1], ["Seconda", 2]]


@pytest.mark.parametrize("disegno", [False, True])
def test_livello_spento(tmp_path, disegno):
    """Il testo di un livello che non si vede: sotto il nero si cancella, e altrove non compare da solo."""
    d = pymupdf.open()
    livello = d.add_ocg("bozza", on=False)
    p = d.new_page()
    p.insert_text((72, 100), "SPENTO", oc=livello)
    p.insert_text((72, 300), "ALTROVE", oc=livello, fontsize=30)
    if disegno:
        p.draw_bezier((80, 90), (100, 60), (120, 200), (400, 150))
    creato = copri(salva(d, tmp_path), (0, [.1, .1, .4, .15]))
    with pymupdf.open(creato) as d:
        assert d[0].get_pixmap(clip=(60, 260, 400, 320)).color_count() == 1
        d.xref_set_key(d.pdf_catalog(), "OCProperties", "null")
        with pymupdf.open("pdf", d.tobytes()) as acceso:
            assert "SPENTO" not in acceso[0].get_text()


def test_originale_intatto_e_piu_pagine(crea_pdf, ctx):
    f = crea_pdf()
    prima = f.read_bytes()
    creato = copri(f, (0, [0, 0, 1, .2]), (2, [0, 0, 1, .2]))
    assert f.read_bytes() == prima and creato.name == "prova (oscurato).pdf"
    with pymupdf.open(creato) as d:
        assert [bool(p.get_text().strip()) for p in d] == [False, True, False]
