/* La pagina di PDF Facile: scelta dello strumento, elenco dei file, opzioni e risultato.
   Il lavoro lo fa motore.js, in un worker. Gli strumenti sono descritti in elenco.json. */
"use strict";
const contenuto = document.getElementById("contenuto");
const TELEFONO = matchMedia("(pointer: coarse)").matches && Math.min(screen.width, screen.height) < 820;
altezzaPiena();
addEventListener("resize", altezzaPiena);
if (window.visualViewport) for (const dove of [visualViewport, window]) dove.addEventListener("resize", lasciaCampo);
const MB = 1048576;
let elenco;
let chiudiSchermata = null;  // () => false se l'utente vuole restare

/* ------------------------------------------------------------ lingua */
/* Quella scelta l'ultima volta, o quella della pagina di partenza (/app/?en), o quella del browser. */
function linguaIniziale() {
  const chiesta = new URLSearchParams(location.search);
  if (chiesta.has("en")) return "en";
  if (chiesta.has("it")) return "it";
  try {
    const scelta = localStorage.getItem("lingua");
    if (scelta === "it" || scelta === "en") return scelta;
  } catch {}  // il browser può vietare di ricordare
  return /^it\b/i.test(navigator.language || "it") ? "it" : "en";
}
let LINGUA = linguaIniziale();
document.documentElement.lang = LINGUA;  // la parte fissa della pagina è in tutte e due, vedi app.css
/* Come in app/lingua.py: ogni scritta sta nel codice nelle due lingue. */
const t = (italiano, inglese) => (LINGUA === "en" ? inglese : italiano);
const mostra = (coppia) => t(...coppia);  // le scritte di elenco.json
document.getElementById("lingua").addEventListener("click", () => {
  LINGUA = LINGUA === "en" ? "it" : "en";
  document.documentElement.lang = LINGUA;
  try { localStorage.setItem("lingua", LINGUA); } catch {}
  if (location.search) history.replaceState(null, "", location.pathname + location.hash);
  if (elenco) mostraHome();
});

/* ------------------------------------------------------------ piccoli aiuti */
function el(nome, attributi = {}, ...figli) {
  const [tag, ...classi] = nome.split(".");
  const e = document.createElement(tag || "div");
  if (classi.length) e.className = classi.join(" ");
  for (const [k, v] of Object.entries(attributi)) {
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k in e && k !== "list") e[k] = v;
    else if (v !== false && v != null) e.setAttribute(k, v);
  }
  e.append(...figli.filter((f) => f != null && f !== false));
  return e;
}
const pulsante = (testo, onclick, classe = "secondario", altro = {}) =>
  el(`button.${classe}`, { type: "button", onclick, ...altro }, testo);
const quanti = (n, uno, tanti, inglese) => `${n} ${t(n === 1 ? uno : tanti, inglese + (n === 1 ? "" : "s"))}`;
const estensione = (nome) => (nome.match(/\.[^.]+$/)?.[0] || "").toLowerCase();
const naturale = new Intl.Collator(LINGUA, { numeric: true, sensitivity: "base" });
function peso(byte) {
  if (byte < 1024) return quanti(byte, "byte", "byte", "byte");
  const [v, u] = byte < MB ? [byte / 1024, "KB"] : [byte / MB, "MB"];
  return `${v.toLocaleString(LINGUA, { maximumFractionDigits: 1 })} ${u}`;
}

/* ------------------------------------------------------------ motore */
class Fermato extends Error {}

const motore = {
  worker: null, richieste: new Map(), prossima: 0, ascolta: null, carico: null,

  avvia() {
    // Un worker preso dal sito non segue le regole di sicurezza scritte nella pagina, uno creato dalla pagina sì:
    // connect-src 'self' vale così anche per il motore, e i file non possono andare a un altro sito
    const qui = JSON.stringify(new URL(".", location.href).href);
    const inizio = URL.createObjectURL(new Blob([`self.SITO = ${qui}; importScripts(SITO + "motore.js");`], { type: "text/javascript" }));
    this.worker = new Worker(inizio);
    this.worker.onmessage = ({ data }) => {
      if (data.evento) {
        if (data.evento === "carico") {
          this.carico = data.dato.arrivati < data.dato.attesi ? data.dato : null;
        }
        this.ascolta?.(data.evento, data.dato);
        return;
      }
      const r = this.richieste.get(data.id);
      this.richieste.delete(data.id);
      if (data.fatale || data.errore === "memoria") this.spegni();
      if (data.errore) r?.rifiuta(Object.assign(new Error(data.testo), { tipo: data.errore }));
      else r?.risolvi(data.valore);
    };
    // il browser non riesce ad avviarlo, o l'ha chiuso perché la memoria è finita
    this.worker.onerror = (e) => {
      e.preventDefault?.();
      const errore = Object.assign(new Error(e.message || ""), { tipo: this.partito ? "memoria" : "avvio" });
      this.spegni(errore);
    };
  },

  chiedi(azione, dati = {}) {
    if (!this.worker) this.avvia();
    return new Promise((risolvi, rifiuta) => {
      const id = ++this.prossima;
      this.richieste.set(id, { risolvi: (v) => { this.partito = true; risolvi(v); }, rifiuta });
      this.worker.postMessage({ id, azione, lingua: LINGUA, ...dati });
    });
  },

  spegni(errore = new Fermato()) {
    this.worker?.terminate();
    this.worker = null;
    this.carico = null;
    for (const r of this.richieste.values()) r.rifiuta(errore);
    this.richieste.clear();
  },
};

function spiega(errore) {
  if (errore.tipo === "memoria") {
    return t("Il file è troppo grande per la memoria di questo dispositivo. ", "The file is too large for this device's memory. ") + (TELEFONO
      ? t("Prova con meno pagine per volta, oppure da un computer.", "Try fewer pages at a time, or use a computer.")
      : t("Prova con meno pagine per volta, o con il programma per computer.", "Try fewer pages at a time, or use the desktop program."));
  }
  if (errore.tipo === "rete") return t("Non riesco a scaricare i componenti: controlla la connessione e riprova.", "I can't download the components: check your connection and try again.");
  if (errore.tipo === "file") return t("Il browser non riesce più a leggere questo file: sceglilo di nuovo.", "The browser can no longer read this file: choose it again.");
  if (errore.tipo === "avvio") return t("Questo browser non riesce ad avviare PDF Facile. Aggiornalo, oppure prova con un altro.", "This browser can't start PDF Facile. Update it, or try another one.");
  if (errore.tipo) {
    console.error(errore);
    return t("Si è verificato un errore imprevisto. Ricarica la pagina e riprova.", "Something unexpected went wrong. Reload the page and try again.");
  }
  return errore.message;
}

/* ------------------------------------------------------------ pagina iniziale */
/* I riquadri sono quelli della home del sito (strumenti.css): chi cambia qui cambi anche là, lo controlla tests/test_sito.py */
const GRUPPI = {
  pagine: [["Pagine", "Pages"], "unisci dividi organizza ruota ritaglia uniforma piu_per_foglio numeri_pagina comprimi"],
  converti: [["Converti", "Convert"], "pdf_word pdf_excel pdf_testo pdf_markdown immagini_pdf pdf_immagini estrai_immagini ricercabile"],
  scrivi: [["Scrivi e firma", "Write and sign"], "correggi_testo aggiungi moduli firma filigrana"],
  proteggi: [["Proteggi e ripara", "Protect and repair"], "oscura pulisci proteggi sblocca ripara"],
};
const gruppo = (chiave) => Object.keys(GRUPPI).find((g) => GRUPPI[g][1].split(" ").includes(chiave));

function segno(chiave) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", "segno");
  svg.setAttribute("aria-hidden", "true");
  svg.append(document.createElementNS(svg.namespaceURI, "use"));
  svg.firstChild.setAttribute("href", `../img/strumenti.svg#${chiave}`);
  return svg;
}

function mostraHome() {
  document.title = t("PDF Facile nel browser", "PDF Facile in your browser");
  document.body.classList.remove("strumento");
  contenuto.replaceChildren(
    el("h1", {}, t("Cosa vuoi fare?", "What do you want to do?")),
    el("p.sotto", {}, t("I file restano sul tuo dispositivo, niente viene caricato su internet.", "Your files stay on your device, nothing is uploaded.")),
    el("fieldset.filtro", {}, el("legend", {}, t("Mostra", "Show")),
      ...[["tutti", [[`Tutti (${elenco.strumenti.length})`, `All (${elenco.strumenti.length})`]]], ...Object.entries(GRUPPI)].map(([valore, [nome]]) =>
        el("label", {}, el("input", { type: "radio", name: "gruppo", value: valore, checked: valore === "tutti" }), el("span", {}, mostra(nome))))),
    el("ul.griglia", {}, ...elenco.strumenti.map((s) =>
      el("li", { className: gruppo(s.chiave) }, el("a.riquadro", { href: `#${s.chiave}` }, segno(s.chiave), el("strong", {}, mostra(s.nome)), el("span", {}, mostra(s.descrizione)))))));
}

/* Quanto resta da scaricare la prima volta, in MB. Poi il browser tiene tutto. */
function daScaricare(...gruppi) {
  const file = Object.assign({}, ...gruppi.map((g) => elenco.gruppi[g].file));
  return Math.round(Object.values(file).reduce((t, [, p]) => t + p, 0) / 1e6);
}

function testata(s) {
  return [
    el("a.indietro", { href: "#" }, t("← Tutti gli strumenti", "← All tools")),
    el("h1", {}, mostra(s.nome)),
    el("p.sotto", {}, mostra(s.descrizione)),
  ];
}

function sceltaFile(s, aggiungi, piu = true) {
  const immagini = s.estensioni.some((e) => e !== ".pdf");
  const accetta = [...s.estensioni, "application/pdf", ...(immagini ? ["image/*"] : [])]
    .filter((a) => s.estensioni.includes(".pdf") || a !== "application/pdf").join(",");
  return el("input", {
    type: "file", multiple: piu, accept: accetta, hidden: true,
    onchange() {
      const scelti = [...this.files];
      this.value = "";
      if (scelti.length) aggiungi(scelti);
    },
  });
}

