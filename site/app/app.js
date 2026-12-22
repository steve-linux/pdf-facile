/* La pagina di PDF Facile: scelta dello strumento, elenco dei file, opzioni e risultato.
   Il lavoro lo fa motore.js, in un worker. Gli strumenti sono descritti in elenco.json. */
"use strict";
const contenuto = document.getElementById("contenuto");
const TELEFONO = matchMedia("(pointer: coarse)").matches && Math.min(screen.width, screen.height) < 820;
const MB = 1048576;
let elenco;
let chiudiSchermata = null;  // () => false se l'utente vuole restare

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
const quanti = (n, uno, tanti) => `${n} ${n === 1 ? uno : tanti}`;
const estensione = (nome) => (nome.match(/\.[^.]+$/)?.[0] || "").toLowerCase();
const naturale = new Intl.Collator("it", { numeric: true, sensitivity: "base" });
function peso(byte) {
  if (byte < 1024) return `${byte} byte`;
  const [v, u] = byte < MB ? [byte / 1024, "KB"] : [byte / MB, "MB"];
  return `${v.toLocaleString("it", { maximumFractionDigits: 1 })} ${u}`;
}

/* ------------------------------------------------------------ motore */
class Fermato extends Error {}

const motore = {
  worker: null, richieste: new Map(), prossima: 0, ascolta: null, carico: null,

  avvia() {
    this.worker = new Worker("motore.js");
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
      this.worker.postMessage({ id, azione, ...dati });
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
    return "Il file è troppo grande per la memoria di questo dispositivo. " + (TELEFONO
      ? "Prova con meno pagine per volta, oppure da un computer." : "Prova con meno pagine per volta, o con il programma per computer.");
  }
  if (errore.tipo === "rete") return "Non riesco a scaricare i componenti: controlla la connessione e riprova.";
  if (errore.tipo === "avvio") return "Questo browser non riesce ad avviare PDF Facile. Aggiornalo, oppure prova con un altro.";
  if (errore.tipo) {
    console.error(errore);
    return "Si è verificato un errore imprevisto. Ricarica la pagina e riprova.";
  }
  return errore.message;
}

/* ------------------------------------------------------------ pagina iniziale */
function mostraHome() {
  document.title = "PDF Facile nel browser";
  contenuto.replaceChildren(
    el("h1", {}, "Cosa vuoi fare?"),
    el("p.sotto", {}, "I file restano sul tuo dispositivo, niente viene caricato su internet."),
    el("ul.griglia", {}, ...elenco.strumenti.map((s) =>
      el("li", {}, el("a.riquadro", { href: `#${s.chiave}` }, el("strong", {}, s.nome), el("span", {}, s.descrizione))))));
}

/* Quanto resta da scaricare la prima volta, in MB. Poi il browser tiene tutto. */
function daScaricare(...gruppi) {
  const file = Object.assign({}, ...gruppi.map((g) => elenco.gruppi[g].file));
  return Math.round(Object.values(file).reduce((t, [, p]) => t + p, 0) / 1e6);
}

function testata(s) {
  return [
    el("a.indietro", { href: "#" }, "← Tutti gli strumenti"),
    el("h1", {}, s.nome),
    el("p.sotto", {}, s.descrizione),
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
          pulsante("Scarica", () => scarica(c), "secondario", { ariaLabel: `Scarica ${c.nome}` })))) : null,
      el("div.fila", {},
        primo && pulsante("Scarica il file", () => scarica(creati[0]), "principale"),
        condivisibili && pulsante("Condividi", () => navigator.share({ files: file }).catch(() => {})),
        ...altri)));
}

const nomeEPeso = (c) => `${c.nome} (${peso(c.dati.size)})`;

/* ------------------------------------------------------------ strumento con elenco di file e Avvia */
const PESANTI = { pdf_word: ["word"], pdf_excel: ["excel"], pdf_testo: [], ricercabile: ["ocr"] };

