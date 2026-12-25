/* Oscura dati riservati, Aggiungi testo e foto e Compila moduli: le stesse schermate di app/schermata_*.py.
   Le usa mostraPagine in app.js, che dà a ognuna l'oggetto g. */
"use strict";
const maiuscola = (testo) => testo[0].toUpperCase() + testo.slice(1);
const senzaFuoco = { onmousedown: (e) => e.preventDefault() };  // premendolo la tastiera del telefono resta aperta

let ultimoDito = -Infinity;
addEventListener("touchmove", () => { ultimoDito = performance.now(); }, { passive: true });

/* Con la tastiera del telefono aperta la parte in basso le sta sopra. Dove la tastiera copre la pagina va spostata,
   e sotto la pagina serve spazio per scorrerla fino in fondo. mostra() rimette in vista quello che si sta scrivendo. */
function sopraTastiera(fondo, mostra) {
  if (!window.visualViewport) return;
  let attesa, alta = innerHeight, eraAperta = false, daMostrare = false;
  // anche quelli della finestra: quando la barra del browser compare o sparisce arrivano solo loro
  const ascolta = (cosa) => { for (const dove of [visualViewport, window]) for (const e of ["resize", "scroll"]) dove[cosa](e, sistema); };
  const sistema = (evento) => {
    if (!fondo.isConnected) return ascolta("removeEventListener");
    const { height, offsetTop } = visualViewport, aperta = tastieraCopre();
    const corpo = fondo.parentElement, sotto = document.documentElement.getBoundingClientRect().bottom - corpo.getBoundingClientRect().bottom;
    corpo.style.paddingBottom = aperta ? `${Math.max(Math.round(innerHeight - height - sotto), 0)}px` : "";
    fondo.style.bottom = aperta ? `${Math.max(Math.round(innerHeight - height - offsetTop), 0)}px` : "";
    // il conto può non tornare, per la barra del browser o in fondo alla pagina: si guarda dov'è finita davvero
    fondo.style.transform = "";
    const manca = aperta && getComputedStyle(fondo).position === "sticky" ? Math.round(offsetTop + height - fondo.getBoundingClientRect().bottom) : 0;
    if (manca) fondo.style.transform = `translateY(${manca}px)`;
    if (evento.type !== "resize") return;
    const ora = tastieraAperta();
    if (ora !== eraAperta) daMostrare = eraAperta = ora;
    // cresciuta, per esempio con le emoji; ma se è la barra del browser, chi scorre col dito va dove vuole
    else if (ora && innerHeight < alta && performance.now() - ultimoDito > 2000) daMostrare = true;
    alta = innerHeight;
    if (!daMostrare) return;
    clearTimeout(attesa);
    attesa = setTimeout(() => {  // dopo che il browser ha spostato la pagina per conto suo
      daMostrare = false;
      if (tastieraAperta()) mostra();
    }, 150);
  };
  ascolta("addEventListener");
}

/* La parte di finestra dove si vede la pagina: [da, a] in verticale. */
function finestraLibera() {
  const fondo = document.querySelector(".fondo");
  const giu = window.visualViewport && tastieraCopre() ? visualViewport.offsetTop + visualViewport.height : innerHeight;
  return [visualViewport?.offsetTop || 0, Math.min(fondo ? fondo.getBoundingClientRect().top : giu, giu)];
}

function portaInVista(e) {
  if (!e?.isConnected) return;
  e.scrollIntoView({ block: "nearest", inline: "nearest" });
  const [su, giu] = finestraLibera(), r = e.getBoundingClientRect();
  if (r.top < su + 12 || r.bottom > giu - 12) scrollBy(0, (r.top + r.bottom) / 2 - (su + giu) / 2);
}

const sistemaArea = (e, [x0, y0, x1, y1]) =>
  Object.assign(e.style, { left: percento(x0), top: percento(y0), width: percento(x1 - x0), height: percento(y1 - y0) });

/* ------------------------------------------------------------ cose messe sulla pagina */
/* Base di "Oscura" e "Aggiungi", come app/schermata_oggetti.py. cosa: {crea(q) disegna q nel suo elemento,
   toccato(x, y) dove non c'è niente, libero(q), traccia(area) un oggetto nuovo tirato col mouse o null,
   cresciuto(q), scelta(q) quando cambia, fuoco(q) quando si tocca, pieni() quelli da salvare}.
   Col dito si sposta solo l'oggetto già scelto: chi scorre la pagina non deve muovere niente per sbaglio. */