/* Dal selettore delle foto di Android Chrome spesso non riesce a leggere la foto (NotReadableError), anche appena
   scelta: dove si può si apre quello dei documenti, e si legge subito. Poi tutto va avanti da onchange. */
async function apriFoto(scegli) {
  if (!TELEFONO || !window.showOpenFilePicker) return scegli.click();
  try {
    const scelte = await showOpenFilePicker({
      multiple: scegli.multiple, types: [{ accept: { "image/*": [".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tif", ".tiff", ".heic", ".heif"] } }],
    });
    const file = new DataTransfer();
    for (const s of scelte) {
      const f = await s.getFile();
      file.items.add(await f.arrayBuffer().then((dati) => new File([dati], f.name, { type: f.type, lastModified: f.lastModified }), () => f));
    }
    scegli.files = file.files;
    scegli.dispatchEvent(new Event("change"));
  } catch (e) {
    if (e.name !== "AbortError") scegli.click();  // AbortError: si è tornati indietro senza scegliere
  }
}

/* Il dubbio viene quando si sta per scegliere un documento: la risposta è lì */
const restaQui = () => el("p.resta", {}, t("Il file resta su questo dispositivo: non viene caricato su internet.", "The file stays on this device: it isn't uploaded."));

/* Trascinare i file in un punto qualsiasi della pagina. */
let riceviFile = null;
addEventListener("dragover", (e) => {
  if (!e.dataTransfer?.types.includes("Files")) return;
  e.preventDefault();
  document.body.classList.toggle("trascina", Boolean(riceviFile));
});
addEventListener("dragleave", (e) => { if (!e.relatedTarget) document.body.classList.remove("trascina"); });
addEventListener("drop", (e) => {
  if (!e.dataTransfer?.types.includes("Files")) return;
  e.preventDefault();
  document.body.classList.remove("trascina");
  const file = [...e.dataTransfer.files];
  if (file.length) riceviFile?.(file);
});

/* ------------------------------------------------------------ risultato */
const ESITI = { ok: "✓", avviso: "!", errore: "✕", neutro: "–" };

function scarica(risultato) {
  const url = URL.createObjectURL(risultato.dati);
  const a = el("a", { href: url, download: risultato.nome });
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 60000);
}

function riquadroEsito(esito, titolo, dettagli, creati, altri) {
  const file = creati.map((c) => new File([c.dati], c.nome, { type: c.dati.type }));
  const condivisibili = TELEFONO && file.length && navigator.canShare?.({ files: file });
  const primo = creati.length === 1;
  return el(`section.esito.${esito}`, { tabIndex: -1, role: "status" },
    el("span.simbolo", { "aria-hidden": "true" }, ESITI[esito]),
    el("div", {},
      el("h2", {}, titolo),
      ...dettagli.filter(Boolean).map((d) => el("p", {}, d)),
      !primo && creati.length ? el("ul.risultati", {}, ...creati.map((c) =>
        el("li", {}, el("span", {}, c.nome), el("small", {}, peso(c.dati.size)),
          pulsante(t("Scarica", "Download"), () => scarica(c), "secondario", { ariaLabel: `${t("Scarica", "Download")} ${c.nome}` })))) : null,
      el("div.fila", {},
        primo && pulsante(t("Scarica il file", "Download file"), () => scarica(creati[0]), "principale"),
        condivisibili && pulsante(t("Condividi", "Share"), () => navigator.share({ files: file }).catch(() => {})),
        ...altri)));
}

const scarico = ({ arrivati, attesi }) => {
  const [fatti, tutti] = [arrivati, attesi].map((b) => Math.round(b / 1e6));
  return t(`Scarico i componenti: ${fatti} MB di ${tutti}. Serve solo la prima volta.`, `Downloading components: ${fatti} of ${tutti} MB. Only needed the first time.`);
};
const nomeEPeso = (c) => `${c.nome} (${peso(c.dati.size)})`;

/* ------------------------------------------------------------ strumento con elenco di file e Avvia */
/* Dopo "Rendi PDF ricercabile": la ricerca è nell'app che apre il PDF, e ogni dispositivo la mette altrove. */
function doveCercare() {
  const mac = /Macintosh/.test(navigator.userAgent);
  // l'iPad si presenta come un Mac, ma ha lo schermo che si tocca
  if (/Android|iPhone|iPad|iPod/.test(navigator.userAgent) || (mac && navigator.maxTouchPoints > 0)) {
    return t("Per cercare una parola apri il PDF e tocca la lente. Se non la vedi, cerca la voce Trova o Cerca nel menu: il punto esatto cambia secondo l'app che apre il PDF.",
      "To search for a word, open the PDF and tap the magnifying glass. If you can't see it, look for Find or Search in the menu: the exact place depends on the app that opens the PDF.");
  }
  const tasti = mac ? "Cmd+F" : "Ctrl+F";
  return t(`Per cercare una parola apri il PDF e premi ${tasti}. Se non succede niente, cerca la lente o la voce Trova nel menu: il punto esatto cambia secondo il programma che apre il PDF.`,
    `To search for a word, open the PDF and press ${tasti}. If nothing happens, look for the magnifying glass or Find in the menu: the exact place depends on the program that opens the PDF.`);
}

const PESANTI = { pdf_word: ["word"], pdf_excel: ["excel"], pdf_testo: [], pdf_markdown: [], ricercabile: ["ocr"] };

const predefinito = (o) => (o.scelte ? o.predefinito : mostra(o.predefinito));

