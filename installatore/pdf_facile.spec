# Ricetta di PyInstaller: mette in una cartella il programma, Python e i componenti.
# Uso (dalla cartella principale): pyinstaller --noconfirm installatore/pdf_facile.spec
import re
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, copy_metadata

RADICE = Path(SPECPATH).parent
APP = RADICE / "app"
ICONA = APP / "icona.ico"

if not all((APP / "tessdata" / f"{l}.traineddata").exists() for l in ("ita", "eng")):
    raise SystemExit("Mancano i dati OCR in app/tessdata: vedi il README, 'Creare l'installatore'.")

# Gli strumenti sono caricati per nome: vanno elencati, così i nuovi entrano da soli
hiddenimports = [f"strumenti.{f.stem}" for f in (APP / "strumenti").glob("*.py") if f.stem != "__init__"]

# Tutto quello che sta in app/ e non è codice: dati OCR, icona...
datas = [(str(f), str(f.relative_to(APP).parent)) for f in APP.rglob("*")
         if f.is_file() and f.suffix not in (".py", ".pyc") and f.name != "registro.txt"]

# Licenze: del programma, di Python e dei componenti
datas.append((str(RADICE / "LICENSE"), "licenze"))
if (Path(sys.base_prefix) / "LICENSE.txt").exists():
    datas.append((str(Path(sys.base_prefix) / "LICENSE.txt"), "licenze/python"))
for riga in (RADICE / "requirements.txt").read_text(encoding="utf-8").splitlines():
    nome = re.match(r"[\w.-]*", riga.strip())[0]  # senza la versione: "pymupdf>=1.26" -> "pymupdf"
    if nome:
        datas += copy_metadata(nome, recursive=True)

binaries = []
for pacchetto in ("pymupdf", "docx", "tkinterdnd2", "pillow_heif"):
    d, b, h = collect_all(pacchetto)
    datas += d
    binaries += b
    hiddenimports += h

if sys.platform.startswith("linux"):  # PyInstaller la lascia fuori, ma non tutti i sistemi ce l'hanno
    binaries.append((str(Path(sys.prefix) / "lib" / "libxcb.so.1"), "."))
    hiddenimports.append("PIL._tkinter_finder")  # l'icona della finestra

a = Analysis([str(APP / "app.py"), str(RADICE / "installatore" / "prova_pacchetto.py")],
             pathex=[str(APP)], datas=datas, binaries=binaries, hiddenimports=hiddenimports,
             excludes=["pytest"])
# OpenCV porta con sé un lettore video (circa 30 MB) che qui non serve
a.binaries = [b for b in a.binaries if "opencv_videoio_ffmpeg" not in b[0]]
# Fa parte della libreria di base di Linux: va usata quella del sistema
a.binaries = [b for b in a.binaries if not b[0].startswith("libmvec.so")]
pyz = PYZ(a.pure)


def programma(nome, escluso, **altro):
    return EXE(pyz, [s for s in a.scripts if s[0] != escluso], exclude_binaries=True, name=nome,
               icon=str(ICONA) if ICONA.exists() else None, upx=False, **altro)


finestra = programma("PDF Facile", "prova_pacchetto", console=False)
# Serve solo alle prove automatiche: l'installatore non lo include
prova = programma("prova_pacchetto", "app", console=True)
COLLECT(finestra, prova, a.binaries, a.datas, name="PDF Facile", upx=False)
