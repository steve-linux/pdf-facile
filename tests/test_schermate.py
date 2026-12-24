"""Le schermate di organizza, firma, filigrana e ritaglia."""
from types import SimpleNamespace

import pymupdf
import pytest
from PIL import Image
from test_finestra import apri, finestra, leggi_scritte  # noqa: F401

import lingua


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


# ---------------------------------------------------------------- tutte
@pytest.mark.parametrize("scelta", ["it", "en"])
@pytest.mark.parametrize("nome", ["Organizza pagine", "Ritaglia PDF", "Filigrana", "Firma PDF"])
def test_tutto_visibile_nella_finestra_piu_piccola(finestra, crea_pdf, nome, scelta):  # noqa: F811
    lingua.imposta(scelta)
    finestra.root.geometry("{}x{}".format(*finestra.root.minsize()))
    finestra.iniziali = [crea_pdf(pagine=20)]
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
    finestra.root.update()

    def controlla(zona):
        for w in zona.winfo_children():
            if w.winfo_manager() and w.winfo_class() not in ("Canvas", "Toplevel"):
                assert w.winfo_width() >= w.winfo_reqwidth(), (w, w.winfo_width(), w.winfo_reqwidth())
                assert w.winfo_rooty() + w.winfo_height() <= finestra.root.winfo_rooty() + finestra.root.winfo_height(), w
                controlla(w)
    controlla(finestra.contenitore)
