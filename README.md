# PDF Facile

**Strumenti PDF che restano sul tuo computer.**

PDF Facile è un'alternativa locale e open source ai servizi online come iLovePDF:
unisce, converte, comprime e legge i PDF senza caricare niente su internet.
È pensato per chi non ha esperienza di informatica: una finestra, dei riquadri,
un pulsante **Avvia**.

![Schermata principale di PDF Facile](docs/schermata-principale.png)

## Cosa fa

| Strumento | A cosa serve |
|---|---|
| **Unisci PDF** | Unisce più PDF (e immagini) in uno solo, nell'ordine che scegli |
| **PDF in Word** | Trasforma PDF, scansioni e foto in documenti Word modificabili |
| **PDF in Excel** | Porta le tabelle in Excel; numeri, percentuali e date diventano valori veri |
| **Foto e PDF in testo** | Ricava il testo da foto, scansioni e PDF e lo salva in un file `.txt` |
| **Immagini in PDF** | Mette foto e immagini in un PDF, una per pagina A4 |
| **Comprimi PDF** | Rende i PDF più leggeri, per esempio da mandare via email |
| **Dividi / estrai pagine** | Tiene solo alcune pagine (`1-3, 7`) o crea un PDF per pagina |
| **Ruota pagine** | Raddrizza pagine storte o capovolte |
| **PDF in immagini** | Salva ogni pagina come JPG o PNG |
| **Rendi PDF ricercabile** | Nelle scansioni si potrà cercare (Ctrl+F) e copiare il testo |
| **Numeri di pagina** | Scrive "Pagina 1 di 10" in fondo a ogni pagina |
| **Metti password** | Crea una copia del PDF che si apre solo con la password |
| **Togli password** | Crea una copia senza password, se conosci quella giusta |

**OCR incluso:** scansioni e foto fatte col telefono vengono lette in italiano
e in inglese, sempre in locale.

![Lo strumento Unisci PDF](docs/unisci-pdf.png)

## Installazione (Windows 10 e 11)

1. In alto in questa pagina clicca **Code → Download ZIP** ed estrai lo zip.
2. Fai doppio clic su **`Installa PDF Facile.bat`**.
   Se Windows mostra "PC protetto da Windows", clicca *Ulteriori informazioni → Esegui comunque*.
3. Fatto: trovi **PDF Facile** sul Desktop, nel menu Start e nel clic destro → *Invia a*.

L'installazione non chiede permessi di amministratore. Se manca, installa
Python da sola (con `winget`), poi i componenti necessari e circa 7 MB di
dati per l'OCR. Serve internet solo durante l'installazione: dopo, PDF Facile
funziona anche offline.

Per aggiornare, scarica la nuova versione e rilancia l'installazione.
Per togliere il programma usa **`Disinstalla PDF Facile.bat`**.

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

## Limiti da conoscere

- L'OCR può sbagliare qualche carattere: rileggi testi e importi.
  Con le foto funziona meglio se il foglio è dritto, ben illuminato e inquadrato da solo.
- Nel Word ottenuto da una scansione c'è il testo, ma non loghi, timbri e firme.
- Le tabelle molto complesse (celle unite, intestazioni su più righe) possono
  uscire da sistemare a mano in Excel.
- I PDF protetti da password vanno prima sbloccati con **Togli password**: serve
  la password giusta, il programma non può indovinarla né recuperarla.

## Per sviluppatori

Il programma è in Python, con interfaccia Tkinter.

```
app/
├── app.py            finestra principale
├── comune.py         file, nomi, immagini, intervalli di pagine
├── ocr.py            OCR locale (motore Tesseract incluso in PyMuPDF)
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

**Avvio dai sorgenti** (funziona anche su Linux e macOS):

```bash
pip install -r requirements.txt
python app/app.py
```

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
modifica (flusso *Installatore Windows*) e, su `main`, lo mette in una bozza nella pagina Releases. Per una nuova versione cambia
`Versione` in `installatore/pdf_facile.iss`.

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
- [Tesseract](https://github.com/tesseract-ocr/tesseract): dati di lingua per l'OCR (Apache-2.0)

## Licenza

Copyright (C) 2026 gli autori di PDF Facile.

PDF Facile è software libero, distribuito con la licenza
**GNU Affero General Public License v3** (vedi [LICENSE](LICENSE)), la stessa
di PyMuPDF su cui si basa. Puoi usarlo, studiarlo, modificarlo e
ridistribuirlo gratuitamente. Se distribuisci una versione modificata, anche
quella deve restare open source con la stessa licenza.