function mostraStrumento(s) {
  let file = [];
  let stato = "pronto";  // "pronto" -> "lavoro" -> "finito"
  let daSostituire = false;
  let ignorati = "";
  const valori = Object.fromEntries(s.opzioni.map((o) => [o.chiave, predefinito(o)]));

  const scegli = sceltaFile(s, aggiungi);
  const apri = () => (s.estensioni.includes(".pdf") ? scegli.click() : apriFoto(scegli));
  const lista = el("ol.elenco", {});
  const zona = el("div.zona", {},
    el("p", {}, TELEFONO ? t("Scegli i file dal telefono", "Choose files from your phone") : t("Trascina qui i file, oppure", "Drag files here, or")),
    pulsante(t("Aggiungi file", "Add files"), apri, "principale"),
    restaQui());
  const comandi = el("div.fila.comandi", {},
    pulsante(t("Aggiungi file", "Add files"), apri),
    s.ordinabile && pulsante(t("Ordina per nome", "Sort by name"), () => { file.sort((a, b) => naturale.compare(a.name, b.name)); cambiato(); }),
    pulsante(t("Svuota", "Clear"), () => { file = []; cambiato(); }));
  const avvisoFile = el("p.nota.attenzione", { hidden: true });
  const opzioni = el("fieldset.opzioni", {}, el("legend", {}, s.opzioni.length ? t("Opzioni", "Options") : t("Da sapere", "Good to know")),
    ...s.opzioni.map(campo));
  if (s.opzioni.some((o) => o.segreto)) {
    opzioni.append(el("label.spunta", {}, el("input", {
      type: "checkbox",
      onchange() { for (const i of opzioni.querySelectorAll("[data-segreto]")) i.type = this.checked ? "text" : "password"; },
    }), t("Mostra password", "Show password")));
  }
  if (s.ordinabile) opzioni.append(el("p.nota", {}, t("L'ordine dell'elenco è l'ordine nel risultato: usa ▲ ▼ per cambiarlo.", "The order of the list is the order in the result: use ▲ ▼ to change it.")));
  if (mostra(s.nota)) opzioni.append(el("p.nota", {}, mostra(s.nota)));
  opzioni.append(el("p.nota", {}, t("I file originali non vengono mai modificati.", "The original files are never changed.")));
  if (TELEFONO && PESANTI[s.chiave]) {
    opzioni.append(el("p.nota.attenzione", {}, t("Sul telefono può essere lento, soprattutto con foto e scansioni. ", "It can be slow on a phone, especially with photos and scans. ") +
      t("La prima volta scarica fino a # MB: meglio con il Wi-Fi.", "The first time it downloads up to # MB: better on Wi-Fi.")
        .replace("#", daScaricare("base", "ocr", ...PESANTI[s.chiave]))));
  }
  const registro = el("div.registro", { hidden: true });
  const azioni = el("div.azioni", {});

  contenuto.replaceChildren(...testata(s),
    el("div.lavoro", {}, el("section", { ariaLabel: t("File", "Files") }, scegli, zona, lista, comandi, avvisoFile), opzioni),
    registro, azioni);

  function campo(o) {
    const id = `o-${o.chiave}`;
    const cambia = function () { valori[o.chiave] = this.value; tornaPronto(); };
    const c = o.scelte
      ? el("select", { id, onchange: cambia }, ...o.scelte.map((v) => el("option", { value: v[0], selected: v[0] === o.predefinito }, mostra(v))))
      : el("input", {
        id, type: o.segreto ? "password" : "text", value: predefinito(o), autocomplete: o.segreto ? "new-password" : "off",
        oninput: cambia, onkeydown: (e) => { if (e.key === "Enter") avvia(); },
      });
    if (o.segreto) c.dataset.segreto = "";
    const aiuto = mostra(o.aiuto);
    if (aiuto) c.setAttribute("aria-describedby", `${id}-aiuto`);
    return el("div.campo", {}, el("label", { htmlFor: id }, mostra(o.etichetta)), c,
      aiuto && el("small", { id: `${id}-aiuto` }, aiuto));
  }

  function aggiungi(nuovi) {
    if (stato === "lavoro") return;
    const buoni = nuovi.filter((f) => s.estensioni.includes(estensione(f.name)));
    const scartati = nuovi.filter((f) => !buoni.includes(f));
    if (s.ordinabile && buoni.length > 1) buoni.sort((a, b) => naturale.compare(a.name, b.name));
    if (daSostituire && buoni.length) file = [];  // quelli di prima sono già fatti
    const uguale = (a, b) => a.name === b.name && a.size === b.size && a.lastModified === b.lastModified;
    file.push(...buoni.filter((b) => !file.some((f) => uguale(f, b))));
    ignorati = scartati.length ? `${t("Non adatti a questo strumento", "This tool can't use")}: ${scartati.map((f) => f.name).join(", ")}. ` +
      `${t("Qui servono file", "Accepted types:")} ${s.estensioni.length === 1 ? "PDF" : s.estensioni.map((e) => e.slice(1).toUpperCase()).join(", ")}.` : "";
    cambiato();
  }

  function cambiato() {
    zona.hidden = file.length > 0;
    comandi.hidden = !file.length;
    lista.classList.toggle("numeri", s.ordinabile);
    lista.replaceChildren(...file.map((f, i) => el("li", {},
      el("span.nome", {}, f.name), el("small", {}, peso(f.size)),
      s.ordinabile && file.length > 1 && pulsante("▲", () => sposta(i, -1), "icona", { disabled: !i, ariaLabel: `${t("Sposta su", "Move up")} ${f.name}` }),
      s.ordinabile && file.length > 1 && pulsante("▼", () => sposta(i, 1), "icona", { disabled: i === file.length - 1, ariaLabel: `${t("Sposta giù", "Move down")} ${f.name}` }),
      pulsante("✕", () => { file.splice(i, 1); cambiato(); }, "icona", { ariaLabel: `${t("Togli", "Remove")} ${f.name}` }))));
    const totale = file.reduce((t, f) => t + f.size, 0);
    const troppo = totale > (TELEFONO ? 40 : 300) * MB;
    avvisoFile.textContent = [ignorati, troppo && `${t("Sono", "Total size")} ${peso(totale)}: ${TELEFONO
      ? t("il telefono potrebbe non avere abbastanza memoria. Se non riesce, prova da un computer.", "your phone may not have enough memory. If it fails, try on a computer.")
      : t("il browser potrebbe non avere abbastanza memoria. Se non riesce, usa il programma per computer.", "your browser may not have enough memory. If it fails, use the desktop program.")}`].filter(Boolean).join(" ");
    avvisoFile.hidden = !avvisoFile.textContent;
    tornaPronto();
  }

  function sposta(i, verso) {
    [file[i], file[i + verso]] = [file[i + verso], file[i]];
    cambiato();
    lista.children[i + verso].querySelectorAll(".icona")[verso < 0 ? 0 : 1].focus();
  }

  function scrivi(testo) {
    registro.hidden = false;
    registro.append(el("p", {}, testo.trim()));
    registro.scrollTop = registro.scrollHeight;
  }

  function tornaPronto() {
    if (stato === "lavoro") return;
    stato = "pronto";
    daSostituire = false;
    registro.hidden = true;
    registro.replaceChildren();
    const mancano = s.minimo - file.length;
    const guida = mancano <= 0 ? quanti(file.length, "file pronto", "file pronti", "file") + t(": premi Avvia.", " ready: press Start.")
      : file.length ? t(`Aggiungi ancora ${mancano} file per iniziare.`, `Add ${quanti(mancano, "", "", "more file")} to start.`)
        : s.minimo === 1 ? t("Per iniziare aggiungi almeno un file.", "To start, add at least one file.") : t(`Per iniziare aggiungi almeno ${s.minimo} file.`, `To start, add at least ${s.minimo} files.`);
    azioni.replaceChildren(el("p.guida", { role: "status" }, guida), pulsante(t("Avvia", "Start"), avvia, "principale", { disabled: mancano > 0 }));
  }

  async function avvia() {
    if (stato === "lavoro" || file.length < s.minimo) return;
    stato = "lavoro";
    registro.hidden = true;
    registro.replaceChildren();
    const guida = el("p.guida", { role: "status" }, t("Sto lavorando, attendi...", "Working, please wait..."));
    const barra = el("progress", { max: 1, ariaLabel: "Avanzamento" });
    azioni.replaceChildren(el("div.avanza", {}, guida, barra), pulsante(t("Ferma", "Stop"), () => motore.spegni(), "ferma"));
    const spenti = [...contenuto.querySelectorAll(".lavoro button, .lavoro input, .lavoro select")].filter((e) => !e.disabled);
    for (const e of spenti) e.disabled = true;

    // chi unisce lavora su tutto l'elenco, gli altri un file alla volta: un errore non ferma gli altri
    const gruppi = s.ordinabile ? [file] : file.map((f) => [f]);
    const creati = [], errori = [], avvisi = [];
    let fermato = false;
    for (const [i, gruppo] of gruppi.entries()) {
      const cosa = gruppi.length > 1 ? t(`Sto lavorando sul file ${i + 1} di ${gruppi.length}...`, `Working on file ${i + 1} of ${gruppi.length}...`)
        : t("Sto lavorando, attendi...", "Working, please wait...");
      motore.ascolta = (evento, dato) => {
        if (evento === "carico" && dato.arrivati < dato.attesi) {
          guida.textContent = scarico(dato);
          barra.value = dato.arrivati / dato.attesi;
        } else if (evento === "carico") {
          guida.textContent = t("Preparo lo strumento...", "Preparing the tool...");
          barra.removeAttribute("value");
        } else if (evento === "inizio") {
          guida.textContent = cosa;
          if (i) barra.value = i / gruppi.length;
          else barra.removeAttribute("value");
        } else if (evento === "avanzamento") barra.value = (i + dato) / gruppi.length;
        else if (evento === "log") scrivi(dato);
      };
      if (motore.carico) motore.ascolta("carico", motore.carico);
      try {
        const esito = await motore.chiedi("esegui", { chiave: s.chiave, file: gruppo, opzioni: { ...valori } });
        creati.push(...esito.creati);
        avvisi.push(...esito.avvisi);
        if (esito.errore) throw new Error(esito.errore);
        // la memoria usata da un lavoro grosso non torna libera da sola
        if (esito.memoria > (TELEFONO ? 300 : 900) * MB) motore.spegni();
      } catch (e) {
        if (e instanceof Fermato) {
          fermato = true;
          break;
        }
        const nome = s.ordinabile || gruppi.length === 1 ? "" : `${gruppo[0].name}: `;
        errori.push(nome + spiega(e));
        if (gruppi.length > 1) scrivi(`${t("Errore con", "Error with")} ${errori.at(-1)}`);
        if (e.tipo === "rete" || e.tipo === "avvio") break;
      }
    }
    motore.ascolta = null;
    if (!contenuto.contains(azioni)) return;  // intanto l'utente è andato altrove
    for (const e of spenti) e.disabled = false;
    finito(creati, errori, avvisi, fermato);
  }

  function finito(creati, errori, avvisi, fermato) {
    stato = "finito";
    const problemi = [...errori, ...avvisi];
    const problema = problemi.length > 1 ? `${problemi[0]} (${t("e altri", "and")} ${problemi.length - 1}${t(", vedi sopra", " more, see above")})` : problemi[0];
    const pronti = creati.length === 1 ? nomeEPeso(creati[0]) : creati.length ? t(`${creati.length} file pronti da scaricare`, `${creati.length} files ready to download`) : "";
    const riprova = pulsante(t("Riprova", "Try again"), avvia);
    const altri = pulsante(t("Lavora su altri file", "Work on other files"), () => { file = []; cambiato(); });
    const dopo = s.chiave === "ricercabile" && doveCercare();
    let esito;
    if (fermato) {
      esito = ["neutro", t("Operazione fermata", "Stopped"), [creati.length ? `${t("Prima di fermarmi ho creato", "Created before stopping")}: ${pronti}` : t("Non è stato creato nessun file.", "No files were created.")], [riprova, altri]];
    } else if (errori.length && !creati.length) {
      esito = ["errore", t("Operazione non riuscita", "It didn't work"), [problema], [riprova, altri]];
    } else if (problemi.length) {
      const titolo = errori.length ? t("Finito, ma ", "Finished, but ") + quanti(errori.length, "file non è riuscito", "file non sono riusciti", "file") + t("", " failed")
        : t("Finito, con qualche avviso", "Finished, with some warnings");
      esito = ["avviso", titolo, [problema, pronti, creati.length && dopo], [altri]];
    } else if (creati.length) {
      esito = ["ok", t("Fatto!", "Done!"), [pronti, dopo], [altri]];
      daSostituire = !s.ordinabile;
    } else {
      esito = ["neutro", t("Finito: non c'era niente da cambiare", "Finished: there was nothing to change"), [t("I file vanno già bene così, non ne ho creati di nuovi.", "The files are already fine, so I didn't create new ones."), dopo], [altri]];
      daSostituire = !s.ordinabile;
    }
    const riquadro = riquadroEsito(esito[0], esito[1], esito[2], creati, esito[3]);
    azioni.replaceChildren(riquadro);
    riquadro.focus({ preventScroll: true });
    riquadro.scrollIntoView({ block: "nearest" });
  }

  riceviFile = aggiungi;
  chiudiSchermata = () => {
    if (stato === "lavoro" && !confirm(t("Il lavoro non è ancora finito. Vuoi lasciarlo?", "The work isn't finished yet. Leave anyway?"))) return false;
    if (stato === "lavoro") motore.spegni();
    return true;
  };
  chiudiSchermata.occupata = () => stato === "lavoro";
  cambiato();
  // mentre l'utente sceglie i file si scaricano già i componenti
  motore.chiedi("prepara", { chiave: s.chiave }).catch(() => {});
}

