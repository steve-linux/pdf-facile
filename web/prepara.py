"""Prepara i componenti della versione web nella cartella site/app/motore.

    python3 web/prepara.py

Scarica una volta sola (poi restano in ~/.cache/pdf-facile-web) Pyodide, cioè Python per il
browser, le librerie e i dati OCR, e ci aggiunge il programma preso da app/. Serve solo la
libreria standard di Python. Le versioni sono fissate e controllate con l'impronta SHA-256.
Va rilanciato dopo ogni modifica in app/, a web/ponte.py o a questo file.
"""
import hashlib
import importlib
import io
import json
import shutil
import sys
import tarfile
import urllib.request
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import MagicMock

RADICE = Path(__file__).resolve().parent.parent
MOTORE = RADICE / "site" / "app" / "motore"
DEPOSITO = Path.home() / ".cache" / "pdf-facile-web"

VERSIONE = "0.29.5"
PYPI = "https://files.pythonhosted.org/packages/"
TESSDATA = "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/87416418657359cb625c412a48b6e1d6d41c29bd/"
DA_SCARICARE = {  # indirizzo: SHA-256
    f"https://github.com/pyodide/pyodide/releases/download/{VERSIONE}/pyodide-{VERSIONE}.tar.bz2":
        "7ae170fe06a68d11f15cbf77fc78488b4712cfbfade81c87e9b4010973cd67c8",
    "https://registry.npmjs.org/tesseract.js-core/-/tesseract.js-core-6.1.2.tgz":
        "1b5863e7d912de9fc639222a38ede7876b2344565f8ad8d9527b242b0d793e24",
    TESSDATA + "ita.traineddata": "b8f89e1e785118dac4d51ae042c029a64edb5c3ee42ef73027a6d412748d8827",
    TESSDATA + "eng.traineddata": "7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2",
    PYPI + "71/4d/4041fddff079a2cd0c87612afe74a16d2cf032b2aa73ecddbc6bca2a04fe/pdf2docx-0.5.13-py3-none-any.whl":
        "a293e9e78d89b12a4a43fcefba1346de220681c3daf20b8a7d3e1fce77f0fe97",
    PYPI + "c0/da/977ded879c29cbd04de313843e76868e6e13408a94ed6b987245dc7c8506/openpyxl-3.1.5-py2.py3-none-any.whl":
        "5282c12b107bffeef825f4617dc029afaf41d0ea60823bbb665ef3079dc79de2",
    PYPI + "c1/8b/5fe2cc11fee489817272089c4203e679c63b570a5aaeb18d852ae3cbba6a/et_xmlfile-2.0.0-py3-none-any.whl":
        "7a91720bc756843502c3b7504c77b8fe44217c85c537d85037f0f536151b2caa",
    PYPI + "d0/00/1e03a4989fa5795da308cd774f05b704ace555a70f9bf9d3be057b680bcf/python_docx-1.2.0-py3-none-any.whl":
        "3fd478f3250fbbbfd3b94fe1e985955737c145627498896a8a6bf81f4baf66c7",
}

NUCLEO = ["pyodide.js", "pyodide.asm.js", "pyodide.asm.wasm", "python_stdlib.zip"]
LIBRERIE = ["pymupdf", "pillow", "pillow-heif", "cffi", "pycparser", "numpy", "opencv-python", "lxml",
            "fonttools", "typing-extensions"]
LIBRERIE_PYPI = {  # nome: (cosa si importa, da cosa dipende)
    "pdf2docx": (["pdf2docx"], ["pymupdf", "python-docx", "fonttools", "numpy", "opencv-python"]),
    "python-docx": (["docx"], ["lxml", "typing-extensions"]),
    "openpyxl": (["openpyxl"], ["et-xmlfile"]),
    "et-xmlfile": (["et_xmlfile"], []),
}

# Cosa serve e quando: (librerie, altri file). "base" serve sempre, il resto solo a chi lo usa
GRUPPI = {
    "base": (["pymupdf", "pillow"], ["pyodide.asm.wasm", "python_stdlib.zip"]),
    "heic": (["pillow-heif"], []),
    "word": (["pdf2docx"], []),
    "excel": (["openpyxl"], []),
    "correggi": (["fonttools"], ["caratteri.zip"]),
    "ocr": (["numpy", "opencv-python"], ["tesseract-core-simd-lstm.js", "tesseract-core-simd-lstm.wasm",
                                         "ita.traineddata.bin", "eng.traineddata.bin",
                                         "LiberationSans-Regular.ttf"]),
}


