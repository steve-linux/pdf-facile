/* Le prove del programma (tests/) eseguite con i componenti della versione web, OCR compreso.

     python3 web/prepara.py
     pip download --only-binary=:all: -d build/pytest pytest
     node web/prove.mjs build/pytest [opzioni di pytest]                                      */
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const radice = path.resolve(import.meta.dirname, "..");
const app = path.join(radice, "site/app");
const elenco = JSON.parse(fs.readFileSync(path.join(app, "elenco.json"), "utf8"));
const componenti = path.join(app, elenco.cartella);
const [cartellaPytest, ...opzioni] = process.argv.slice(2);
const leggi = (...parti) => new Uint8Array(fs.readFileSync(path.join(...parti)));

const { loadPyodide } = require(path.join(componenti, "pyodide.js"));
const py = await loadPyodide({ indexURL: componenti });
const librerie = Object.values(elenco.gruppi).flatMap((g) => g.librerie);
await py.loadPackage(librerie, { messageCallback() {} });
for (const f of fs.readdirSync(cartellaPytest).filter((n) => n.endsWith(".whl"))) {
  py.unpackArchive(leggi(cartellaPytest, f), "zip", { extractDir: "/lib/python3.13/site-packages" });
}
py.unpackArchive(leggi(app, elenco.codice), "zip", { extractDir: "/progetto/app" });
py.unpackArchive(leggi(componenti, "caratteri.zip"), "zip", { extractDir: "/usr/share/fonts/truetype/dejavu" });
py.FS.mkdirTree("/progetto/tests");
for (const f of fs.readdirSync(path.join(radice, "tests")).filter((n) => n.endsWith(".py"))) {
  py.FS.writeFile(`/progetto/tests/${f}`, leggi(radice, "tests", f));
}
// solo perché le prove importano anche quelle della finestra, che qui non si fanno
py.FS.writeFile("/progetto/app/app.py", "");

// l'OCR è quello vero di motore.js: se ne prende la funzione senza avviare tutto il worker
const motore = fs.readFileSync(path.join(app, "motore.js"), "utf8");
const TesseractCore = require(path.join(componenti, "tesseract-core-simd-lstm.js"));
const modulo = await TesseractCore({ TesseractProgress() {}, print() {}, printErr() {} });
for (const l of ["ita", "eng"]) modulo.FS.writeFile(`${l}.traineddata`, leggi(componenti, `${l}.traineddata.bin`));
const api = new modulo.TessBaseAPI();
api.Init(null, "ita+eng", 1);
const funzione = motore.match(/function leggiImmagine[^]*?\n}\n/)[0];
const leggiImmagine = vm.runInThisContext(`(tesseract) => { ${funzione} return leggiImmagine; }`)({ modulo, api });
py.FS.mkdirTree("/caratteri");
py.FS.writeFile("/caratteri/LiberationSans-Regular.ttf", leggi(componenti, "LiberationSans-Regular.ttf"));

py.globals.set("opzioni", py.toPy(opzioni));
py.globals.set("leggi", leggiImmagine);
process.exitCode = py.runPython(`
import importlib, os, sys
from unittest.mock import MagicMock
importlib.invalidate_caches()
for m in ("tkinter", "tkinter.ttk", "tkinter.filedialog", "tkinter.messagebox"):
    sys.modules[m] = MagicMock()
sys.path.insert(0, "/progetto/app")
os.chdir("/progetto")
import ponte, pytest
ponte.attiva_ocr(leggi)
finestra = "test_clic_riscrivi_salva or test_uscire_senza_salvare_chiede or test_errori_della_schermata"
finestra += " or test_clicca_le_storte or test_molte_pagine or test_gira_insieme or test_piu_file or test_se_un_file or test_tutto_visibile"
int(pytest.main(["-q", "-rs", "-p", "no:cacheprovider", "-k", f"not ({finestra})",
                 "tests/test_strumenti.py", "tests/test_correggi.py", "tests/test_ruota.py", "tests/test_lingua.py", "tests/test_pagine.py",
                 "tests/test_oscura.py", "tests/test_moduli_aggiungi.py", "tests/test_fogli_pulizia.py", *opzioni]))
`);