/* ------------------------------------------------------------ "Correggi testo" */
function mostraCorreggi(s) {
  const AIUTO = TELEFONO ? t("Tocca la parola da correggere.", "Tap the word to change.") : t("Clicca la parola da correggere.", "Click the word to change.");
  let doc = null;        // {nome, pagine, fatte, daSalvare}
  let n = 0, zoom = 1;
  let vista = null;      // l'ultima pagina disegnata
  let scelta = null;     // numero della riga che si riscrive
  let occupato = false;

  const scegli = sceltaFile(s, (f) => apri(f), false);
  const corpo = el("div", {});
  contenuto.replaceChildren(...testata(s), scegli, corpo);

  function inizio(errore) {
    doc = null;
    contenuto.classList.remove("aperto");
    corpo.replaceChildren(
      el("div.zona.grande", {}, el("p", {}, TELEFONO ? t("Scegli il PDF dal telefono", "Choose the PDF from your phone") : t("Trascina qui un PDF, oppure", "Drag a PDF here, or")),
        pulsante(t("Scegli il PDF", "Choose the PDF"), () => scegli.click(), "principale"),
        restaQui()),
      el("p.nota", {}, t("Va bene per piccole correzioni: una data, un nome, un importo. L'originale non viene mai modificato.", "Good for small changes: a date, a name, an amount. The original is never changed.")));
    if (errore) corpo.prepend(riquadroEsito("errore", t("Non riesco ad aprire il PDF", "I can't open the PDF"), [errore], [], []));
  }

  const vaBene = () => !doc?.daSalvare || confirm(t("Ci sono correzioni non ancora salvate. Vuoi abbandonarle?", "Some changes aren't saved yet. Discard them?"));

  async function apri(file) {
    const pdf = file.find((f) => estensione(f.name) === ".pdf");
    if (!pdf) {
      const serve = t("Qui serve un file PDF.", "You need a PDF file here.");
      return doc ? guida(serve, true) : inizio(serve);
    }
    if (occupato || !vaBene()) return;
    const testo = el("p.guida", { role: "status" }, t("Apro il PDF...", "Opening the PDF..."));
    const barra = el("progress", { max: 1, ariaLabel: "Avanzamento" });
    corpo.replaceChildren(el("div.zona.grande", {}, el("div.avanza", {}, testo, barra)));
    motore.ascolta = (evento, dato) => {
      if (evento !== "carico") return;
      const manca = dato.arrivati < dato.attesi;
      testo.textContent = manca ? scarico(dato) : t("Apro il PDF...", "Opening the PDF...");
      if (manca) barra.value = dato.arrivati / dato.attesi;
      else barra.removeAttribute("value");
    };
    if (motore.carico) motore.ascolta("carico", motore.carico);
    occupato = true;
    doc = null;
    try {
      const esito = await motore.chiedi("apri", { file: pdf });
      if (esito.errore) throw new Error(esito.errore);
      doc = { nome: pdf.name, pagine: esito.pagine, fatte: 0, daSalvare: false };
      n = 0;
      zoom = 1;
      costruisci();
      occupato = false;
      await disegna();
      if (esito.firmato) guida(`${t("Questo PDF ha una firma digitale: nella copia corretta la firma non sarà più valida.", "This PDF is digitally signed: the signature won't be valid in the edited copy.")} ${AIUTO}`, true);
      else if (file.length > 1) guida(`${t("Si corregge un PDF alla volta: ho aperto", "You can edit one PDF at a time: I opened")} ${pdf.name}. ${AIUTO}`, true);
    } catch (e) {
      if (!(e instanceof Fermato)) inizio(spiega(e));
    } finally {
      occupato = false;
      motore.ascolta = null;
    }
  }

  let tela, sopra, cornice, dove, indietro, avanti, pannello, azioni;
  function costruisci() {
    contenuto.classList.add("aperto");
    tela = el("canvas", { role: "img", ariaLabel: t("Pagina del PDF", "PDF page") });
    sopra = el("div.righe", {});
    cornice = el("div.pagina", {}, el("div.foglio", {}, tela, sopra));
    indietro = pulsante("◀", () => vai(n - 1), "icona", { ariaLabel: t("Pagina precedente", "Previous page") });
    avanti = pulsante("▶", () => vai(n + 1), "icona", { ariaLabel: t("Pagina successiva", "Next page") });
    dove = el("span", {});
    pannello = el("div.pannello", {});
    azioni = el("div.azioni", {});
    const fondo = el("div.fondo", {}, pannello, azioni);
    corpo.replaceChildren(
      el("div.fila.barra", {},
        doc.pagine > 1 && el("div.fila", {}, indietro, dove, avanti),
        el("div.fila", {}, pulsante("−", () => ingrandisci(1 / 1.35), "icona", { ariaLabel: t("Rimpicciolisci", "Zoom out") }),
          pulsante("+", () => ingrandisci(1.35), "icona", { ariaLabel: t("Ingrandisci", "Zoom in") })),
        el("small.nome", {}, doc.nome),
        pulsante(t("Altro PDF", "Other PDF"), () => scegli.click())),
      cornice, fondo);
    sopraTastiera(fondo, mostraRiga);
    guida(AIUTO);
    mostraSalva();
  }

  async function disegna() {
    const larga = Math.max(200, Math.round((cornice.clientWidth - 2) * zoom));
    const densita = Math.min(devicePixelRatio || 1, 2);
    vista = await motore.chiedi("pagina", { n, larghezza: larga * densita, massimo: TELEFONO ? 6e6 : 16e6 });
    if (!doc) return;
    tela.width = vista.larghezza;
    tela.height = vista.altezza;
    tela.getContext("2d").putImageData(new ImageData(new Uint8ClampedArray(vista.punti), vista.larghezza, vista.altezza), 0, 0);
    vista.punti = null;
    const foglio = tela.parentElement;
    foglio.style.width = `${larga}px`;
    foglio.style.aspectRatio = `${vista.larghezza} / ${vista.altezza}`;
    const perc = (v, tot) => `${(v / tot) * 100}%`;
    sopra.replaceChildren(...vista.righe.map((r, i) => {
      const [x0, y0, x1, y1] = r.area;
      const b = el("button.riga", { type: "button", ariaLabel: `${t("Correggi", "Edit")}: ${r.testo}`, onclick: (e) => scegliRiga(i, e) });
      Object.assign(b.style, {
        left: perc(x0, vista.larghezza), top: perc(y0, vista.altezza),
        width: perc(x1 - x0, vista.larghezza), height: perc(y1 - y0, vista.altezza),
      });
      return b;
    }));
    dove.textContent = t(`Pagina ${n + 1} di ${doc.pagine}`, `Page ${n + 1} of ${doc.pagine}`);
    indietro.disabled = !n;
    avanti.disabled = n === doc.pagine - 1;
    if (scelta != null) sopra.children[scelta]?.classList.add("scelta");
    else if (!vista.righe.length) {
      guida(vista.scansione ? t('Questa pagina è una scansione o un\'immagine: qui il testo non si può correggere. Puoi usare "PDF in Word".',
        'This page is a scan or an image: its text can\'t be edited here. You can use "PDF to Word".')
        : t("In questa pagina non c'è testo da correggere.", "There is no text to edit on this page."));
    }
  }

  /* Una richiesta alla volta; gli imprevisti finiscono nel messaggio. */
  async function lavora(compito) {
    if (occupato || !doc) return;
    occupato = true;
    corpo.classList.add("attesa");
    try {
      await compito();
    } catch (e) {
      if (!(e instanceof Fermato)) {
        if (!motore.worker) inizio(spiega(e));
        else guida(spiega(e), true);
      }
    } finally {
      occupato = false;
      corpo.classList.remove("attesa");
    }
  }

  const vai = (nuova) => lavora(async () => {
    if (!await tieni()) return;
    n = nuova;
    scelta = null;
    guida(AIUTO);
    await disegna();
    cornice.scrollTop = 0;
  });

  const ingrandisci = (quanto) => lavora(async () => {
    zoom = Math.min(Math.max(zoom * quanto, 0.5), 5);
    await disegna();
  });

  function guida(testo, attenzione = false) {
    pannello.replaceChildren(el(`p.guida${attenzione ? ".attenzione" : ""}`, { role: "status" }, testo));
  }

  const mostraRiga = () => portaInVista(sopra.querySelector(".scelta"));
  const scritto = () => pannello.querySelector("input");

  /* La correzione lasciata a metà non va persa. False se non è riuscita. */
  async function tieni() {
    return scelta == null || scritto().value.trim() === vista.righe[scelta].testo || applicaOra();
  }

  function scegliRiga(i, evento) {
    // la parola più vicina al punto toccato
    const q = tela.getBoundingClientRect();
    const x = (evento.clientX - q.left) * vista.larghezza / q.width, y = (evento.clientY - q.top) * vista.altezza / q.height;
    const daTastiera = evento.detail === 0;
    const lontana = ([x0, y0, x1, y1]) => Math.max(x0 - x, x - x1, 0) + Math.max(y0 - y, y - y1, 0);
    const area = vista.righe[i].area;
    lavora(async () => {
      if (scelta === i) return scritto().focus({ preventScroll: true });  // col tocco la tastiera si sta chiudendo
      if (scelta != null) {
        const prima = scelta;
        if (!await tieni()) return;
        if (prima !== i && scelta == null) {  // la pagina è stata ridisegnata: si ritrova la riga
          i = vista.righe.findIndex((r) => Math.abs(r.area[0] - area[0]) + Math.abs(r.area[1] - area[1]) < 2);
          if (i < 0) return;
        }
      }
      const riga = vista.righe[i];
      const parole = riga.parole;
      const p = daTastiera ? 0 : parole.reduce((m, w, k) => (lontana(w.area) < lontana(parole[m].area) ? k : m), 0);
      apriRiga(i, riga.testo, p);
    });
  }

  function segna(i) {
    sopra.querySelector(".scelta")?.classList.remove("scelta");
    if (i != null) sopra.children[i]?.classList.add("scelta");
  }

  function apriRiga(i, testo, parola, errore) {
    scelta = i;
    segna(i);
    const campo = el("input", {
      type: "text", id: "nuovo-testo", value: testo, autocomplete: "off", autocapitalize: "off", spellcheck: false,
      onkeydown: (e) => {
        if (e.key === "Enter") applica();
        if (e.key === "Escape") lascia();
      },
    });
    pannello.replaceChildren(
      el("label", { htmlFor: "nuovo-testo" }, t("Riscrivi il testo e premi Correggi:", "Rewrite the text and press Replace:")),
      el("div.fila", {}, campo, pulsante(t("Correggi", "Replace"), applica, "principale"), pulsante(t("Lascia com'era", "Leave as it was"), lascia)),
      errore ? el("p.errore", { role: "alert" }, errore) : "");
    campo.focus({ preventScroll: true });
    if (parola != null) {
      const parole = vista.righe[i].parole;
      const da = parole.slice(0, parola).reduce((t, w) => t + w.testo.length + 1, 0);
      campo.setSelectionRange(da, da + parole[parola].testo.length);
    }
    if (azioni.querySelector(".esito")) mostraSalva();
    if (window.visualViewport && tastieraAperta()) mostraRiga();  // il pannello è cresciuto e può coprirla
  }

  function lascia() {
    scelta = null;
    segna(null);
    guida(AIUTO);
  }

  const applica = () => lavora(applicaOra);

  async function applicaOra() {
    const nuovo = scritto().value;
    const esito = await motore.chiedi("correggi", { n, indice: scelta, nuovo });
    if (esito.errore) {
      scelta = null;
      await disegna();
      apriRiga(esito.indice, nuovo, null, esito.errore);
      return false;
    }
    const cambiato = esito.fatte > doc.fatte;
    scelta = null;
    segna(null);
    if (cambiato) {
      doc.fatte = esito.fatte;
      doc.daSalvare = true;
      await disegna();
      mostraSalva();
    }
    guida([cambiato && t("Corretto.", "Replaced."), ...esito.avvisi, TELEFONO
      ? t("Tocca un'altra parola per continuare.", "Tap another word to continue.") : t("Clicca un'altra parola per continuare.", "Click another word to continue.")].filter(Boolean).join(" "));
    return true;
  }

  const annulla = () => lavora(async () => {
    const esito = await motore.chiedi("annulla");
    n = esito.pagina;
    doc.fatte = esito.fatte;
    doc.daSalvare = esito.fatte > 0;
    scelta = null;
    guida(`${t("Ultima correzione annullata.", "Last change undone.")} ${AIUTO}`);
    await disegna();
    mostraSalva();
  });

  function mostraSalva() {
    const testo = !doc.fatte ? t("Nessuna correzione, per ora.", "No changes yet.")
      : quanti(doc.fatte, "correzione", "correzioni", "change") + (doc.daSalvare ? "" : t(" (già salvate)", " (already saved)"));
    azioni.replaceChildren(el("p.guida", {}, testo),
      doc.fatte ? pulsante(t("Annulla l'ultima", "Undo last"), annulla) : "",
      pulsante(t("Salva una copia", "Save a copy"), salva, "principale", { disabled: !doc.daSalvare }));
  }

  const salva = () => lavora(async () => {
    if (!await tieni()) return;
    lascia();
    const esito = await motore.chiedi("salva");
    if (esito.errore) {
      azioni.replaceChildren(riquadroEsito("errore", t("Copia non salvata", "Copy not saved"), [esito.errore], [], [pulsante(t("Riprova", "Try again"), salva)]));
      return;
    }
    doc.daSalvare = false;
    guida(`${t("Puoi continuare a correggere:", "You can keep editing:")} ${TELEFONO ? t("tocca", "tap") : t("clicca", "click")} ${t("un'altra parola", "another word")}.`);
    const riquadro = riquadroEsito("ok", t("Fatto!", "Done!"), [nomeEPeso(esito.creati[0])], esito.creati,
      [pulsante(t("Correggi un altro PDF", "Edit another PDF"), () => scegli.click())]);
    azioni.replaceChildren(riquadro);
    riquadro.focus({ preventScroll: true });
    riquadro.scrollIntoView({ block: "nearest" });
  });

  let attesa;
  let larghezza = innerWidth;
  const ridimensiona = () => {
    if (innerWidth === larghezza) return;  // sul telefono cambia solo l'altezza quando compare la tastiera
    larghezza = innerWidth;
    clearTimeout(attesa);
    attesa = setTimeout(() => lavora(disegna), 250);
  };
  addEventListener("resize", ridimensiona);

  riceviFile = apri;
  chiudiSchermata = () => {
    if (!vaBene()) return false;
    removeEventListener("resize", ridimensiona);
    contenuto.classList.remove("aperto");
    if (occupato) motore.spegni();
    doc = null;
    return true;
  };
  chiudiSchermata.occupata = () => Boolean(doc?.daSalvare);
  inizio();
  motore.chiedi("prepara", { chiave: s.chiave }).catch(() => {});
}

