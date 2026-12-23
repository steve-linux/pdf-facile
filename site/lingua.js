/* Solo nella pagina italiana: chi non ha il browser in italiano passa a quella inglese.
   Resta chi l'ha chiesta ("/?it", il pulsante della lingua) e restano i motori di ricerca. */
"use strict";
(() => {
  if (new URLSearchParams(location.search).has("it") || /bot|crawl|spider|preview|facebookexternalhit/i.test(navigator.userAgent)) return;
  let scelta = null;
  try { scelta = localStorage.getItem("lingua"); } catch {}  // quella della versione web
  if (!/^it\b/i.test(scelta || navigator.language || "it")) location.replace("/en/" + location.hash);
})();
