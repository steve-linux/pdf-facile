/* Il motore di PDF Facile: Python nel browser (Pyodide), in un worker separato dalla pagina.
   Riceve i file dalla pagina e li elabora in memoria: non li manda da nessuna parte. */
"use strict";
/* global SITO: l'indirizzo della cartella di questo file, lo scrive app.js quando avvia il worker */
let QUI;  // cartella dei componenti, vedi elenco.json
let py, ponte, elenco, avvio, lingua;
let tesseract;
const pronti = new Map();     // gruppo -> promessa di caricamento
const scaricati = new Set();  // file già contati nella barra
let attesi = 0, arrivati = 0;

const manda = (evento, dato) => postMessage({ evento, dato });

/* Conta i byte dei componenti mentre arrivano, chiunque li chieda. */
const fetchVero = self.fetch.bind(self);
self.fetch = async (indirizzo, opzioni) => {
  const nome = String(indirizzo.url || indirizzo).split("/").pop();
  const risposta = await fetchVero(indirizzo, opzioni);
  if (!risposta.ok) throw new Error(`componente non scaricato (${risposta.status})`);
  if (!scaricati.has(nome) || !risposta.body || typeof TransformStream === "undefined") return risposta;
  let ultimo = 0;
  const conta = new TransformStream({
    transform(pezzo, controllo) {
      arrivati += pezzo.byteLength;
      const ora = Date.now();
      if (ora - ultimo > 100) {
        ultimo = ora;
        manda("carico", { arrivati, attesi });
      }
      controllo.enqueue(pezzo);
    },
  });
  return new Response(risposta.body.pipeThrough(conta), { status: 200, headers: risposta.headers });
};

function annuncia(gruppo) {
  for (const [nome, [peso]] of Object.entries(elenco.gruppi[gruppo].file)) {
    if (!scaricati.has(nome)) {
      scaricati.add(nome);
      attesi += peso;
    }
  }
  manda("carico", { arrivati, attesi });
}

async function prendi(nome, cartella = QUI) {
  return new Uint8Array(await (await fetch(cartella + nome)).arrayBuffer());
}

function serve(gruppo) {
  if (!pronti.has(gruppo)) {
    const promessa = carica[gruppo]();
    pronti.set(gruppo, promessa);
    promessa.catch(() => pronti.delete(gruppo));  // senza rete: si può riprovare
  }
  return pronti.get(gruppo);
}

async function librerie(gruppo) {
  await py.loadPackage(elenco.gruppi[gruppo].librerie, { messageCallback() {}, errorCallback: console.warn });
  // se manca la rete loadPackage non dà errore
  const caricate = Object.keys(py.loadedPackages).map((n) => n.toLowerCase());
  if (elenco.gruppi[gruppo].librerie.some((n) => !caricate.includes(n))) throw new Error("componente non scaricato");
}

const carica = {
  async base() {
    annuncia("base");
    const codice = prendi(elenco.codice, SITO);
    codice.catch(() => {});
    importScripts(QUI + "pyodide.js");
    py = await loadPyodide({ indexURL: QUI, stdout() {}, stderr: (t) => console.debug(t) });
    await librerie("base");
    py.unpackArchive(await codice, "zip", { extractDir: "/programma" });
    py.runPython("import sys, importlib; sys.path.insert(0, '/programma'); importlib.invalidate_caches()");
    py.FS.mkdirTree("/lavoro");
    ponte = py.pyimport("ponte");
    ponte.parla(lingua);
  },
  async heic() {
    annuncia("heic");
    await librerie("heic");
    ponte.attiva_heic();
  },
  async word() {
    annuncia("word");
    await librerie("word");
  },
  async excel() {
    annuncia("excel");
    await librerie("excel");
  },
  async correggi() {
    annuncia("correggi");
    const [caratteri] = await Promise.all([prendi("caratteri.zip"), librerie("correggi")]);
    py.unpackArchive(caratteri, "zip", { extractDir: "/usr/share/fonts" });
  },
  async ocr() {
    annuncia("ocr");
    importScripts(QUI + "tesseract-core-simd-lstm.js");
    const [ita, eng, carattere, nucleo] = await Promise.all([
      prendi("ita.traineddata.bin"), prendi("eng.traineddata.bin"), prendi("LiberationSans-Regular.ttf"),
      prendi("tesseract-core-simd-lstm.wasm"), librerie("ocr"),
    ]);
    const modulo = await TesseractCore({ wasmBinary: nucleo, TesseractProgress() {}, print() {}, printErr() {} });
    modulo.FS.writeFile("ita.traineddata", ita);
    modulo.FS.writeFile("eng.traineddata", eng);
    const api = new modulo.TessBaseAPI();
    if (api.Init(null, "ita+eng", 1)) throw new Error("l'OCR non si avvia");
    tesseract = { modulo, api };
    py.FS.mkdirTree("/caratteri");
    py.FS.writeFile("/caratteri/LiberationSans-Regular.ttf", carattere);
    ponte.attiva_ocr(leggiImmagine);
  },
};

