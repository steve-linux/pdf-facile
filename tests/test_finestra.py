"""La finestra vera, guidata dal test. Serve uno schermo (su Linux: xvfb-run)."""
import threading
import time
import tkinter as tk
from pathlib import Path

import pytest

import app as modulo
import lingua
from strumenti import Strumento


@pytest.fixture
def finestra(monkeypatch):
    try:
        root = modulo.crea_finestra()
    except tk.TclError:
        pytest.skip("nessuno schermo disponibile")
    avvisi = []
    monkeypatch.setattr(modulo.messagebox, "showinfo", lambda *a, **k: avvisi.append(a[1]))
    a = modulo.App(root, [])
    a.avvisi_mostrati = avvisi
    yield a
    root.destroy()


def apri(a, nome, file=()):
    a.apri_strumento(next(s for s in a.strumenti if s.nome == nome))
    if file:
        a.aggiungi(file)
    a.root.update()


def leggi_scritte(w):
    trovati = []
    for f in w.winfo_children():
        if f.winfo_class() in ("Button", "TButton", "Label"):
            trovati.append(str(f.cget("text")))
        trovati += leggi_scritte(f)
    return trovati


def aspetta(a, stato="finito", secondi=30):
    fine = time.time() + secondi
    while a.stato != stato:
        assert time.time() < fine, "il lavoro non finisce"
        a.root.update()
        time.sleep(0.02)
    a.root.update()


def test_avvia_acceso_solo_quando_serve(finestra, crea_pdf):
    apri(finestra, "Unisci PDF")
    assert str(finestra.pulsante_avvia.cget("state")) == "disabled"
    finestra.aggiungi([crea_pdf("a.pdf")])
    assert "ancora 1 file" in finestra.guida.cget("text")
    assert str(finestra.pulsante_avvia.cget("state")) == "disabled"
    finestra.aggiungi([crea_pdf("b.pdf")])
    assert str(finestra.pulsante_avvia.cget("state")) == "normal"


def test_a_fine_lavoro_avvia_non_c_e_piu(finestra, crea_pdf):
    apri(finestra, "Numeri di pagina", [crea_pdf()])
    finestra.avvia()
    aspetta(finestra)
    visibili = leggi_scritte(finestra.contenitore)
    assert finestra.esito == "ok"
    assert "Fatto!" in visibili and "Apri il file" in visibili and "Apri la cartella" in visibili
    assert "Avvia" not in visibili and "Ferma" not in visibili
    assert "prova (numerato).pdf" in finestra.dettaglio_esito.cget("text")


def test_ricercabile_dice_dove_cercare(finestra, crea_pdf, monkeypatch):
    s = next(s for s in finestra.strumenti if s.nome == "Rendi PDF ricercabile")
    # senza file creati: il testo c'era già, e si può cercare nell'originale
    for creati, esito in (lambda file: [], "neutro"), (lambda file: file, "ok"):
        monkeypatch.setattr(s, "esegui", lambda file, opzioni, ctx: creati(file))
        apri(finestra, "Rendi PDF ricercabile", [crea_pdf()])
        finestra.avvia()
        aspetta(finestra)
        assert finestra.esito == esito and "Ctrl+F" in finestra.dettaglio_esito.cget("text")
        finestra.mostra_home()
    apri(finestra, "Numeri di pagina", [crea_pdf()])
    finestra.avvia()
    aspetta(finestra)
    assert "Ctrl+F" not in finestra.dettaglio_esito.cget("text")


def test_dopo_la_fine_cambiare_opzione_riaccende_avvia(finestra, crea_pdf):
    apri(finestra, "Numeri di pagina", [crea_pdf()])
    finestra.avvia()
    aspetta(finestra)
    finestra.valori["posizione"].set("In basso a destra")
    finestra.root.update()
    assert finestra.stato == "pronto" and "Avvia" in leggi_scritte(finestra.contenitore)


def test_nuovi_file_dopo_la_fine_sostituiscono_i_vecchi(finestra, crea_pdf):
    apri(finestra, "Numeri di pagina", [crea_pdf("a.pdf")])
    finestra.avvia()
    aspetta(finestra)
    finestra.aggiungi([crea_pdf("b.pdf")])
    finestra.aggiungi([crea_pdf("c.pdf")])
    assert [f.name for f in finestra.file] == ["b.pdf", "c.pdf"]