def impronta(dati):
    return hashlib.sha256(dati).hexdigest()


def scarica(indirizzo):
    """File nel deposito, scaricato se manca. Errore se il contenuto non è quello atteso."""
    file = DEPOSITO / indirizzo.rsplit("/", 1)[1]
    for tentativo in range(2):
        if not file.exists():
            print(f"Scarico {file.name}")
            provvisorio = file.with_name(file.name + ".parziale")
            with urllib.request.urlopen(indirizzo) as r, open(provvisorio, "wb") as f:
                shutil.copyfileobj(r, f, 1 << 20)
            provvisorio.replace(file)
        with open(file, "rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() == DA_SCARICARE[indirizzo]:
                return file
        file.unlink()
    sys.exit(f"{indirizzo}: il contenuto non è quello atteso")


def estrai(archivio, voluto):
    """Cartella nel deposito con i soli file dell'archivio per cui voluto(nome) è vero."""
    cartella = DEPOSITO / archivio.name.removesuffix(".tgz").removesuffix(".tar.bz2")
    if not cartella.exists():
        print(f"Apro {archivio.name}")
        provvisoria = cartella.with_name(cartella.name + ".parziale")
        shutil.rmtree(provvisoria, ignore_errors=True)
        provvisoria.mkdir()
        with tarfile.open(archivio, "r|*") as t:
            for voce in t:
                nome = voce.name.rsplit("/", 1)[-1]
                if voce.isfile() and voluto(nome):
                    with open(provvisoria / nome, "wb") as f:
                        shutil.copyfileobj(t.extractfile(voce), f)
        provvisoria.rename(cartella)
    return cartella


def codice():
    """Il programma e il ponte con la pagina, in uno zip sempre uguale a parità di contenuto."""
    file = sorted(f for f in (RADICE / "app").rglob("*.py")
                  if f.name not in ("app.py", "stile.py") and not f.name.startswith("schermata_"))
    file += sorted((RADICE / "app" / "firme").glob("*"))  # i caratteri di "Firma PDF"
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        for f in [*file, RADICE / "web" / "ponte.py"]:
            nome = "ponte.py" if f.name == "ponte.py" else f.relative_to(RADICE / "app").as_posix()
            z.writestr(zipfile.ZipInfo(nome), f.read_bytes(), zipfile.ZIP_DEFLATED)
    return buffer.getvalue()


def strumenti():
    """Nomi, descrizioni e opzioni presi dal programma, senza installare le sue librerie."""
    for nome in ("pymupdf", "PIL", "pdf2docx", "openpyxl", "openpyxl.cell", "openpyxl.cell.cell", "openpyxl.styles",
                 "openpyxl.utils", "cv2", "numpy", "pillow_heif"):
        sys.modules[nome] = MagicMock()
    sys.path.insert(0, str(RADICE / "app"))
    sys.dont_write_bytecode = True
    modulo = importlib.import_module("strumenti")
    def lingue(testo):
        """[italiano, inglese]: la pagina prende quella che serve."""
        return [str(testo), getattr(testo, "inglese", str(testo))]

    elenco = []
    for chiave, s in zip(modulo.ORDINE, modulo.tutti()):
        elenco.append({
            "chiave": chiave, "nome": lingue(s.nome), "descrizione": lingue(s.descrizione),
            "estensioni": sorted(s.estensioni), "ordinabile": s.ordinabile, "minimo": s.minimo_file, "nota": lingue(s.nota),
            "schermata": bool(s.schermata),
            "opzioni": [{"chiave": o.chiave, "etichetta": lingue(o.etichetta), "scelte": o.scelte and [lingue(v) for v in o.scelte],
                         "predefinito": o.predefinito if o.scelte else lingue(o.predefinito), "aiuto": lingue(o.aiuto),
                          "segreto": o.segreto, "immagine": o.immagine} for o in s.opzioni],
        })
    return elenco


def main():
    DEPOSITO.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor() as gruppo:
        file = {f.name: f for f in gruppo.map(scarica, DA_SCARICARE)}
    shutil.rmtree(MOTORE, ignore_errors=True)
    MOTORE.mkdir(parents=True)

    inizi = tuple(n.replace("-", "_") + "-" for n in LIBRERIE)
    pyodide = estrai(file[f"pyodide-{VERSIONE}.tar.bz2"],
                     lambda n: n in (*NUCLEO, "pyodide-lock.json") or n.startswith(inizi))
    lock = json.loads((pyodide / "pyodide-lock.json").read_text())
    scelte = {n: lock["packages"][n] for n in LIBRERIE}
    for nome in NUCLEO + [p["file_name"] for p in scelte.values()]:
        shutil.copyfile(pyodide / nome, MOTORE / nome)
    for nome, (importa, dipende) in LIBRERIE_PYPI.items():
        f = next(f for n, f in file.items() if n.startswith(nome.replace("-", "_") + "-"))
        shutil.copy(f, MOTORE)
        scelte[nome] = {"name": nome, "version": f.name.split("-")[1], "file_name": f.name, "install_dir": "site",
                        "sha256": impronta(f.read_bytes()), "package_type": "package", "imports": importa,
                        "depends": dipende, "unvendored_tests": False}
    lock["packages"] = scelte
    (MOTORE / "pyodide-lock.json").write_text(json.dumps(lock))

    tesseract = estrai(file["tesseract.js-core-6.1.2.tgz"], lambda n: n in GRUPPI["ocr"][1])
    for f in tesseract.iterdir():
        shutil.copyfile(f, MOTORE / f.name)
    for lingua in ("ita", "eng"):
        shutil.copy(file[f"{lingua}.traineddata"], MOTORE / f"{lingua}.traineddata.bin")
    shutil.copy(RADICE / "web" / "caratteri.zip", MOTORE)
    with zipfile.ZipFile(MOTORE / "caratteri.zip") as z:
        z.extract("LiberationSans-Regular.ttf", MOTORE)

    programma = codice()
    nome_codice = f"codice-{impronta(programma)[:12]}.zip"
    # L'elenco cambia a ogni versione e la pagina lo chiede sempre al sito. I componenti stanno in una
    # cartella che ha per nome la loro impronta: il browser li può tenere per sempre
    gruppi = {nome: descrivi(librerie, altri, scelte) for nome, (librerie, altri) in GRUPPI.items()}
    gruppi["base"]["file"][nome_codice] = [len(programma)] * 2
    insieme = impronta("".join(impronta(f.read_bytes()) for f in sorted(MOTORE.iterdir())).encode())[:12]
    componenti = MOTORE.rename(MOTORE.with_name("motore-nuovo"))
    MOTORE.mkdir()
    componenti.rename(MOTORE / insieme)
    (MOTORE / nome_codice).write_bytes(programma)  # cambia più spesso: non fa riscaricare il resto
    (MOTORE.parent / "elenco.json").write_text(json.dumps(
        {"cartella": f"motore/{insieme}/", "codice": f"motore/{nome_codice}", "gruppi": gruppi, "strumenti": strumenti()}, ensure_ascii=False, indent=1), "utf-8")
    totale = sum(f.stat().st_size for f in (MOTORE / insieme).iterdir())
    print(f"Pronto: {totale / 1e6:.0f} MB in {MOTORE}")
    for nome, g in gruppi.items():
        nuovi = [p[1] for f, p in g["file"].items() if nome == "base" or f not in gruppi["base"]["file"]]
        print(f"  {nome}: {sum(nuovi) / 1e6:.1f} MB da scaricare")


def descrivi(librerie, altri, tutte):
    """{librerie, file: {nome: [peso, byte che passano davvero dalla rete]}}"""
    da_vedere, nomi = list(librerie), []
    while da_vedere:
        n = da_vedere.pop()
        if n not in nomi:
            nomi.append(n)
            da_vedere += tutte[n.lower()]["depends"]
    pesi = {}
    for f in [tutte[n]["file_name"] for n in nomi] + altri:
        dati = (MOTORE / f).read_bytes()
        # il sito comprime da solo questi tipi di file
        scarico = len(zlib.compress(dati)) if f.endswith((".wasm", ".js", ".ttf")) else len(dati)
        pesi[f] = [len(dati), scarico]
    return {"librerie": librerie, "file": pesi}


if __name__ == "__main__":
    main()
