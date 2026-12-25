/* Organizza pagine, Firma PDF, Filigrana e Ritaglia PDF: le stesse schermate di app/schermata_*.py.
   Le usa mostraPagine in app.js, che dà a ognuna l'oggetto g. */
"use strict";
const tocca = (telefono, computer) => (TELEFONO ? telefono : computer);
const stringi = (v, a, b) => Math.min(Math.max(v, a), b);
const percento = (v) => `${v * 100}%`;

/* ------------------------------------------------------------ "Organizza pagine" */
function organizza(g) {
  let scelte = [], ultima = null, passi = [];
  let sposta = false;       // premuto Sposta: il prossimo tocco dice dove
  let trascina = null;      // {p, x, y, via, posto} mentre si trascina con il mouse
  let ignoraClic = false;
  let cerca = false;        // sta cercando le pagine bianche
  let comandiPagine = [], inFondo, bianche;

  function comandi() {
    scelte = [];
    passi = [];
    sposta = false;
    comandiPagine = [
      pulsante("◀", () => passo(-1), "icona", { ariaLabel: t("Sposta indietro di un posto", "Move back one place") }),
      pulsante("▶", () => passo(1), "icona", { ariaLabel: t("Sposta avanti di un posto", "Move forward one place") }),
      pulsante(t("Sposta...", "Move..."), () => { sposta = !sposta; cambiato(); }),
      pulsante(t("Elimina", "Delete"), elimina)];
    inFondo = pulsante(t("Metti in fondo", "Put at the end"), () => {
      const d = scelte.at(-1).documento;
      posa(d, d.ordine.length);
    });
    bianche = pulsante(t("Togli le bianche", "Remove blank pages"), togliBianche);
    return [el("div.fila.scelte.sposta", {}, ...comandiPagine, inFondo, bianche)];
  }

  /* ---- spostare ed eliminare */
  function fatto(d, ordine) {
    if (ordine.length === d.ordine.length && ordine.every((p, i) => p === d.ordine[i])) return;
    passi.push([d, d.ordine]);
    d.ordine = ordine;
  }

  function passo(verso) {
    if (g.occupato()) return;
    for (const d of new Set(scelte.map((p) => p.documento))) {
      const o = [...d.ordine];
      const posti = verso < 0 ? o.keys() : [...o.keys()].reverse();
      for (const i of posti) {
        const j = i + verso;
        if (scelte.includes(o[i]) && j >= 0 && j < o.length && !scelte.includes(o[j])) [o[i], o[j]] = [o[j], o[i]];
      }
      fatto(d, o);
    }
    cambiato(true);
  }

  function elimina() {
    if (g.occupato()) return;
    const documenti = [...new Set(scelte.map((p) => p.documento))];
    if (documenti.some((d) => d.ordine.every((p) => scelte.includes(p)))) {
      return g.guida(t("In ogni PDF deve restare almeno una pagina.", "At least one page must stay in each PDF."), true);
    }
    for (const d of documenti) fatto(d, d.ordine.filter((p) => !scelte.includes(p)));
    scelte = [];
    sposta = false;
    cambiato(true);
  }

  /* Cerca le pagine bianche e le toglie. Con Annulla tornano. */
  async function togliBianche() {
    if (g.occupato() || cerca) return;
    cerca = true;
    bianche.disabled = true;
    const pagine = g.documenti().flatMap((d) => d.ordine), trovate = new Set();
    try {
      for (const [i, p] of pagine.entries()) {
        if (g.chiuso() || g.occupato() || !g.tutte().includes(p)) return;
        if (i % 5 === 0) g.guida(t(`Cerco le pagine bianche: ${i + 1} di ${pagine.length}...`, `Looking for blank pages: ${i + 1} of ${pagine.length}...`));
        if (await motore.chiedi("bianca", { percorso: p.documento.percorso, n: p.n })) trovate.add(p);
      }
    } catch (e) {
      if (!(e instanceof Fermato)) g.guida(spiega(e), true);
      return;
    } finally {
      cerca = false;
      bianche.disabled = false;
    }
    if (g.chiuso() || g.occupato() || !g.tutte().includes(pagine[0])) return;
    const dette = [], documenti = g.documenti();
    let tolte = 0;
    for (const d of documenti) {
      const sue = d.ordine.filter((p) => trovate.has(p));
      if (!sue.length || sue.length === d.ordine.length) continue;
      const quali = sue.map((p) => d.ordine.indexOf(p) + 1).join(", ");
      dette.push(documenti.length === 1 ? quali : `${d.nome}: ${quali}`);
      tolte += sue.length;
      fatto(d, d.ordine.filter((p) => !trovate.has(p)));
    }
    scelte = scelte.filter((p) => p.documento.ordine.includes(p));
    sposta = false;
    cambiato(true);
    g.guida(tolte ? t(`${tolte === 1 ? "Tolta 1 pagina bianca" : `Tolte ${tolte} pagine bianche`} (${dette.join("; ")}). Se ne serve qualcuna, premi Annulla.`,
      `Removed ${quanti(tolte, "", "", "blank page")} (${dette.join("; ")}). If you need any of them, press Undo.`)
      : trovate.size ? t("Le pagine sono tutte bianche: non ne ho tolta nessuna.", "Every page is blank: I didn't remove any.")
        : t("Non ho trovato pagine bianche.", "I found no blank pages."));
  }

  function posa(d, posto, pagine = scelte) {
    const vanno = d.ordine.filter((p) => pagine.includes(p));
    if (vanno.length) {
      const resta = (tratto) => tratto.filter((p) => !vanno.includes(p));
      fatto(d, [...resta(d.ordine.slice(0, posto)), ...vanno, ...resta(d.ordine.slice(posto))]);
    }
    sposta = false;
    cambiato(true);
  }

  function annulla() {
    if (g.occupato() || !passi.length) return;
    const [d, prima] = passi.pop();
    d.ordine = prima;
    scelte = scelte.filter((p) => p.documento.ordine.includes(p));
    cambiato(true);
  }

  /* ---- scegliere */
  function premi(p, evento) {
    if (ignoraClic) return;
    if (sposta) {
      const dopo = !TELEFONO && meta(p, evento);
      return posa(p.documento, p.documento.ordine.indexOf(p) + dopo);
    }
    const o = p.documento.ordine;
    if (evento.shiftKey && ultima && o.includes(ultima)) {
      const [a, b] = [o.indexOf(ultima), o.indexOf(p)].sort((x, y) => x - y);
      scelte.push(...o.slice(a, b + 1).filter((q) => !scelte.includes(q)));
    } else if (scelte.includes(p)) scelte = scelte.filter((q) => q !== p);
    else scelte.push(p);
    ultima = p;
    cambiato();
  }

  /* ---- trascinare, solo con il mouse: col dito si scorre la pagina */
  const meta = (p, e) => {
    const r = p.bottone.getBoundingClientRect();
    return e.clientX > r.left + r.width / 2;
  };

  function segnaPosto(p, dopo) {
    for (const b of g.griglie()?.querySelectorAll(".prima,.dopo") || []) b.classList.remove("prima", "dopo");
    p?.bottone.classList.add(dopo ? "dopo" : "prima");
  }

  function sotto(e, solo) {
    const b = document.elementFromPoint(e.clientX, e.clientY)?.closest?.(".miniatura");
    return b?.pagina && (!solo || b.pagina.documento === solo) ? b.pagina : null;
  }

  function giu(e) {
    if (e.pointerType !== "mouse" || e.button || g.occupato() || sposta) return;
    const p = sotto(e);
    if (p) trascina = { p, x: e.clientX, y: e.clientY, via: false, posto: null };
  }

  function mosso(e) {
    if (sposta && e.pointerType === "mouse") {
      const p = sotto(e);
      return segnaPosto(p, p && meta(p, e));
    }
    if (!trascina) return;
    if (!trascina.via) {
      if (Math.abs(e.clientX - trascina.x) + Math.abs(e.clientY - trascina.y) < 8) return;
      trascina.via = true;
      document.body.classList.add("trascinando");
      scorri();
    }
    trascina.evento = e;
    const p = sotto(e, trascina.p.documento);
    if (p) {
      const dopo = meta(p, e);
      trascina.posto = p.documento.ordine.indexOf(p) + dopo;
      segnaPosto(p, dopo);
    }
  }

  function scorri() {
    if (!trascina?.via) return;
    const y = trascina.evento?.clientY ?? innerHeight / 2;
    if (y < 60) scrollBy(0, -14);
    else if (y > innerHeight - 150) scrollBy(0, 14);
    requestAnimationFrame(scorri);
  }

  function su() {
    const fine = trascina;
    trascina = null;
    document.body.classList.remove("trascinando");
    if (!fine?.via) return;
    ignoraClic = true;  // il clic che arriva subito dopo non deve scegliere la pagina
    setTimeout(() => { ignoraClic = false; });
    segnaPosto(null);
    if (fine.posto != null) posa(fine.p.documento, fine.posto, scelte.includes(fine.p) ? scelte : [fine.p]);
  }

  /* ---- quello che si vede */
  function cambiato(ordine = false) {
    for (const d of g.documenti()) {
      if (ordine) d.griglia.replaceChildren(...d.ordine.map((p) => p.bottone));
      d.ordine.forEach((p, i) => {
        const scelta = scelte.includes(p);
        const era = p.n === i ? "" : t(` (era ${p.n + 1})`, ` (was ${p.n + 1})`);
        p.numero.textContent = `${i + 1}${era}`;
        p.bottone.classList.toggle("segnata", scelta);
        p.bottone.classList.toggle("scelta", scelta);
        p.bottone.setAttribute("aria-pressed", scelta);
        p.bottone.ariaLabel = `${t("Pagina", "Page")} ${i + 1}${era}`;
      });
    }
    segnaPosto(null);
    for (const b of comandiPagine) b.disabled = !scelte.length;
    comandiPagine[2].setAttribute("aria-pressed", sposta);
    inFondo.hidden = !sposta;
    g.daSalvare(g.documenti().some(cambiata));
    if (!g.occupato()) g.mostraSalva();
  }

  const cambiata = (d) => d.ordine.length !== d.pagine.length || d.ordine.some((p, i) => p.n !== i);

  return {
    comandi, tocca: premi,
    nota: t("Vedrai tutte le pagine: potrai metterle in un altro ordine ed eliminare quelle che non servono. L'originale non viene mai modificato.",
      "You'll see every page: you can put them in another order and delete the ones you don't need. The original is never changed."),
    abbandona: t("Le modifiche alle pagine non sono ancora salvate. Vuoi abbandonarle?", "The changes to the pages aren't saved yet. Discard them?"),
    continua: t("Puoi continuare a spostare ed eliminare pagine.", "You can keep moving and deleting pages."),
    altri: t("Organizza altri PDF", "Organize other PDFs"),
    aperti(documenti) {
      for (const d of documenti) d.ordine = [...d.pagine];
      const griglie = g.griglie();
      griglie.onpointerdown = giu;
      griglie.onpointermove = mosso;
      onpointerup = onpointercancel = () => su();
      cambiato();
    },
    opzioni: (d) => cambiata(d) && { pagine: d.ordine.map((p) => p.n) },
    stato() {
      const restano = g.documenti().reduce((n, d) => n + d.ordine.length, 0), tolte = g.tutte().length - restano;
      const quante = `${quanti(restano, "pagina", "pagine", "page")}${tolte ? t(`, ${tolte} ${tolte === 1 ? "eliminata" : "eliminate"}`, `, ${tolte} deleted`) : ""}. `;
      let testo;
      if (sposta) {
        testo = tocca(t("Tocca la pagina che deve venire subito dopo quelle scelte.", "Tap the page that should come right after the chosen ones."),
          t("Clicca il punto dove mettere le pagine scelte: la riga arancione mostra dove andranno.", "Click where the chosen pages should go: the orange line shows the spot."));
      } else if (scelte.length) {
        testo = t(`${scelte.length} ${scelte.length === 1 ? "pagina scelta" : "pagine scelte"}: usa i pulsanti in alto`, `${quanti(scelte.length, "", "", "page")} chosen: use the buttons at the top`) +
          tocca(".", t(", oppure trascina.", ", or drag."));
      } else {
        testo = (tolte ? quante : "") + tocca(t("Tocca le pagine da spostare o da eliminare.", "Tap the pages to move or delete."),
          t("Trascina una pagina dove vuoi metterla. Per eliminarne qualcuna, cliccale e premi Elimina.", "Drag a page to where you want it. To delete some, click them and press Delete."));
      }
      return { testo, scritta: t("Salva una copia", "Save a copy"), pronto: g.documenti().some(cambiata), azzera: passi.length > 0 && pulsante(t("Annulla", "Undo"), annulla) };
    },
  };
}