function oggetti(g, cosa) {
  const angolo = el("span.angolo", {});
  const togli = pulsante(t("Togli", "Remove"), () => o.togli(), "secondario", { disabled: true });
  let segni, premuto = null, ignora = false;

  const o = {
    posti: [], scelto: null, pulsanteTogli: togli,
    pieni: () => cosa.pieni?.() || o.posti,
    qui: () => o.posti.filter((q) => q.p === g.pagina()),

    metti(area, altro = {}) {
      const q = { p: g.pagina(), area, ...altro };
      o.posti.push(q);
      o.scegli(q);
      o.cambiato();
      return q;
    },
    cambiato() {
      g.daSalvare(o.pieni().length > 0);
      o.ridisegna();
      g.mostraSalva();
    },
    scegli(q) {
      if (q === o.scelto) return;
      const prima = o.scelto;
      o.scelto = q;
      cosa.scelta?.(q, prima);
      o.ridisegna();
      g.mostraSalva();
    },
    togli() {
      if (!o.scelto || g.occupato()) return;
      const q = o.scelto;
      o.posti = o.posti.filter((altro) => altro !== q);
      o.scegli(null);
      o.cambiato();
    },
    ridisegna() {
      togli.disabled = !o.scelto;
      angolo.remove();
      if (!segni) return;
      segni.replaceChildren(...o.qui().map((q) => {
        if (!q.e) {
          q.e = el("div.oggetto", {});
          q.e.posto = q;
          cosa.crea(q);
        }
        q.e.classList.toggle("scelta", q === o.scelto);
        if (q === o.scelto) q.e.append(angolo);
        sistemaArea(q.e, q.area);
        return q.e;
      }));
    },
    pronta(zona, etichetta) {
      segni = zona;
      segni.classList.add("mobili");
      segni.tabIndex = 0;
      segni.ariaLabel = etichetta;
      segni.onkeydown = tasto;
      segni.onclick = toccata;
      trascinabile(segni, prendi);
      sopraTastiera(document.querySelector(".fondo.fisso"), () => portaInVista(o.scelto?.e));
    },
    cambiataPagina() {
      if (o.scelto && o.scelto.p !== g.pagina()) o.scegli(null);
      else g.mostraSalva();
    },
    /* Il centro della parte di pagina che si vede, per le cose che non si mettono con un tocco. */
    centro(larga, alta) {
      const r = segni.getBoundingClientRect(), c = segni.closest(".pagina").getBoundingClientRect(), [su, giu] = finestraLibera();
      const da = [Math.max(r.left, c.left), Math.max(r.top, c.top, su)], a = [Math.min(r.right, c.right), Math.min(r.bottom, c.bottom, giu)];
      const entra = Math.min(1, 0.8 * (a[0] - da[0]) / (larga * r.width));  // la pagina può essere ingrandita
      larga *= entra;
      alta *= entra;
      const x = stringi(((da[0] + a[0]) / 2 - r.left) / r.width - larga / 2, 0, 1 - larga);
      let y = stringi(((da[1] + a[1]) / 2 - r.top) / r.height - alta / 2, 0, 1 - alta);
      const occupato = () => o.qui().some((q) => Math.abs(q.area[0] - x) < 0.01 && Math.abs(q.area[1] - y) < alta * 0.9);
      while (occupato() && y + 2.2 * alta < 1) y += alta * 1.2;  // non sopra quello appena messo
      return [x, y, x + larga, y + alta];
    },
    svuota() {
      o.posti = [];
      o.scegli(null);
      o.cambiato();
    },
  };

  function tasto(e) {
    const q = o.scelto;
    if (!q || g.occupato()) return;
    const passo = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
    if (e.key === "Delete" || e.key === "Backspace") o.togli();
    else if (e.key === "Escape") o.scegli(null);
    else if (passo) {
      const [dx, dy] = passo.map((v) => v * (e.shiftKey ? 0.02 : 0.003));
      sposta(q, q.area, dx, dy);
      o.cambiato();
    } else return;
    e.preventDefault();
  }

  function sposta(q, a, dx, dy) {
    dx = stringi(dx, -a[0], 1 - a[2]);
    dy = stringi(dy, -a[1], 1 - a[3]);
    q.area = [a[0] + dx, a[1] + dy, a[2] + dx, a[3] + dy];
  }

  /* Quanti punti dello schermo c'è da qui all'oggetto: 0 = proprio sopra. */
  function distanza({ area: [x0, y0, x1, y1] }, x, y) {
    return Math.hypot(Math.max(x0 - x, 0, x - x1) * segni.clientWidth, Math.max(y0 - y, 0, y - y1) * segni.clientHeight);
  }

  /* Un tocco o un clic; chi scorre la pagina col dito non arriva qui. */
  async function toccata(e) {
    if (g.occupato() || ignora) return;
    const r = segni.getBoundingClientRect(), x = (e.clientX - r.left) / r.width, y = (e.clientY - r.top) / r.height;
    const q = premuto || e.target.closest(".oggetto")?.posto;
    // il bordo in più per il dito e l'angolo blu stanno sopra alle parole vicine, che si devono poter toccare
    if (q && (distanza(q, x, y) < 1 || !cosa.parole?.() || !await parolaIn(g.pagina(), x, y, r, o.qui()))) {
      o.scegli(q);
      if (cosa.fuoco) cosa.fuoco(q);
      else segni.focus({ preventScroll: true });
      return;
    }
    if (g.chiuso() || g.occupato()) return;
    o.scegli(null);
    if (x >= 0 && x <= 1 && y >= 0 && y <= 1) cosa.toccato(x, y, r);
  }

  function prendi(x, y, e) {
    premuto = null;
    ignora = false;
    if (g.occupato()) return null;
    const q = e.target.closest(".oggetto")?.posto, mouse = e.pointerType === "mouse";
    if (!mouse && (!q || q !== o.scelto)) return null;
    if (!q) return tira(x, y);
    premuto = q;
    o.scegli(q);
    const a = [...q.area];
    // una spunta sta tutta sotto il dito: l'angolo vale solo se si preme proprio fuori
    const tiraAngolo = e.target === angolo && (x - a[2]) * segni.clientWidth > 7 && (y - a[3]) * segni.clientHeight > 7;
    let mossa = false;
    return {
      mosso(x1, y1) {
        const dx = x1 - x, dy = y1 - y;
        if (!mossa && Math.hypot(dx * segni.clientWidth, dy * segni.clientHeight) < 3) return;  // un dito non sta mai fermo del tutto
        mossa = ignora = true;
        if (tiraAngolo && cosa.libero(q)) q.area = [a[0], a[1], stringi(a[2] + dx, a[0] + 0.008, 1), stringi(a[3] + dy, a[1] + 0.005, 1)];
        else if (tiraAngolo) {
          const w = a[2] - a[0], h = a[3] - a[1];
          const cresce = Math.min(Math.max((w + dx) / w, (h + dy) / h, Math.min(0.01 / w, 1)), Math.max((1 - a[0]) / w, 1), Math.max((1 - a[1]) / h, 1));
          q.area = [a[0], a[1], a[0] + w * cresce, a[1] + h * cresce];
        } else sposta(q, a, dx, dy);
        sistemaArea(q.e, q.area);
      },
      lasciato() {
        if (!mossa) return;
        if (tiraAngolo) cosa.cresciuto?.(q, (q.area[3] - q.area[1]) / (a[3] - a[1]));
        o.cambiato();
      },
    };
  }

  /* Un riquadro nuovo, tenendo premuto il mouse. */
  function tira(x, y) {
    if (!cosa.traccia) return null;
    let q = null;
    return {
      mosso(x1, y1) {
        x1 = stringi(x1, 0, 1);
        y1 = stringi(y1, 0, 1);
        const area = [Math.min(x, x1), Math.min(y, y1), Math.max(x, x1), Math.max(y, y1)];
        if (q) {
          q.area = area;
          sistemaArea(q.e, area);
        } else if (Math.abs(x1 - x) * segni.clientWidth > 5 && Math.abs(y1 - y) * segni.clientHeight > 3) {
          const altro = cosa.traccia();
          if (!altro) return;
          ignora = true;
          q = o.metti(area, altro);
        }
      },
      lasciato() { if (q) o.cambiato(); },
    };
  }
  return o;
}

