"""Le schermate di organizza, firma, filigrana e ritaglia."""
import time
from types import SimpleNamespace

import pymupdf
import pytest
from PIL import Image
from test_finestra import apri, finestra, leggi_scritte  # noqa: F401
from test_moduli_aggiungi import crea_modulo

import lingua
from strumenti import moduli


def apri_con(a, nome, *file):
    a.iniziali = list(file)
    apri(a, nome)
    a.root.update()
    return a.schermata


def leggi(pdf):
    with pymupdf.open(pdf) as d:
        return [p.get_text().strip()[-1:] for p in d]


def sulla_pagina(s, *punti):
    """Preme il mouse sul primo punto, lo trascina sugli altri e lo lascia. In parti della pagina."""
    def evento(x, y):
        x, y, *_ = s.sulla_tela((x, y, x, y))
        return SimpleNamespace(x=x - s.tela.canvasx(0), y=y - s.tela.canvasy(0), state=0)

    s.clic(evento(*punti[0]))
    for p in punti[1:]:
        s.tieni_premuto(evento(*p), s.trascinato)
    s.tieni_premuto(evento(*punti[-1]), s.lasciato, fine=True)
    s.root.update()


def salva(a, s):
    s.salva()
    assert "Fatto!" in leggi_scritte(a.azioni) and not s.da_salvare
    return a.creati[0]


# ---------------------------------------------------------------- organizza
def su_miniatura(s, r, parte=.5):
    s.aggiorna()
    return SimpleNamespace(x=r.x + s.lato * parte - s.tela.canvasx(0), y=r.y + s.lato / 2 - s.tela.canvasy(0), state=0)


def trascina(s, r, su, parte):
    s.clic(su_miniatura(s, r))
    s.trascinato(su_miniatura(s, su, parte))
    s.lasciato(su_miniatura(s, su, parte))
    s.root.update()


def test_organizza_trascina_elimina_annulla(finestra, crea_pdf):  # noqa: F811
    s = apri_con(finestra, "Organizza pagine", crea_pdf(pagine=6))
    trascina(s, s.riquadri[0], s.riquadri[2], .9)
    assert [r.n for r in s.riquadri] == [1, 2, 0, 3, 4, 5] and not s.scelti
    for n in (3, 4):
        s.scegli_riquadro(s.riquadri[n])
    s.elimina()
    assert [r.n for r in s.riquadri] == [1, 2, 0, 5] and "4 pagine, 2 eliminate" in leggi_scritte(finestra.azioni)
    s.annulla()
    assert len(s.riquadri) == 6
    s.scegli_riquadro(s.riquadri[5])
    s.passo(-1)
    s.scegli_posto()
    s.clic(su_miniatura(s, s.riquadri[0], .1))
    assert [r.n for r in s.riquadri] == [5, 1, 2, 0, 3, 4]
    assert leggi(salva(finestra, s)) == ["6", "2", "3", "1", "4", "5"]


def test_organizza_toglie_le_bianche(finestra, crea_pdf, tmp_path):  # noqa: F811
    with pymupdf.open(crea_pdf(pagine=4)) as d:
        d.new_page(1)
        d.new_page()
        d.save(tmp_path / "bianche.pdf")
    s = apri_con(finestra, "Organizza pagine", tmp_path / "bianche.pdf")
    s.togli_bianche()
    assert [r.n for r in s.riquadri] == [0, 2, 3, 4] and "(2, 6)" in s.guida.cget("text") and s.da_salvare
    s.togli_bianche()
    assert "Non ho trovato" in s.guida.cget("text") and len(s.riquadri) == 4
    s.annulla()
    assert len(s.riquadri) == 6 and not s.da_salvare
    finestra.root.after(1, finestra.ferma)
    s.togli_bianche()
    assert len(s.riquadri) == 6 and finestra.stato == "pronto"
    s.togli_bianche()
    salva(finestra, s)
    assert len(leggi(finestra.creati[0])) == 4


def test_organizza_non_toglie_tutto(finestra, tmp_path):  # noqa: F811
    with pymupdf.open() as d:
        d.new_page()
        d.save(tmp_path / "vuoto.pdf")
    s = apri_con(finestra, "Organizza pagine", tmp_path / "vuoto.pdf")
    s.togli_bianche()
    assert len(s.riquadri) == 1 and "tutte bianche" in s.guida.cget("text")


