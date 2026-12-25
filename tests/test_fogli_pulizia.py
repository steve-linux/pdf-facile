"""Più pagine per foglio, Uniforma in A4, Pulisci dati nascosti, Estrai immagini, e le opzioni nuove di
Dividi, Organizza e Comprimi: il lavoro, senza la finestra."""
import io
import random

import pymupdf
import pytest
from conftest import CtxProva
from PIL import Image, ImageChops, ImageDraw, ImageStat

import lingua
from comune import Annullato
from strumenti import comprimi, dividi, estrai_immagini, organizza, piu_per_foglio, pulisci, uniforma

ROTAZIONI = pytest.mark.parametrize("rotazione", [0, 90, 180, 270])


def predefinite(modulo, **altre):
    return {o.chiave: o.predefinito for o in modulo.STRUMENTO.opzioni} | altre


def fai(modulo, f, ctx, **altre):
    return modulo.esegui([f], predefinite(modulo, **altre), ctx)


def foto(larga=600, alta=400, formato="JPEG", angolo="red", **salva):
    """Bianca, con l'angolo in alto a sinistra colorato: si vede da che parte è girata."""
    im = Image.new("RGB", (larga, alta), "white")
    ImageDraw.Draw(im).rectangle((0, 0, larga // 3, alta // 3), fill=angolo)
    b = io.BytesIO()
    im.save(b, formato, **salva)
    return b.getvalue()


def rumore(larga, alta, seme=0):
    """Una foto che pesa: il rumore non si comprime."""
    im = Image.frombytes("RGB", (larga, alta), random.Random(seme).randbytes(larga * alta * 3))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=80)
    return b.getvalue()


def immagine(pagina, dpi=72):
    pix = pagina.get_pixmap(dpi=dpi, alpha=False)
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def dove(im, colore):
    """Il riquadro, in parti dell'immagine, di quello che ha quasi quel colore."""
    bande = [b.point(lambda v, c=c: 255 if abs(v - c) < 60 else 0) for b, c in zip(im.split(), colore)]
    r = ImageChops.multiply(ImageChops.multiply(*bande[:2]), bande[2]).point(lambda v: 255 if v > 250 else 0).getbbox()
    return r and (r[0] / im.width, r[1] / im.height, r[2] / im.width, r[3] / im.height)


def verde(im):
    """True se si vede quello che era ritagliato: più del punto che resta sul bordo quando la pagina cambia misura."""
    r = dove(im, (0, 255, 0))
    return bool(r) and min((r[2] - r[0]) * im.width, (r[3] - r[1]) * im.height) > 1.5


def a_colori(im):
    r, g, b = im.split()
    return max(ImageChops.difference(r, g).getextrema()[1], ImageChops.difference(g, b).getextrema()[1]) > 12


@pytest.fixture
def pagina_strana(tmp_path):
    """Un foglio ruotato, con l'origine che non è nell'angolo e i margini ritagliati: quello che si vede ha un quadrato
    rosso in alto a sinistra e uno blu in basso a destra; oltre il taglio c'è del verde."""
    def crea(rotazione, pagine=1, larga=300, alta=500):
        x0, y0, x1, y1 = 80, 90, 80 + larga, 90 + alta
        angoli = [(x0, y1 - 60), (x0, y0), (x1 - 60, y0), (x1 - 60, y1 - 60)]  # quello in alto a sinistra, secondo come è girata
        (rx, ry), (bx, by) = angoli[rotazione // 90], angoli[(rotazione // 90 + 2) % 4]
        doc = pymupdf.open()
        for _ in range(pagine):
            p = doc.new_page()
            c = doc.get_new_xref()
            doc.update_object(c, "<<>>")
            doc.update_stream(c, f"0 1 0 rg 0 0 2000 2000 re f 1 g {x0} {y0} {larga} {alta} re f "
                                 f"1 0 0 rg {rx} {ry} 60 60 re f 0 0 1 rg {bx} {by} 60 60 re f".encode())
            for chiave, valore in (("Contents", f"{c} 0 R"), ("MediaBox", f"[30 40 {x1 + 50} {y1 + 50}]"),
                                   ("CropBox", f"[{x0} {y0} {x1} {y1}]"), ("Rotate", str(rotazione))):
                doc.xref_set_key(p.xref, chiave, valore)
        doc.save(tmp_path / "strana.pdf")
        return tmp_path / "strana.pdf"
    return crea


# ---------------------------------------------------------------- più pagine per foglio
@pytest.mark.parametrize("insieme, fogli, misura", [("2 pagine", 3, (842, 595)), ("4 pagine", 2, (595, 842))])
def test_piu_pagine_per_foglio(crea_pdf, ctx, insieme, fogli, misura):
    [out] = fai(piu_per_foglio, crea_pdf(pagine=5), ctx, quante=insieme)
    with pymupdf.open(out) as d:
        assert d.page_count == fogli and (round(d[0].rect.width), round(d[0].rect.height)) == misura
        parole = [(w[4], w[0] > misura[0] / 2, w[1] > misura[1] / 2) for w in d[0].get_text("words") if w[4].isdigit()]
        assert parole == [("1", False, False), ("2", True, False), ("3", False, True), ("4", True, True)][:int(insieme[0])]
        assert "5" in d[-1].get_text()
    assert out.name == f"prova ({insieme[0]} per foglio).pdf"


@ROTAZIONI
def test_per_foglio_come_si_vedono(pagina_strana, ctx, rotazione):
    [out] = fai(piu_per_foglio, pagina_strana(rotazione, 2), ctx, bordo=piu_per_foglio.CON)
    with pymupdf.open(out) as d:
        im = immagine(d[0])
    distesa = rotazione in (90, 270)  # due pagine orizzontali stanno una sopra l'altra
    assert (im.width > im.height) != distesa
    prima = im.crop((0, 0, im.width, im.height // 2) if distesa else (0, 0, im.width // 2, im.height))
    rosso, blu = dove(prima, (255, 0, 0)), dove(prima, (0, 0, 255))
    assert rosso[2] < .5 and rosso[3] < .5 and blu[0] > .5 and blu[1] > .5
    assert not verde(im)  # quello che era ritagliato resta nascosto


def test_per_foglio_stampa_anche_campi_e_segni_e_non_lascia_le_pagine_vecchie(tmp_path, ctx):
    doc = pymupdf.open()
    for n in range(4):
        p = doc.new_page()
        p.insert_image((50, 100, 550, 500), stream=rumore(500, 400, n))
        w = pymupdf.Widget()
        w.field_name, w.field_type, w.rect, w.field_value = f"c{n}", pymupdf.PDF_WIDGET_TYPE_TEXT, pymupdf.Rect(50, 20, 300, 50), f"Rossi{n}"
        p.add_widget(w)
        p.insert_link({"kind": pymupdf.LINK_GOTO, "page": 0, "from": pymupdf.Rect(0, 0, 50, 50), "to": pymupdf.Point(0, 0)})
    doc.set_toc([[1, "Uno", 1], [2, "Tre", 3], [1, "Quattro", 4]])
    f = tmp_path / "modulo.pdf"
    doc.save(f)
    [out] = fai(piu_per_foglio, f, ctx)
    with pymupdf.open(out) as d:
        assert [w for p in d for w in p.get_text().split()] == ["Rossi0", "Rossi1", "Rossi2", "Rossi3"]
        assert [v[1:] for v in d.get_toc()] == [["Uno", 1], ["Tre", 2], ["Quattro", 2]]
    assert out.stat().st_size < f.stat().st_size * 1.1


# ---------------------------------------------------------------- uniforma
@ROTAZIONI
def test_uniforma_come_si_vede(pagina_strana, ctx, rotazione):
    f = pagina_strana(rotazione)
    [out] = fai(uniforma, f, ctx)
    with pymupdf.open(out) as d:
        p = d[0]
        assert sorted((round(p.rect.width), round(p.rect.height))) == [595, 842]
        assert (p.rect.width > p.rect.height) == (rotazione in (90, 270))
        im = immagine(p)
    rosso, blu = dove(im, (255, 0, 0)), dove(im, (0, 0, 255))
    assert rosso[2] < .3 and rosso[3] < .3 and blu[0] > .7 and blu[1] > .7 and not verde(im)


def test_uniforma_porta_con_se_collegamenti_campi_e_segni(tmp_path, ctx):
    doc = pymupdf.open()
    p = doc.new_page(width=1190.55, height=1683.78)  # A2: diventa la metà
    p.insert_text((200, 400), "Parola", fontsize=40)
    p.insert_link({"kind": pymupdf.LINK_URI, "uri": "https://example.org", "from": pymupdf.Rect(200, 360, 400, 420)})
    largo = p.add_highlight_annot(pymupdf.Rect(200, 360, 400, 420)).rect.width
    w = pymupdf.Widget()
    w.field_name, w.field_type, w.rect, w.text_fontsize = "nome", pymupdf.PDF_WIDGET_TYPE_TEXT, pymupdf.Rect(200, 800, 600, 860), 30
    w.field_value = "Rossi"
    p.add_widget(w)
    doc.new_page()  # questa è già A4
    f = tmp_path / "grande.pdf"
    doc.save(f)
    [out] = fai(uniforma, f, ctx)
    with pymupdf.open(out) as d:
        p = d[0]
        parola = pymupdf.Rect(p.get_text("words")[0][:4])
        assert abs(parola.x0 - 100) < 2 and "Parola" in p.get_text()
        assert pymupdf.Rect(p.get_links()[0]["from"]).round() == pymupdf.IRect(100, 180, 200, 210)
        segno = next(p.annots())
        assert abs(segno.rect.width - largo / 2) < 1 and abs(segno.vertices[0][1] - 180) < 1
        campo = next(p.widgets())
        assert abs(campo.rect.width - 200) < 1 and campo.text_fontsize == 15 and campo.field_value == "Rossi"
    assert "1 pagine su 2" in ctx.messaggi[-1]


def test_uniforma_ridimensiona_anche_le_sfumature(tmp_path, ctx):
    """Le sfumature si misurano dall'angolo del foglio, non da dove si disegna."""
    doc = pymupdf.open()
    p = doc.new_page(width=300, height=424)
    x = doc.get_new_xref()
    doc.update_object(x, "<</Type/Pattern/PatternType 2/Shading<</ShadingType 2/ColorSpace/DeviceRGB/Coords[0 0 300 0]/Function"
                         "<</FunctionType 2/Domain[0 1]/C0[1 0 0]/C1[0 0 1]/N 1>>/Extend[true true]>>>>")
    c = doc.get_new_xref()
    doc.update_object(c, "<<>>")
    doc.update_stream(c, b"/Pattern cs /P1 scn 0 0 300 424 re f")
    doc.xref_set_key(p.xref, "Resources", f"<</Pattern<</P1 {x} 0 R>>>>")
    doc.xref_set_key(p.xref, "Contents", f"{c} 0 R")
    f = tmp_path / "sfumata.pdf"
    doc.save(f)
    [out] = fai(uniforma, f, ctx)
    with pymupdf.open(out) as d:
        im = immagine(d[0])
        a, m, b = (im.getpixel((round(im.width * v), im.height // 2)) for v in (.05, .5, .95))
        assert a[0] > 220 and b[2] > 220 and abs(m[0] - m[2]) < 25


def test_uniforma_pagine_piccole_e_file_gia_a_posto(tmp_path, crea_pdf, ctx):
    doc = pymupdf.open()
    doc.new_page(width=200, height=300).draw_rect((0, 0, 200, 300), color=None, fill=(1, 0, 0))
    doc.save(tmp_path / "scontrino.pdf")
    [out] = fai(uniforma, tmp_path / "scontrino.pdf", ctx, piccole=uniforma.LASCIA)
    with pymupdf.open(out) as d:
        r = dove(immagine(d[0]), (255, 0, 0))
        assert abs(r[2] - r[0] - 200 / 595) < .01 and abs(r[0] + r[2] - 1) < .01
    assert fai(uniforma, crea_pdf(), ctx) == []


# ---------------------------------------------------------------- pulisci
SEGRETI = [b"Mario", b"Segreto", b"Telefono di", b"commento privato"]


@pytest.fixture
def con_segreti(tmp_path):
    def crea(**salva):
        esif = Image.Exif()
        esif[0x010F], esif[0x013B] = "Telefono di Mario", "Mario"
        doc = pymupdf.open()
        p = doc.new_page()
        p.insert_text((72, 100), "Testo visibile")
        p.insert_image((72, 200, 372, 400), stream=foto(exif=esif, comment=b"Segreto"))
        p.add_text_annot((300, 100), "commento privato").set_info(title="Mario")
        p.add_highlight_annot(pymupdf.Rect(72, 85, 150, 105)).set_info(title="Mario", content="commento privato")
        p.add_freetext_annot(pymupdf.Rect(72, 500, 300, 530), "Firmato Rossi", fontsize=14)
        p.add_file_annot((400, 100), b"Segreto", "Mario.txt")
        p.insert_link({"kind": pymupdf.LINK_URI, "uri": "https://example.org", "from": pymupdf.Rect(72, 600, 200, 620)})
        p.insert_link({"kind": pymupdf.LINK_URI, "uri": "file:///C:/Users/Mario/nota.docx", "from": pymupdf.Rect(72, 640, 200, 660)})
        doc.embfile_add("Mario.xlsx", b"Segreto", desc="Mario")
        doc.set_metadata({"author": "Mario", "title": "Segreto", "producer": "Word di Mario"})
        doc.set_xml_metadata("<x>Mario Segreto</x>")
        f = tmp_path / "lettera.pdf"
        doc.save(f, **salva)
        return f
    return crea


def tutto(pdf):
    """Tutti i byte del file, anche quelli compressi."""
    with pymupdf.open(pdf) as d:
        pezzi = [pdf.read_bytes(), str(d.metadata).encode()]
        for x in range(1, d.xref_length()):
            pezzi.append(d.xref_object(x).encode())
            if d.xref_is_stream(x):
                pezzi += [d.xref_stream_raw(x), d.xref_stream(x)]
    return b"\n".join(pezzi)


def test_pulisci_non_lascia_niente(con_segreti, ctx):
    f = con_segreti()
    assert all(s in tutto(f) for s in SEGRETI)
    [out] = fai(pulisci, f, ctx)
    assert out.name == "lettera (pulito).pdf"
    dentro = tutto(out)
    assert not [s for s in SEGRETI if s in dentro or s.decode().encode("utf-16-be") in dentro]
    with pymupdf.open(out) as d:
        assert "Testo visibile" in d[0].get_text() and "Firmato" not in d[0].get_text() and not list(d[0].annots())
        assert [c["uri"] for c in d[0].get_links()] == ["https://example.org"]
        assert dove(immagine(d[0]), (255, 0, 0))  # la foto c'è ancora
    detto = ctx.messaggi[-1]
    for cosa in ("autore", "titolo", "4 commenti", "1 allegato", "1 foto", "1 collegamento"):
        assert cosa in detto
    assert len(ctx.avvisi) == 1 and "firma" in ctx.avvisi[0]
    assert fai(pulisci, out, ctx) == []  # la seconda volta non c'è più niente


def test_pulisci_lascia_i_segni_ma_non_chi_li_ha_fatti(con_segreti, ctx):
    [out] = fai(pulisci, con_segreti(), ctx, commenti=pulisci.SOLO_NOTE)
    dentro = tutto(out)
    assert not [s for s in SEGRETI if s in dentro]
    with pymupdf.open(out) as d:
        assert "Firmato Rossi" in d[0].get_text() and not list(d[0].annots()) and len(d[0].get_links()) == 1
    assert not ctx.avvisi


def test_pulisci_toglie_le_versioni_precedenti(crea_pdf, ctx):
    f = crea_pdf()
    with pymupdf.open(f) as d:
        d.set_metadata({})
        d[0].insert_text((72, 300), "Prezzo vecchio 999")
        d.saveIncr()
        x = d[0].get_contents()[-1]
        d.update_stream(x, b" ")
        d.saveIncr()
    [out] = fai(pulisci, f, ctx)
    assert "versioni precedenti" in ctx.messaggi[-1]
    assert out.read_bytes().count(b"%%EOF") == 1


def test_pulisci_lascia_i_campi_compilati(tmp_path, ctx):
    doc = pymupdf.open()
    w = pymupdf.Widget()
    w.field_name, w.field_type, w.rect, w.field_value = "nome", pymupdf.PDF_WIDGET_TYPE_TEXT, pymupdf.Rect(50, 20, 300, 50), "Bianchi"
    doc.new_page().add_widget(w)
    doc.set_metadata({"author": "Mario"})
    doc.save(tmp_path / "modulo.pdf")
    [out] = fai(pulisci, tmp_path / "modulo.pdf", ctx)
    with pymupdf.open(out) as d:
        assert next(d[0].widgets()).field_value == "Bianchi"


def test_pulisci_avvisa_di_quello_che_resta(pagina_strana, ctx):
    f = pagina_strana(90)
    with pymupdf.open(f) as d:
        d.set_metadata({"author": "Mario"})
        d.add_ocg("Bozza", on=False)
        d.saveIncr()
    fai(pulisci, f, ctx)
    assert any("oltre il taglio" in a for a in ctx.avvisi) and any("livelli" in a for a in ctx.avvisi)


# ---------------------------------------------------------------- estrai immagini
def estratte(cartella):
    return {f.name: Image.open(f).convert("RGBA" if Image.open(f).mode in ("RGBA", "LA") else "RGB") for f in sorted(cartella.iterdir())}


@pytest.mark.parametrize("giro, rotazione", [(0, 0), (90, 0), (180, 0), (270, 0), (0, 90), (90, 90), (90, 270)])
def test_estrai_diritte_come_sulla_pagina(tmp_path, ctx, giro, rotazione):
    doc = pymupdf.open()
    p = doc.new_page()
    p.insert_image((100, 100, 400, 400), stream=foto(), rotate=giro)
    p.set_rotation(rotazione)
    vista = immagine(p)
    doc.save(tmp_path / "a.pdf")
    [cartella] = fai(estrai_immagini, tmp_path / "a.pdf", ctx)
    (nome, im), = estratte(cartella).items()
    assert nome == "a - pagina 1 - 1.jpg"
    r = dove(im, (255, 0, 0))
    v = dove(vista, (255, 0, 0))
    with pymupdf.open(tmp_path / "a.pdf") as d:
        q = pymupdf.Rect(d[0].get_image_info()[0]["bbox"]) * d[0].rotation_matrix
        centro = ((q.x0 + q.x1) / 2 / d[0].rect.width, (q.y0 + q.y1) / 2 / d[0].rect.height)
    assert (r[0] < .1) == (v[0] < centro[0]) and (r[1] < .1) == (v[1] < centro[1])
    assert (im.width > im.height) == ((giro + rotazione) % 180 == 0)


def test_estrai_non_ricomprime_e_non_ripete(tmp_path, ctx):
    originale = foto()
    doc = pymupdf.open()
    for n in range(12):
        p = doc.new_page()
        p.insert_image((100, 100, 400, 300), stream=originale)
        p.insert_image((10, 10, 40, 40), stream=foto(40, 40, "PNG", "blue"))
    doc[11].insert_image((100, 400, 400, 600), stream=foto(300, 200, "PNG", "green"))
    doc.save(tmp_path / "a.pdf")
    [cartella] = fai(estrai_immagini, tmp_path / "a.pdf", ctx)
    assert sorted(f.name for f in cartella.iterdir()) == ["a - pagina 01 - 1.jpg", "a - pagina 12 - 1.png"]
    assert (cartella / "a - pagina 01 - 1.jpg").read_bytes() == originale
    assert "1 piccola saltata" in ctx.messaggi[-1]
    [cartella] = fai(estrai_immagini, tmp_path / "a.pdf", ctx, piccole=estrai_immagini.TUTTE)
    assert len(list(cartella.iterdir())) == 3


def test_estrai_trasparenti_cmyk_e_in_bianco_e_nero(tmp_path, ctx):
    doc = pymupdf.open()
    p = doc.new_page()
    im = Image.new("RGBA", (200, 200), (0, 0, 255, 0))
    ImageDraw.Draw(im).rectangle((0, 0, 99, 199), fill=(0, 0, 255, 255))
    b = io.BytesIO()
    im.save(b, "PNG")
    p.insert_image((50, 50, 150, 150), stream=b.getvalue())
    b = io.BytesIO()
    Image.new("CMYK", (200, 200), (0, 255, 255, 0)).save(b, "JPEG")
    p.insert_image((50, 200, 150, 300), stream=b.getvalue())
    b = io.BytesIO()
    fax = Image.new("1", (200, 200), 1)
    ImageDraw.Draw(fax).rectangle((0, 0, 60, 60), fill=0)
    fax.save(b, "PNG")
    p.insert_image((50, 350, 150, 450), stream=b.getvalue())
    doc.save(tmp_path / "a.pdf")
    [cartella] = fai(estrai_immagini, tmp_path / "a.pdf", ctx)
    sfumata, rossa, fax = estratte(cartella).values()
    assert sfumata.mode == "RGBA" and sfumata.getpixel((150, 100))[3] == 0 and sfumata.getpixel((20, 100)) == (0, 0, 255, 255)
    r, g, b = rossa.getpixel((100, 100))
    assert r > 180 and g < 80 and b < 80
    assert fax.getpixel((20, 20)) == (0, 0, 0) and fax.getpixel((150, 150)) == (255, 255, 255)


def test_estrai_immagine_scritta_nella_pagina_e_sagoma(tmp_path, ctx):
    """Le immagini "in linea" non hanno un numero; le sagome sono a un colore solo."""
    doc = pymupdf.open()
    p = doc.new_page()
    c = doc.get_new_xref()
    doc.update_object(c, "<<>>")
    punti = bytes(255 if x < 60 else 0 for y in range(120) for x in range(120))
    doc.update_stream(c, b"q 200 0 0 200 50 500 cm BI /W 120 /H 120 /CS /G /BPC 8 ID " + punti + b" EI Q q 200 0 0 200 50 100 cm /S Do Q")
    s = doc.get_new_xref()
    doc.update_object(s, "<</Type/XObject/Subtype/Image/ImageMask true/Width 120/Height 120/BitsPerComponent 1>>")
    doc.update_stream(s, (b"\x00" * 7 + b"\xff" * 8) * 120)  # 0 = si disegna
    doc.xref_set_key(p.xref, "Resources", f"<</XObject<</S {s} 0 R>>>>")
    doc.xref_set_key(p.xref, "Contents", f"{c} 0 R")
    doc.save(tmp_path / "a.pdf")
    [cartella] = fai(estrai_immagini, tmp_path / "a.pdf", ctx)
    linea, sagoma = estratte(cartella).values()
    assert linea.getpixel((10, 60))[0] == 255 and linea.getpixel((100, 60))[0] == 0
    assert sagoma.getpixel((10, 60))[0] == 0 and sagoma.getpixel((100, 60))[0] == 255


def test_estrai_senza_immagini(crea_pdf, tmp_path, ctx):
    with pytest.raises(ValueError, match="non ci sono immagini"):
        fai(estrai_immagini, crea_pdf(), ctx)
    assert [f.name for f in tmp_path.iterdir()] == ["prova.pdf"]


# ---------------------------------------------------------------- dividi per peso
@pytest.fixture
def pesante(tmp_path):
    """Dieci pagine: la 4 pesa come tre delle altre."""
    doc = pymupdf.open()
    for n in range(10):
        p = doc.new_page()
        p.insert_text((72, 60), f"pagina {n + 1}")
        lato = 1000 if n == 3 else 560
        p.insert_image((72, 100, 500, 500), stream=rumore(lato, lato, n))
    f = tmp_path / "foto.pdf"
    doc.save(f)
    return f


def test_dividi_per_peso(pesante, ctx):
    totale = pesante.stat().st_size
    massimo = round(totale / 3 / 1e6, 2)
    [cartella] = dividi.esegui([pesante], {"peso": str(massimo).replace(".", ",")}, ctx)
    file = sorted(cartella.iterdir())
    assert all(f.stat().st_size <= massimo * 1e6 for f in file) and 3 <= len(file) <= 5
    pagine = []
    for f in file:
        with pymupdf.open(f) as d:
            pagine += [int(p.get_text().split()[1]) for p in d]
    assert pagine == list(range(1, 11)) and file[0].name.startswith("foto - 1 (pagin")
    # ogni file è pieno: con la prima pagina di quello dopo passerebbe il limite
    with pymupdf.open(pesante) as d:
        prime = pymupdf.open(file[0]).page_count
        assert len(dividi._nuovo(d, range(prime + 1), ctx)) > massimo * 1e6
    assert not ctx.avvisi


def test_dividi_per_peso_con_una_pagina_troppo_grande(pesante, ctx):
    with pymupdf.open(pesante) as d:
        una = len(dividi._nuovo(d, [0], ctx))
    [cartella] = dividi.esegui([pesante], {"peso": str(una * 1.2 / 1e6)}, ctx)
    assert len(list(cartella.iterdir())) == 10 and "la pagina 4" in ctx.avvisi[0]


def test_dividi_per_peso_quando_non_serve(crea_pdf, pesante, tmp_path, ctx):
    with pytest.raises(ValueError, match="già sotto il limite"):
        dividi.esegui([crea_pdf()], {"peso": "10"}, ctx)
    for testo in ("", "abc", "0", "-3", "nan"):
        with pytest.raises(ValueError, match="quanti MB"):
            dividi.leggi_peso(testo)
    assert dividi.leggi_peso(" 2,5 MB") == 2_500_000
    with pytest.raises(Annullato):
        dividi.esegui([pesante], {"peso": "0.2"}, CtxProva(ferma_dopo=6))
    assert sorted(f.name for f in tmp_path.iterdir()) == ["foto.pdf", "prova.pdf"]


# ---------------------------------------------------------------- pagine bianche
def scansione(scritta="", polvere=True, ombra=False):
    im = Image.new("L", (1240, 1754), 243)
    caso = random.Random(1)
    d = ImageDraw.Draw(im)
    if ombra:
        for x in range(200):
            d.line((x, 0, x, 1754), fill=205 + x * 38 // 200)
    if polvere:
        for _ in range(60):
            x, y = caso.randrange(1240), caso.randrange(1754)
            d.rectangle((x, y, x + 2, y + 2), fill=90)
        d.line((3, 0, 3, 1754), fill=0, width=4)  # il bordo del coperchio
    if scritta:
        d.text((600, 1640), scritta, fill=40, font_size=26)
    b = io.BytesIO()
    im.save(b, "JPEG", quality=80)
    return b.getvalue()


@pytest.mark.parametrize("cosa, atteso", [
    ("vuota", True), ("scansione", True), ("scansione con ombra", True), ("numero", False), ("numero su scansione", False),
    ("grigio chiaro", False), ("campo", False), ("foto scura", False), ("commento", False), ("righe", False)])
def test_pagine_bianche(cosa, atteso):
    with pymupdf.open() as doc:
        p = doc.new_page()
        if cosa.startswith("scansione") or cosa == "numero su scansione":
            p.insert_image(p.rect, stream=scansione("7" if "numero" in cosa else "", ombra="ombra" in cosa))
        elif cosa == "numero":
            p.insert_text((300, 820), "7", fontsize=8)
        elif cosa == "grigio chiaro":
            p.insert_text((100, 100), "bozza", color=(.9, .9, .9))
        elif cosa == "campo":
            w = pymupdf.Widget()
            w.field_name, w.field_type, w.rect = "a", pymupdf.PDF_WIDGET_TYPE_TEXT, pymupdf.Rect(50, 20, 300, 50)
            p.add_widget(w)
        elif cosa == "foto scura":
            p.insert_image(p.rect, stream=foto(300, 424, angolo="black"))
        elif cosa == "commento":
            p.add_text_annot((100, 100), "ciao")
        elif cosa == "righe":
            p.draw_line((50, 400), (500, 400), width=.3)
        assert organizza.bianca(doc[0]) is atteso


# ---------------------------------------------------------------- comprimi in bianco e nero
def test_comprimi_in_bianco_e_nero(tmp_path, ctx):
    doc = pymupdf.open()
    p = doc.new_page()
    p.insert_text((50, 50), "rosso", color=(1, 0, 0), fontsize=30)
    p.draw_rect((50, 60, 200, 100), fill=(0, 0, 1), color=(0, 1, 0), width=4)
    p.insert_image((50, 110, 450, 380), stream=rumore(1200, 800))
    p.add_highlight_annot(pymupdf.Rect(50, 30, 120, 55))
    w = pymupdf.Widget()
    w.field_name, w.field_type, w.rect, w.field_value = "x", pymupdf.PDF_WIDGET_TYPE_TEXT, pymupdf.Rect(50, 450, 200, 480), "ciao"
    w.fill_color, w.text_color, w.border_color = (1, 1, 0), (1, 0, 0), (0, .5, 0)
    p.add_widget(w)
    f = tmp_path / "colori.pdf"
    doc.save(f)
    [a_colori_], [grigio] = fai(comprimi, f, ctx), fai(comprimi, f, ctx, colori=comprimi.GRIGIO)
    assert a_colori_.name == "colori (compresso).pdf" and grigio.name == "colori (bianco e nero).pdf"
    with pymupdf.open(a_colori_) as d, pymupdf.open(grigio) as g:
        assert a_colori(immagine(d[0])) and not a_colori(immagine(g[0]))
        assert "rosso" in g[0].get_text() and next(g[0].widgets()).field_value == "ciao"
        pagina = g[0]
        campo = next(pagina.widgets())
        campo.field_value = "nuovo"  # anche quello che si scrive dopo
        campo.update()
        assert not a_colori(immagine(pagina))
    assert grigio.stat().st_size < a_colori_.stat().st_size


def test_in_bianco_e_nero_scritte_e_foto_restano_uguali(tmp_path, ctx):
    """Con MuPDF usato nel modo più semplice le foto uscivano a strisce e le scritte con i caratteri sbagliati."""
    doc = pymupdf.open()
    for n in range(4):
        p = doc.new_page()
        for i, font in enumerate(("helv", "tiro", "cour", "symb")):
            p.insert_text((50, 60 + 40 * i), f"Prova {n} con lettere", fontname=font, fontsize=24, color=(.8 * (n % 2), 0, .5))
        p.insert_image((50, 300, 550, 640), stream=foto(2000, 1360, angolo="blue"))
        p.insert_image((50, 660, 200, 760), stream=foto(300, 200, "PNG", "red"))
    f = tmp_path / "a.pdf"
    doc.save(f)
    [out] = fai(comprimi, f, ctx, colori=comprimi.GRIGIO)
    with pymupdf.open(f) as a, pymupdf.open(out) as b:
        for p, q in zip(a, b):
            assert p.get_text() == q.get_text()
            diverso = ImageChops.difference(immagine(p).convert("L"), immagine(q).convert("L"))
            # il grigio di un colore si può calcolare in più modi, quindi un po' cambia
            assert ImageStat.Stat(diverso).mean[0] < 4 and diverso.point(lambda v: 255 * (v > 90)).reduce(8).getextrema()[1] < 60


def test_in_bianco_e_nero_anche_se_non_pesa_di_meno(crea_pdf, ctx):
    [f] = fai(comprimi, crea_pdf(), ctx)
    assert fai(comprimi, f, ctx) == []
    assert len(fai(comprimi, f, ctx, colori=comprimi.GRIGIO)) == 1


@pytest.mark.parametrize("colori", [comprimi.A_COLORI, comprimi.GRIGIO])
def test_comprimi_con_una_sfumatura(tmp_path, ctx, colori):
    """MuPDF si ferma con un errore quando riscrive le foto di una pagina con una sfumatura."""
    doc = pymupdf.open()
    p = doc.new_page()
    p.insert_image((50, 450, 450, 800), stream=rumore(1600, 1400))
    x = doc.get_new_xref()
    doc.update_object(x, "<</Type/Pattern/PatternType 2/Shading<</ShadingType 2/ColorSpace/DeviceRGB/Coords[50 0 400 0]/Function"
                         "<</FunctionType 2/Domain[0 1]/C0[1 0 0]/C1[0 0 1]/N 1>>/Extend[true true]>>>>")
    c = doc.get_new_xref()
    doc.update_object(c, "<<>>")
    doc.update_stream(c, b"q /Pattern cs /P1 scn 50 500 350 200 re f Q")
    [nome] = [i[7] for i in p.get_images()]
    doc.xref_set_key(p.xref, "Resources", f"<</XObject<</{nome} {p.get_images()[0][0]} 0 R>>/Pattern<</P1 {x} 0 R>>>>")
    doc.xref_set_key(p.xref, "Contents", "[" + " ".join(f"{n} 0 R" for n in [*p.get_contents(), c]) + "]")
    f = tmp_path / "volantino.pdf"
    doc.save(f)
    [out] = fai(comprimi, f, ctx, colori=colori)
    assert out.stat().st_size < f.stat().st_size * .6
    with pymupdf.open(out) as d:
        im = immagine(d[0])
        assert a_colori(im) == (colori == comprimi.A_COLORI)
        assert im.getpixel((60, 240)) != im.getpixel((390, 240)) != (255, 255, 255)


@pytest.mark.parametrize("modulo", [piu_per_foglio, uniforma, pulisci, estrai_immagini])
def test_messaggi_in_inglese(tmp_path, ctx, modulo):
    lingua.imposta("en")
    doc = pymupdf.open()
    doc.new_page(width=300, height=300).insert_image((0, 0, 300, 300), stream=foto())
    doc.set_metadata({"author": "Mario"})
    doc.save(tmp_path / "a.pdf")
    [out] = fai(modulo, tmp_path / "a.pdf", ctx)
    assert out.name in {"a (2 per sheet).pdf", "a (A4).pdf", "a (clean).pdf", "a - extracted images"}
    assert not any(p in " ".join(ctx.messaggi) for p in ("pagin", "tolt", "cartella", "immagin"))