/* L'area della parola toccata, o null. Il dito può mancarla di poco. Non quelle dove c'è già qualcosa di messi. */
async function parolaIn(p, x, y, r, messi) {
  try {
    p.parole ||= await motore.chiedi("parole", { percorso: p.documento.percorso, n: p.n });
  } catch {
    return null;
  }
  const lontana = ([x0, y0, x1, y1]) => Math.hypot(Math.max(x0 - x, 0, x - x1) * r.width, Math.max(y0 - y, 0, y - y1) * r.height);
  const libere = p.parole.filter((a) => !messi.some((q) => String(q.area) === String(a)));
  const vicina = libere.reduce((m, a) => (!m || lontana(a) < lontana(m) ? a : m), null);
  return vicina && lontana(vicina) <= tocca(10, 2) ? [...vicina] : null;
}

const suQuante = (posti) => {
  const n = new Set(posti.map((q) => q.p)).size;
  return t(`su ${quanti(n, "pagina", "pagine", "")}`, `on ${quanti(n, "", "", "page")}`);
};

/* ------------------------------------------------------------ "Oscura dati riservati" */
function oscura(g) {
  let campo, cerca, cercando = false;
  const o = oggetti(g, {
    crea: (q) => q.e.append(el("div.nero", {})),
    libero: () => true,
    parole: () => true,
    traccia: () => ({}),
    async toccato(x, y, r) {
      const p = g.pagina(), area = await parolaIn(p, x, y, r, o.qui());
      if (g.chiuso() || g.occupato() || p !== g.pagina()) return;
      if (area) o.metti(area);
      else g.guida(tocca(t("Qui non trovo parole. Per coprire una zona premi Nuovo riquadro.", "I can't find a word here. To cover an area, press New box."),
        t("Qui non trovo parole: trascina il mouse per coprire una zona.", "I can't find a word here: drag the mouse to cover an area.")));
    },
  });

  /* Copre il testo cercato in tutte le pagine di tutti i PDF aperti. */
  async function ovunque() {
    const testo = campo.value.trim();
    if (g.occupato() || cercando || !testo) return;
    cercando = cerca.disabled = true;
    if (TELEFONO) campo.blur();
    g.guida(t("Cerco...", "Searching..."));
    let trovate = 0;
    const nuovi = [];
    try {
      for (const d of [...g.documenti()]) {
        const aree = await motore.chiedi("cerca", { percorso: d.percorso, testo });
        if (g.chiuso() || !g.documenti().includes(d)) return;
        trovate += aree.length;
        for (const { pagina, area } of aree) {
          const p = d.pagine[pagina];
          if (!o.posti.some((q) => q.p === p && String(q.area) === String(area))) nuovi.push({ p, area });
        }
      }
    } catch (e) {
      if (!(e instanceof Fermato)) g.guida(spiega(e), true);
      return;
    } finally {
      cercando = cerca.disabled = false;
    }
    if (g.occupato()) return;
    o.scegli(null);
    o.posti.push(...nuovi);
    if (nuovi.length && !nuovi.some((q) => q.p === g.pagina())) g.vai(nuovi[0].p);
    if (nuovi.length) o.cambiato();
    portaInVista(nuovi.find((q) => q.p === g.pagina())?.e);
    if (!trovate) {
      g.guida(t("Non l'ho trovato. Nelle scansioni non si può cercare: copri tu le zone.",
        "I couldn't find it. You can't search in scans: cover the areas yourself."), true);
    } else if (nuovi.length) {
      g.guida(t(`Coperto in ${nuovi.length} ${nuovi.length === 1 ? "punto" : "punti"}. Sfoglia le pagine per controllare: per togliere un riquadro ${tocca("toccalo", "cliccalo")} e premi Togli.`,
        `Covered in ${quanti(nuovi.length, "", "", "place")}. Look through the pages to check: to remove a box, ${tocca("tap", "click")} it and press Remove.`));
    } else g.guida(t("È già coperto dappertutto.", "It's already covered everywhere."));
  }

  return {
    foglio: true, larga: true, ridisegna: o.ridisegna, cambiataPagina: o.cambiataPagina,
    nota: t("Coprirai di nero nomi, numeri e firme. Nella copia vengono cancellati davvero, non solo coperti. L'originale non viene mai modificato.",
      "You'll black out names, numbers and signatures. In the copy they're really deleted, not just covered. The original is never changed."),
    abbandona: t("Quello che hai coperto non è ancora salvato. Vuoi abbandonarlo?", "What you covered isn't saved yet. Discard it?"),
    continua: t("Quello che hai coperto nella copia non c'è più. Prima di mandarla ricontrollala: lo stesso dato può essere scritto anche altrove.",
      "What you covered is gone from the copy. Check it before sending it: the same data may be written elsewhere too."),
    altri: t("Oscura altri PDF", "Redact other PDFs"),
    comandi() {
      o.posti = [];
      o.scelto = null;
      campo = el("input", {
        type: "text", autocomplete: "off", autocapitalize: "off", spellcheck: false, enterKeyHint: "search",
        placeholder: t("Nome, numero, IBAN...", "Name, number, IBAN..."), ariaLabel: t("Testo da coprire", "Text to cover"),
        onkeydown: (e) => { if (e.key === "Enter") ovunque(); },
      });
      cerca = pulsante(t("Copri ovunque", "Cover everywhere"), ovunque, "secondario", senzaFuoco);  // se la tastiera si chiude col tocco il pulsante può spostarsi sotto il dito
      return [el("div.fila.cerca", {}, campo, cerca),
        el("div.fila.cose", {}, pulsante(t("Nuovo riquadro", "New box"), () => {
          if (g.occupato()) return;
          o.scegli(null);
          o.metti(o.centro(0.36, 0.05));
        }), o.pulsanteTogli)];
    },
    pronta: (zona) => o.pronta(zona, t("Riquadri neri sulla pagina", "Black boxes on the page")),
    aperti() {},
    opzioni(d) {
      const suoi = o.posti.filter((q) => q.p.documento === d);
      return suoi.length > 0 && { posti: suoi.map((q) => ({ pagina: q.p.n, area: q.area })) };
    },
    stato() {
      const n = o.posti.length;
      return {
        testo: o.scelto ? t("Trascina il riquadro per spostarlo, tira l'angolo blu per cambiarne la misura.", "Drag the box to move it, pull the blue corner to resize it.")
          : (n ? t(`${quanti(n, "riquadro", "riquadri", "")} `, `${n} ${n === 1 ? "box" : "boxes"} `) + `${suQuante(o.posti)}. ` : "") +
            tocca(t("Tocca una parola per coprirla.", "Tap a word to cover it."), t("Clicca una parola per coprirla, o trascina un riquadro.", "Click a word to cover it, or drag a box.")),
        scritta: t("Salva una copia", "Save a copy"), pronto: n > 0,
        azzera: n > 1 && pulsante(t("Togli tutti", "Remove all"), () => { if (!g.occupato()) o.svuota(); }),
      };
    },
  };
}