def test_organizza_lascia_almeno_una_pagina(finestra, crea_pdf):  # noqa: F811
    s = apri_con(finestra, "Organizza pagine", crea_pdf(pagine=2))
    for r in s.riquadri:
        s.scegli_riquadro(r)
    s.elimina()
    assert len(s.riquadri) == 2 and "almeno una pagina" in " ".join(leggi_scritte(finestra.azioni.master))


# ---------------------------------------------------------------- ritaglia
def test_ritaglia_trascinando(finestra, crea_pdf):  # noqa: F811
    s = apri_con(finestra, "Ritaglia PDF", crea_pdf())
    sulla_pagina(s, (0, 0), (.1, .1), (.2, .1))  # l'angolo
    assert s.tieni(s.riquadri[2]) == pytest.approx([.2, .1, 1, 1], abs=.02)
    s.vale.set("Solo questa pagina")
    s.vai(1)
    sulla_pagina(s, (.6, .5), (.5, .5))  # tutto il riquadro
    assert s.tieni(s.riquadro)[2] == pytest.approx(.9, abs=.02)
    assert s.tieni(s.riquadri[0])[2] == 1
    s.com_era()
    with pymupdf.open(salva(finestra, s)) as d:
        assert [round(p.rect.width / 595, 1) for p in d] == [.8, 1, .8]


# ---------------------------------------------------------------- filigrana
def test_filigrana_si_vede_subito(finestra, crea_pdf):  # noqa: F811
    s = apri_con(finestra, "Filigrana", crea_pdf())
    prima = bytes(s.disegno(s.riquadro, 300).samples)
    s.valori["testo"].set("COPIA")
    assert bytes(s.disegno(s.riquadro, 300).samples) != prima
    s.valori["testo"].set("")
    s.disponi()
    assert str(s.pulsante_salva.cget("state")) == "disabled" and "Scrivi il testo" in s.guida.cget("text")
    s.valori["testo"].set("COPIA")
    s.disponi()
    with pymupdf.open(salva(finestra, s)) as d:
        assert all("COPIA" in p.get_text() for p in d)


# ---------------------------------------------------------------- firma
def test_firma_disegnata_e_messa_sulla_pagina(finestra, crea_pdf):  # noqa: F811
    s = apri_con(finestra, "Firma PDF", crea_pdf())
    f = s.finestra
    f.usa()
    assert "Disegna prima la firma" in f.errore.cget("text")
    f.tratti = [[[.1, .1], [.2, .3], [.5, .1], [.8, .3]]]
    f.usa()
    assert s.finestra is None and len(s.posti) == 1
    x0, y0, x1, y1 = s.scelto.area
    sulla_pagina(s, ((x0 + x1) / 2, (y0 + y1) / 2), (.4, .4))
    assert s.scelto.area[1] < .5
    a = list(s.scelto.area)
    sulla_pagina(s, (a[2], a[3]), (a[2] + .1, a[3]))
    assert s.scelto.area[2] == pytest.approx(a[2] + .1, abs=.01) and s.scelto.area[3] > a[3]
    s.ovunque()
    assert "3 firme su 3 pagine" in leggi_scritte(finestra.azioni)
    s.togli()
    with pymupdf.open(salva(finestra, s)) as d:
        assert [len(p.get_xobjects()) > 0 for p in d] == [False, True, True]


@pytest.mark.parametrize("scelta", ["it", "en"])
def test_finestra_della_firma(finestra, crea_pdf, tmp_path, scelta):  # noqa: F811
    lingua.imposta(scelta)
    finestra.iniziali = [crea_pdf()]
    finestra.apri_strumento(next(s for s in finestra.strumenti if s.nome == "Firma PDF"))
    finestra.root.update()
    s = finestra.schermata
    f = s.finestra
    Image.new("RGB", (200, 100), "white").save(tmp_path / "bianca.png")
    from schermata_firma import IMMAGINE, SCRIVI
    f.cambia(IMMAGINE)
    f.file = tmp_path / "bianca.png"
    f.usa()
    assert f.errore.cget("text") == ("Nell'immagine non vedo nessuna firma." if scelta == "it"
                                     else "I can't see a signature in the image.")
    f.cambia(SCRIVI)
    f.testo.set("Mario Rossi")
    f.anteprime()
    f.update()
    for w in f.winfo_children():
        assert not w.winfo_manager() or (w.winfo_width() >= w.winfo_reqwidth() and w.winfo_height() >= w.winfo_reqheight()), w
    f.usa()
    assert len(s.posti) == 1


