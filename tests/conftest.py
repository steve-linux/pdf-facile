import sys
from pathlib import Path

import pymupdf
import pytest
from PIL import Image, ImageDraw, ImageFont

APP = Path(__file__).resolve().parent.parent / "app"
sys.path.insert(0, str(APP))

import lingua  # noqa: E402
from comune import Annullato  # noqa: E402

FONT = next((f for f in (Path("C:/Windows/Fonts/arial.ttf"), Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
             if f.exists()), None)


@pytest.fixture(autouse=True)
def in_italiano():
    """Le prove controllano le scritte italiane, qualunque sia la lingua del computer."""
    lingua.imposta("it")
    yield
    lingua.imposta("it")


class CtxProva:
    """Sostituto di Contesto: ricorda messaggi e avvisi, si può fermare dopo n controlli."""

    def __init__(self, ferma_dopo=None):
        self.messaggi, self.avvisi, self.passi = [], [], []
        self.ferma_dopo = ferma_dopo

    def log(self, testo):
        self.messaggi.append(testo)

    def avviso(self, testo):
        self.avvisi.append(testo)

    def avanzamento(self, fatto, totale):
        self.passi.append(fatto / totale)

    def controlla(self):
        if self.ferma_dopo is not None:
            self.ferma_dopo -= 1
            if self.ferma_dopo < 0:
                raise Annullato()


@pytest.fixture
def ctx():
    return CtxProva()


@pytest.fixture
def crea_pdf(tmp_path):
    def crea(nome="prova.pdf", pagine=3, rotazione=0, **salva):
        doc = pymupdf.open()
        for n in range(1, pagine + 1):
            p = doc.new_page()
            p.insert_text((72, 100), f"Questo è il testo della pagina {n}", fontsize=14)
            p.set_rotation(rotazione)
        out = tmp_path / nome
        doc.save(out, **salva)
        return out
    return crea


@pytest.fixture
def crea_scansione(tmp_path):
    def crea(nome="scansione.png", righe=("Fattura numero 42", "Totale da pagare entro marzo"),
             sfondo="white", colore="black"):
        im = Image.new("RGB", (1240, 1754), sfondo)
        d = ImageDraw.Draw(im)
        font = ImageFont.truetype(str(FONT), 44) if FONT else ImageFont.load_default(44)
        for i, r in enumerate(righe):
            d.text((120, 200 + i * 120), r, fill=colore, font=font)
        out = tmp_path / nome
        im.save(out)
        return out
    return crea