/* ------------------------------------------------------------ trascinare i segni su una pagina */
/* premuto(x, y, evento) restituisce {mosso(x, y), lasciato()} se c'è qualcosa da trascinare. Misure in parti della pagina. */
function trascinabile(segni, premuto) {
  let presa = null;
  const punto = (e) => {
    const r = segni.getBoundingClientRect();
    return [(e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height];
  };
  segni.onpointerdown = (e) => {
    if (e.button) return;
    presa = premuto(...punto(e), e);
    if (!presa) return;
    e.preventDefault();
    segni.setPointerCapture(e.pointerId);
  };
  segni.onpointermove = (e) => presa?.mosso(...punto(e));
  // annullato: il dito stava scorrendo la pagina
  segni.onpointerup = segni.onpointercancel = (e) => {
    const prima = presa;
    presa = null;
    prima?.lasciato?.(e.type === "pointercancel");
  };
}

/* ------------------------------------------------------------ "Ritaglia PDF" */
function ritaglia(g) {
  const INTERA = [0, 0, 1, 1], MINIMO = 0.05;
  const intera = (a) => a.every((v, i) => v === INTERA[i]);
  let vale, riquadro, segni, cerca = false;

  const scelte = () => (vale.value === "tutte" ? g.tutte() : [g.pagina()]);
  const tieni = (p) => p.tieni || INTERA;

  function imposta(area, pagine = scelte()) {
    for (const p of pagine) p.tieni = [...area];
    g.daSalvare(g.tutte().some((p) => !intera(tieni(p))));
    ridisegna();
  }

  function ridisegna() {
    if (!riquadro) return;
    const [x0, y0, x1, y1] = tieni(g.pagina());
    Object.assign(riquadro.style, { left: percento(x0), top: percento(y0), width: percento(x1 - x0), height: percento(y1 - y0) });
  }

  function premuto(x, y, e) {
    if (g.occupato()) return null;
    const maniglia = e.target.dataset?.lati;
    if (!maniglia && e.pointerType === "touch") return null;  // col dito si scorre la pagina
    const a = [...tieni(g.pagina())];
    const dentro = e.target.closest(".riquadro-taglio");
    let muovi;
    if (maniglia) {
      const lati = maniglia.split(",").map(Number);  // -1, 0, 1 in orizzontale e in verticale
      muovi = (dx, dy) => {
        const n = [...a];
        [dx, dy].forEach((d, i) => {
          if (lati[i] < 0) n[i] = Math.min(stringi(a[i] + d, 0, 1), a[i + 2] - MINIMO);
          if (lati[i] > 0) n[i + 2] = Math.max(stringi(a[i + 2] + d, 0, 1), a[i] + MINIMO);
        });
        return n;
      };
    } else if (dentro && !intera(a)) {
      muovi = (dx, dy) => {
        dx = stringi(dx, -a[0], 1 - a[2]);
        dy = stringi(dy, -a[1], 1 - a[3]);
        return [a[0] + dx, a[1] + dy, a[2] + dx, a[3] + dy];
      };
    } else if (e.pointerType === "mouse") {  // un riquadro nuovo; col dito qui si scorre la pagina
      muovi = (dx, dy) => {
        const v = [x, x + dx].map((k) => stringi(k, 0, 1)).sort((p, q) => p - q), w = [y, y + dy].map((k) => stringi(k, 0, 1)).sort((p, q) => p - q);
        return v[1] - v[0] < MINIMO || w[1] - w[0] < MINIMO ? null : [v[0], w[0], v[1], w[1]];
      };
    } else return null;
    return {
      mosso(x1, y1) {
        const n = muovi(x1 - x, y1 - y);
        if (n) imposta(n);
      },
      lasciato: () => g.mostraSalva(),
    };
  }

  async function daSoli() {
    if (g.occupato() || cerca) return;
    cerca = true;
    const pagine = scelte();
    g.guida(t("Cerco i margini...", "Looking for the margins..."));
    let area = null;
    try {
      for (const p of pagine) {
        const c = await motore.chiedi("cornicePagina", { percorso: p.documento.percorso, n: p.n });
        if (g.chiuso() || !g.tutte().includes(p)) return;
        if (c.length) area = area ? [Math.min(area[0], c[0]), Math.min(area[1], c[1]), Math.max(area[2], c[2]), Math.max(area[3], c[3])] : c;
      }
    } catch (e) {
      if (!(e instanceof Fermato)) g.guida(spiega(e), true);
      return;
    } finally {
      cerca = false;
    }
    if (area) imposta(area, pagine);
    if (g.occupato()) return;
    g.mostraSalva();
    if (!area || intera(area)) g.guida(t("Non ho trovato margini bianchi da togliere: trascina tu il riquadro.", "I found no white margins to remove: drag the box yourself."), true);
  }

  return {
    foglio: true, ridisegna,
    nota: t("Trascinerai un riquadro attorno a quello che vuoi tenere. L'originale non viene mai modificato.", "You'll drag a box around what you want to keep. The original is never changed."),
    abbandona: t("Il ritaglio non è ancora salvato. Vuoi abbandonarlo?", "The crop isn't saved yet. Discard it?"),
    continua: t("La parte tolta non si vede più, ma resta dentro il file: per nascondere dati riservati non basta.", "The part you removed is no longer visible, but it stays inside the file: it's not enough to hide private data."),
    altri: t("Ritaglia altri PDF", "Crop other PDFs"),
    comandi() {
      vale = el("select", { ariaLabel: t("Vale per", "Applies to"), onchange: () => g.mostraSalva() },
        el("option", { value: "tutte" }, t("Tutte le pagine", "All pages")), el("option", { value: "questa" }, t("Solo questa pagina", "Only this page")));
      return [pulsante(t("Togli i margini bianchi", "Remove white margins"), daSoli), vale];
    },
    pronta(zona) {
      segni = zona;
      const maniglie = [[-1, -1], [0, -1], [1, -1], [-1, 0], [1, 0], [-1, 1], [0, 1], [1, 1]].map(([x, y]) => {
        const m = el("span.maniglia", {});
        m.dataset.lati = `${x},${y}`;
        Object.assign(m.style, { left: percento((x + 1) / 2), top: percento((y + 1) / 2), cursor: x && y ? (x === y ? "nwse-resize" : "nesw-resize") : x ? "ew-resize" : "ns-resize" });
        return m;
      });
      riquadro = el("div.riquadro-taglio", {}, ...maniglie);
      segni.classList.add("taglia");
      segni.replaceChildren(riquadro);
      trascinabile(segni, premuto);
    },
    cambiataPagina: () => g.mostraSalva(),
    aperti() { ridisegna(); },
    opzioni(d) {
      const riquadri = d.pagine.map(tieni);
      return riquadri.some((a) => !intera(a)) && { riquadri };
    },
    stato() {
      const fatte = g.tutte().filter((p) => !intera(tieni(p))).length;
      return {
        testo: (fatte ? t(`${fatte} ${fatte === 1 ? "pagina ritagliata" : "pagine ritagliate"} su ${g.tutte().length}. `, `${fatte} of ${quanti(g.tutte().length, "", "", "page")} cropped. `) : "") +
          t("Trascina i bordi del riquadro: quello che resta fuori non si vedrà più.", "Drag the edges of the box: what's outside won't show."),
        scritta: t("Salva una copia", "Save a copy"), pronto: fatte > 0,
        azzera: scelte().some((p) => !intera(tieni(p))) && pulsante(t("Rimetti com'era", "Put it back"), () => { imposta(INTERA); g.mostraSalva(); }),
      };
    },
  };
}

/* La tastiera del telefono: Chrome rimpicciolisce la pagina (interactive-widget in index.html), e quello che sta
   in basso finisce da solo sopra la tastiera. Non si usa visualViewport.height: con le barre di Chrome in alto e in
   basso sbaglia di una barra. Safari invece copre la pagina, e la parte che si vede la dice solo visualViewport. */
const tastieraCopre = () => !("virtualKeyboard" in navigator) && visualViewport.scale < 1.05 && visualViewport.height < innerHeight - 100;
const tastieraAperta = () => tastieraCopre() || TELEFONO && visualViewport.scale < 1.05
  && document.activeElement.matches("input,select,textarea") && innerHeight < altezzaPiena() - 160;  // più delle barre del browser

/* L'altezza della finestra senza tastiera. app.js la chiama all'inizio e a ogni resize. */
let piena = 0, pienaLarga = 0;
function altezzaPiena() {
  if (!TELEFONO) return innerHeight;
  piena = pienaLarga === innerWidth ? Math.max(piena, innerHeight) : innerHeight;
  pienaLarga = innerWidth;
  return piena;
}

/* Chiusa la tastiera col tasto Indietro il campo resterebbe attivo, e la parte in basso, che mentre ci si scrive
   sta in fondo alla pagina (app.css), tornerebbe al suo posto solo al tocco dopo, spostandosi sotto il dito. */
let scriveva = 0;  // la larghezza della finestra con la tastiera aperta: girando il telefono cambia
function lasciaCampo() {
  const aperta = tastieraAperta(), attivo = document.activeElement;
  if (!aperta && scriveva === innerWidth && attivo.matches(".quali, .mb, .cerca input, .accanto input")) attivo.blur();
  scriveva = aperta ? innerWidth : 0;
}

/* ------------------------------------------------------------ "Filigrana" */
function filigrana(g, s) {
  const valori = Object.fromEntries(s.opzioni.map((o) => [o.chiave, predefinito(o)]));
  let errore = "", attesa, vicino, campi, nomeLogo = "";

  function cambiato() {
    g.daSalvare(true);
    clearTimeout(attesa);
    attesa = setTimeout(g.disegnaFoglio, 250);
  }

  /* Con la tastiera aperta l'anteprima resta in cima alla parte visibile, e il campo in cui si scrive subito sotto */
  function seguiTastiera(evento) {
    if (!campi.isConnected) {
      for (const e of ["resize", "scroll"]) visualViewport.removeEventListener(e, seguiTastiera);
      return;
    }
    campi.previousElementSibling.style.top = tastieraCopre() ? `${visualViewport.offsetTop}px` : "";
    if (evento.type === "resize") avvicina();
  }

  function avvicina() {
    clearTimeout(vicino);
    vicino = setTimeout(() => {  // dopo che il browser ha spostato la pagina per conto suo
      const attivo = document.activeElement, foglio = campi.previousElementSibling;
      if (!campi.isConnected || !tastieraAperta() || attivo.type !== "text" || !campi.contains(attivo)) return;
      if (getComputedStyle(foglio).position !== "sticky") return;
      scrollBy(0, attivo.closest(".campo").getBoundingClientRect().top - visualViewport.offsetTop - foglio.offsetHeight - 8);
    }, 150);
  }

  function campo(o) {
    const id = `o-${o.chiave}`;
    const cambia = function () { valori[o.chiave] = this.value; cambiato(); };
    let c;
    if (o.immagine) {
      const nome = el("span", {});
      const via = pulsante("✕", () => { valori[o.chiave] = nomeLogo = ""; mostraNome(); cambiato(); }, "icona", { ariaLabel: t("Togli l'immagine", "Remove the image") });
      const scegli = el("input", {
        type: "file", accept: "image/*,.heic,.heif", hidden: true,
        async onchange() {
          const file = this.files[0];
          this.value = "";
          if (!file) return;
          try {
            valori[o.chiave] = await motore.chiedi("mettiImmagine", { file });
          } catch (e) {
            if (!(e instanceof Fermato)) g.guida(spiega(e), true);
            return;
          }
          nomeLogo = file.name;
          mostraNome();
          cambiato();
        },
      });
      const apri = pulsante("", () => apriFoto(scegli), "secondario", { id });
      const mostraNome = () => {
        nome.textContent = nomeLogo || t("Scegli l'immagine", "Choose the image");
        via.hidden = !nomeLogo;
      };
      apri.append(nome);
      mostraNome();
      c = el("div.fila.logo", {}, scegli, apri, via);
    } else if (o.scelte) {
      c = el("select", { id, onchange: cambia }, ...o.scelte.map((v) => el("option", { value: v[0], selected: v[0] === valori[o.chiave] }, mostra(v))));
    } else c = el("input", { id, type: "text", value: valori[o.chiave], autocomplete: "off", oninput: cambia });
    return el("div.campo", {}, el("label", { htmlFor: id }, mostra(o.etichetta)), c);
  }

  return {
    foglio: true,
    nota: t("Vedrai subito come viene. Si possono aprire più PDF insieme. L'originale non viene mai modificato.", "You'll see the result right away. You can open several PDFs together. The original is never changed."),
    abbandona: t("La filigrana non è ancora salvata. Vuoi abbandonarla?", "The watermark isn't saved yet. Discard it?"),
    continua: t("Puoi cambiare le scelte e salvare un'altra copia.", "You can change the choices and save another copy."),
    altri: t("Metti la filigrana ad altri PDF", "Watermark other PDFs"),
    comandi: () => [],
    fianco() {
      campi = el("fieldset.opzioni.filigrana", {}, ...s.opzioni.map(campo));
      if (window.visualViewport) {
        for (const e of ["resize", "scroll"]) visualViewport.addEventListener(e, seguiTastiera);
        campi.addEventListener("focusin", avvicina);
      }
      return campi;
    },
    aperti() {},
    async disegno(p, lato) {
      const esito = await motore.chiedi("anteprima", { percorso: p.documento.percorso, n: p.n, lato, opzioni: { ...valori } });
      if (g.chiuso() || !g.tutte().includes(p)) return null;
      const prima = errore;
      errore = esito.errore ? `${esito.errore[0].toUpperCase()}${esito.errore.slice(1)}.` : "";
      if (!g.occupato() && (prima !== errore || g.sporco())) g.mostraSalva();
      return esito.errore ? motore.chiedi("miniatura", { percorso: p.documento.percorso, n: p.n, lato }) : esito;
    },
    opzioni: () => ({ ...valori }),
    stato() {
      const n = g.documenti().length;
      return {
        testo: errore || t("Scegli come deve essere: la pagina mostra il risultato.", "Choose how it should look: the page shows the result."), attenzione: Boolean(errore),
        scritta: n > 1 ? t(`Salva ${n} copie`, `Save ${n} copies`) : t("Salva una copia", "Save a copy"), pronto: !errore,
      };
    },
  };
}

/* ------------------------------------------------------------ "Firma PDF" */
const COLORI_FIRMA = [["Nero", "Black", "#12121a"], ["Blu", "Blue", "#143399"], ["Rosso", "Red", "#bf1a1a"], ["Verde", "Green", "#146b33"]];
const STILI_FIRMA = [["Corsivo", "Script"], ["Elegante", "Elegant"], ["Fine", "Fine"], ["A mano", "Handwritten"], ["Stampatello", "Plain"]];

function firma(g) {
  let firme = [];     // {dati per lo strumento, rapporto altezza / larghezza, url dell'immagine}
  let posti = [];     // {p, firma, area: [x0, y0, x1, y1] in parti della pagina}
  let scelto = null, segni, suiScelti = [], worker = null;

  /* ---- sulla pagina */
  function areaNuova(quale, p) {
    const { dati, rapporto } = firme[quale];
    const [larga, alta] = p.misura;
    let w = dati.stile === "Stampatello" ? 0.2 : 0.3, h = w * larga * rapporto / alta;
    if (h > 0.16) [w, h] = [w * 0.16 / h, 0.16];
    const x = Math.min(0.62, 0.95 - w);
    let y = 0.78;
    while (y > 0.1 && posti.some((q) => q.p === p && Math.abs(q.area[0] - x) + Math.abs(q.area[1] - y) < 0.03)) y -= 0.07;
    y = Math.min(y, 1 - h);
    return [x, y, x + w, y + h];
  }

  function metti(quale, area) {
    scelto = { p: g.pagina(), firma: quale, area: area || areaNuova(quale, g.pagina()) };
    posti.push(scelto);
    cambiato();
    segni.querySelector(".firma.scelta").scrollIntoView({ block: "center" });  // sul telefono la pagina non ci sta tutta
  }

  function cambiato() {
    g.daSalvare(posti.length > 0);
    ridisegna();
    g.mostraSalva();
  }

  function ripeti() {
    const [x0, y0, x1, y1] = scelto.area, su = y0 > 0.1 ? -0.08 : 0.08;
    metti(scelto.firma, scelto.p === g.pagina() ? [x0, y0 + su, x1, y1 + su] : [x0, y0, x1, y1]);
  }

  function ovunque() {
    const { p, firma: quale, area: [x0, y0, x1, y1] } = scelto;
    for (const q of g.tutte()) {
      if (posti.some((o) => o.p === q && o.firma === quale)) continue;
      const h = (y1 - y0) * (p.misura[1] / p.misura[0]) * (q.misura[0] / q.misura[1]), y = Math.min(y0, 1 - h);
      posti.push({ p: q, firma: quale, area: [x0, y, x1, y + h] });
    }
    cambiato();
  }

  function togli() {
    posti = posti.filter((q) => q !== scelto);
    scelto = null;
    cambiato();
  }

  function ridisegna() {
    if (!segni) return;
    segni.replaceChildren(...posti.filter((q) => q.p === g.pagina()).map((q) => {
      const e = el(`div.firma${q === scelto ? ".scelta" : ""}`, {}, el("img", { src: firme[q.firma].url, alt: t("Firma", "Signature"), draggable: false }), q === scelto && el("span.angolo", {}));
      e.posto = q;
      sistema(e);
      return e;
    }));
    for (const b of suiScelti) b.disabled = !scelto;
  }

  function sistema(e) {
    const [x0, y0, x1, y1] = e.posto.area;
    Object.assign(e.style, { left: percento(x0), top: percento(y0), width: percento(x1 - x0), height: percento(y1 - y0) });
  }

  function premuto(x, y, evento) {
    if (g.occupato()) return null;
    const angolo = evento.target.classList.contains("angolo");
    const q = evento.target.closest(".firma")?.posto || null;
    const scegli = () => {
      if (q === scelto) return;
      scelto = q;
      ridisegna();
      g.mostraSalva();
    };
    // si lascia la firma con un tocco fermo: chi scorre la pagina col dito la tiene scelta
    if (!q) return { mosso() {}, lasciato(annullato) { if (!annullato) scegli(); } };
    scegli();
    const a = [...q.area];
    let mossa = false;
    return {
      mosso(x1, y1) {
        mossa = true;
        if (angolo) {
          const w = a[2] - a[0], h = a[3] - a[1];
          const cresce = Math.min(Math.max((x1 - a[0]) / w, (y1 - a[1]) / h, 0.03 / w), (1 - a[0]) / w, (1 - a[1]) / h);
          q.area = [a[0], a[1], a[0] + w * cresce, a[1] + h * cresce];
        } else {
          const dx = stringi(x1 - x, -a[0], 1 - a[2]), dy = stringi(y1 - y, -a[1], 1 - a[3]);
          q.area = [a[0] + dx, a[1] + dy, a[2] + dx, a[3] + dy];
        }
        sistema([...segni.children].find((e) => e.posto === q));
      },
      lasciato() { if (mossa) cambiato(); },
    };
  }

  async function prepara() {
    if (g.occupato()) return;
    const nuova = await finestraFirma();
    if (!nuova || g.chiuso() || !g.documenti().length) return;
    firme.push(nuova);
    metti(firme.length - 1);
  }

  return {
    foglio: true, ridisegna,
    nota: t("Disegni la firma, la scrivi o usi un'immagine, poi la trascini al suo posto. È come firmare un foglio e scansionarlo: non è una firma digitale certificata.",
      "Draw your signature, type it or use an image, then drag it into place. It's like signing a sheet and scanning it: it's not a certified digital signature."),
    abbandona: t("Le firme non sono ancora salvate. Vuoi abbandonarle?", "The signatures aren't saved yet. Discard them?"),
    continua: t("Puoi continuare: aggiungi un'altra firma o spostane una.", "You can keep going: add another signature or move one."),
    altri: t("Firma altri PDF", "Sign other PDFs"),
    comandi() {
      posti = [];
      scelto = null;
      if (worker !== motore.worker) firme = [];  // il motore è ripartito: le immagini caricate non ci sono più
      worker = motore.worker;
      suiScelti = [pulsante(t("Un'altra uguale", "Another copy"), ripeti), pulsante(t("Su tutte le pagine", "On every page"), ovunque), pulsante(t("Togli", "Remove"), togli)];
      return [el("div.fila.firme", {}, pulsante(t("Nuova firma", "New signature"), prepara), ...suiScelti)];
    },
    pronta(zona) {
      segni = zona;
      trascinabile(segni, premuto);
    },
    cambiataPagina() {
      if (scelto && scelto.p !== g.pagina()) scelto = posti.findLast((q) => q.p === g.pagina()) || null;
      g.mostraSalva();
    },
    aperti() {
      if (posti.length) return;
      if (firme.length) metti(firme.length - 1);
      else {
        ridisegna();
        prepara();
      }
    },
    opzioni(d) {
      const suoi = posti.filter((q) => q.p.documento === d);
      return suoi.length > 0 && { firme: firme.map((f) => f.dati), posti: suoi.map((q) => ({ firma: q.firma, pagina: q.p.n, area: q.area })) };
    },
    stato() {
      const n = posti.length, pagine = new Set(posti.map((q) => q.p)).size;
      return {
        testo: n ? t(`${n} ${n === 1 ? "firma" : "firme"} su ${pagine} ${pagine === 1 ? "pagina" : "pagine"}. Trascina la firma al suo posto. Per ingrandirla tira l'angolo blu.`,
          `${quanti(n, "", "", "signature")} on ${quanti(pagine, "", "", "page")}. Drag the signature into place. To resize it, pull the blue corner.`)
          : t("Premi Nuova firma per prepararla.", "Press New signature to create one."),
        scritta: t("Salva una copia", "Save a copy"), pronto: n > 0,
      };
    },
  };
}

/* Dove si prepara la firma. Restituisce {dati, rapporto, url}, o null se si chiude. */
function finestraFirma() {
  return new Promise((risolvi) => {
    let modo = "disegna", colore = "Nero", stile = "Corsivo", tratti = [], tratto = null;
    let file = null, carta = true, attesa, turno = 0, finita = false;
    let tela, campo, stili, scritto = "", vista, togli;
    const url = new Set();
    const vedi = (dati) => {
      const u = URL.createObjectURL(dati);
      url.add(u);
      return u;
    };
    const errore = el("p.errore", { role: "alert" });
    const dentro = el("div.dentro", {});
    const modi = Object.fromEntries([["disegna", t("Disegna", "Draw")], ["scrivi", t("Scrivi", "Type")], ["immagine", t("Immagine", "Image")]]
      .map(([chiave, testo]) => [chiave, pulsante(testo, () => cambia(chiave), "modo")]));
    const colori = el("div.fila.colori", { role: "radiogroup", ariaLabel: t("Colore", "Colour") }, ...COLORI_FIRMA.map(([nome, inglese, tinta]) => {
      const scritta = el("span", {}, t(nome, inglese));
      scritta.style.color = tinta;
      return el("label", {}, el("input", { type: "radio", name: "colore-firma", checked: nome === colore, onchange() { colore = nome; ridisegna(); anteprime(); } }), scritta);
    }));
    const usa = pulsante(t("Usa questa firma", "Use this signature"), fatto, "principale");
    const finestra = el("dialog.prepara-firma", { ariaLabel: t("Nuova firma", "New signature"), onclose: () => fine(null) },
      el("div.modi", {}, ...Object.values(modi)), dentro, colori, errore,
      el("div.fila.fine", {}, pulsante(t("Annulla", "Cancel"), () => finestra.close()), usa));
    document.body.append(finestra);
    addEventListener("hashchange", chiudi);
    visualViewport?.addEventListener("resize", sopraTastiera);
    finestra.showModal();
    cambia("disegna");

    function chiudi() { finestra.close(); }
    function sopraTastiera() {
      const { height, offsetTop } = visualViewport, aperta = tastieraCopre();
      finestra.style.maxHeight = aperta ? `${height - 16}px` : "";
      finestra.style.marginTop = aperta ? `${offsetTop + 8}px` : "";
    }
    function fine(risultato) {
      if (finita) return;
      finita = true;
      clearTimeout(attesa);
      removeEventListener("hashchange", chiudi);
      visualViewport?.removeEventListener("resize", sopraTastiera);
      for (const u of url) if (u !== risultato?.url) URL.revokeObjectURL(u);
      finestra.remove();
      risolvi(risultato);
    }
    function mostraErrore(e) { errore.textContent = e ? `${e[0].toUpperCase()}${e.slice(1).replace(/\.$/, "")}.` : ""; }

    function cambia(nuovo) {
      modo = nuovo;
      for (const [chiave, b] of Object.entries(modi)) b.setAttribute("aria-pressed", chiave === modo);
      mostraErrore("");
      colori.hidden = modo === "immagine";
      ({ disegna: mostraDisegno, scrivi: mostraScritta, immagine: mostraImmagine })[modo]();
    }

    /* ---- disegnare: i punti sono in parti della larghezza del foglio */
    function mostraDisegno() {
      tela = el("canvas", { ariaLabel: t("Foglio per la firma", "Signature pad") });
      dentro.replaceChildren(tela, el("div.fila.sotto-tela", {},
        el("small", {}, tocca(t("Firma con il dito. Con il telefono in orizzontale c'è più spazio.", "Sign with your finger. Turn the phone sideways for more room."), t("Firma tenendo premuto il tasto del mouse.", "Hold down the mouse button and sign."))),
        pulsante(t("Cancella", "Clear"), () => { tratti = []; ridisegna(); })));
      tela.width = Math.round(tela.clientWidth * 2);
      tela.height = Math.round(tela.clientHeight * 2);
      const punto = (e) => {
        const r = tela.getBoundingClientRect();
        return [stringi((e.clientX - r.left) / r.width, 0, 1), stringi((e.clientY - r.top) / r.width, 0, r.height / r.width)];
      };
      tela.onpointerdown = (e) => {
        if (e.button) return;
        e.preventDefault();
        tela.setPointerCapture(e.pointerId);
        tratto = [punto(e)];
        tratti.push(tratto);
        mostraErrore("");
        ridisegna();
      };
      tela.onpointermove = (e) => {
        if (!tratto) return;
        for (const uno of e.getCoalescedEvents?.().length ? e.getCoalescedEvents() : [e]) {
          const p = punto(uno), [x, y] = tratto.at(-1);
          if (Math.abs(p[0] - x) + Math.abs(p[1] - y) > 0.004) tratto.push(p);
        }
        ridisegna();
      };
      tela.onpointerup = tela.onpointercancel = () => { tratto = null; };
      ridisegna();
    }

    function ridisegna() {
      if (modo !== "disegna" || !tela) return;
      const c = tela.getContext("2d"), l = tela.width;
      c.clearRect(0, 0, l, tela.height);
      c.fillStyle = "#cbd2db";
      c.fillRect(l * 0.08, tela.height * 0.75, l * 0.84, 2);
      c.strokeStyle = COLORI_FIRMA.find(([nome]) => nome === colore)[2];
      c.lineWidth = l * 0.008;
      c.lineCap = c.lineJoin = "round";
      for (const punti of tratti) {  // le stesse curve di app/strumenti/firma.py
        c.beginPath();
        c.moveTo(punti[0][0] * l, punti[0][1] * l);
        for (let i = 1; i < punti.length - 1; i++) {
          c.quadraticCurveTo(punti[i][0] * l, punti[i][1] * l, (punti[i][0] + punti[i + 1][0]) / 2 * l, (punti[i][1] + punti[i + 1][1]) / 2 * l);
        }
        c.lineTo(punti.at(-1)[0] * l, punti.at(-1)[1] * l);
        c.stroke();
      }
    }

    /* ---- scrivere */
    function mostraScritta() {
      campo = el("input", {
        type: "text", id: "testo-firma", value: scritto, autocomplete: "off", placeholder: t("Nome, iniziali o data", "Name, initials or date"),
        oninput() {
          scritto = this.value;
          mostraErrore("");
          clearTimeout(attesa);
          attesa = setTimeout(anteprime, 200);
        },
        onkeydown: (e) => { if (e.key === "Enter") fatto(); },
      });
      stili = Object.fromEntries(STILI_FIRMA.map(([nome, inglese]) => [nome, {
        immagine: el("img", { alt: "" }), avviso: el("small", {}, t(nome, inglese)),
        scelta: el("input", { type: "radio", name: "stile-firma", checked: nome === stile, onchange() { stile = nome; } }),
      }]));
      dentro.replaceChildren(
        el("div.fila", {}, campo, pulsante(t("Data di oggi", "Today's date"), () => {
          scritto = campo.value = new Date().toLocaleDateString(LINGUA === "en" ? "en-GB" : "it-IT", LINGUA === "en" ? { day: "2-digit", month: "long", year: "numeric" } : { day: "2-digit", month: "2-digit", year: "numeric" });
          stile = "Stampatello";
          stili[stile].scelta.checked = true;
          anteprime();
        })),
        el("div.stili", { role: "radiogroup", ariaLabel: t("Stile", "Style") }, ...Object.values(stili).map((v) => el("label", {}, v.scelta, v.immagine, v.avviso))));
      if (!TELEFONO) campo.focus();
      anteprime();
    }

    async function anteprime() {
      if (modo !== "scrivi") return;
      const questo = ++turno, testo = scritto.trim() || t("La tua firma", "Your signature");
      try {
        for (const [nome, inglese] of STILI_FIRMA) {
          const esito = await motore.chiedi("firma", { firma: { tipo: "scritta", testo, stile: nome, colore }, larga: 520, alta: 72 });
          if (questo !== turno || finita || modo !== "scrivi") return;
          const v = stili[nome];
          v.scelta.disabled = Boolean(esito.errore);
          v.immagine.hidden = Boolean(esito.errore);
          v.avviso.textContent = esito.errore || t(nome, inglese);
          if (!esito.errore) v.immagine.src = vedi(esito.dati);
        }
      } catch (e) {
        if (!(e instanceof Fermato) && !finita) mostraErrore(spiega(e));
      }
    }

    /* ---- immagine */
    function mostraImmagine() {
      const scegli = el("input", {
        type: "file", accept: "image/*,.heic,.heif", hidden: true,
        async onchange() {
          const nuovo = this.files[0];
          this.value = "";
          if (!nuovo) return;
          try {
            file = await motore.chiedi("mettiImmagine", { file: nuovo });
            carta = togli.checked = !(await trasparente(nuovo));
            vediImmagine();
          } catch (e) {
            if (!(e instanceof Fermato)) mostraErrore(spiega(e));
          }
        },
      });
      togli = el("input", { type: "checkbox", checked: carta, onchange() { carta = this.checked; vediImmagine(); } });
      vista = el("div.vista", {});
      dentro.replaceChildren(scegli, el("div.fila", {}, pulsante(t("Scegli l'immagine", "Choose the image"), () => apriFoto(scegli)),
        el("label.spunta", {}, togli, t("Togli lo sfondo del foglio", "Remove the paper background"))), vista);
      vediImmagine();
    }

    /* Se l'immagine è già trasparente non c'è un foglio da togliere. */
    async function trasparente(immagine) {
      try {
        const b = await createImageBitmap(immagine), c = new OffscreenCanvas(64, 64).getContext("2d");
        c.drawImage(b, 0, 0, 64, 64);
        return c.getImageData(0, 0, 64, 64).data.some((v, i) => i % 4 === 3 && v < 250);
      } catch { return false; }  // HEIC: sono foto, il foglio c'è
    }

    async function vediImmagine() {
      mostraErrore("");
      if (!file) return vista.replaceChildren(el("p.nota", {}, t("La foto di una firma su un foglio bianco, o il timbro della tua azienda.", "A photo of a signature on white paper, or your company stamp.")));
      const questo = ++turno;
      try {
        const esito = await motore.chiedi("firma", { firma: { tipo: "immagine", file, carta }, larga: 900, alta: 400 });
        if (questo !== turno || finita || modo !== "immagine") return;
        if (esito.errore) {
          vista.replaceChildren();
          mostraErrore(esito.errore);
        } else vista.replaceChildren(el("img", { src: vedi(esito.dati), alt: t("Firma", "Signature") }));
      } catch (e) {
        if (!(e instanceof Fermato) && !finita) mostraErrore(spiega(e));
      }
    }

    /* ---- fine */
    async function fatto() {
      if (modo === "immagine" && !file) return mostraErrore(t("scegli prima un'immagine", "choose an image first"));
      const dati = { disegna: () => ({ tipo: "disegno", tratti, colore }), scrivi: () => ({ tipo: "scritta", testo: scritto, stile, colore }), immagine: () => ({ tipo: "immagine", file, carta }) }[modo]();
      usa.disabled = true;
      try {
        const esito = await motore.chiedi("firma", { firma: dati, larga: 1000, alta: 1000 });
        if (finita) return;
        if (esito.errore) return mostraErrore(esito.errore);
        fine({ dati, rapporto: esito.rapporto, url: vedi(esito.dati) });
      } catch (e) {
        if (!(e instanceof Fermato) && !finita) mostraErrore(spiega(e));
      } finally {
        usa.disabled = false;
      }
    }
  });
}