/* ------------------------------------------------------------ "Aggiungi testo e foto" */
const EVIDENZIATORI = [["Giallo", "Yellow", "#ffed33"], ["Verde", "Green", "#99f280"], ["Rosa", "Pink", "#ffa6cc"], ["Azzurro", "Light blue", "#99d9ff"]];

function aggiungi(g) {
  const MISURE = [5, 200], INTERLINEA = 1.2;  // come app/strumenti/aggiungi.py
  let modo = "testo", misura = 12, latoSegno = 13;  // le ultime scelte valgono per le cose nuove, in punti
  const colori = { testo: "Nero", evidenzia: "Giallo" };
  const famiglia = (tipo) => (tipo === "evidenzia" ? "evidenzia" : "testo");
  let modi, pannello, casella, tinte = [];

  const vuoto = (q) => q.segno.tipo === "testo" && !q.segno.testo.trim();
  const o = oggetti(g, {
    crea(q) {
      q.disegno = q.segno.tipo === "evidenzia" ? el("div.evidenziato", {}) : el("img", { alt: q.segno.tipo === "testo" ? "" : t("Aggiunta", "Item"), draggable: false, hidden: true });
      q.e.append(q.disegno);
      rifai(q);
    },
    libero: (q) => q.segno.tipo === "evidenzia",
    traccia: () => modo === "evidenzia" && { segno: { tipo: modo, colore: colori.evidenzia } },
    toccato,
    parole: () => modo === "evidenzia",
    pieni: () => o.posti.filter((q) => !vuoto(q)),
    cresciuto(q, quanto) {
      if (q.segno.tipo === "testo") cambiaMisura(q, q.segno.misura * quanto);
      else if (q.segno.tipo === "spunta" || q.segno.tipo === "croce") latoSegno = (q.area[2] - q.area[0]) * q.p.misura[0];
    },
    scelta(q, prima) {
      if (prima && prima !== q && vuoto(prima)) o.posti = o.posti.filter((altro) => altro !== prima);  // lasciato vuoto
      mostraPannello();
    },
    fuoco() { casella?.focus({ preventScroll: true }); },
  });

  async function toccato(x, y, r) {
    const p = g.pagina(), [larga, alta] = p.misura;
    if (modo === "testo") {
      const w = misura * 0.6 / larga, h = misura * INTERLINEA / alta;
      y = stringi(y - h / 2, 0, 1 - h);
      x = Math.min(x, 1 - w);
      const q = o.metti([x, y, x + w, y + h], { segno: { tipo: "testo", testo: "", misura, colore: colori.testo } });
      casella.focus({ preventScroll: true });  // subito: più tardi il telefono non aprirebbe la tastiera
      portaInVista(q.e);
    } else if (modo === "evidenzia") {
      const area = await parolaIn(p, x, y, r, o.qui());
      if (g.chiuso() || g.occupato() || p !== g.pagina()) return;
      if (area) o.metti(area, { segno: { tipo: modo, colore: colori.evidenzia } });
      else {
        const lunga = [0.3, 14 / alta];  // una scansione: un tratto da spostare e allungare
        o.metti([stringi(x - 0.02, 0, 1 - lunga[0]), stringi(y - lunga[1] / 2, 0, 1 - lunga[1]), stringi(x - 0.02, 0, 1 - lunga[0]) + lunga[0], stringi(y - lunga[1] / 2, 0, 1 - lunga[1]) + lunga[1]],
          { segno: { tipo: modo, colore: colori.evidenzia } });
      }
    } else {
      const w = latoSegno / larga, h = latoSegno / alta;
      x = stringi(x - w / 2, 0, 1 - w);
      y = stringi(y - h / 2, 0, 1 - h);
      o.metti([x, y, x + w, y + h], { segno: { tipo: modo, colore: colori.testo } });
    }
  }

  /* Il segno è cambiato: lo ridisegna il motore, com'è nel PDF. Il testo prende lo spazio che gli serve. */
  async function rifai(q) {
    if (q.segno.tipo === "evidenzia") {
      q.disegno.style.background = EVIDENZIATORI.find(([nome]) => nome === q.segno.colore)[2];
      return;
    }
    q.vecchio = true;
    if (q.lavora) return;
    q.lavora = true;
    try {
      while (q.vecchio && !g.chiuso()) {
        q.vecchio = false;
        const testo = q.segno.tipo === "testo";
        let larga = q.segno.misura * 0.6, alta = q.segno.misura * INTERLINEA;
        q.e.classList.toggle("vuoto", vuoto(q));
        if (vuoto(q)) q.disegno.hidden = true;
        else {
          const nitido = Math.min(devicePixelRatio || 1, 3) * (q.e.parentElement?.clientWidth || 600) / q.p.misura[0];
          const esito = await motore.chiedi("segno", { segno: { ...q.segno }, scala: testo ? Math.max(nitido, 2) : q.segno.tipo === "immagine" ? 900 : 2 });
          if (g.chiuso()) return;
          if (esito.errore) {
            g.guida(`${maiuscola(esito.errore)}.`, true);
            continue;
          }
          if (q.disegno.src) URL.revokeObjectURL(q.disegno.src);
          q.disegno.src = URL.createObjectURL(esito.dati);
          q.disegno.hidden = false;
          ({ larga, alta } = esito);
        }
        if (testo) {
          q.area = [q.area[0], q.area[1], q.area[0] + larga / q.p.misura[0], q.area[1] + alta / q.p.misura[1]];
          sistemaArea(q.e, q.area);
        }
      }
    } catch (e) {
      if (!(e instanceof Fermato)) g.guida(spiega(e), true);
    } finally {
      q.lavora = false;
    }
  }

  /* ---- i comandi per la cosa scelta, o per la prossima da mettere */
  function mostraPannello() {
    const q = o.scelto, tipo = q?.segno.tipo || modo;
    casella = null;
    tinte = tipo === "immagine" ? [] : (tipo === "evidenzia" ? EVIDENZIATORI : COLORI_FIRMA).map(([nome, inglese, tinta]) => {
      const b = pulsante("", () => cambiaColore(nome), "tinta", { ariaLabel: t(nome, inglese), title: t(nome, inglese), ...senzaFuoco });
      b.style.setProperty("--tinta", tinta);
      b.nome = nome;
      return b;
    });
    segnaTinta();
    const comandi = el("div.fila.fianco", {});
    if (tipo === "testo") {
      comandi.append(pulsante("A−", () => piu(-1), "icona", { ariaLabel: t("Testo più piccolo", "Smaller text"), ...senzaFuoco }),
        pulsante("A+", () => piu(1), "icona", { ariaLabel: t("Testo più grande", "Larger text"), ...senzaFuoco }));
      if (q) {
        casella = el("textarea", {
          rows: 2, value: q.segno.testo, spellcheck: false, ariaLabel: t("Testo da scrivere", "Text to write"), placeholder: t("Scrivi qui", "Type here"),
          oninput() {
            q.segno.testo = this.value;
            rifai(q);
            g.daSalvare(o.pieni().length > 0);
            g.mostraSalva();
          },
          onkeydown(e) { if (e.key === "Escape") o.scegli(null); },
        });
      }
    }
    if (tinte.length) comandi.append(el("div.fila.tinte", { role: "group", ariaLabel: t("Colore", "Colour") }, ...tinte));
    if (casella) comandi.append(pulsante(t("Fatto", "Done"), () => o.scegli(null), "principale.stretto"));
    pannello.replaceChildren(...[casella, comandi.children.length && comandi].filter(Boolean));
  }

  function segnaTinta() {
    const ora = o.scelto?.segno.colore || colori[famiglia(o.scelto?.segno.tipo || modo)];
    for (const b of tinte) b.setAttribute("aria-pressed", b.nome === ora);
  }

  function cambiaColore(nome) {
    if (g.occupato()) return;
    colori[famiglia(o.scelto?.segno.tipo || modo)] = nome;
    if (o.scelto) {
      o.scelto.segno.colore = nome;
      rifai(o.scelto);
      o.cambiato();
    }
    segnaTinta();
  }

  function cambiaMisura(q, nuova) {
    misura = stringi(nuova, ...MISURE);
    if (!q) return;
    q.segno.misura = misura;
    rifai(q);
  }

  function piu(verso) {
    if (g.occupato()) return;
    const ora = o.scelto?.segno.misura || misura;
    cambiaMisura(o.scelto, Math.round(ora) + verso * (ora < 24 ? 1 : 4));
    if (o.scelto) o.cambiato();
    else g.guida(t(`Il prossimo testo sarà alto ${misura} punti.`, `The next text will be ${misura} points.`));
  }

  function cambiaModo(nuovo) {
    if (g.occupato()) return;
    modo = nuovo;
    o.scegli(null);
    for (const [chiave, b] of Object.entries(modi)) b.setAttribute("aria-pressed", chiave === modo);
    mostraPannello();
    if (g.documenti().length) g.mostraSalva();
  }

  async function mettiImmagine(file) {
    const avvisa = (testo) => {
      if (g.chiuso()) return;
      o.scegli(null);  // mentre si scrive, sul telefono la guida non si vede
      g.guida(testo, true);
    };
    g.guida(t("Preparo l'immagine...", "Preparing the image..."));
    try {
      const segno = { tipo: "immagine", file: await motore.chiedi("mettiImmagine", { file }) };
      const esito = await motore.chiedi("segno", { segno, scala: 20 });
      if (g.chiuso() || g.occupato() || !g.documenti().length) return;
      if (esito.errore) return avvisa(`${maiuscola(esito.errore)}.`);
      const [larga, alta] = g.pagina().misura, rapporto = larga * esito.alta / esito.larga / alta;
      const w = Math.min(0.35, 0.35 / rapporto);  // al massimo un terzo della pagina
      o.scegli(null);
      o.metti(o.centro(w, w * rapporto), { segno });
    } catch (e) {
      if (!(e instanceof Fermato)) avvisa(spiega(e));
    }
  }

  const GUIDE = {
    testo: tocca(t("Tocca il punto della pagina dove vuoi scrivere.", "Tap the spot on the page where you want to write."),
      t("Clicca il punto della pagina dove vuoi scrivere.", "Click the spot on the page where you want to write.")),
    evidenzia: tocca(t("Tocca una parola per evidenziarla.", "Tap a word to highlight it."),
      t("Clicca una parola per evidenziarla, o trascina il mouse sul testo.", "Click a word to highlight it, or drag the mouse over the text.")),
    spunta: tocca(t("Tocca dove vuoi mettere la spunta.", "Tap where you want the tick."), t("Clicca dove vuoi mettere la spunta.", "Click where you want the tick.")),
    croce: tocca(t("Tocca dove vuoi mettere la croce.", "Tap where you want the cross."), t("Clicca dove vuoi mettere la croce.", "Click where you want the cross.")),
  };

  return {
    foglio: true, larga: true, ridisegna: o.ridisegna, cambiataPagina: o.cambiataPagina,
    nota: t("Potrai scrivere sulla pagina, evidenziare, mettere spunte e immagini: va bene anche per i moduli senza campi. L'originale non viene mai modificato.",
      "You can write on the page, highlight, add ticks and images: it also works for forms without fields. The original is never changed."),
    abbandona: t("Le aggiunte non sono ancora salvate. Vuoi abbandonarle?", "The additions aren't saved yet. Discard them?"),
    continua: t("Puoi continuare: aggiungi altro o sposta quello che c'è.", "You can keep going: add something else or move what's there."),
    altri: t("Lavora su altri PDF", "Work on other PDFs"),
    comandi() {
      o.posti = [];
      o.scelto = null;
      const scegli = el("input", {
        type: "file", accept: "image/*,.heic,.heif", hidden: true,
        onchange() {
          const file = this.files[0];
          this.value = "";
          if (file && !g.occupato()) mettiImmagine(file);
        },
      });
      const scelta = (chiave, testo, nome) => pulsante(testo, () => cambiaModo(chiave), "modo", nome ? { ariaLabel: nome, title: nome } : {});
      modi = {
        testo: scelta("testo", t("Testo", "Text")), evidenzia: scelta("evidenzia", t("Evidenzia", "Highlight")),
        spunta: scelta("spunta", "✓", t("Spunta", "Tick")), croce: scelta("croce", "✕", t("Croce", "Cross")),
      };
      return [el("div.modi", { role: "group", ariaLabel: t("Che cosa aggiungere", "What to add") }, ...Object.values(modi)),
        el("div.fila.cose", {}, scegli, pulsante(t("Immagine", "Image"), () => { if (!g.occupato()) apriFoto(scegli); }), o.pulsanteTogli)];
    },
    strumenti() {
      pannello = el("div.scrivere", {});
      cambiaModo(modo);
      return pannello;
    },
    pronta: (zona) => o.pronta(zona, t("Aggiunte sulla pagina", "Items on the page")),
    aperti() {},
    primaDiSalvare: () => o.scegli(null),
    opzioni(d) {
      const suoi = o.pieni().filter((q) => q.p.documento === d);
      return suoi.length > 0 && { posti: suoi.map((q) => ({ segno: q.segno, pagina: q.p.n, area: q.area })) };
    },
    stato() {
      const pieni = o.pieni(), n = pieni.length, tipo = o.scelto?.segno.tipo;
      return {
        testo: tipo === "testo" ? t("Scrivi nella casella. Trascina il testo per spostarlo, tira l'angolo blu per ingrandirlo.", "Type in the box. Drag the text to move it, pull the blue corner to resize it.")
          : tipo ? t("Trascina per spostare, tira l'angolo blu per cambiare la misura.", "Drag to move, pull the blue corner to resize.")
            : (n ? t(`${quanti(n, "aggiunta", "aggiunte", "")} `, `${quanti(n, "", "", "item")} `) + `${suQuante(pieni)}. ` : "") + GUIDE[modo],
        scritta: t("Salva una copia", "Save a copy"), pronto: n > 0,
      };
    },
  };
}

