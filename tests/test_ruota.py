"""Ruota pagine: il lavoro e la schermata con le miniature."""
import time

import pymupdf
import pytest
from conftest import CtxProva
from test_finestra import apri, finestra, leggi_scritte  # noqa: F401

import lingua
from lingua import mostra
from miniature import Pagine
from strumenti import ruota
from strumenti.ruota import ALCUNE, DISPARI, PARI, TUTTE, scegli_pagine


def rotazioni(pdf):
    with pymupdf.open(pdf) as d:
        return [p.rotation for p in d]


def test_ognuna_nel_suo_verso(crea_pdf):
    f = crea_pdf(pagine=4)
    [out] = ruota.esegui([f], {"giri": [0, 90, 180, 270]}, CtxProva())
    assert rotazioni(out) == [0, 90, 180, 270] and rotazioni(f) == [0] * 4


def test_si_somma_alla_rotazione_che_c_era(crea_pdf):
    [out] = ruota.esegui([crea_pdf(rotazione=270)], {"giri": [90, 180, 0]}, CtxProva())
    assert rotazioni(out) == [0, 90, 270]


def test_scegli_pagine():
    assert scegli_pagine(TUTTE, "2", 3) == [0, 1, 2]
    assert scegli_pagine(PARI, "", 5) == [1, 3] and scegli_pagine(DISPARI, "", 5) == [0, 2, 4]
    assert scegli_pagine(ALCUNE, "2, 4-", 5) == [1, 3, 4]
    for testo in ("", "9", "due"):
        with pytest.raises(ValueError):
            scegli_pagine(ALCUNE, testo, 5)


def test_miniature(tmp_path):
    doc = pymupdf.open()
    doc.new_page(width=600, height=300)
    doc.new_page(width=300, height=600).set_rotation(90)
    doc.new_page(width=3, height=9000)
    doc.save(tmp_path / "a.pdf")
    p = Pagine(tmp_path / "a.pdf")
    assert [(m.width, m.height) for m in (p.miniatura(0, 100), p.miniatura(1, 100))] == [(100, 50)] * 2
    assert p.miniatura(2, 100).height == 100
    p.chiudi()


# ---------------------------------------------------------------- schermata
class Clic:
    state = 0

    def __init__(self, s, r):
        s.mostra_riquadro(r)
        s.root.update()
        s.aggiorna()
        self.x = r.x + s.lato / 2 - s.tela.canvasx(0)
        self.y = r.y + s.lato / 2 - s.tela.canvasy(0)


def clicca(s, n, volte=1, gradi=90):
    for _ in range(volte):
        s.clic(Clic(s, s.riquadri[n]), gradi)


def apri_ruota(a, *file):
    a.iniziali = list(file)
    apri(a, "Ruota pagine")
    return a.schermata


def test_clicca_le_storte_e_salva(finestra, crea_pdf):  # noqa: F811
    s = apri_ruota(finestra, crea_pdf(pagine=30))
    assert str(s.pulsante_salva.cget("state")) == "disabled"
    clicca(s, 0)
    clicca(s, 1, volte=2)
    clicca(s, 28, gradi=-90)
    clicca(s, 5, volte=4)  # giro completo: torna com'era
    assert "3 pagine girate su 30" in leggi_scritte(finestra.azioni) and s.da_salvare
    s.salva()
    assert "Fatto!" in leggi_scritte(finestra.azioni) and not s.da_salvare
    assert finestra.creati[0].name == "prova (ruotato).pdf"
    attese = [0] * 30
    attese[0], attese[1], attese[28] = 90, 180, 270
    assert rotazioni(finestra.creati[0]) == attese


def test_molte_pagine_si_disegnano_solo_quelle_che_si_vedono(finestra, crea_pdf):  # noqa: F811
    s = apri_ruota(finestra, crea_pdf(pagine=600))
    s.mostra_riquadro(s.riquadri[400])
    fine = time.time() + 20
    while not s.visibili or s.riquadri[400] not in s.pronte:
        assert time.time() < fine
        finestra.root.update()
    assert s.riquadri[400] in s.visibili and len(s.visibili) < 60 and len(s.pronte) < 120