/* ------------------------------------------------------------ pagine in piccolo */
/* Base degli strumenti che mostrano le pagine, come app/schermata_pagine.py.
   crea(g, s) dice cosa succede toccando una pagina, come si segna e cosa si salva; g è quello che può usare.
   Se crea dice "foglio: true" si vede una pagina alla volta, come in app/schermata_foglio.py. */
function mostraPagine(s, crea) {
  const LATI = [84, 110, 140, 220, 330];  // larghezza minima di una miniatura
  let documenti = [];    // {nome, file, percorso, pagine: [{n, bottone, immagine, numero, ...}]}
  let grandezza = 2;
  let daSalvare = false, salvato = false, occupato = false, chiuso = false;

  const scegli = sceltaFile(s, (f) => apri(f));
  const corpo = el("div", {});
  contenuto.replaceChildren(...testata(s), scegli, corpo);

  const tutte = () => documenti.flatMap((d) => d.pagine);

  /* ---- miniature: una alla volta, solo quelle che si vedono */
  const inVista = new Set();
  let disegna = false;
  const osserva = new IntersectionObserver((voci) => {
    for (const v of voci) {
      if (v.isIntersecting) inVista.add(v.target.pagina);
      else inVista.delete(v.target.pagina);
    }
    prepara();
  }, { rootMargin: "300px 0px" });

  async function prepara() {
    if (tipo.foglio) return disegnaFoglio();
    if (disegna || occupato) return;
    disegna = true;
    try {
      while (!occupato && !chiuso) {
        const lato = Math.round(latoVero() * Math.min(devicePixelRatio || 1, 2));
        const p = [...inVista].find((q) => q.lato < lato);
        if (!p) break;
        p.lato = lato;
        const dati = await motore.chiedi("miniatura", { percorso: p.documento.percorso, n: p.n, lato });
        if (chiuso || !documenti.includes(p.documento)) continue;
        if (p.immagine.src) URL.revokeObjectURL(p.immagine.src);
        p.immagine.src = URL.createObjectURL(dati);
      }
    } catch (e) {
      if (!(e instanceof Fermato) && !motore.worker) inizio([spiega(e)]);
    } finally {
      disegna = false;
    }
  }
  const latoVero = () => corpo.querySelector(".quadro")?.clientWidth || LATI[grandezza];

  function libera() {
    richiesta++;
    if (foglio?.immagine.src) URL.revokeObjectURL(foglio.immagine.src);
    foglio = null;
    osserva.disconnect();
    inVista.clear();
    for (const p of tutte()) if (p.immagine.src) URL.revokeObjectURL(p.immagine.src);
    documenti = [];
    daSalvare = salvato = false;
    if (motore.worker) motore.chiedi("lasciaPagine").catch(() => {});
  }

  /* ---- apertura */
  function inizio(errori = []) {
    libera();
    corpo.replaceChildren(
      ...(errori.length ? [riquadroEsito("errore", t("Non riesco ad aprire il PDF", "I can't open the PDF"), errori, [], [])] : []),
      el("div.zona.grande", {}, el("p", {}, TELEFONO ? t("Scegli il PDF dal telefono", "Choose the PDF from your phone") : t("Trascina qui un PDF, oppure", "Drag a PDF here, or")),
        pulsante(t("Scegli il PDF", "Choose the PDF"), () => scegli.click(), "principale"),
        restaQui()),
      el("p.nota", {}, tipo.nota));
  }

  const vaBene = () => !daSalvare || confirm(tipo.abbandona);

  async function apri(file) {
    if (occupato) return;
    if (salvato && !daSalvare) libera();  // quelli già salvati lasciano il posto ai nuovi
    const uguale = (a, b) => a.name === b.name && a.size === b.size && a.lastModified === b.lastModified;
    const pdf = file.filter((f) => estensione(f.name) === ".pdf" && !documenti.some((d) => uguale(d.file, f)));
    if (!pdf.length) {
      if (documenti.length) return;
      return inizio([t("Qui serve un file PDF.", "You need a PDF file here.")]);
    }
    occupato = true;
    const testo = el("p.guida", { role: "status" }, t("Apro il PDF...", "Opening the PDF..."));
    const barra = el("progress", { max: 1, ariaLabel: t("Avanzamento", "Progress") });
    const avanza = el("div.avanza", {}, testo, barra);
    if (documenti.length) azioni.replaceChildren(avanza);
    else corpo.replaceChildren(el("div.zona.grande", {}, avanza));
    motore.ascolta = (evento, dato) => {
      if (evento !== "carico") return;
      const manca = dato.arrivati < dato.attesi;
      testo.textContent = manca ? scarico(dato) : t("Apro il PDF...", "Opening the PDF...");
      if (manca) barra.value = dato.arrivati / dato.attesi;
      else barra.removeAttribute("value");
    };
    if (motore.carico) motore.ascolta("carico", motore.carico);
    const nuovi = [], errori = [];
    try {
      for (const f of pdf) {
        const esito = await motore.chiedi("apriPagine", { file: f });
        if (chiuso) return;
        if (esito.errore) errori.push(pdf.length > 1 ? `${f.name}: ${esito.errore}` : esito.errore);
        else nuovi.push({ nome: f.name, file: f, percorso: esito.percorso, misure: esito.misure, firmato: esito.firmato });
      }
    } catch (e) {
      if (e instanceof Fermato || chiuso) return;
      occupato = false;
      motore.ascolta = null;
      return inizio([spiega(e)]);
    } finally {
      occupato = false;
    }
    motore.ascolta = null;
    if (!nuovi.length && !documenti.length) return inizio(errori);
    if (!documenti.length) costruisci();
    for (const d of nuovi) aggiungi(d);
    if (tipo.foglio && nuovi.some((d) => d.firmato)) {
      avvisa(t("Questo PDF ha già una firma digitale: nella copia non sarà più valida.", "This PDF already has a digital signature: it won't be valid in the copy."));
    }
    tipo.aperti(nuovi);
    for (const d of documenti) d.titolo.hidden = documenti.length === 1;
    mostraSalva();
    if (errori.length) guida(errori.join(" "), true);
    if (nuovi.length && documenti.length > nuovi.length) {
      if (tipo.foglio) vai(tutte().indexOf(nuovi[0].pagine[0]));
      else nuovi[0].titolo.scrollIntoView({ block: "start" });
    }
    prepara();
  }

  /* ---- griglia */
  let griglie, pannello, azioni;
  function costruisci() {
    if (tipo.foglio) return costruisciFoglio();
    griglie = el("div.pagine", {});
    pannello = el("div.pannello", {});
    azioni = el("div.azioni", {});
    const fondo = el("div.fondo.fisso", {}, pannello, azioni);
    corpo.replaceChildren(
      el("div.fila.barra.gira", {},
        ...tipo.comandi(),
        el("div.fila.zoom", {}, pulsante("−", () => ingrandisci(-1), "icona", { ariaLabel: t("Miniature più piccole", "Smaller thumbnails") }),
          pulsante("+", () => ingrandisci(1), "icona", { ariaLabel: t("Miniature più grandi", "Larger thumbnails") }))),
      griglie, fondo);
    sopraTastiera(fondo, mostraCampo);
    ingrandisci(0);
  }

  function aggiungi(d) {
    d.titolo = el("h2", {}, d.nome);
    if (tipo.foglio) {
      d.pagine = d.misure.map((misura, n) => ({ documento: d, n, misura, immagine: {} }));
      documenti.push(d);
      return;
    }
    d.pagine = d.misure.map(([larga, alta], n) => {
      const p = { documento: d, n, giro: 0, lato: 0 };  // giro: i gradi in più, solo per "Ruota pagine"
      p.immagine = el("img", { alt: "", draggable: false });
      const lungo = Math.max(larga, alta);
      p.immagine.style.width = `${(larga / lungo) * 100}%`;
      p.immagine.style.height = `${(alta / lungo) * 100}%`;
      p.numero = el("span", {});
      p.bottone = el("button.miniatura", { type: "button", onclick: (e) => { if (!occupato) tipo.tocca(p, e); } }, el("span.quadro", {}, p.immagine), p.numero);
      p.bottone.pagina = p;
      osserva.observe(p.bottone);
      return p;
    });
    documenti.push(d);
    d.griglia = el("div.miniature", {}, ...d.pagine.map((p) => p.bottone));
    griglie.append(d.titolo, d.griglia);
  }

  function ingrandisci(verso) {
    grandezza = Math.min(Math.max(grandezza + verso, 0), LATI.length - 1);
    griglie.style.setProperty("--lato-pagina", `${LATI[grandezza]}px`);
    prepara();
  }

  /* ---- una pagina alla volta */
  let foglio = null;      // {cornice, carta, immagine, segni, dove, indietro, avanti}
  let qui = 0, zoom = 1, richiesta = 0;
  let strumenti, avviso;  // i comandi in più sopra la guida, e quello che va saputo di questi PDF

  function avvisa(testo) {
    avviso.textContent = `${avviso.textContent} ${testo}`.trim();
    avviso.hidden = false;
  }

  function costruisciFoglio() {
    qui = 0;
    zoom = 1;
    const immagine = el("img", { alt: t("Pagina del PDF", "PDF page"), draggable: false });
    const segni = el("div.segni", {});
    const carta = el("div.foglio", {
      // tenendo premuto col dito il telefono offrirebbe di scaricare l'immagine della pagina
      oncontextmenu: (e) => { if (e.pointerType !== "mouse") e.preventDefault(); },
    }, immagine, segni);
    foglio = {
      immagine, segni, carta, cornice: el("div.pagina", {}, carta), dove: el("span", {}),
      indietro: pulsante("◀", () => vai(qui - 1), "icona", { ariaLabel: t("Pagina precedente", "Previous page") }),
      avanti: pulsante("▶", () => vai(qui + 1), "icona", { ariaLabel: t("Pagina successiva", "Next page") }),
    };
    foglio.giro = el("div.fila.giro", {}, foglio.indietro, foglio.dove, foglio.avanti);
    pannello = el("div.pannello", {});
    azioni = el("div.azioni", {});
    const cambiaZoom = (quanto) => { zoom = Math.min(Math.max(zoom * quanto, 1), 5); disegnaFoglio(); };
    const fianco = tipo.fianco?.(), comandi = tipo.comandi();
    strumenti = tipo.strumenti?.();
    avviso = el("p.nota.attenzione", { hidden: true });
    corpo.replaceChildren(
      el("div.fila.barra.gira", {}, foglio.giro, ...comandi,
        el("div.fila.zoom", {}, pulsante("−", () => cambiaZoom(1 / 1.35), "icona", { ariaLabel: t("Rimpicciolisci", "Zoom out") }),
          pulsante("+", () => cambiaZoom(1.35), "icona", { ariaLabel: t("Ingrandisci", "Zoom in") }))),
      avviso,
      fianco ? el("div.accanto", {}, foglio.cornice, fianco) : foglio.cornice,
      el("div.fondo.fisso", {}, strumenti, pannello, azioni));
    tipo.pronta?.(segni);
  }

  function vai(n) {
    if (occupato || n < 0 || n >= tutte().length) return;
    qui = n;
    foglio.cornice.scrollTop = 0;
    tipo.cambiataPagina?.();
    disegnaFoglio();
  }

  async function disegnaFoglio() {
    if (!foglio || !documenti.length || chiuso) return;
    const pagine = tutte(), p = pagine[qui], questa = ++richiesta;
    const [larga, alta] = p.misura;
    const spazio = foglio.cornice.clientWidth - 2 * parseFloat(getComputedStyle(foglio.cornice).paddingLeft) - 2;
    // sul computer si vede la pagina intera, o larga abbastanza da leggerla se ci si lavora sopra; sul telefono riempie la larghezza, ma lascia posto alle opzioni se ci sono
    const altezza = !matchMedia("(max-width: 760px)").matches && !tipo.larga ? Math.max(innerHeight - 370, 280)
      : tipo.fianco ? Math.max(altezzaPiena() * 0.38, 200) : Infinity;
    const base = Math.min(spazio, altezza * larga / alta, larga * (tipo.larga && !TELEFONO ? 1.4 : 3));
    foglio.carta.style.width = `${Math.round(base * zoom)}px`;
    foglio.carta.style.aspectRatio = `${larga} / ${alta}`;
    foglio.giro.hidden = pagine.length < 2;
    foglio.dove.textContent = t(`${qui + 1} di ${pagine.length}`, `${qui + 1} of ${pagine.length}`);
    foglio.indietro.disabled = !qui;
    foglio.avanti.disabled = qui === pagine.length - 1;
    tipo.ridisegna?.();
    if (occupato) return;
    const lato = Math.round(Math.min(base * zoom * Math.max(1, alta / larga) * Math.min(devicePixelRatio || 1, 2), TELEFONO ? 2400 : 4000));
    try {
      const dati = await (tipo.disegno ? tipo.disegno(p, lato) : motore.chiedi("miniatura", { percorso: p.documento.percorso, n: p.n, lato }));
      if (questa !== richiesta || chiuso || !foglio || !dati) return;
      if (foglio.immagine.src) URL.revokeObjectURL(foglio.immagine.src);
      foglio.immagine.src = URL.createObjectURL(dati);
    } catch (e) {
      if (!(e instanceof Fermato) && !motore.worker) inizio([spiega(e)]);
    }
  }

  /* ---- parte in basso */
  function guida(testo, attenzione = false) {
    pannello.replaceChildren(el(`p.guida${attenzione ? ".attenzione" : ""}`, { role: "status" }, testo));
  }

  function mostraSalva() {
    const { testo, attenzione, scritta, pronto, azzera } = tipo.stato();
    guida(testo, attenzione);
    azioni.replaceChildren(
      azzera || pulsante(t("Svuota", "Clear"), () => { if (vaBene()) inizio(); }),
      pulsante(t("Aggiungi PDF", "Add PDFs"), () => scegli.click()),
      pulsante(scritta, () => salva(), "principale", { disabled: !pronto }));
    if (window.visualViewport && tastieraAperta()) mostraCampo();  // con un pulsante in più la parte in basso cresce e può coprirlo
  }

  /* Il campo delle pagine, o quello del peso, mentre ci si scrive. */
  function mostraCampo() {
    if (document.activeElement.matches(".quali, .mb")) portaInVista(document.activeElement);
  }

  async function salva(quelli = documenti) {
    if (occupato) return;
    tipo.primaDiSalvare?.();
    occupato = true;
    if (strumenti) strumenti.inert = true;
    corpo.classList.add("attesa");
    const barra = el("progress", { max: 1, ariaLabel: t("Avanzamento", "Progress") });
    azioni.replaceChildren(el("div.avanza", {}, el("p.guida", { role: "status" }, t("Salvo...", "Saving...")), barra));
    motore.ascolta = (evento, dato) => { if (evento === "avanzamento") barra.value = dato; };
    const creati = [], errori = [], falliti = [], avvisi = [];
    try {
      for (const d of quelli) {
        const opzioni = tipo.opzioni(d);
        if (!opzioni) continue;
        const esito = await motore.chiedi("salvaPagine", { chiave: s.chiave, percorso: d.percorso, opzioni });
        if (chiuso) return;
        creati.push(...esito.creati);
        avvisi.push(...esito.avvisi);
        if (esito.errore) {
          errori.push(`${d.nome}: ${esito.errore}`);
          falliti.push(d);
        }
      }
    } catch (e) {
      if (e instanceof Fermato || chiuso) return;
      if (!motore.worker) return inizio([spiega(e)]);
      errori.push(spiega(e));
      falliti.push(...quelli);
    } finally {
      occupato = false;
      motore.ascolta = null;
      corpo.classList.remove("attesa");
      if (strumenti) strumenti.inert = false;
    }
    const pronti = creati.length === 1 ? nomeEPeso(creati[0]) : creati.length ? t(`${creati.length} file pronti da scaricare`, `${creati.length} files ready to download`) : "";
    let riquadro;
    if (errori.length) {
      riquadro = riquadroEsito(creati.length ? "avviso" : "errore", creati.length ? t("Non tutto è stato salvato", "Not everything was saved") : t("Copia non salvata", "Copy not saved"),
        [...errori, pronti], creati, [pulsante(t("Riprova", "Try again"), () => salva(falliti))]);
    } else {
      daSalvare = false;
      salvato = true;
      guida(tipo.continua);
      riquadro = riquadroEsito("ok", t("Fatto!", "Done!"), [pronti, ...avvisi], creati, [pulsante(tipo.altri, () => scegli.click())]);
    }
    azioni.replaceChildren(riquadro);
    riquadro.focus({ preventScroll: true });
    prepara();
  }

  let attesa;
  const ridimensiona = () => {
    clearTimeout(attesa);
    attesa = setTimeout(prepara, 250);
  };
  addEventListener("resize", ridimensiona);

  riceviFile = apri;
  chiudiSchermata = () => {
    if (!vaBene()) return false;
    removeEventListener("resize", ridimensiona);
    chiuso = true;
    if (occupato) motore.spegni();
    libera();
    return true;
  };
  chiudiSchermata.occupata = () => daSalvare;
  const tipo = crea({
    tutte, guida, mostraSalva, avvisa,
    vai: (p) => vai(tutte().indexOf(p)),
    documenti: () => documenti,
    occupato: () => occupato,
    chiuso: () => chiuso,
    daSalvare(si) { daSalvare = si; },
    griglie: () => griglie,
    pagina: () => tutte()[qui],
    disegnaFoglio,
    sporco: () => daSalvare,
  }, s);
  inizio();
  motore.chiedi("prepara", { chiave: s.chiave }).catch(() => {});
}