/* Chiamata da Python: immagine PGM -> PDF con il solo testo, invisibile, e JSON con le posizioni. */
function leggiImmagine(immagine, dpi) {
  const { modulo, api } = tesseract;
  const dati = immagine.toJs();
  modulo.FS.writeFile("/input", dati);  // il nome che SetImageFile si aspetta
  if (api.SetImageFile(1, 0)) throw new Error("immagine non leggibile");
  api.SetSourceResolution(dpi);
  api.Recognize(null);
  const scrittore = new modulo.TessPDFRenderer("testo", "/", true);
  scrittore.BeginDocument("");
  scrittore.AddImage(api);
  scrittore.EndDocument();
  modulo._free(scrittore);
  const letto = api.GetJSONText();
  api.Clear();
  const pdf = modulo.FS.readFile("/testo.pdf");
  modulo.FS.unlink("/testo.pdf");
  modulo.FS.unlink("/input");
  return [pdf, letto];
}

const senzaProxy = (valore) => {
  if (!valore?.toJs) return valore;
  const copia = valore.toJs({ dict_converter: Object.fromEntries });
  valore.destroy();
  return copia;
};

function ritira(percorso) {
  const dati = py.FS.readFile(percorso);
  py.FS.unlink(percorso);
  return { nome: percorso.split("/").pop(), dati: new Blob([dati], { type: tipo(percorso) }) };
}

function tipo(nome) {
  return {
    pdf: "application/pdf", zip: "application/zip", txt: "text/plain", md: "text/markdown",
    docx: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    xlsx: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
  }[nome.split(".").pop()] || "application/octet-stream";
}

let numero = 0;
async function metti(file) {
  // ognuno nella sua cartella: due file possono avere lo stesso nome
  const cartella = `/lavoro/${++numero}`;
  py.FS.mkdirTree(cartella);
  const percorso = `${cartella}/${file.name.replaceAll("/", "-")}`;
  let dati;
  try {
    dati = await file.arrayBuffer();
  } catch (e) {  // sul telefono capita se il file è stato scelto dopo un po': basta sceglierlo di nuovo
    if (["NotReadableError", "NotFoundError"].includes(e.name)) e.tipo = "file";
    throw e;
  }
  py.FS.writeFile(percorso, new Uint8Array(dati));
  return percorso;
}

const GRUPPO = { pdf_word: "word", pdf_excel: "excel", correggi_testo: "correggi" };
const rotazione = (nome, ...dati) => senzaProxy(ponte.rotazione[nome](...dati));
const correzione = (nome, ...dati) => senzaProxy(ponte.correzione[nome](...dati));