def test_gira_insieme_e_rimetti(finestra, crea_pdf):  # noqa: F811
    s = apri_ruota(finestra, crea_pdf(pagine=5))
    s.gruppo.set(mostra(PARI))
    s.gira_insieme(90)
    s.gira_insieme(90)
    assert [r.giro for r in s.riquadri] == [0, 180, 0, 180, 0]
    s.gruppo.set(mostra(ALCUNE))
    s.gruppo_cambiato()
    s.gira_insieme(90)
    assert "quali pagine" in s.guida.cget("text")
    s.quali.set("1, 4-5")
    s.gira_insieme(-90)
    assert [r.giro for r in s.riquadri] == [270, 180, 0, 90, 270]
    s.com_erano()
    assert not s.da_salvare and not any(r.giro for r in s.riquadri)


def test_piu_file(finestra, crea_pdf, tmp_path):  # noqa: F811
    rotto = tmp_path / "rotto.pdf"
    rotto.write_bytes(b"x")
    s = apri_ruota(finestra, crea_pdf("a.pdf"), rotto, crea_pdf("b.pdf"))
    assert "rotto.pdf" in finestra.avvisi_mostrati[0] and len(s.riquadri) == 6
    s.apri([crea_pdf("c.pdf"), tmp_path / "a.pdf"])  # a.pdf c'è già
    assert len(s.riquadri) == 9
    clicca(s, 4)
    s.salva()
    assert [f.name for f in finestra.creati] == ["b (ruotato).pdf"]
    s.apri([tmp_path / "a.pdf"])  # dopo aver salvato si ricomincia
    assert [d.file.name for d in s.documenti] == ["a.pdf"]


def test_se_un_file_non_si_salva_si_riprova_solo_quello(finestra, crea_pdf, monkeypatch):  # noqa: F811
    import schermata_ruota

    s = apri_ruota(finestra, crea_pdf("a.pdf"), crea_pdf("b.pdf"))
    s.gira_insieme(90)
    vero = ruota.esegui

    def difettoso(file, *altro):
        if file[0].name == "b.pdf":
            raise PermissionError()
        return vero(file, *altro)

    monkeypatch.setattr(schermata_ruota, "esegui", difettoso)
    s.salva()
    assert finestra.esito == "avviso" and s.da_salvare
    monkeypatch.setattr(schermata_ruota, "esegui", vero)
    s.salva_di_nuovo([s.documenti[1]])
    assert finestra.esito == "ok" and [f.name for f in finestra.creati] == ["b (ruotato).pdf"] and not s.da_salvare


def test_uscire_senza_salvare_chiede(finestra, crea_pdf, monkeypatch):  # noqa: F811
    import schermata_pagine

    risposte = [False, True]
    monkeypatch.setattr(schermata_pagine.messagebox, "askyesno", lambda *a: risposte.pop(0))
    s = apri_ruota(finestra, crea_pdf())
    clicca(s, 1)
    finestra.mostra_home()
    assert finestra.schermata is s
    finestra.mostra_home()
    assert finestra.schermata is None and not risposte


@pytest.mark.parametrize("scelta", ["it", "en"])
def test_tutto_visibile_nella_finestra_piu_piccola(finestra, crea_pdf, scelta):  # noqa: F811
    lingua.imposta(scelta)
    finestra.root.geometry("{}x{}".format(*finestra.root.minsize()))
    finestra.iniziali = [crea_pdf(pagine=20)]
    finestra.apri_strumento(next(s for s in finestra.strumenti if s.nome == "Ruota pagine"))
    s = finestra.schermata
    s.gruppo.set(mostra(ALCUNE))
    s.gruppo_cambiato()
    s.gira_insieme(90) or s.gira(s.riquadri, 90)
    finestra.root.update()
    for zona in (s.campo.master, finestra.azioni):
        for w in zona.winfo_children():
            if w.winfo_manager():
                assert w.winfo_width() >= w.winfo_reqwidth(), w
