# PDF Facile

**Strumenti PDF per computer, telefono e tablet. I file restano sul tuo dispositivo.**

*English: PDF Facile is a free, offline PDF toolbox for Windows and Linux, in English and Italian.
See [steve-linux.github.io/pdf-facile/en](https://steve-linux.github.io/pdf-facile/en/).*

PDF Facile è un'alternativa locale e open source ai servizi online come iLovePDF:
unisce, converte, comprime e legge i PDF senza caricare niente su internet.
È pensato per chi non ha esperienza di informatica: una finestra, dei riquadri,
un pulsante **Avvia**.

![Schermata principale di PDF Facile](docs/schermata-principale.png)

## Cosa fa

| Strumento | A cosa serve |
|---|---|
| **Unisci PDF** | Unisce più PDF (e immagini) in uno solo, nell'ordine che scegli |
| **Dividi / estrai pagine** | Mostra tutte le pagine: si cliccano quelle da tenere, o quelle da cui comincia un altro PDF. Divide anche per peso, per esempio in file da 10 MB |
| **Organizza pagine** | Trascini le pagine nell'ordine che vuoi ed elimini quelle che non servono; quelle bianche le trova da solo |
| **Ruota pagine** | Vedi tutte le pagine e clicchi quelle storte o capovolte: ognuna si gira nel suo verso |
| **PDF in Word** | Trasforma PDF, scansioni e foto in documenti Word modificabili |
| **PDF in Excel** | Porta le tabelle in Excel; numeri, percentuali e date diventano valori veri |
| **Foto e PDF in testo** | Ricava il testo da foto, scansioni e PDF e lo salva in un file `.txt` |
| **PDF in Markdown** | Ricava titoli, elenchi, tabelle e collegamenti in un file `.md`, per appunti e siti |
| **Correggi testo** | Clicchi una parola nel PDF, la riscrivi e salvi una copia: una data, un nome, un importo |
| **Compila moduli** | Clicchi i campi di un modulo PDF e li riempi; il risultato si può riaprire e correggere |
| **Aggiungi testo e foto** | Scrivi sulla pagina, evidenzi, metti spunte e immagini: va bene anche per i moduli senza campi |
| **Firma PDF** | Disegni la firma, la scrivi o usi una foto, e la metti dove vuoi sulla pagina |
| **Filigrana** | Mette una scritta o un logo sulle pagine, con l'anteprima mentre scegli |
| **Numeri di pagina** | Scrive "Pagina 1 di 10" in fondo a ogni pagina |
| **Immagini in PDF** | Mette foto e immagini in un PDF, una per pagina A4 |
| **PDF in immagini** | Salva ogni pagina come JPG o PNG |
| **Estrai immagini** | Salva le foto contenute nel PDF, una per una, con la loro qualità |
| **Comprimi PDF** | Rende i PDF più leggeri, per esempio da mandare via email, anche in bianco e nero |
| **Ritaglia PDF** | Toglie i margini, trascinando un riquadro o trovando da solo quelli bianchi |
| **Uniforma in A4** | Porta in A4 le pagine di misure diverse, per esempio scansioni e foto |
| **Più pagine per foglio** | Mette 2 o 4 pagine su ogni A4, per stampare risparmiando carta |
| **Rendi PDF ricercabile** | Nelle scansioni si potrà cercare (Ctrl+F) e copiare il testo |
| **Oscura dati riservati** | Copri nomi, numeri e firme: nella copia vengono cancellati davvero, non solo coperti |
| **Pulisci dati nascosti** | Toglie autore, commenti e allegati prima di inviare un file, e il luogo dalle foto |
| **Metti password** | Crea una copia del PDF che si apre solo con la password |
| **Togli password** | Crea una copia senza password, se conosci quella giusta |
| **Ripara PDF** | Recupera quello che si può dai PDF rovinati che non si aprono più |

**In italiano e in inglese:** il programma, la versione web e il sito seguono la lingua del
computer o del browser; si cambia con il pulsante in alto a destra.

**OCR incluso:** scansioni e foto fatte col telefono vengono lette in italiano
e in inglese, sempre in locale.

![Lo strumento Unisci PDF](docs/unisci-pdf.png)

## Installazione (Windows 10 e 11, a 64 bit)

1. Scarica **`Installa-PDF-Facile.exe`** dalla [pagina delle versioni](https://github.com/steve-linux/pdf-facile/releases/latest).
2. Aprilo e premi **Installa**.
   Se Windows mostra "PC protetto da Windows", clicca *Ulteriori informazioni → Esegui comunque*.
3. Fatto: trovi **PDF Facile** sul Desktop, nel menu Start e nel clic destro → *Invia a*.

Contiene tutto, compreso l'OCR: non servono internet né permessi di amministratore.
Per aggiornare, apri l'installatore della nuova versione. Per togliere il programma
usa *Impostazioni → App* di Windows.

## Installazione (Linux)

Per i computer a 64 bit (x86_64) c'è un file solo, `PDF-Facile-x86_64.AppImage`: contiene tutto,
compreso l'OCR, e non serve internet.

1. Fai clic destro sul file → **Proprietà** e attiva **Eseguibile come programma**
   (il nome cambia un po' da un sistema all'altro). Dal terminale: `chmod +x PDF-Facile-x86_64.AppImage`.
2. Aprilo con un doppio clic.
3. In alto a destra premi **Aggiungi al menu delle applicazioni**: da lì in poi lo apri come gli altri
   programmi, e il file scaricato si può cancellare.

Non chiede la password di amministratore. Per aggiornarlo apri il file della nuova versione e premi
**Metti questa versione nel menu**; per toglierlo premi **Togli dal menu delle applicazioni**.
Se non si apre, avvialo dal terminale con `--appimage-extract-and-run`: funziona anche dove manca FUSE.

## Come si usa

1. Apri **PDF Facile** e clicca lo strumento che ti serve.
2. Trascina i file nella finestra, oppure usa *Aggiungi file...* / *Aggiungi cartella...*.
3. Se servono, scegli le opzioni a destra, poi premi **Avvia**
   (si accende quando ci sono abbastanza file).
4. Quando compare il riquadro verde **Fatto!** il lavoro è finito e già salvato:
   da lì puoi aprire il file o la cartella, oppure passare ad altri file.
   Se qualcosa non è riuscito, il riquadro è giallo o rosso e spiega il perché.

I risultati vengono salvati accanto ai file originali, che non vengono mai
modificati né sovrascritti.

**Correggi testo** ha una schermata sua: apri il PDF, clicca la parola sbagliata,
riscrivila, premi **Correggi** e alla fine **Salva una copia**. Il testo vecchio
viene tolto davvero dal PDF, non solo coperto.

![Lo strumento Correggi testo](docs/correggi-testo.png)

## Limiti da conoscere

- *Firma PDF* mette un segno sulla pagina, come firmare un foglio e scansionarlo: non è una firma digitale
  certificata.
- *Ritaglia PDF* nasconde i margini ma non li cancella dal file: per togliere dati riservati usa *Oscura dati riservati*.
- *Oscura dati riservati* toglie dal file quello che copri: lettere, parti di immagini, testo nascosto delle scansioni,
  e in più allegati, commenti nascosti e proprietà del documento. I moduli non si possono più riempire. Se in una
  pagina resta qualcosa sotto un riquadro, la pagina diventa un'immagine e il programma lo dice. Cerca il testo ma non
  nelle scansioni senza testo: prima di mandare la copia ricontrollala, perché lo stesso dato può essere scritto altrove.
- *Pulisci dati nascosti* non cambia quello che si legge sulla pagina. Avvisa, ma non li toglie, se ci sono livelli spenti o
  qualcosa oltre il bordo delle pagine ritagliate. Le firme digitali non restano, perché contengono il nome di chi firma.
- *Più pagine per foglio* è per stampare: nella copia i collegamenti non funzionano e i moduli non si possono più riempire.
- *Togli le bianche* nel dubbio lascia la pagina: una macchia o un'ombra scura bastano perché resti.
- *Compila moduli* non fa i calcoli che alcuni moduli farebbero da soli, e non apre quelli di tipo XFA, che funzionano
  solo con Adobe Reader. Se il PDF non ha campi si passa ad *Aggiungi testo e foto*.
- *Ripara PDF* recupera le pagine che ci sono ancora: quelle andate perse non tornano, e il programma dice quali.
- *PDF in Markdown* riconosce i titoli dalla grandezza del testo: con le pagine molto elaborate ricontrolla.
- *Correggi testo* serve per piccole correzioni dentro una riga: il testo non va a capo da solo.
  Se è un po' più lungo viene stretto, se è troppo lungo il programma lo dice.
  Per riscrivere interi paragrafi usa *PDF in Word*.
- *Correggi testo* non funziona su scansioni, moduli e scritte inclinate. Se il carattere
  originale non è disponibile ne usa uno simile e avvisa; se il PDF è firmato
  digitalmente, nella copia la firma non è più valida.
- L'OCR può sbagliare qualche carattere: rileggi testi e importi.
  Con le foto funziona meglio se il foglio è dritto, ben illuminato e inquadrato da solo.
- Nel Word ottenuto da una scansione c'è il testo, ma non loghi, timbri e firme.
- Le tabelle molto complesse (celle unite, intestazioni su più righe) possono
  uscire da sistemare a mano in Excel.
- I PDF protetti da password vanno prima sbloccati con **Togli password**: serve
  la password giusta, il programma non può indovinarla né recuperarla.

## Versione web

Gli stessi 27 strumenti si usano anche dal browser, su computer e telefono, senza
installare niente: [steve-linux.github.io/pdf-facile/app](https://steve-linux.github.io/pdf-facile/app/).
I file non vengono caricati: il programma gira dentro il browser. La prima volta
scarica circa 23 MB di componenti, che diventano fino a 60 con Word e OCR; poi il browser li tiene.
I file molto grandi possono non entrare nella memoria di un telefono.

## Per sviluppatori

Il programma è in Python, con interfaccia Tkinter.

```
app/
├── app.py            finestra principale
├── comune.py         file, nomi, immagini, intervalli di pagine
├── fogli.py          pagine intere rimpicciolite o ingrandite su un foglio A4
├── ocr.py            OCR locale (motore Tesseract incluso in PyMuPDF)
├── lingua.py         italiano e inglese
├── stile.py          colori della finestra
├── linux.py          finestre di scelta dei file, voce nel menu e AppImage su Linux
├── caratteri.py      caratteri con cui riscrivere il testo dei PDF
├── schermata_correggi.py   schermata di "Correggi testo"
├── schermata_pagine.py     miniature di tutte le pagine: da qui dividi, ruota e organizza
├── schermata_foglio.py     una pagina alla volta: da qui filigrana, ritaglia e moduli
├── schermata_oggetti.py    cose che si spostano sulla pagina: da qui firma, aggiungi e oscura
├── firme/            caratteri per le firme scritte
└── strumenti/        uno strumento per file
    ├── __init__.py   elenco e ordine degli strumenti
    ├── unisci.py
    └── ...
```

**Aggiungere uno strumento:** crea un file in `app/strumenti/` che definisce
`STRUMENTO = Strumento(nome=..., descrizione=..., estensioni=..., esegui=...)`
e aggiungilo a `ORDINE` in `app/strumenti/__init__.py`. La funzione
`esegui(file, opzioni, ctx)` riceve l'elenco dei file e le opzioni scelte,
scrive i messaggi con `ctx.log(...)`, aggiorna la barra con
`ctx.avanzamento(fatto, totale)` e restituisce i file creati. I problemi che
non fermano il lavoro si segnalano con `ctx.avviso(...)`: compaiono anche alla fine.
Le opzioni (menu a tendina o campi di testo) si dichiarano con `Opzione(...)`
e l'interfaccia le mostra da sola; con `segreto=True` il testo resta nascosto
(per le password, da non scrivere mai nei messaggi o negli errori).

**Le due lingue:** ogni scritta sta nel codice in italiano e in inglese, con `t("Avvia", "Start")`
se si usa subito o `Doppia("Unisci PDF", "Merge PDF")` per nomi, descrizioni e opzioni (vedi
`app/lingua.py`). Lo strumento riceve sempre la scelta italiana, anche quando a schermo si legge
quella inglese. `site/app/app.js` fa lo stesso con la sua `t(...)`; il sito in inglese è `site/en/`.
Con la lingua inglese *PDF in Excel* legge anche i numeri scritti all'inglese (1,234.56).

**Avvio dai sorgenti** (funziona anche su Linux e macOS):

```bash
pip install -r requirements.txt
python app/app.py
```

Uno strumento che non segue lo schema "elenco di file + Avvia" può avere una
schermata propria con `schermata=...` (vedi `correggi_testo.py`).

PyMuPDF è fermo alla 1.27: dalla 1.28 alla 2.3, togliendo una parola, le altre
lettere della riga si spostano. Prima di passare a una versione nuova controlla
che `tests/test_correggi.py` riesca.

Per l'OCR metti `ita.traineddata` ed `eng.traineddata` da
[tessdata_fast](https://github.com/tesseract-ocr/tessdata_fast) nella cartella
`app/tessdata/`. Non serve installare Tesseract.

**Creare l'installatore** (su Windows, con i dati OCR già in `app/tessdata/` e
[Inno Setup 6](https://jrsoftware.org/isinfo.php) installato):

```bash
pip install -r requirements.txt pyinstaller
pyinstaller --noconfirm installatore/pdf_facile.spec
iscc installatore/pdf_facile.iss
```

Il risultato è `dist/Installa-PDF-Facile.exe`: contiene Python, i componenti e i
dati OCR, e si installa senza internet e senza permessi di amministratore in
`%LOCALAPPDATA%\Programs\PDF Facile`. GitHub lo crea e lo prova da solo a ogni
modifica (flusso *Installatori*) e, su `main`, lo mette in una bozza nella pagina Releases. Per una nuova versione cambia
`Versione` in `installatore/pdf_facile.iss`.

**Creare l'AppImage** (su Linux x86_64, non serve installare niente prima):

```bash
bash installatore/crea_appimage.sh    # crea dist/PDF-Facile-x86_64.AppImage
bash installatore/prova_appimage.sh   # la prova su più distribuzioni con Docker
```

Python e Tk vengono da conda-forge, così il file funziona da glibc 2.28 in poi (Ubuntu 20.04, Debian 10,
Fedora 29); lo script si ferma se un componente chiede un sistema più recente.

**Versione web:** usa il codice di `app/` così com'è, con Python per il browser
([Pyodide](https://pyodide.org/)). La pagina è in `site/app/`: `app.js` è l'interfaccia
(`schermate.js` quelle di organizza, firma, filigrana e ritaglia, `scrivere.js` quelle di oscura,
aggiungi e moduli),
`motore.js` il worker che fa il lavoro, `web/ponte.py` li collega agli strumenti.

```bash
python3 web/prepara.py                      # scarica i componenti in site/app/motore
python3 -m http.server -d site              # poi apri http://localhost:8000/app/
pip download --only-binary=:all: -d build/pytest pytest
node web/prove.mjs build/pytest             # le prove, con i componenti della versione web
```

`web/prepara.py` va rilanciato dopo ogni modifica in `app/`; strumenti e opzioni nuovi compaiono
da soli, ma quelli che usano l'OCR o altre librerie vanno aggiunti anche in `ponte.py` e `motore.js`.
Pyodide contiene PyMuPDF 1.26.3: il codice deve funzionare anche con quella versione.

**Prove automatiche:** `pip install pytest`, poi `python -m pytest tests`
(su Linux senza schermo: `xvfb-run python -m pytest tests`).

Quando il programma è avviato senza console, i messaggi tecnici ed eventuali
errori finiscono in `registro.txt` nella cartella del programma
(`%LOCALAPPDATA%\PDFFacile`, oppure `%LOCALAPPDATA%\Programs\PDF Facile\_internal`
se è stato installato con l'installatore `.exe`).

## Componenti usati

- [PyMuPDF](https://github.com/pymupdf/PyMuPDF): lettura e scrittura dei PDF, OCR (AGPL-3.0)
- [pdf2docx](https://github.com/ArtifexSoftware/pdf2docx): conversione in Word (MIT)
- [openpyxl](https://foss.heptapod.net/openpyxl/openpyxl): file Excel (MIT)
- [Pillow](https://python-pillow.org/): immagini (MIT-CMU)
- [OpenCV](https://opencv.org/): pulizia delle immagini prima dell'OCR (Apache-2.0)
- [tkinterdnd2](https://github.com/Eliav2/tkinterdnd2): trascinare i file nella finestra (MIT)
- [Pyodide](https://pyodide.org/): Python nel browser, per la versione web (MPL-2.0)
- [tesseract.js-core](https://github.com/naptha/tesseract.js-core): Tesseract per il browser (Apache-2.0)
- Caratteri Liberation, Carlito, Caladea e DejaVu, per la versione web (licenze in `web/caratteri.zip`)
- Caratteri Dancing Script, Great Vibes, Sacramento e Caveat, per le firme (OFL-1.1, vedi `app/firme/LICENZA.txt`)
- [Tesseract](https://github.com/tesseract-ocr/tesseract): dati di lingua per l'OCR (Apache-2.0)

## Licenza

Copyright (C) 2026 gli autori di PDF Facile.

PDF Facile è software libero, distribuito con la licenza
**GNU Affero General Public License v3** (vedi [LICENSE](LICENSE)), la stessa
di PyMuPDF su cui si basa. Puoi usarlo, studiarlo, modificarlo e
ridistribuirlo gratuitamente. Se distribuisci una versione modificata, anche
quella deve restare open source con la stessa licenza.