const azioni = {
  /* Scarica in anticipo quello che servirà di sicuro. */
  async prepara({ chiave }) {
    await serve("base");
    if (GRUPPO[chiave]) await serve(GRUPPO[chiave]);
  },
  async esegui({ chiave, file, opzioni }) {
    await azioni.prepara({ chiave });
    if (file.some((f) => /\.hei[cf]$/i.test(f.name))) await serve("heic");
    const percorsi = [];
    try {
      for (const f of file) percorsi.push(await metti(f));
      if (percorsi.some((p) => ponte.serve_ocr(chiave, p))) await serve("ocr");
      manda("inizio");
      const esito = senzaProxy(ponte.esegui(chiave, py.toPy(percorsi), py.toPy(opzioni), manda));
      return { ...esito, creati: esito.creati.map(ritira), memoria: py._module.HEAPU8.length };
    } finally {
      try {
        for (const p of percorsi) ponte.pulisci(p.slice(0, p.lastIndexOf("/")));
      } catch {}  // il motore si è bloccato: la pagina ne avvia uno nuovo
    }
  },
  async apri({ file }) {
    await azioni.prepara({ chiave: "correggi_testo" });
    const percorso = await metti(file);
    return correzione("apri", percorso);
  },
  pagina: ({ n, larghezza, massimo }) => correzione("pagina", n, larghezza, massimo),
  correggi: ({ n, indice, nuovo }) => correzione("correggi", n, indice, nuovo),
  annulla: () => correzione("annulla"),
  salva() {
    const esito = correzione("salva");
    return { ...esito, creati: esito.creati.map(ritira) };
  },
  async apriPagine({ file }) {
    await serve("base");
    const percorso = await metti(file);
    const esito = rotazione("apri", percorso);
    if (esito.errore) ponte.pulisci(percorso.slice(0, percorso.lastIndexOf("/")));
    return esito;
  },
  miniatura: ({ percorso, n, lato }) => new Blob([rotazione("miniatura", percorso, n, lato)], { type: "image/jpeg" }),
  cornicePagina: ({ percorso, n }) => rotazione("cornice", percorso, n),
  bianca: ({ percorso, n }) => rotazione("bianca", percorso, n),
  async anteprima({ percorso, n, lato, opzioni }) {
    const esito = rotazione("anteprima", percorso, n, lato, py.toPy(opzioni));
    return esito.errore ? esito : new Blob([esito.dati], { type: "image/jpeg" });
  },
  firma({ firma, larga, alta }) {
    const esito = rotazione("firma", py.toPy(firma), larga, alta);
    return esito.errore ? esito : { ...esito, dati: new Blob([esito.dati], { type: "image/png" }) };
  },
  parole: ({ percorso, n }) => rotazione("parole", percorso, n),
  cerca: ({ percorso, testo }) => rotazione("cerca", percorso, testo),
  segno({ segno, scala }) {
    const esito = rotazione("segno", py.toPy(segno), scala);
    return esito.errore ? esito : { ...esito, dati: new Blob([esito.dati], { type: "image/png" }) };
  },
  campi: ({ percorso }) => rotazione("campi", percorso),
  riempi: ({ percorso, valori, pagine }) => rotazione("riempi", percorso, py.toPy(valori), py.toPy(pagine)),
  /* Un logo, un'immagine o la foto di una firma: resta a disposizione finché la pagina è aperta. */
  async mettiImmagine({ file }) {
    if (/\.hei[cf]$/i.test(file.name)) await serve("heic");
    return metti(file);
  },
  scegliPagine: ({ gruppo, testo, totale }) => rotazione("scegli", gruppo, testo, totale),
  salvaPagine({ chiave, percorso, opzioni }) {
    const esito = senzaProxy(ponte.esegui(chiave, py.toPy([percorso]), py.toPy(opzioni), manda));
    return { ...esito, creati: esito.creati.map(ritira) };
  },
  lasciaPagine() {
    if (!ponte) return;  // si è usciti prima che il programma fosse caricato
    for (const p of rotazione("chiudi")) ponte.pulisci(p.slice(0, p.lastIndexOf("/")));
  },
};

onmessage = async ({ data: { id, azione, lingua: scelta, ...dati } }) => {
  if (lingua !== scelta) {
    lingua = scelta;
    ponte?.parla(lingua);
  }
  try {
    if (!elenco) {
      avvio ||= fetchVero(SITO + "elenco.json", { cache: "no-cache" }).then((r) => r.json());
      elenco = await avvio.finally(() => (avvio = null));
      QUI = SITO + elenco.cartella;
    }
    postMessage({ id, valore: await azioni[azione](dati) });
  } catch (e) {
    console.error(e);
    const testo = String(e?.message || e);
    const memoria = /memory|alloc|RangeError/i.test(testo + e?.name);
    const rete = e instanceof TypeError && /fetch|network|load/i.test(testo) || /componente non scaricato/.test(testo);
    postMessage({ id, errore: e?.tipo === "file" ? "file" : memoria ? "memoria" : rete ? "rete" : "altro", testo, fatale: Boolean(e?.pyodide_fatal_error) });
  }
};