def test_errore_su_un_file_solo(finestra, crea_pdf, tmp_path):
    rotto = tmp_path / "rotto.pdf"
    rotto.write_bytes(b"x")
    apri(finestra, "Numeri di pagina", [crea_pdf(), rotto])
    finestra.avvia()
    aspetta(finestra)
    assert finestra.esito == "avviso"
    assert finestra.titolo_esito.cget("text") == "Finito, ma 1 file non è riuscito"
    assert "rotto.pdf" in finestra.dettaglio_esito.cget("text")
    assert len(finestra.creati) == 1


def test_tutto_non_riuscito(finestra, tmp_path):
    rotto = tmp_path / "rotto.pdf"
    rotto.write_bytes(b"x")
    apri(finestra, "Numeri di pagina", [rotto])
    finestra.avvia()
    aspetta(finestra)
    visibili = leggi_scritte(finestra.azioni)
    assert finestra.esito == "errore" and "Riprova" in visibili and "Apri la cartella" not in visibili


def test_immagine_saltata_non_e_un_fatto(finestra, crea_scansione, tmp_path):
    rotta = tmp_path / "rotta.jpg"
    rotta.write_bytes(b"x")
    apri(finestra, "Immagini in PDF", [crea_scansione(), rotta])
    finestra.avvia()
    aspetta(finestra)
    assert finestra.esito == "avviso"


def test_ferma_e_comandi_spenti(finestra, crea_pdf):
    via = threading.Event()

    def lento(file, opzioni, ctx):
        while True:
            via.set()
            time.sleep(0.01)
            ctx.controlla()

    finestra.apri_strumento(Strumento("Lento", "prova", {".pdf"}, lento))
    finestra.aggiungi([crea_pdf()])
    finestra.avvia()
    via.wait(5)
    finestra.root.update()
    assert all(str(w.cget("state")) == "disabled" for w, _ in finestra.comandi)
    finestra.mostra_home()  # durante il lavoro non si esce
    assert finestra.strumento.nome == "Lento"
    finestra.ferma()
    aspetta(finestra)
    assert finestra.titolo_esito.cget("text") == "Operazione fermata"
    assert all(str(w.cget("state")) != "disabled" for w, _ in finestra.comandi)
    finestra.mostra_home()
    assert finestra.strumento is None


def test_icona(finestra, capsys):
    modulo.metti_icona(finestra.root)
    finestra.root.update()
    assert capsys.readouterr().err == ""


def test_file_non_adatti(finestra, tmp_path):
    apri(finestra, "Numeri di pagina")
    finestra.aggiungi([tmp_path])  # cartella vuota
    assert finestra.file == [] and "PDF" in finestra.avvisi_mostrati[0]


def test_apri_la_cartella_su_linux(finestra, crea_pdf, monkeypatch):
    lanciati = []
    monkeypatch.setattr(modulo.sys, "platform", "linux")
    monkeypatch.delattr(modulo.os, "startfile", raising=False)
    monkeypatch.setattr(modulo.shutil, "which", lambda c: f"/usr/bin/{c}")
    monkeypatch.setattr(modulo.subprocess, "Popen", lambda c, **k: lanciati.append(c))
    f = crea_pdf()
    apri(finestra, "Numeri di pagina", [f])
    finestra.avvia()
    aspetta(finestra)
    finestra.apri_cartella()
    finestra.apri_file()
    assert lanciati == [["xdg-open", str(f.parent)], ["xdg-open", str(finestra.creati[0])]]


def campi_testo(w):
    return [f for f in w.winfo_children() if f.winfo_class() == "TEntry"] + \
        [c for f in w.winfo_children() for c in campi_testo(f)]


def pulsante_con(w, testo):
    for f in w.winfo_children():
        if f.winfo_class() in ("TButton", "TCheckbutton") and f.cget("text") == testo:
            return f
        if trovato := pulsante_con(f, testo):
            return trovato


def test_password_nascosta_finche_non_si_chiede(finestra):
    apri(finestra, "Metti password")
    campi = campi_testo(finestra.contenitore)
    assert len(campi) == 2 and all(c.cget("show") == "•" for c in campi)
    casella = pulsante_con(finestra.contenitore, "Mostra password")
    casella.invoke()
    assert all(c.cget("show") == "" for c in campi)
    casella.invoke()
    assert all(c.cget("show") == "•" for c in campi)
    apri(finestra, "Numeri di pagina")
    assert all(c.cget("show") == "" for c in campi_testo(finestra.contenitore))