/* ------------------------------------------------------------ "Ruota pagine" */
function ruota(g) {
  // le scelte come le conosce app/strumenti/ruota.py
  const GRUPPI = [["Tutte le pagine", "All pages"], ["Solo le pagine pari", "Even pages only"],
    ["Solo le pagine dispari", "Odd pages only"], ["Queste pagine:", "These pages:"]];
  const girata = (p) => ((p.giro % 360) + 360) % 360;
  let quali, gruppo;

  function comandi() {
    quali = el("input.quali", {
      type: "text", hidden: true, autocomplete: "off", placeholder: "2, 5-6", ariaLabel: t("Pagine da girare", "Pages to turn"),
      onkeydown: (e) => { if (e.key === "Enter") giraInsieme(90); },
    });
    gruppo = el("select", {
      ariaLabel: t("Gira insieme", "Turn together"),
      onchange() {
        quali.hidden = this.value !== GRUPPI[3][0];
        if (!quali.hidden) quali.focus();
      },
    }, ...GRUPPI.map((v) => el("option", { value: v[0] }, mostra(v))));
    return [gruppo, quali,
      el("div.fila", {}, pulsante(t("↺ A sinistra", "↺ Left"), () => giraInsieme(-90)), pulsante(t("↻ A destra", "↻ Right"), () => giraInsieme(90)))];
  }

  function scriviPagina(p) {
    const giro = girata(p);
    p.immagine.style.transform = p.giro ? `rotate(${p.giro}deg)` : "";
    p.numero.textContent = p.n + 1 + { 0: "", 90: " · 90° ↻", 180: " · 180°", 270: " · 90° ↺" }[giro];
    p.bottone.classList.toggle("segnata", giro !== 0);
    p.bottone.ariaLabel = `${t("Pagina", "Page")} ${p.n + 1}${{
      0: "", 90: t(", girata a destra", ", turned right"), 180: t(", capovolta", ", turned upside down"), 270: t(", girata a sinistra", ", turned left"),
    }[giro]}. ${t("Gira a destra", "Turn right")}`;
  }

  function gira(pagine, gradi) {
    if (g.occupato()) return;
    for (const p of pagine) {
      p.giro += gradi;
      scriviPagina(p);
    }
    g.daSalvare(g.tutte().some(girata));
    g.mostraSalva();
  }

  async function giraInsieme(gradi) {
    if (g.occupato()) return;
    let scelte = [], errore;
    try {
      for (const d of g.documenti()) {
        const esito = await motore.chiedi("scegliPagine", { gruppo: gruppo.value, testo: quali.value, totale: d.pagine.length });
        errore ||= esito.errore;
        scelte.push(...esito.pagine.map((n) => d.pagine[n]));
      }
    } catch (e) {
      if (!(e instanceof Fermato)) g.guida(spiega(e), true);
      return;
    }
    if (g.chiuso()) return;
    if (scelte.length) gira(scelte, gradi);
    else if (errore) g.guida(`${errore[0].toUpperCase()}${errore.slice(1)}.`, true);
  }

  function comErano() {
    for (const p of g.tutte()) {
      p.giro = 0;
      scriviPagina(p);
    }
    g.daSalvare(false);
    g.mostraSalva();
  }

  return {
    comandi,
    nota: TELEFONO ? t("Vedrai tutte le pagine e toccherai quelle da girare. L'originale non viene mai modificato.", "You'll see every page and tap the ones to turn. The original is never changed.")
      : t("Vedrai tutte le pagine e cliccherai quelle da girare. L'originale non viene mai modificato.", "You'll see every page and click the ones to turn. The original is never changed."),
    abbandona: t("Ci sono pagine girate non ancora salvate. Vuoi abbandonarle?", "Some turned pages aren't saved yet. Discard them?"),
    continua: TELEFONO ? t("Puoi continuare: tocca un'altra pagina.", "You can keep going: tap another page.") : t("Puoi continuare: clicca un'altra pagina.", "You can keep going: click another page."),
    altri: t("Ruota altri PDF", "Rotate other PDFs"),
    aperti(documenti) { for (const d of documenti) d.pagine.forEach(scriviPagina); },
    tocca: (p) => gira([p], 90),
    opzioni(d) {
      const giri = d.pagine.map(girata);
      return giri.some(Boolean) && { giri };
    },
    stato() {
      const pagine = g.tutte(), girate = pagine.filter(girata).length;
      return {
        testo: girate ? t(`${girate} ${girate === 1 ? "pagina girata" : "pagine girate"} su ${pagine.length}`, `${girate} of ${quanti(pagine.length, "", "", "page")} turned`)
          : TELEFONO ? t("Tocca le pagine storte: ogni tocco le gira a destra di un quarto di giro.", "Tap the pages that are wrong: each tap turns them a quarter turn to the right.")
            : t("Clicca le pagine storte: ogni clic le gira a destra di un quarto di giro.", "Click the pages that are wrong: each click turns them a quarter turn to the right."),
        scritta: t("Salva una copia", "Save a copy"), pronto: girate > 0,
        azzera: girate > 0 && pulsante(t("Rimetti com'erano", "Put them back"), comErano),
      };
    },
  };
}

