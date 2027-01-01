# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

PDF Facile: strumenti PDF offline per Windows e Linux (Python + Tkinter), più una versione web che esegue
lo stesso codice Python nel browser. Codice, commenti, commit e scritte sono in italiano; i dettagli per
l'utente e per chi sviluppa sono nel `README.md`.

## Comandi

```bash
pip install -r requirements.txt pytest        # Python 3.13 nelle prove automatiche
python app/app.py                             # avvia il programma

xvfb-run -a python -m pytest tests            # tutte le prove (senza xvfb-run se c'è uno schermo)
xvfb-run -a python -m pytest tests/test_oscura.py -k nome_della_prova    # una sola
```

Le prove hanno bisogno di Tk. Nei container cloud il `python3` predefinito può non averlo: installa `python3-tk` e
`python3.12-venv` con apt e crea l'ambiente con `/usr/bin/python3.12 -m venv`. Senza i dati OCR in `app/tessdata/`
(non sono nel repository) le prove dell'OCR vengono saltate (si vede con `-rs`); per farle girare:

```bash
mkdir -p app/tessdata
for l in ita eng; do curl -fsSL -o app/tessdata/$l.traineddata \
  https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/4.1.0/$l.traineddata; done
```

Versione web (Node 22), da rifare dopo ogni modifica in `app/` o a `web/ponte.py`:

```bash
python3 web/prepara.py                        # crea site/app/motore/ e site/app/elenco.json, ignorati da git
pip download --only-binary=:all: -d build/pytest pytest
node web/prove.mjs build/pytest -k test_oscura    # le stesse prove dentro Pyodide; senza -k le fa tutte
python3 -m http.server -d site                # http://localhost:8000/app/
```

Installatori: `bash installatore/crea_appimage.sh` e `bash installatore/prova_appimage.sh` (Linux, il secondo usa
Docker); per Windows vedi il README. Non è configurato nessun linter.

## Architettura

Un solo insieme di strumenti, due interfacce:

- **`app/strumenti/`**: uno strumento per file, ciascuno con `STRUMENTO = Strumento(...)`. L'ordine e l'elenco
  sono `ORDINE` in `__init__.py`. La logica sta in `esegui(file, opzioni, ctx)`, che non sa niente
  dell'interfaccia: parla solo con `ctx` (`log`, `avviso`, `avanzamento`, `controlla`) e restituisce i file creati.
- **Programma**: `app/app.py` costruisce da `STRUMENTO` la schermata "elenco di file + Avvia" ed esegue lo
  strumento in un thread che comunica con la finestra tramite una coda. Chi è `ordinabile` riceve tutti i file
  insieme, gli altri un file per volta, così un errore non ferma i successivi.
- **Schermate proprie**: con `schermata=` uno strumento sostituisce quella standard. Gerarchia:
  `SchermataPagine` (griglia di miniature) → `SchermataFoglio` (una pagina per volta) → `SchermataOggetti` (cose da
  spostare sulla pagina). `SchermataCorreggi` è a parte. Queste lavorano senza thread: `ctx.controlla()` aggiorna
  la finestra, quindi va chiamato spesso nei cicli lunghi.
- **Versione web**: `web/prepara.py` mette in uno zip `app/` (senza `app.py`, `stile.py` e `schermata_*`) e ricava
  `elenco.json` dagli `STRUMENTO`. `site/app/app.js` è l'interfaccia, `motore.js` il worker con Pyodide,
  `web/ponte.py` il collegamento tra i due. Le schermate proprie sono riscritte in JavaScript (`app.js`,
  `schermate.js`, `scrivere.js`; le sceglie `vaiA()` in `app.js`) e usano la stessa logica Python: una modifica al comportamento di una schermata va fatta
  da entrambe le parti.

## Regole da rispettare

- I file originali non si modificano né si sovrascrivono mai: i nomi dei risultati passano da `nome_libero` o
  `cartella_risultati` in `comune.py`, i PDF si aprono con `apri_pdf` o `apri_come_pdf`.
- Il testo delle eccezioni arriva all'utente così com'è: `ValueError` con una frase semplice, nelle due lingue.
- Ogni scritta è in italiano e in inglese: `t("...", "...")` se si usa subito, `Doppia("...", "...")` per ciò che si
  prepara una volta sola (nomi, opzioni). In `opzioni` arriva sempre la scelta italiana. Nei file JavaScript
  c'è una `t(...)` equivalente; il sito inglese è `site/en/`.
- In `strumenti/` e negli altri moduli condivisi niente `tkinter` né `schermata_*` importati in cima al file: nel
  browser non esistono. La schermata si importa dentro la funzione `schermata()` (vedi `dividi.py`).
- `pymupdf` resta sotto la 1.28 (le versioni successive spostano le lettere quando si toglie una parola; lo controlla
  `tests/test_correggi.py`), e il codice deve funzionare anche con la 1.26.3 di Pyodide.
- Il sito sta in una sottocartella di GitHub Pages: nessun link che comincia con `/`. Le regole di sicurezza (CSP)
  sono scritte sia nelle pagine sia in `netlify.toml`: vanno cambiate insieme.

## Aggiungere o rinominare uno strumento

Oltre al file in `app/strumenti/` e a `ORDINE`:

- `tests/test_sito.py` pretende che nomi e descrizioni in `site/index.html` e `site/en/index.html` siano identici a
  quelli del programma, che il gruppo sia in `GRUPPI` di `site/app/app.js` e l'icona in `site/img/strumenti.svg`.
- Se usa l'OCR: `CON_OCR` in `web/ponte.py`. Se usa altre librerie: `GRUPPO` e `carica` in `motore.js`, `GRUPPI`
  in `web/prepara.py`, e l'elenco dei moduli finti in `strumenti()` dello stesso file se si importano in cima.
- `web/prove.mjs` elenca a mano i file di prova da eseguire e quelle della finestra da escludere: un file nuovo in
  `tests/` va aggiunto lì.

## Pubblicazione

- Non pubblicare niente (Netlify, GitHub Pages, Releases) senza il consenso esplicito di Stefano per quella
  pubblicazione, nemmeno con azioni che ne farebbero partire una automatica.
- Il sito va su GitHub Pages solo avviando a mano il flusso *Pubblica il sito* (`sito.yml`).
- A ogni push su `main`, `installatore.yml` mette Windows e AppImage in una **bozza** di versione, che si pubblica a
  mano. Il numero è `Versione` in `installatore/pdf_facile.iss`: se quella versione è già pubblicata la bozza non si crea.