# ---------------------------------------------------------------- oscura
def test_oscura_cerca_clicca_e_trascina(finestra, crea_pdf):  # noqa: F811
    s = apri_con(finestra, "Oscura dati riservati", crea_pdf())
    s.testo.set("testo della")
    s.copri_tutte()
    assert len(s.posti) == 3 and "3 riquadri su 3 pagine" in leggi_scritte(finestra.azioni)
    s.copri_tutte()
    assert len(s.posti) == 3  # non si copre due volte lo stesso posto
    x, y = 80 / 595, 97 / 842  # "Questo"
    sulla_pagina(s, (x, y))
    assert len(s.posti) == 4 and s.scelto.area[0] < x < s.scelto.area[2]
    s.togli()
    sulla_pagina(s, (.1, .5), (.2, .55), (.4, .6))
    assert s.scelto.area == pytest.approx([.1, .5, .4, .6], abs=.01)
    a = s.scelto.area
    sulla_pagina(s, (a[2], a[3]), (.6, .62))  # si allarga come si vuole
    assert s.scelto.area == pytest.approx([.1, .5, .6, .62], abs=.01)
    sulla_pagina(s, (.8, .8))  # un clic nel vuoto non copre niente
    assert len(s.posti) == 4 and s.scelto is None
    s.testo.set("Pippo")
    s.copri_tutte()
    assert "Non l'ho trovato" in s.guida.cget("text")
    with pymupdf.open(salva(finestra, s)) as d:
        assert all("testo" not in p.get_text() and "Questo" in p.get_text() for p in d)
    s.togli_tutti()
    assert not s.da_salvare


def test_oscura_dice_se_la_pagina_diventa_un_immagine(finestra, tmp_path):  # noqa: F811
    d = pymupdf.open()
    d.new_page().draw_bezier((80, 110), (100, 60), (120, 200), (400, 150))
    d.save(tmp_path / "disegno.pdf")
    s = apri_con(finestra, "Oscura dati riservati", tmp_path / "disegno.pdf")
    sulla_pagina(s, (.1, .1), (.2, .2), (.3, .3))
    salva(finestra, s)
    assert "diventata un'immagine" in finestra.dettaglio_esito.cget("text")


# ---------------------------------------------------------------- moduli
def test_compila_un_modulo(finestra, tmp_path):  # noqa: F811
    f = crea_modulo(tmp_path / "modulo.pdf")
    s = apri_con(finestra, "Compila moduli", f)
    s.root.update()
    assert s.campo[1]["nome"] == "nome"  # si può scrivere subito
    s.casella.insert(0, "Mario")
    s.passa(1)
    assert s.campo[1]["nome"] == "note"
    s.casella.insert("1.0", "uno\ndue")
    s.root.update()
    campi = {c["nome"]: c for c in s.campi_di(s.riquadro)}

    def clicca(area):
        sulla_pagina(s, ((area[0] + area[2]) / 2, (area[1] + area[3]) / 2))

    clicca(campi["accetto"]["area"])
    donna, uomo = (c for c in s.campi_di(s.riquadro) if c["tipo"] == "radio")
    clicca(donna["area"])
    clicca(uomo["area"])
    clicca(campi["cf"]["area"])
    s.casella.insert(0, "x" * 30)
    assert len(s.casella.get()) == 16
    clicca(campi["paese"]["area"])
    s.casella.set("Francia")
    with pymupdf.open(salva(finestra, s)) as d:
        valori = moduli.campi(d)[1]
    assert valori == {"nome": "Mario", "note": "uno\ndue", "cf": "x" * 16, "accetto": "Yes", "citta": "", "paese": "fr",
                      "sesso": uomo["stato"]}
    assert f.exists() and not s.da_salvare


def test_avviso_appena_aperto(finestra, tmp_path):  # noqa: F811
    """Con la finestra già disegnata l'avviso resta: non lo copre la guida, e il primo campo è pronto."""
    f = crea_modulo(tmp_path / "firmato.pdf")
    with pymupdf.open(f) as d:
        d.xref_set_key(d.pdf_catalog(), "AcroForm/SigFlags", "3")
        d.saveIncr()
    for nome in ("Firma PDF", "Compila moduli", "Oscura dati riservati"):
        apri(finestra, nome)
        finestra.root.update()
        s = finestra.schermata
        s.apri([f])
        time.sleep(.05)
        finestra.root.update()
        assert "firma digitale" in s.guida.cget("text"), nome
        if nome == "Compila moduli":
            assert s.campo[1]["nome"] == "nome" and s.area
        s.libera()
        finestra.schermata = None