/* ------------------------------------------------------------ "Dividi / estrai pagine" */
function dividi(g) {
  let modo = "estrai";
  let ultima = null;   // l'ultima pagina cliccata, per Maiusc + clic
  let errore = "";
  let lettura = 0, leggo = false;  // il campo Pagine lo legge il motore
  let quali, zona, modi, peso;

  /* ---- comandi */
  function comandi() {
    modo = "estrai";
    quali = el("input.quali", {
      type: "text", autocomplete: "off", placeholder: "1-3, 7", ariaLabel: t("Pagine da tenere", "Pages to keep"), oninput: leggi,
      onkeydown(e) { if (e.key === "Enter") this.blur(); },
    });
    const scelta = (chiave, testo) => pulsante(testo, () => cambiaModo(chiave), "modo");
    peso ||= el("input.mb", {
      type: "text", inputMode: "decimal", autocomplete: "off", value: "10", id: "mb", oninput: () => { if (!g.occupato()) g.mostraSalva(); },
      onkeydown(e) { if (e.key === "Enter") this.blur(); },
    });
    modi = {
      estrai: scelta("estrai", t("Estrai pagine", "Extract pages")), dividi: scelta("dividi", t("Dividi in più PDF", "Split the PDF")),
      peso: scelta("peso", t("Per peso", "By size")),
    };
    zona = el("div.fila.scelte", {});
    mostraComandi();
    return [el("div.modi", { role: "group", ariaLabel: t("Cosa fare", "What to do") }, modi.estrai, modi.dividi, modi.peso), zona];
  }

  function mostraComandi() {
    for (const [chiave, b] of Object.entries(modi)) b.setAttribute("aria-pressed", chiave === modo);
    zona.replaceChildren(...(modo === "estrai"
      ? [quali, pulsante(t("Tutte", "All"), () => scegliOgni(true)), pulsante(t("Nessuna", "None"), () => scegliOgni(false))]
      : modo === "peso" ? [el("label", { htmlFor: "mb" }, t("Al massimo", "At most")), peso, el("span", {}, t("MB per ogni PDF", "MB for each PDF"))]
      : [pulsante(t("Un PDF per pagina", "One PDF per page"), () => tagliaOgni(true)), pulsante(t("Togli i tagli", "Remove the cuts"), () => tagliaOgni(false))]));
  }

  function cambiaModo(nuovo) {
    if (g.occupato() || nuovo === modo) return;
    modo = nuovo;
    mostraComandi();
    cambiato();
  }

  function cambiato() {
    for (const d of g.documenti()) {
      let parte = 0;
      for (const p of d.pagine) {
        const scelta = modo === "estrai" && d.scelte.includes(p.n);
        const taglio = modo === "dividi" && d.tagli.has(p.n);
        if (taglio) parte++;
        const comincia = modo === "dividi" && d.tagli.size > 0 && (taglio || !p.n);
        p.bottone.classList.toggle("segnata", scelta);
        p.bottone.classList.toggle("scelta", scelta);
        p.bottone.classList.toggle("taglio", taglio);
        p.bottone.classList.toggle("fascia", modo === "dividi" && d.tagli.size > 0);
        p.bottone.classList.toggle("altra", parte % 2 === 1);
        p.numero.textContent = comincia ? `PDF ${parte + 1} · ${p.n + 1}` : p.n + 1;
        p.bottone.ariaLabel = `${t("Pagina", "Page")} ${p.n + 1}` + (comincia ? `. ${t("Qui comincia il PDF", "Start of PDF")} ${parte + 1}` : "");
        if (modo === "estrai") p.bottone.setAttribute("aria-pressed", scelta);
        else p.bottone.removeAttribute("aria-pressed");
        p.bottone.disabled = modo === "peso";  // dove tagliare lo decide il peso
      }
      d.griglia.classList.toggle("tagliabile", modo === "dividi");
    }
    if (!g.occupato()) g.mostraSalva();
  }

  /* ---- estrarre */
  /* Il contrario del campo Pagine, come scrivi_pagine in app/comune.py: [0, 1, 2, 6] -> "1-3, 7" */
  function scrivi(pagine) {
    const tratti = [];
    for (const n of pagine) {
      if (tratti.length && n === tratti.at(-1)[1] + 1) tratti.at(-1)[1] = n;
      else tratti.push([n, n]);
    }
    return tratti.map(([a, b]) => (a === b ? `${a + 1}` : `${a + 1}-${b + 1}`)).join(", ");
  }

  /* Nel campo si vedono le pagine toccate. Con più PDF, solo se sono le stesse in tutti. */
  function scriviCampo() {
    const testi = new Set(g.documenti().map((d) => scrivi(d.scelte)));
    lettura++;  // quello che si stava leggendo non vale più
    leggo = false;
    errore = "";
    quali.value = testi.size === 1 ? [...testi][0] : "";
  }

  /* Il campo è stato cambiato a mano: vale per tutti i PDF aperti. */
  async function leggi() {
    if (g.occupato()) return;
    const questa = ++lettura, testo = quali.value;
    const documenti = g.documenti(), trovate = [];
    leggo = true;
    g.mostraSalva();
    let sbaglio = "";
    try {
      for (const d of documenti) {
        const esito = testo.trim() ? await motore.chiedi("scegliPagine", { gruppo: "Queste pagine:", testo, totale: d.pagine.length }) : { pagine: [] };
        if (esito.errore) sbaglio = `${esito.errore[0].toUpperCase()}${esito.errore.slice(1)}.`;
        trovate.push(esito.pagine);
      }
    } catch (e) {
      if (e instanceof Fermato) return;
      sbaglio = spiega(e);
    }
    if (questa !== lettura || g.chiuso()) return;
    leggo = false;
    documenti.forEach((d, i) => { d.scelte = trovate[i] || []; });
    errore = trovate.some((p) => p.length) ? "" : sbaglio;  // con più file, le pagine possono esserci solo in alcuni
    cambiato();
  }

  function scegliPagine(d, pagine, tieni) {
    const inOrdine = d.scelte.every((n, i) => !i || d.scelte[i - 1] < n);
    if (!tieni) {
      d.scelte = d.scelte.filter((n) => !pagine.includes(n));
      return;
    }
    d.scelte = [...d.scelte, ...pagine.filter((n) => !d.scelte.includes(n))];
    if (inOrdine) d.scelte.sort((a, b) => a - b);  // altrimenti l'ordine l'ha scritto l'utente, e le nuove vanno in fondo
  }

  function scegliOgni(tieni) {
    if (g.occupato()) return;
    for (const d of g.documenti()) d.scelte = tieni ? d.pagine.map((p) => p.n) : [];
    scriviCampo();
    cambiato();
  }

  /* ---- dividere */
  function tagliaOgni(taglia) {
    if (g.occupato()) return;
    for (const d of g.documenti()) d.tagli = new Set(taglia ? d.pagine.slice(1).map((p) => p.n) : []);
    cambiato();
  }

  /* I byte di "10" o "2,5" MB, come leggi_peso in app/strumenti/dividi.py. 0 se non è un numero che va bene. */
  function massimo() {
    const testo = peso.value.trim().toLowerCase().replace(/mb$/, "").trim().replace(",", ".");
    const mb = /^\d*\.?\d+$|^\d+\.$/.test(testo) ? Number(testo) : 0;
    return mb >= 0.1 && mb <= 10000 ? mb * 1e6 : 0;
  }

  function tocca(p, evento) {
    const d = p.documento;
    if (modo === "dividi") {
      if (p.n && !d.tagli.delete(p.n)) d.tagli.add(p.n);  // la prima comincia sempre un PDF
    } else {
      const da = evento.shiftKey && ultima?.documento === d ? ultima.n : p.n;
      const [a, b] = [Math.min(da, p.n), Math.max(da, p.n)];
      scegliPagine(d, d.pagine.slice(a, b + 1).map((q) => q.n), da !== p.n || !d.scelte.includes(p.n));
      ultima = p;
      scriviCampo();
    }
    cambiato();
  }

  return {
    comandi, tocca,
    nota: TELEFONO ? t("Vedrai tutte le pagine: toccherai quelle da tenere, o quelle da cui deve cominciare un altro PDF. L'originale non viene mai modificato.",
      "You'll see every page and tap the ones to keep, or the ones where another PDF should start. The original is never changed.")
      : t("Vedrai tutte le pagine: cliccherai quelle da tenere, o quelle da cui deve cominciare un altro PDF. L'originale non viene mai modificato.",
        "You'll see every page and click the ones to keep, or the ones where another PDF should start. The original is never changed."),
    get continua() {
      if (modo === "peso") return t("Puoi dividere di nuovo lo stesso PDF: scrivi un altro peso.", "You can split the same PDF again: enter a different size.");
      return TELEFONO ? t("Puoi continuare con lo stesso PDF: tocca un'altra pagina.", "You can keep going with the same PDF: tap another page.")
      : t("Puoi continuare con lo stesso PDF: clicca un'altra pagina.", "You can keep going with the same PDF: click another page.");
    },
    altri: t("Lavora su altri PDF", "Work on other PDFs"),
    aperti(documenti) {
      for (const d of documenti) {
        d.scelte = [];         // le pagine da tenere, nell'ordine in cui andranno nel nuovo PDF
        d.tagli = new Set();   // le pagine da cui comincia un altro PDF
      }
      scriviCampo();
      cambiato();
    },
    opzioni: (d) => (modo === "peso" ? massimo() > 0 && d.file.size > massimo() && { peso: peso.value } : modo === "dividi" ? d.tagli.size > 0 && { tagli: [...d.tagli] } : d.scelte.length > 0 && { pagine: d.scelte }),
    stato() {
      const documenti = g.documenti(), totale = g.tutte().length;
      if (modo === "peso") {
        const limite = massimo(), serve = limite > 0 && documenti.some((d) => d.file.size > limite), uno = documenti.length === 1;
        return {
          testo: !limite ? t("Scrivi quanti MB al massimo, per esempio 10.", "Write the maximum size in MB, for example 10.")
            : serve ? t("Ogni nuovo PDF avrà più pagine possibile senza superare il peso scelto: comodo per gli allegati delle email.",
              "Each new PDF will have as many pages as possible without going over the size: handy for email attachments.")
              : uno ? t("Pesa già meno del limite: non serve dividerlo.", "It's already under the limit: no need to split it.")
                : t("Pesano già meno del limite: non serve dividerli.", "They're already under the limit: no need to split them."),
          attenzione: !limite, scritta: t("Dividi", "Split"), pronto: serve,
        };
      }
      if (modo === "dividi") {
        const pdf = documenti.reduce((n, d) => n + (d.tagli.size && d.tagli.size + 1), 0);
        return {
          testo: TELEFONO ? t("Tocca la pagina da cui deve cominciare un altro PDF. Toccala di nuovo per togliere il taglio.", "Tap the page where another PDF should start. Tap it again to remove the cut.")
            : t("Clicca la pagina da cui deve cominciare un altro PDF. Cliccala di nuovo per togliere il taglio.", "Click the page where another PDF should start. Click it again to remove the cut."),
          scritta: pdf ? t(`Crea ${pdf} PDF`, `Create ${pdf} PDFs`) : t("Dividi", "Split"), pronto: pdf > 0,
        };
      }
      const scelte = documenti.reduce((n, d) => n + d.scelte.length, 0), nuovi = documenti.filter((d) => d.scelte.length).length;
      return {
        testo: errore || (scelte ? t(`${scelte} ${scelte === 1 ? "pagina scelta" : "pagine scelte"} su ${totale}`, `${scelte} of ${quanti(totale, "", "", "page")} chosen`)
          : TELEFONO ? t("Tocca le pagine da tenere. Per toglierne solo qualcuna, premi Tutte e tocca quelle che non vuoi.", "Tap the pages to keep. To remove just a few, press All and tap the ones you don't want.")
            : t("Clicca le pagine da tenere. Per toglierne solo qualcuna, premi Tutte e clicca quelle che non vuoi.", "Click the pages to keep. To remove just a few, press All and click the ones you don't want.")),
        attenzione: Boolean(errore),
        scritta: nuovi > 1 ? t(`Crea ${nuovi} PDF`, `Create ${nuovi} PDFs`) : t("Crea il PDF", "Create the PDF"), pronto: scelte > 0 && !leggo,
      };
    },
  };
}