@pytest.mark.skipif(modulo.TkinterDnD is None, reason="tkinterdnd2 non installato")
def test_senza_trascinamento_non_resta_una_finestra_a_meta(monkeypatch):
    class Difettosa(tk.Tk):
        def __init__(self, **nome):
            super().__init__(**nome)
            raise RuntimeError("tkdnd non si carica")

    try:
        tk.Tk().destroy()
    except tk.TclError:
        pytest.skip("nessuno schermo disponibile")
    monkeypatch.setattr(modulo, "TkinterDnD", type("Finto", (), {"Tk": Difettosa}))
    root = modulo.crea_finestra()
    try:
        assert tk._default_root is root
        a = modulo.App(root, [])
        apri(a, "Metti password")
        pulsante_con(a.contenitore, "Mostra password").invoke()
        assert all(c.cget("show") == "" for c in campi_testo(a.contenitore))
    finally:
        root.destroy()


def test_password_mai_nei_messaggi(finestra, crea_pdf, capfd):
    """Quello che va su stdout e stderr è ciò che finisce in registro.txt."""
    apri(finestra, "Metti password", [crea_pdf()])
    finestra.valori["password"].set("Segreta1")
    finestra.valori["ripeti"].set("Segreta1")
    finestra.avvia()
    aspetta(finestra)
    assert finestra.esito == "ok"
    visibili = [finestra.registro.get("1.0", "end"), *leggi_scritte(finestra.contenitore)]
    protetto = finestra.creati[0]
    apri(finestra, "Togli password", [protetto])
    finestra.valori["password"].set("Sbagliata9")
    finestra.avvia()
    aspetta(finestra)
    assert finestra.esito == "errore"
    visibili += [finestra.registro.get("1.0", "end"), *leggi_scritte(finestra.contenitore)]
    visibili += capfd.readouterr()
    assert not any("Segreta1" in v or "Sbagliata9" in v for v in visibili)


@pytest.mark.parametrize("scelta", ["it", "en"])
def test_riquadri_tutti_visibili_nella_finestra_piu_piccola(finestra, scelta):
    """Anche con l'avviso dei file aperti da "Invia a", che occupa una riga in più."""
    lingua.imposta(scelta)
    a = finestra
    a.iniziali = [Path("documento.pdf")]
    a.mostra_home()
    a.root.geometry("{}x{}".format(*a.root.minsize()))
    a.root.update()
    griglia = a.contenitore.winfo_children()[-1]
    assert len(griglia.winfo_children()) == len(a.strumenti)
    for riquadro in griglia.winfo_children():
        for scritta in riquadro.winfo_children():
            assert scritta.winfo_width() >= scritta.winfo_reqwidth(), scritta.cget("text")
            assert scritta.winfo_height() >= scritta.winfo_reqheight(), scritta.cget("text")
        assert riquadro.winfo_rooty() + riquadro.winfo_height() <= a.root.winfo_rooty() + a.root.winfo_height()


def test_cambiare_lingua(finestra, crea_pdf, monkeypatch, tmp_path):
    monkeypatch.setattr(lingua, "_file", lambda: tmp_path / "impostazioni" / "lingua.txt")
    pulsante_con(finestra.contenitore, "English").invoke()
    assert lingua.iniziale() == "en"  # la scelta resta anche alla prossima apertura
    assert "Merge PDF" in leggi_scritte(finestra.contenitore)
    apri(finestra, "Numeri di pagina", [crea_pdf()])
    assert finestra.guida.cget("text") == "1 file ready: press Start."
    assert finestra.valori["posizione"].get() == "Bottom centre"
    finestra.valori["formato"].set("Page 1 of 10")
    finestra.avvia()
    aspetta(finestra)
    assert finestra.titolo_esito.cget("text") == "Done!"
    assert finestra.creati[0].name == "prova (numbered).pdf"
    with modulo.strumenti.importlib.import_module("comune").apri_pdf(finestra.creati[0]) as doc:
        assert "Page 1 of 3" in doc[0].get_text()
    finestra.mostra_home()
    pulsante_con(finestra.contenitore, "Italiano").invoke()
    assert lingua.iniziale() == "it" and "Unisci PDF" in leggi_scritte(finestra.contenitore)
