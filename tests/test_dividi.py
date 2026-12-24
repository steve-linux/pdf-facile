"""La schermata di "Dividi / estrai pagine"."""
import pymupdf
import pytest
from test_finestra import apri, finestra, leggi_scritte  # noqa: F811, F401

import lingua
import schermata_dividi
from schermata_dividi import DIVIDI, ESTRAI, PESO


def apri_dividi(a, *file):
    a.iniziali = list(file)
    apri(a, "Dividi / estrai pagine")
    return a.schermata


class Clic:
    def __init__(self, s, r, maiusc=False):
        s.mostra_riquadro(r)
        s.root.update()
        s.aggiorna()
        self.state = int(maiusc)
        self.x = r.x + s.lato / 2 - s.tela.canvasx(0)
        self.y = r.y + s.lato / 2 - s.tela.canvasy(0)


def clicca(s, *pagine, maiusc=False):
    """Le pagine come le vede l'utente, dalla 1."""
    for n in pagine:
        s.clic(Clic(s, s.riquadri[n - 1], maiusc))


def leggi(pdf):
    with pymupdf.open(pdf) as d:
        return [int(p.get_text().split()[-1]) for p in d]


def spento(s):
    return str(s.pulsante_salva.cget("state")) == "disabled"


def test_clicca_le_pagine_da_tenere(finestra, crea_pdf):  # noqa: F811
    s = apri_dividi(finestra, crea_pdf(pagine=30))
    assert spento(s)
    clicca(s, 28, 3, 1, 2, 9, 9)  # la 9 no: due clic
    assert s.quali.get() == "1-3, 28" and "4 pagine scelte su 30" in leggi_scritte(finestra.azioni)
    s.salva()
    assert "Fatto!" in leggi_scritte(finestra.azioni) and finestra.creati[0].name == "prova (pagine 1-3, 28).pdf"
    assert leggi(finestra.creati[0]) == [1, 2, 3, 28]
    clicca(s, 5)  # si continua con lo stesso PDF
    assert s.quali.get() == "1-3, 5, 28" and not spento(s)


def test_maiusc_e_togliere_qualche_pagina(finestra, crea_pdf):  # noqa: F811
    s = apri_dividi(finestra, crea_pdf(pagine=20))
    clicca(s, 4)
    clicca(s, 11, maiusc=True)
    assert s.quali.get() == "4-11"
    s.tutte()
    clicca(s, 7)
    assert s.quali.get() == "1-6, 8-20"
    s.nessuna()
    assert s.quali.get() == "" and spento(s)


def test_pagine_scritte_a_mano(finestra, crea_pdf):  # noqa: F811
    s = apri_dividi(finestra, crea_pdf(pagine=8))
    s.quali.set("7, 1-3")
    clicca(s, 5)  # l'ordine l'ha scelto l'utente: la nuova va in fondo
    assert s.quali.get() == "7, 1-3, 5"
    s.quali.set("7, 99")
    assert "99" in s.guida.cget("text") and spento(s)
    s.quali.set("7, 2")
    s.salva()
    assert leggi(finestra.creati[0]) == [7, 2]


def test_clicca_dove_comincia_un_altro_pdf(finestra, crea_pdf):  # noqa: F811
    s = apri_dividi(finestra, crea_pdf(pagine=6))
    clicca(s, 2)
    s.cambia_modo(DIVIDI)
    assert spento(s)
    clicca(s, 1, 3, 5, 6, 5)  # la 1 comincia già un PDF, la 5 torna com'era
    assert "Otterrai 3 PDF" in leggi_scritte(finestra.azioni) and s.pulsante_salva.cget("text") == "Crea 3 PDF"
    assert [s.scritta(r)[0] for r in s.riquadri] == ["PDF 1  ·  1", "2", "PDF 2  ·  3", "4", "5", "PDF 3  ·  6"]
    s.salva()
    assert sorted(map(leggi, finestra.creati[0].iterdir())) == [[1, 2], [3, 4, 5], [6]]
    s.taglia_tutto()
    assert s.pulsante_salva.cget("text") == "Crea 6 PDF"
    s.togli_tagli()
    assert spento(s)
    s.cambia_modo(ESTRAI)
    assert s.quali.get() == "2" and not spento(s)


def test_dividi_per_peso(finestra, tmp_path):  # noqa: F811
    from test_fogli_pulizia import rumore

    doc = pymupdf.open()
    for n in range(6):
        doc.new_page().insert_image((72, 100, 500, 500), stream=rumore(560, 560, n))
    doc.save(tmp_path / "foto.pdf")
    s = apri_dividi(finestra, tmp_path / "foto.pdf")
    s.cambia_modo(PESO)
    assert s.peso.get() == "10" and spento(s) and "non serve" in s.guida.cget("text")
    s.peso.set("tanto")
    assert spento(s) and "MB" in s.guida.cget("text")
    s.peso.set("0,5")
    clicca(s, 3)
    assert not spento(s)
    s.salva()
    assert finestra.esito == "ok"
    file = list(finestra.creati[0].iterdir())
    assert len(file) > 1 and all(f.stat().st_size <= 500_000 for f in file)
    assert "un altro peso" in s.guida.cget("text")  # qui le pagine non si cliccano
    s.cambia_modo(ESTRAI)
    assert spento(s)


def test_piu_file(finestra, crea_pdf):  # noqa: F811
    s = apri_dividi(finestra, crea_pdf("a.pdf", pagine=2), crea_pdf("b.pdf", pagine=5))
    s.quali.set("1, 4")
    assert [d.scelte for d in s.documenti] == [[], [0, 3]] and not spento(s)  # a.pdf non ha la 4
    s.quali.set("2")
    s.salva()
    assert [f.name for f in finestra.creati] == ["a (pagina 2).pdf", "b (pagina 2).pdf"]
    clicca(s, 3)  # la prima di b.pdf: adesso sono diverse
    assert s.quali.get() == ""


def test_ferma(finestra, crea_pdf, tmp_path, monkeypatch):  # noqa: F811
    s = apri_dividi(finestra, crea_pdf(pagine=9))
    s.cambia_modo(DIVIDI)
    s.taglia_tutto()
    finestra.root.after(1, finestra.ferma)
    s.salva()
    assert finestra.esito == "neutro" and [f.name for f in tmp_path.iterdir()] == ["prova.pdf"]
    s.salva_di_nuovo(s.documenti)
    assert finestra.esito == "ok"
    vero = schermata_dividi.esegui
    monkeypatch.setattr(schermata_dividi, "esegui", lambda *a: (_ for _ in ()).throw(PermissionError()))
    s.salva_di_nuovo(s.documenti)
    assert finestra.esito == "errore" and "permesso" in finestra.dettaglio_esito.cget("text")
    monkeypatch.setattr(schermata_dividi, "esegui", vero)


@pytest.mark.parametrize("scelta", ["it", "en"])
def test_tutto_visibile_nella_finestra_piu_piccola(finestra, crea_pdf, scelta):  # noqa: F811
    lingua.imposta(scelta)
    finestra.root.geometry("{}x{}".format(*finestra.root.minsize()))
    finestra.iniziali = [crea_pdf(pagine=20)]
    finestra.apri_strumento(next(s for s in finestra.strumenti if s.nome == "Dividi / estrai pagine"))
    s = finestra.schermata
    s.tutte()
    for modo in (ESTRAI, DIVIDI, PESO):
        s.cambia_modo(modo)
        finestra.root.update()
        for zona in (s.zona.master, s.zona, finestra.azioni):
            for w in zona.winfo_children():
                assert w.winfo_width() >= w.winfo_reqwidth(), w