/* ------------------------------------------------------------ navigazione */
let attuale = null;
let daAprire = null;  // file da aprire subito nello strumento dove si sta andando
function vaiA() {
  const chiave = location.hash.slice(1);
  if (chiave === attuale) return;
  if (chiudiSchermata && !chiudiSchermata()) {
    history.replaceState(null, "", `#${attuale}`);
    return;
  }
  attuale = chiave;
  chiudiSchermata = riceviFile = null;
  motore.ascolta = null;
  const s = elenco.strumenti.find((t) => t.chiave === chiave);
  if (!s) mostraHome();
  else {
    document.title = `${mostra(s.nome)} - PDF Facile`;
    document.body.classList.add("strumento");  // la lingua si cambia dalla pagina iniziale
    const pagine = { ruota, dividi, organizza, firma, filigrana, ritaglia, oscura, moduli, aggiungi }[s.chiave];
    if (pagine) mostraPagine(s, pagine);
    else (s.chiave === "correggi_testo" ? mostraCorreggi : mostraStrumento)(s);
    if (daAprire) riceviFile(daAprire);
  }
  daAprire = null;
  scrollTo(0, 0);
}
addEventListener("hashchange", vaiA);
addEventListener("beforeunload", (e) => { if (chiudiSchermata?.occupata()) e.preventDefault(); });

fetch("elenco.json", { cache: "no-cache" }).then((r) => {
  if (!r.ok) throw new Error(r.status);
  return r.json();
}).then((dati) => {
  elenco = dati;
  vaiA();
}).catch(() => {
  contenuto.replaceChildren(el("h1", {}, t("PDF Facile non si è aperto", "PDF Facile didn't open")),
    el("p.sotto", {}, t("Controlla la connessione e ricarica la pagina.", "Check your connection and reload the page.")),
    pulsante(t("Ricarica", "Reload"), () => location.reload(), "principale"));
});