function mostraStrumento(s) {
  let file = [];
  let stato = "pronto";  // "pronto" -> "lavoro" -> "finito"
  let daSostituire = false;
  let ignorati = "";
  const valori = Object.fromEntries(s.opzioni.map((o) => [o.chiave, o.predefinito]));

  const scegli = sceltaFile(s, aggiungi);
  const lista = el("ol.elenco", {});
  const zona = el("div.zona", {},
    el("p", {}, TELEFONO ? "Scegli i file dal telefono" : "Trascina qui i file, oppure"),
    pulsante("Aggiungi file", () => scegli.click(), "principale"));
  const comandi = el("div.fila.comandi", {},
    pulsante("Aggiungi file", () => scegli.click()),
    s.ordinabile && pulsante("Ordina per nome", () => { file.sort((a, b) => naturale.compare(a.name, b.name)); cambiato(); }),
    pulsante("Svuota", () => { file = []; cambiato(); }));
  const avvisoFile = el("p.nota.attenzione", { hidden: true });
  const opzioni = el("fieldset.opzioni", {}, el("legend", {}, s.opzioni.length ? "Opzioni" : "Da sapere"),
    ...s.opzioni.map(campo));
  if (s.opzioni.some((o) => o.segreto)) {
    opzioni.append(el("label.spunta", {}, el("input", {
      type: "checkbox",
      onchange() { for (const i of opzioni.querySelectorAll("[data-segreto]")) i.type = this.checked ? "text" : "password"; },
    }), "Mostra password"));
  }
  if (s.ordinabile) opzioni.append(el("p.nota", {}, "L'ordine dell'elenco è l'ordine nel risultato: usa ▲ ▼ per cambiarlo."));
  if (s.nota) opzioni.append(el("p.nota", {}, s.nota));
  opzioni.append(el("p.nota", {}, "I file originali non vengono mai modificati."));
  if (TELEFONO && PESANTI[s.chiave]) {
    opzioni.append(el("p.nota.attenzione", {}, "Sul telefono può essere lento, soprattutto con foto e scansioni. " +
      `La prima volta scarica fino a ${daScaricare("base", "ocr", ...PESANTI[s.chiave])} MB: meglio con il Wi-Fi.`));
  }
  const registro = el("div.registro", { hidden: true });
  const azioni = el("div.azioni", {});

  contenuto.replaceChildren(...testata(s),
    el("div.lavoro", {}, el("section", { ariaLabel: "File" }, scegli, zona, lista, comandi, avvisoFile), opzioni),
    registro, azioni);

  function campo(o) {
    const id = `o-${o.chiave}`;
    const cambia = function () { valori[o.chiave] = this.value; tornaPronto(); };
    const c = o.scelte
      ? el("select", { id, onchange: cambia }, ...o.scelte.map((v) => el("option", { selected: v === o.predefinito }, v)))
      : el("input", {
        id, type: o.segreto ? "password" : "text", value: o.predefinito, autocomplete: o.segreto ? "new-password" : "off",
        oninput: cambia, onkeydown: (e) => { if (e.key === "Enter") avvia(); },
      });
    if (o.segreto) c.dataset.segreto = "";
    if (o.aiuto) c.setAttribute("aria-describedby", `${id}-aiuto`);
    return el("div.campo", {}, el("label", { htmlFor: id }, o.etichetta), c,
      o.aiuto && el("small", { id: `${id}-aiuto` }, o.aiuto));
  }

  function aggiungi(nuovi) {
    if (stato === "lavoro") return;
    const buoni = nuovi.filter((f) => s.estensioni.includes(estensione(f.name)));
    const scartati = nuovi.filter((f) => !buoni.includes(f));
    if (s.ordinabile && buoni.length > 1) buoni.sort((a, b) => naturale.compare(a.name, b.name));
    if (daSostituire && buoni.length) file = [];  // quelli di prima sono già fatti
    const uguale = (a, b) => a.name === b.name && a.size === b.size && a.lastModified === b.lastModified;
    file.push(...buoni.filter((b) => !file.some((f) => uguale(f, b))));
    ignorati = scartati.length ? `Non adatti a questo strumento: ${scartati.map((f) => f.name).join(", ")}. ` +
      `Qui servono file ${s.estensioni.length === 1 ? "PDF" : s.estensioni.map((e) => e.slice(1).toUpperCase()).join(", ")}.` : "";
    cambiato();
  }

  function cambiato() {
    zona.hidden = file.length > 0;
    comandi.hidden = !file.length;
    lista.classList.toggle("numeri", s.ordinabile);
    lista.replaceChildren(...file.map((f, i) => el("li", {},
      el("span.nome", {}, f.name), el("small", {}, peso(f.size)),
      s.ordinabile && file.length > 1 && pulsante("▲", () => sposta(i, -1), "icona", { disabled: !i, ariaLabel: `Sposta su ${f.name}` }),
      s.ordinabile && file.length > 1 && pulsante("▼", () => sposta(i, 1), "icona", { disabled: i === file.length - 1, ariaLabel: `Sposta giù ${f.name}` }),
      pulsante("✕", () => { file.splice(i, 1); cambiato(); }, "icona", { ariaLabel: `Togli ${f.name}` }))));
    const totale = file.reduce((t, f) => t + f.size, 0);
    const troppo = totale > (TELEFONO ? 40 : 300) * MB;
    avvisoFile.textContent = [ignorati, troppo && `Sono ${peso(totale)}: ${TELEFONO
      ? "il telefono potrebbe non avere abbastanza memoria. Se non riesce, prova da un computer."
      : "il browser potrebbe non avere abbastanza memoria. Se non riesce, usa il programma per computer."}`].filter(Boolean).join(" ");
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
    const guida = mancano <= 0 ? `${quanti(file.length, "file pronto", "file pronti")}: premi Avvia.`
      : file.length ? `Aggiungi ancora ${mancano} file per iniziare.`
        : s.minimo === 1 ? "Per iniziare aggiungi almeno un file." : `Per iniziare aggiungi almeno ${s.minimo} file.`;
    azioni.replaceChildren(el("p.guida", { role: "status" }, guida), pulsante("Avvia", avvia, "principale", { disabled: mancano > 0 }));
  }

  async function avvia() {
    if (stato === "lavoro" || file.length < s.minimo) return;
    stato = "lavoro";
    registro.hidden = true;
    registro.replaceChildren();
    const guida = el("p.guida", { role: "status" }, "Sto lavorando, attendi...");
    const barra = el("progress", { max: 1, ariaLabel: "Avanzamento" });
    azioni.replaceChildren(el("div.avanza", {}, guida, barra), pulsante("Ferma", () => motore.spegni(), "ferma"));
    const spenti = [...contenuto.querySelectorAll(".lavoro button, .lavoro input, .lavoro select")].filter((e) => !e.disabled);
    for (const e of spenti) e.disabled = true;

    // chi unisce lavora su tutto l'elenco, gli altri un file alla volta: un errore non ferma gli altri
    const gruppi = s.ordinabile ? [file] : file.map((f) => [f]);
    const creati = [], errori = [], avvisi = [];
    let fermato = false;
    for (const [i, gruppo] of gruppi.entries()) {
      const cosa = gruppi.length > 1 ? `Sto lavorando sul file ${i + 1} di ${gruppi.length}...` : "Sto lavorando, attendi...";
      motore.ascolta = (evento, dato) => {
        if (evento === "carico" && dato.arrivati < dato.attesi) {
          guida.textContent = `Scarico i componenti: ${Math.round(dato.arrivati / 1e6)} MB di ${Math.round(dato.attesi / 1e6)}. Serve solo la prima volta.`;
          barra.value = dato.arrivati / dato.attesi;
        } else if (evento === "carico") {
          guida.textContent = "Preparo lo strumento...";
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
        if (gruppi.length > 1) scrivi(`Errore con ${errori.at(-1)}`);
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
    const problema = problemi.length > 1 ? `${problemi[0]} (e altri ${problemi.length - 1}, vedi sopra)` : problemi[0];
    const pronti = creati.length === 1 ? nomeEPeso(creati[0]) : creati.length ? `${creati.length} file pronti da scaricare` : "";
    const riprova = pulsante("Riprova", avvia);
    const altri = pulsante("Lavora su altri file", () => { file = []; cambiato(); });
    let esito;
    if (fermato) {
      esito = ["neutro", "Operazione fermata", [creati.length ? `Prima di fermarmi ho creato: ${pronti}` : "Non è stato creato nessun file."], [riprova, altri]];
    } else if (errori.length && !creati.length) {
      esito = ["errore", "Operazione non riuscita", [problema], [riprova, altri]];
    } else if (problemi.length) {
      const titolo = errori.length ? `Finito, ma ${quanti(errori.length, "file non è riuscito", "file non sono riusciti")}` : "Finito, con qualche avviso";
      esito = ["avviso", titolo, [problema, pronti], [altri]];
    } else if (creati.length) {
      esito = ["ok", "Fatto!", [pronti], [altri]];
      daSostituire = !s.ordinabile;
    } else {
      esito = ["neutro", "Finito: non c'era niente da cambiare", ["I file vanno già bene così, non ne ho creati di nuovi."], [altri]];
      daSostituire = !s.ordinabile;
    }
    const riquadro = riquadroEsito(esito[0], esito[1], esito[2], creati, esito[3]);
    azioni.replaceChildren(riquadro);
    riquadro.focus({ preventScroll: true });
    riquadro.scrollIntoView({ block: "nearest" });
  }

  riceviFile = aggiungi;
  chiudiSchermata = () => {
    if (stato === "lavoro" && !confirm("Il lavoro non è ancora finito. Vuoi lasciarlo?")) return false;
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
  const AIUTO = `${TELEFONO ? "Tocca" : "Clicca"} la parola da correggere.`;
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
      el("div.zona.grande", {}, el("p", {}, TELEFONO ? "Scegli il PDF dal telefono" : "Trascina qui un PDF, oppure"),
        pulsante("Scegli il PDF", () => scegli.click(), "principale")),
      el("p.nota", {}, "Va bene per piccole correzioni: una data, un nome, un importo. L'originale non viene mai modificato."));
    if (errore) corpo.prepend(riquadroEsito("errore", "Non riesco ad aprire il PDF", [errore], [], []));
  }

  const vaBene = () => !doc?.daSalvare || confirm("Ci sono correzioni non ancora salvate. Vuoi abbandonarle?");

  async function apri(file) {
    const pdf = file.find((f) => estensione(f.name) === ".pdf");
    if (!pdf) return doc ? guida("Qui serve un file PDF.", true) : inizio("Qui serve un file PDF.");
    if (occupato || !vaBene()) return;
    const testo = el("p.guida", { role: "status" }, "Apro il PDF...");
    const barra = el("progress", { max: 1, ariaLabel: "Avanzamento" });
    corpo.replaceChildren(el("div.zona.grande", {}, el("div.avanza", {}, testo, barra)));
    motore.ascolta = (evento, dato) => {
      if (evento !== "carico") return;
      const manca = dato.arrivati < dato.attesi;
      testo.textContent = manca ? `Scarico i componenti: ${Math.round(dato.arrivati / 1e6)} MB di ${Math.round(dato.attesi / 1e6)}. Serve solo la prima volta.` : "Apro il PDF...";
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
      if (esito.firmato) guida(`Questo PDF ha una firma digitale: nella copia corretta la firma non sarà più valida. ${AIUTO}`, true);
      else if (file.length > 1) guida(`Si corregge un PDF alla volta: ho aperto ${pdf.name}. ${AIUTO}`, true);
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
    tela = el("canvas", { role: "img", ariaLabel: "Pagina del PDF" });
    sopra = el("div.righe", {});
    cornice = el("div.pagina", {}, el("div.foglio", {}, tela, sopra));
    indietro = pulsante("◀", () => vai(n - 1), "icona", { ariaLabel: "Pagina precedente" });
    avanti = pulsante("▶", () => vai(n + 1), "icona", { ariaLabel: "Pagina successiva" });
    dove = el("span", {});
    pannello = el("div.pannello", {});
    azioni = el("div.azioni", {});
    corpo.replaceChildren(
      el("div.fila.barra", {},
        doc.pagine > 1 && el("div.fila", {}, indietro, dove, avanti),
        el("div.fila", {}, pulsante("−", () => ingrandisci(1 / 1.35), "icona", { ariaLabel: "Rimpicciolisci" }),
          pulsante("+", () => ingrandisci(1.35), "icona", { ariaLabel: "Ingrandisci" })),
        el("small.nome", {}, doc.nome),
        pulsante("Altro PDF", () => scegli.click())),
      cornice, el("div.fondo", {}, pannello, azioni));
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
      const b = el("button.riga", { type: "button", ariaLabel: `Correggi: ${r.testo}`, onclick: (e) => scegliRiga(i, e) });
      Object.assign(b.style, {
        left: perc(x0, vista.larghezza), top: perc(y0, vista.altezza),
        width: perc(x1 - x0, vista.larghezza), height: perc(y1 - y0, vista.altezza),
      });
      return b;
    }));
    dove.textContent = `Pagina ${n + 1} di ${doc.pagine}`;
    indietro.disabled = !n;
    avanti.disabled = n === doc.pagine - 1;
    if (scelta != null) sopra.children[scelta]?.classList.add("scelta");
    else if (!vista.righe.length) {
      guida(vista.scansione ? 'Questa pagina è una scansione o un\'immagine: qui il testo non si può correggere. Puoi usare "PDF in Word".'
        : "In questa pagina non c'è testo da correggere.");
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
      if (scelta === i) return;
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
      el("label", { htmlFor: "nuovo-testo" }, "Riscrivi il testo e premi Correggi:"),
      el("div.fila", {}, campo, pulsante("Correggi", applica, "principale"), pulsante("Lascia com'era", lascia)),
      errore ? el("p.errore", { role: "alert" }, errore) : "");
    campo.focus({ preventScroll: true });
    if (parola != null) {
      const parole = vista.righe[i].parole;
      const da = parole.slice(0, parola).reduce((t, w) => t + w.testo.length + 1, 0);
      campo.setSelectionRange(da, da + parole[parola].testo.length);
    }
    if (azioni.querySelector(".esito")) mostraSalva();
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
    guida([cambiato && "Corretto.", ...esito.avvisi, `${TELEFONO ? "Tocca" : "Clicca"} un'altra parola per continuare.`].filter(Boolean).join(" "));
    return true;
  }

  const annulla = () => lavora(async () => {
    const esito = await motore.chiedi("annulla");
    n = esito.pagina;
    doc.fatte = esito.fatte;
    doc.daSalvare = esito.fatte > 0;
    scelta = null;
    guida(`Ultima correzione annullata. ${AIUTO}`);
    await disegna();
    mostraSalva();
  });

  function mostraSalva() {
    const testo = !doc.fatte ? "Nessuna correzione, per ora."
      : quanti(doc.fatte, "correzione", "correzioni") + (doc.daSalvare ? "" : " (già salvate)");
    azioni.replaceChildren(el("p.guida", {}, testo),
      doc.fatte ? pulsante("Annulla l'ultima", annulla) : "",
      pulsante("Salva una copia", salva, "principale", { disabled: !doc.daSalvare }));
  }

  const salva = () => lavora(async () => {
    if (!await tieni()) return;
    lascia();
    const esito = await motore.chiedi("salva");
    if (esito.errore) {
      azioni.replaceChildren(riquadroEsito("errore", "Copia non salvata", [esito.errore], [], [pulsante("Riprova", salva)]));
      return;
    }
    doc.daSalvare = false;
    guida(`Puoi continuare a correggere: ${TELEFONO ? "tocca" : "clicca"} un'altra parola.`);
    const riquadro = riquadroEsito("ok", "Fatto!", [nomeEPeso(esito.creati[0])], esito.creati,
      [pulsante("Correggi un altro PDF", () => scegli.click())]);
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

/* ------------------------------------------------------------ navigazione */
let attuale = null;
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
    document.title = `${s.nome} - PDF Facile`;
    (s.schermata ? mostraCorreggi : mostraStrumento)(s);
  }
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
  contenuto.replaceChildren(el("h1", {}, "PDF Facile non si è aperto"),
    el("p.sotto", {}, "Controlla la connessione e ricarica la pagina."),
    pulsante("Ricarica", () => location.reload(), "principale"));
});