/* ------------------------------------------------------------ "Compila moduli" */
function moduli(g) {
  let campo = null;     // quello che si sta riempiendo: {p, c, e}
  let segni, pannello, mostrata = null, attesa, daRiempire = new Map();

  const campiDi = (p) => p.documento.campi?.filter((c) => c.pagina === p.n) || [];
  const daScrivere = () => g.tutte().flatMap((p) => campiDi(p).filter((c) => c.tipo === "testo" || c.tipo === "scelta").map((c) => ({ p, c })));
  const cambiati = (d) => Object.fromEntries(Object.entries(d.valori || {}).filter(([nome, v]) => v !== d.prima[nome]));
  const letti = () => g.documenti().every((d) => d.campi);
  const casella = (c) => c.tipo === "spunta" || c.tipo === "radio";

  async function leggi(documenti) {
    try {
      for (const d of documenti) {
        const { campi, valori, ...altro } = await motore.chiedi("campi", { percorso: d.percorso });
        if (g.chiuso() || !g.documenti().includes(d)) return;
        Object.assign(d, altro, { campi, valori, prima: { ...valori } });
      }
    } catch (e) {
      if (!(e instanceof Fermato)) g.guida(spiega(e), true);
      return;
    }
    if (g.documenti().some((d) => d.campi?.length && d.calcola)) {
      g.avvisa(t("Questo modulo farebbe dei calcoli da solo, ma qui no: i totali vanno scritti a mano.", "This form would do some sums by itself, but not here: type in the totals yourself."));
    }
    mostrata = null;
    ridisegna();
    if (g.occupato()) return;
    g.mostraSalva();
    const primo = daScrivere()[0];
    if (primo && !campo && !TELEFONO) scegli(primo.p, primo.c);  // sul telefono si aprirebbe subito la tastiera
  }

  /* ---- sulla pagina */
  function ridisegna() {
    if (!segni) return;
    const p = g.pagina();
    if (mostrata !== p) {
      mostrata = p;
      segni.replaceChildren(...campiDi(p).map((c) => {
        const e = el(`button.campo-pdf${casella(c) ? ".casella" : ""}`, { type: "button", ariaLabel: c.etichetta || t("Campo", "Field"), onclick: () => tocco(p, c) });
        if (casella(c)) e.setAttribute("role", c.tipo === "radio" ? "radio" : "checkbox");
        e.campo = c;
        sistemaArea(e, c.area);
        return e;
      }));
    }
    for (const e of segni.children) {
      e.classList.toggle("scelta", campo?.c === e.campo);
      if (casella(e.campo)) e.setAttribute("aria-checked", p.documento.valori[e.campo.nome] === e.campo.stato);
    }
  }

  function tocco(p, c) {
    if (g.occupato()) return;
    if (!casella(c)) return scegli(p, c);
    scegli(p, null);
    const acceso = p.documento.valori[c.nome] === c.stato;
    if (acceso && c.tipo === "radio") return;
    scrivi(p.documento, c, acceso ? "" : c.stato, 0);
  }

  function scrivi(d, c, valore, fra) {
    if (d.valori[c.nome] === valore) return;
    d.valori[c.nome] = valore;
    if (!daRiempire.has(d)) daRiempire.set(d, {});
    daRiempire.get(d)[c.nome] = valore;
    g.daSalvare(g.documenti().some((altro) => Object.keys(cambiati(altro)).length));
    ridisegna();
    g.mostraSalva();
    clearTimeout(attesa);
    if (fra) attesa = setTimeout(riempi, fra);
    else riempi();
  }

  /* Il motore scrive nella copia che si vede: così il modulo appare come verrà. */
  async function riempi() {
    clearTimeout(attesa);
    const lavori = [...daRiempire];
    daRiempire = new Map();
    try {
      for (const [d, valori] of lavori) {
        if (!g.documenti().includes(d)) continue;
        const pagine = [...new Set(d.campi.filter((c) => c.nome in valori).map((c) => c.pagina))];
        const esito = await motore.chiedi("riempi", { percorso: d.percorso, valori, pagine });
        if (esito.errore && !g.chiuso()) g.guida(`${maiuscola(esito.errore)}.`, true);
      }
      if (lavori.length && !g.chiuso() && g.documenti().length) g.disegnaFoglio();
    } catch (e) {
      if (!(e instanceof Fermato) && !g.chiuso()) g.guida(spiega(e), true);
    }
  }

  /* ---- la casella in basso */
  function scegli(p, c) {
    if (daRiempire.size) riempi();
    campo = c && { p, c };
    if (p !== g.pagina()) g.vai(p);
    mostraCasella();
    ridisegna();
    g.mostraSalva();
    if (c) portaInVista([...segni.children].find((e) => e.campo === c));
  }

  function passa(verso) {
    const tutti = daScrivere(), ora = tutti.findIndex(({ p, c }) => p === campo.p && c === campo.c);
    const dopo = tutti[(ora + verso + tutti.length) % tutti.length];
    scegli(dopo.p, dopo.c);
  }

  function mostraCasella() {
    if (!campo) return pannello.replaceChildren();
    const { p, c } = campo, d = p.documento, valore = d.valori[c.nome];
    const scritto = function () { scrivi(d, c, this.value, tocca(400, 250)); };
    const altro = {
      id: "valore", autocomplete: "off",
      onkeydown(e) {
        const tutti = daScrivere(), ora = tutti.findIndex((x) => x.c === c);
        if (e.key === "Escape") scegli(p, null);
        else if (e.key === "Enter" && e.target.tagName !== "TEXTAREA") passa(1);
        // con Tab si passa al campo dopo; dall'ultimo si esce dal modulo
        else if (e.key === "Tab" && tutti[ora + (e.shiftKey ? -1 : 1)]) passa(e.shiftKey ? -1 : 1);
        else return;
        e.preventDefault();
      },
    };
    let ingresso, lista = null;
    if (c.tipo === "scelta" && !c.libera) {
      const scelte = c.scelte.some(([v]) => v === valore) ? c.scelte : [[valore, valore], ...c.scelte];
      ingresso = el("select", { ...altro, onchange: scritto }, ...scelte.map(([v, scritta]) => el("option", { value: v, selected: v === valore }, scritta)));
    } else if (c.tipo === "testo" && c.righe) {
      ingresso = el("textarea", { ...altro, rows: 2, value: valore, oninput: scritto });
    } else {
      const scritta = c.scelte?.find(([v]) => v === valore)?.[1] ?? valore;
      ingresso = el("input", {
        ...altro, type: c.segreto ? "password" : "text", value: scritta, enterKeyHint: "next",
        oninput() { scrivi(d, c, c.scelte?.find(([, nome]) => nome === this.value)?.[0] ?? this.value, tocca(400, 250)); },
      });
      if (c.segreto) ingresso.autocomplete = "new-password";
      if (c.scelte) {
        lista = el("datalist", { id: "valori" }, ...c.scelte.map(([, nome]) => el("option", { value: nome })));
        ingresso.setAttribute("list", "valori");
      }
    }
    if (c.massimo) ingresso.maxLength = c.massimo;
    pannello.replaceChildren(el("label", { htmlFor: "valore" }, c.etichetta || t("Scrivi qui", "Type here")), ingresso, lista || "",
      el("div.fila.fianco", {},
        pulsante(t("Indietro", "Back"), () => passa(-1), "secondario", senzaFuoco), pulsante(t("Avanti", "Next"), () => passa(1), "secondario", senzaFuoco),
        pulsante(t("Fatto", "Done"), () => scegli(p, null), "principale.stretto")));
    ingresso.focus({ preventScroll: true });
    if (ingresso.setSelectionRange) ingresso.setSelectionRange(ingresso.value.length, ingresso.value.length);
  }

  return {
    foglio: true, larga: true, ridisegna,
    nota: t("Riempirai i campi del modulo e segnerai le caselle. Il risultato si può riaprire e correggere. L'originale non viene mai modificato.",
      "You'll fill in the form's fields and tick the boxes. You can reopen the result and change it. The original is never changed."),
    abbandona: t("Quello che hai scritto non è ancora salvato. Vuoi abbandonarlo?", "What you wrote isn't saved yet. Discard it?"),
    continua: tocca(t("Puoi continuare: tocca un altro campo.", "You can keep going: tap another field."), t("Puoi continuare: clicca un altro campo.", "You can keep going: click another field.")),
    altri: t("Compila altri PDF", "Fill in other PDFs"),
    comandi() {
      campo = mostrata = null;
      clearTimeout(attesa);
      daRiempire = new Map();
      return [];
    },
    strumenti: () => (pannello = el("div.scrivere", {})),
    pronta(zona) {
      segni = zona;
      sopraTastiera(document.querySelector(".fondo.fisso"), () => portaInVista(segni.querySelector(".scelta")));
    },
    aperti: (documenti) => { leggi(documenti); },
    cambiataPagina() {
      if (campo && campo.p !== g.pagina()) {
        if (daRiempire.size) riempi();
        campo = null;
        mostraCasella();
      }
      g.mostraSalva();
    },
    primaDiSalvare: () => scegli(g.pagina(), null),
    opzioni(d) {
      const valori = cambiati(d);
      return Object.keys(valori).length > 0 && { valori };
    },
    stato() {
      const documenti = g.documenti(), scritta = t("Salva una copia", "Save a copy");
      if (!letti()) return { testo: t("Cerco i campi...", "Looking for the fields..."), scritta, pronto: false };
      if (!documenti.some((d) => d.campi.length)) {
        const chiuso = documenti.some((d) => d.speciale);
        return {
          testo: chiuso ? t("Questo modulo è di un tipo speciale che si compila solo con Adobe Reader.", "This is a special type of form that can only be filled in with Adobe Reader.")
            : t("Questo PDF non ha campi da riempire, ma puoi scriverci sopra.", "This PDF has no fields to fill in, but you can write on it."),
          attenzione: chiuso, scritta, pronto: false,
          azzera: !chiuso && pulsante(t("Scrivi sopra la pagina", "Write on the page"), () => {
            daAprire = documenti.map((d) => d.file);  // gli stessi PDF, in "Aggiungi testo e foto"
            location.hash = "#aggiungi";
          }, "principale"),
        };
      }
      const n = documenti.reduce((somma, d) => somma + Object.keys(cambiati(d)).length, 0);
      return {
        testo: (n ? t(`${n} ${n === 1 ? "campo cambiato" : "campi cambiati"}. `, `${quanti(n, "", "", "field")} changed. `) : "") +
          tocca(t("Tocca un campo azzurro e scrivi.", "Tap a blue field and type."), t("Clicca un campo azzurro e scrivi. Con il tasto Tab passi al campo dopo.", "Click a blue field and type. Press Tab to go to the next one.")),
        scritta, pronto: n > 0,
      };
    },
  };
}