def test_modulo_senza_campi(finestra, crea_pdf):  # noqa: F811
    s = apri_con(finestra, "Compila moduli", crea_pdf())
    assert "non ha campi" in s.guida.cget("text")
    next(w for w in finestra.azioni.winfo_children() if w.cget("text") == "Scrivi sopra la pagina").invoke()
    s.root.update()
    assert finestra.strumento.nome == "Aggiungi testo e foto" and len(finestra.schermata.riquadri) == 3


# ---------------------------------------------------------------- aggiungi
def test_scrive_evidenzia_e_spunta(finestra, crea_pdf, tmp_path):  # noqa: F811
    s = apri_con(finestra, "Aggiungi testo e foto", crea_pdf())
    sulla_pagina(s, (.3, .3))
    assert s.scelto and str(s.pulsante_salva.cget("state")) == "disabled"  # vuoto: non c'è ancora niente
    sulla_pagina(s, (.3, .4))
    assert len(s.posti) == 1  # quello lasciato vuoto è sparito
    s.casella.insert("1.0", "Mario Rossi")
    s.scritto()
    assert str(s.pulsante_salva.cget("state")) == "normal"
    larga = s.scelto.area[2] - s.scelto.area[0]
    s.cambia_misura(1)
    assert s.scelto.segno["misura"] == 13 and s.scelto.area[2] - s.scelto.area[0] > larga
    a = list(s.scelto.area)
    sulla_pagina(s, (a[2], a[3]), (a[2] + (a[2] - a[0]), a[3]))
    assert s.scelto.segno["misura"] == pytest.approx(26, abs=1.5)
    s.cambia_colore("Blu")
    s.cambia_modo("evidenzia")
    sulla_pagina(s, (80 / 595, 97 / 842))
    assert s.scelto.segno == {"tipo": "evidenzia", "colore": "Giallo"}
    s.cambia_modo("spunta")
    sulla_pagina(s, (.5, .6))
    assert (s.scelto.area[0] + s.scelto.area[2]) / 2 == pytest.approx(.5, abs=.01) and s.scelto.segno["colore"] == "Blu"
    Image.new("RGB", (300, 200), "red").save(tmp_path / "foto.png")
    s.metti_immagine(tmp_path / "foto.png")
    (tmp_path / "rotta.png").write_bytes(b"no")
    s.metti_immagine(tmp_path / "rotta.png")
    assert "Non riesco a leggere l'immagine" in s.guida.cget("text") and len(s.posti) == 4
    with pymupdf.open(salva(finestra, s)) as d:
        assert "Mario Rossi" in d[0].get_text() and len(d[0].get_images()) == 1 and "Mario" not in d[1].get_text()


# ---------------------------------------------------------------- tutte
@pytest.mark.parametrize("scelta", ["it", "en"])
@pytest.mark.parametrize("nome", ["Organizza pagine", "Ritaglia PDF", "Filigrana", "Firma PDF", "Oscura dati riservati",
                                  "Compila moduli", "Aggiungi testo e foto"])
def test_tutto_visibile_nella_finestra_piu_piccola(finestra, crea_pdf, tmp_path, nome, scelta):  # noqa: F811
    lingua.imposta(scelta)
    finestra.root.geometry("{}x{}".format(*finestra.root.minsize()))
    finestra.iniziali = [crea_modulo(tmp_path / "modulo.pdf") if nome == "Compila moduli" else crea_pdf(pagine=20)]
    finestra.apri_strumento(next(s for s in finestra.strumenti if s.nome == nome))
    finestra.root.update()
    s = finestra.schermata
    if nome == "Firma PDF":
        s.finestra.chiudi()
        s.pronta({"tipo": "scritta", "testo": "Mario", "stile": "Corsivo", "colore": "Nero"}, .4)
    elif nome == "Organizza pagine":
        s.scegli_riquadro(s.riquadri[0])
        s.elimina()
        s.scegli_riquadro(s.riquadri[0])
    elif nome == "Ritaglia PDF":
        s.imposta([.1, .1, .9, .9])
        s.mostra_salva()
    elif nome == "Oscura dati riservati":
        s.testo.set("testo")
        s.copri_tutte()
    elif nome == "Aggiungi testo e foto":
        sulla_pagina(s, (.3, .3))
    finestra.root.update()

    def controlla(zona):
        for w in zona.winfo_children():
            if w.winfo_manager() and w.winfo_class() not in ("Canvas", "Toplevel"):
                assert w.winfo_width() >= w.winfo_reqwidth(), (w, w.winfo_width(), w.winfo_reqwidth())
                assert w.winfo_rooty() + w.winfo_height() <= finestra.root.winfo_rooty() + finestra.root.winfo_height(), w
                controlla(w)
    controlla(finestra.contenitore)
