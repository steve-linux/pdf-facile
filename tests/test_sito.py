"""La home del sito mostra gli stessi strumenti del programma e della versione web."""
import re
from pathlib import Path

import pytest

import strumenti
from lingua import imposta, mostra

SITO = Path(__file__).resolve().parent.parent / "site"


@pytest.mark.parametrize("lingua, pagina", [("it", "index.html"), ("en", "en/index.html")])
def test_home_con_tutti_gli_strumenti(lingua, pagina):
    imposta(lingua)
    app = "app/" if lingua == "it" else "../app/"
    riquadri = re.findall(rf'<li class="(\w+)"><a class="riquadro" href="{app}\?{lingua}#(\w+)"><svg.*?#(\w+)"/></svg>'
                          r"<strong>(.*?)</strong><span>(.*?)</span>", (SITO / pagina).read_text("utf-8"))
    assert [(r[1], r[3], r[4]) for r in riquadri] == [
        (chiave, mostra(s.nome), mostra(s.descrizione)) for chiave, s in zip(strumenti.ORDINE, strumenti.tutti())]
    # stesso colore e stessa icona nella versione web
    gruppi = dict(re.findall(r'^  (\w+): \[\[.*?\], "([\w ]+)"\],$', (SITO / "app/app.js").read_text("utf-8"), re.M))
    icone = re.findall(r'<symbol id="(\w+)"', (SITO / "img/strumenti.svg").read_text("utf-8"))
    for gruppo, chiave, icona, *_ in riquadri:
        assert chiave == icona and chiave in icone and chiave in gruppi[gruppo].split()


@pytest.mark.parametrize("pagina", ["index.html", "en/index.html", "app/index.html"])
def test_link_interni(pagina):
    """Il sito sta in una sottocartella (steve-linux.github.io/pdf-facile): niente link che partono da "/"."""
    testo = (SITO / pagina).read_text("utf-8")
    for link in re.findall(r'(?:href|src)="([^"]*)"', testo):
        assert not link.startswith("/"), link
        if not link.startswith(("https://", "#")):
            file = (SITO / pagina).parent / re.split("[?#]", link)[0]
            assert (file / "index.html" if file.is_dir() else file).is_file(), link
    # GitHub Pages non manda intestazioni: le regole di sicurezza stanno nella pagina, prima di tutto il resto
    assert testo.index("Content-Security-Policy") < testo.index("<link")
