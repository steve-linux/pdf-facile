"""Corregge il testo di un PDF: si clicca una riga, si riscrive e si salva una copia.

Il testo vecchio viene tolto dal PDF, non coperto. Si riscrivono solo le parole
cambiate e quelle che devono spostarsi; il resto della pagina non si tocca.
"""
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from difflib import SequenceMatcher
from statistics import median

import pymupdf

from caratteri import Caratteri, alleggerisci, senza_prefisso
from comune import PDF, apri_pdf, nome_libero
from lingua import Doppia, t
from strumenti import Strumento

RIDUZIONE_MINIMA = 0.7   # sotto, il testo diventa troppo piccolo: meglio dire che non ci sta
SPAZIO_MINIMO = 0.19     # tra le parole, in altezze del carattere
STACCO = 1.5             # spazio (in altezze del carattere) oltre il quale è un'altra colonna
STACCO_COLONNA = 0.6     # come sopra, se la parola è anche allineata con quelle di altre righe
NUMERO = re.compile(r"[\d.,'’%€$£+\-\s]*\d[\d.,'’%€$£+\-\s]*")


class NonSiPuo(Exception):
    """La correzione non è possibile: il messaggio è per l'utente."""


@dataclass
class Pezzo:
    """Lettere vicine con lo stesso aspetto."""
    testo: str
    stile: tuple      # (nome del carattere, flags)
    corpo: float
    colore: int
    alfa: float
    x0: float
    x1: float
    base: float       # altezza della linea su cui poggia


class Parola:
    def __init__(self, pezzi):
        self.pezzi = pezzi
        self.testo = "".join(p.testo for p in pezzi)
        self.x0, self.x1 = pezzi[0].x0, pezzi[-1].x1
        self.principale = max(pezzi, key=lambda p: len(p.testo))


class Riga:
    """Parole vicine sulla stessa riga. Le misure sono come se il testo fosse orizzontale:
    'giro' porta dalla pagina a queste misure, ~giro torna indietro."""

    def __init__(self, parole, direzione):
        self.parole = parole
        self.direzione = direzione
        dx, dy = direzione
        self.giro = pymupdf.Matrix(dx, -dy, dy, dx, 0, 0)
        self.testo = " ".join(p.testo for p in parole)
        self.x0, self.x1 = parole[0].x0, parole[-1].x1
        self.corpo = max(p.principale.corpo for p in parole)
        self.base = parole[0].principale.base

    def sulla_pagina(self, x0, y0, x1, y1):
        return pymupdf.Rect(x0, y0, x1, y1) * ~self.giro

    @property
    def rettangolo(self):
        return self.sulla_pagina(self.x0, self.base - self.corpo * 0.85, self.x1, self.base + self.corpo * 0.25)

    def rettangolo_parola(self, i):
        p = self.parole[i]
        return self.sulla_pagina(p.x0, self.base - self.corpo * 0.85, p.x1, self.base + self.corpo * 0.25)


def normale(testo):
    """Per confrontare: legature sciolte, trattini tutti uguali, niente spazi."""
    testo = unicodedata.normalize("NFKC", testo)
    return re.sub(r"\s", "", re.sub(r"[\u00ad\u2010-\u2015\u2212]", "-", testo))


def lettere(pagina):
    """Le lettere del contenuto della pagina (non dei moduli o delle note), divise per riga:
    (direzione, [(lettera, rettangolo, origine, tratto)]), come se la pagina non fosse ruotata."""
    dritta = pagina.derotation_matrix
    zero = pymupdf.Point(0, 0) * dritta
    grezzo = pagina.get_displaylist(annots=False).get_textpage(pymupdf.TEXT_PRESERVE_WHITESPACE)
    pagina_testo = grezzo if hasattr(grezzo, "extractRAWDICT") else pymupdf.TextPage(grezzo)
    for blocco in pagina_testo.extractRAWDICT()["blocks"]:
        for riga in blocco.get("lines", []):
            yield tuple(pymupdf.Point(riga["dir"]) * dritta - zero), [
                (c["c"], pymupdf.Rect(c["bbox"]) * dritta, pymupdf.Point(c["origin"]) * dritta, tratto)
                for tratto in riga["spans"] for c in tratto["chars"]]


def separatori(pagina):
    """Linee dei bordi (tabelle, riquadri) che il testo non deve attraversare."""
    trovati = []
    for d in pagina.get_drawings():
        for v in d["items"]:
            if v[0] == "l":
                trovati.append(pymupdf.Rect(v[1], v[2]).normalize())
            elif v[0] in ("re", "qu"):
                r = pymupdf.Rect(v[1]) if v[0] == "re" else v[1].rect
                trovati += [pymupdf.Rect(r.x0, r.y0, r.x0, r.y1), pymupdf.Rect(r.x1, r.y0, r.x1, r.y1),
                            pymupdf.Rect(r.x0, r.y0, r.x1, r.y0), pymupdf.Rect(r.x0, r.y1, r.x1, r.y1)]
    return trovati


def verticali(bordi, giro, base, corpo):
    """Posizioni dei bordi che tagliano una riga a quell'altezza."""
    dentro = []
    for r in bordi:
        r = r * giro
        if r.x1 - r.x0 < 1.5 and r.y0 < base - corpo * 0.3 and r.y1 > base - corpo * 0.1:
            dentro.append((r.x0 + r.x1) / 2)
    return dentro


def leggi_righe(pagina, bordi):
    """(righe correggibili, c'è testo invisibile, c'è testo inclinato)"""
    file, invisibile, inclinato = {}, False, False
    for direzione, contenuto in lettere(pagina):
        contenuto = [v for v in contenuto if v[3]["alpha"] > 0 or v[0].isspace()]
        if not any(not v[0].isspace() for v in contenuto):
            invisibile = True
            continue
        direzione = tuple(round(v, 3) for v in direzione)
        if sorted(abs(v) for v in direzione) != [0, 1]:
            inclinato = True
            continue
        dx, dy = direzione = tuple(int(v) for v in direzione)
        giro = pymupdf.Matrix(dx, -dy, dy, dx, 0, 0)
        parole, pezzi = [], []
        for c, r, origine, t in contenuto:
            if c.isspace() or not c.isprintable():
                if pezzi:
                    parole.append(Parola(pezzi))
                    pezzi = []
                continue
            r = r * giro
            base = (origine * giro).y
            aspetto = ((t["font"], t["flags"]), t["size"], t["color"], t["alpha"] / 255)
            if pezzi and not -t["size"] < r.x0 - pezzi[-1].x1 < t["size"] * 0.5:
                parole.append(Parola(pezzi))
                pezzi = []
            ultimo = pezzi[-1] if pezzi else None
            if ultimo and (ultimo.stile, ultimo.corpo, ultimo.colore, ultimo.alfa) == aspetto \
                    and abs(ultimo.base - base) < 0.1:
                ultimo.testo += c
                ultimo.x1 = r.x1
            else:
                pezzi.append(Pezzo(c, *aspetto, r.x0, r.x1, base))
        if pezzi:
            parole.append(Parola(pezzi))
        file.setdefault(direzione, []).extend(parole)
    righe = [r for direzione, parole in file.items() for r in componi(parole, direzione, bordi)]
    return righe, invisibile, inclinato


def componi(parole, direzione, bordi):
    """Divide le parole in righe. Non ci si fida dell'ordine nel PDF: la stessa riga può essere
    scritta in momenti diversi (succede sempre dopo una correzione)."""
    altezze = []
    for p in sorted(parole, key=lambda p: p.principale.base):
        if not altezze or p.principale.base - altezze[-1][0].principale.base > p.principale.corpo * 0.1:
            altezze.append([])
        altezze[-1].append(p)
    for fila in altezze:
        fila.sort(key=lambda p: p.x0)
    # nelle tabelle senza bordi le colonne si riconoscono perché cominciano (o finiscono) allo stesso punto
    staccate = [p for fila in altezze for prima, p in zip([None] + fila, fila)
                if prima is None or p.x0 - prima.x1 > p.principale.corpo * STACCO_COLONNA]

    def colonna(p):
        return p in staccate and (
            sum(abs(q.x0 - p.x0) < 0.5 for q in staccate) > 2
            or NUMERO.fullmatch(p.testo) and sum(abs(q.x1 - p.x1) < 0.5 for q in staccate) > 2)

    for fila in altezze:
        gruppo = fila[:1]
        for prima, dopo in zip(fila, fila[1:]):
            # colonne e celle diverse sono righe diverse
            if colonna(dopo) or not vicine(prima, dopo, bordi, Riga([dopo], direzione).giro):
                yield Riga(gruppo, direzione)
                gruppo = []
            gruppo.append(dopo)
        yield Riga(gruppo, direzione)


def vicine(prima, dopo, bordi, giro):
    """True se le due parole si leggono di seguito."""
    corpo, base = dopo.principale.corpo, dopo.principale.base
    return -corpo * 0.5 < dopo.x0 - prima.x1 < corpo * STACCO and not any(
        prima.x1 - 1 <= x <= dopo.x0 + 1 for x in verticali(bordi, giro, base, corpo))


@dataclass
class Voce:
    """Una parola della riga corretta."""
    pezzi: list           # [(testo, Pezzo da imitare, Carattere, stiramento)]; None = resta dov'è
    larghezza: float
    spazio: float         # distanza dalla parola prima
    vecchia: Parola = None  # se la parola non cambia
    x: float = 0


class Documento:
    """Un PDF aperto da correggere. L'originale non viene mai toccato."""

    def __init__(self, file):
        self.file = file
        apri_pdf(file).close()  # errori chiari se è rovinato o protetto
        self.dati = file.read_bytes()  # così il file non resta occupato
        self.doc = pymupdf.open(stream=self.dati, filetype="pdf")
        self.firmato = self.doc.get_sigflags() == 3
        self.primo_nuovo = self.doc.xref_length()
        self.originale = pymupdf.open(stream=self.dati, filetype="pdf")  # mai modificato: da qui si leggono i caratteri
        self.caratteri = Caratteri(self.originale)
        self.fatte = []               # correzioni: (pagina, riga, voci)
        self.scritte = set()
        self.pagine = {}

    def chiudi(self):
        self.doc.close()
        self.originale.close()

    def leggi(self, n):
        """(righe, invisibile, inclinato) della pagina n, vedi leggi_righe."""
        if n not in self.pagine:
            bordi = separatori(self.originale[n])  # le linee non cambiano mai
            self.pagine[n] = (*leggi_righe(self.doc[n], bordi), bordi)
        return self.pagine[n][:3]

    # ------------------------------------------------------------ correzione
    def correggi(self, n, riga, nuovo):
        """Riscrive una riga. Restituisce gli avvisi per l'utente. NonSiPuo se non riesce:
        in quel caso il documento resta com'era."""
        nuovo = " ".join(unicodedata.normalize("NFC", nuovo).split())
        nuovo = re.sub("[\u2010\u2011]", "-", nuovo.replace("\u00ad", ""))
        if nuovo == riga.testo:
            return []
        righe = self.leggi(n)[0]
        bordi = self.pagine[n][3]
        pagina = self.doc[n]
        if any(a.type[0] == pymupdf.PDF_ANNOT_REDACT for a in pagina.annots() or []):
            raise NonSiPuo(t("In questa pagina ci sono cancellazioni ancora da applicare, fatte con un altro programma.",
                             "This page has redactions made with another program that were never applied."))
        voci, avvisi = self.prepara(pagina, riga, nuovo, righe, bordi)
        self.fatte.append((n, riga, voci))
        try:
            self.applica(pagina, riga, voci)
        except BaseException:
            self.annulla()
            raise
        self.pagine.pop(n, None)
        return avvisi

    def annulla(self):
        """Toglie l'ultima correzione; restituisce la sua pagina.

        Riparte dall'originale e rifà le altre: è veloce e il PDF non si porta dietro resti."""
        n = self.fatte.pop()[0]
        self.doc.close()
        self.doc = pymupdf.open(stream=self.dati, filetype="pdf")
        self.pagine.pop(n, None)
        for numero, riga, voci in self.fatte:
            self.applica(self.doc[numero], riga, voci)
        return n

    def carattere(self, pagina, pezzo, testo):
        c = self.caratteri.scegli(pagina, pezzo.stile, testo)
        if c is None:
            manca = next((l for l in testo if self.caratteri.scegli(pagina, pezzo.stile, l) is None), testo)
            raise NonSiPuo(t(f"Non ho un carattere adatto per scrivere \"{manca}\".",
                             f"I have no suitable font to write \"{manca}\"."))
        return c

    def nuova_voce(self, pagina, testo, modello, spazio):
        """Parola nuova, con l'aspetto della parola 'modello'."""
        p = modello.principale
        c = self.carattere(pagina, p, testo)
        stiramento = 1.0
        if c.ha(p.testo):  # lettere più strette o larghe del normale: si rispetta
            naturale = c.larghezza(p.testo, p.corpo)
            if naturale > 0:
                minimo, massimo = (0.5, 2) if c.esatto else (0.9, 1.1)
                stiramento = min(max((p.x1 - p.x0) / naturale, minimo), massimo)
        return Voce([(testo, p, c, stiramento)], c.larghezza(testo, p.corpo) * stiramento, spazio)

    def prepara(self, pagina, riga, nuovo, righe, bordi):
        """Cosa scrivere e dove, senza ancora toccare la pagina."""
        vecchie, nuove = riga.parole, nuovo.split()
        spazi = [b.x0 - a.x1 for a, b in zip(vecchie, vecchie[1:])]
        spazio = median(spazi) if spazi else riga.corpo * 0.26
        voci = []
        for tipo, i1, i2, j1, j2 in SequenceMatcher(None, [p.testo for p in vecchie], nuove, False).get_opcodes():
            for j in range(j1, j2):
                i = min(i1 + j - j1, i2 - 1) if i2 > i1 else max(i1 - 1, 0)
                nuovo_spazio = spazi[i - 1] if voci and i2 > i1 and i and i == i1 + j - j1 else spazio
                if tipo == "equal":
                    voci.append(Voce(None, vecchie[i].x1 - vecchie[i].x0, nuovo_spazio, vecchie[i]))
                else:
                    voci.append(self.nuova_voce(pagina, nuove[j], vecchie[i], nuovo_spazio))
        if not voci:
            return voci, []
        voci[0].spazio = 0

        # quanto posto c'è
        minimo, massimo = self.limiti(pagina, riga, righe, bordi)
        lato, giustificata = self.allineamento(pagina, riga, righe)
        if lato == "sinistra" and not giustificata and riga.x1 > massimo - riga.corpo * 2 and riga.x0 - minimo > riga.corpo * 3 \
                and sum(v.larghezza + v.spazio for v in voci) > riga.x1 - riga.x0:
            lato = "destra"  # sta contro il margine destro, per esempio un numero di pagina: cresce verso sinistra
        disponibile = {"sinistra": massimo - riga.x0, "destra": riga.x1 - minimo,
                       "centro": 2 * min(massimo - riga.centro, riga.centro - minimo)}[lato]
        totale = sum(v.larghezza + v.spazio for v in voci)
        vuoti = sum(v.spazio for v in voci)
        scala = 1.0
        # gli spazi non si stringono più di così, o le parole si attaccano
        piu_stretto = min(1, SPAZIO_MINIMO * riga.corpo / min([v.spazio for v in voci[1:]] or [1]))
        # riga allineata da tutte e due le parti: si ritoccano gli spazi per arrivare al margine
        ritocco = (riga.x1 - riga.x0 - totale + vuoti) / vuoti if giustificata and len(voci) > 3 and vuoti else 0
        if piu_stretto <= ritocco <= 1.7:
            if not self.al_suo_posto(voci, riga):
                for v in voci:
                    v.spazio *= ritocco
        elif totale > disponibile + 0.5 and vuoti:  # prima si stringono un po' gli spazi
            stretto = max((vuoti - totale + disponibile) / vuoti, piu_stretto)
            for v in voci:
                v.spazio *= stretto
        totale = sum(v.larghezza + v.spazio for v in voci)
        if totale > disponibile + 0.5:
            scala = disponibile / totale
            if scala < RIDUZIONE_MINIMA:
                raise NonSiPuo(t("Il testo nuovo è troppo lungo: non ci sta in questa riga. Prova ad accorciarlo.",
                                 "The new text is too long to fit on this line. Try making it shorter."))
            for v in voci:
                v.larghezza *= scala
                v.spazio *= scala

        self.disponi(voci, riga, lato, ferme=scala == 1)
        if voci[0].x < minimo - 1 or voci[-1].x + voci[-1].larghezza > massimo + 1:
            self.disponi(voci, riga, lato, ferme=False)
        simili = False
        for v in voci:
            if v.vecchia and scala == 1 and abs(v.x - v.vecchia.x0) < 0.3:
                continue  # resta dov'è
            if v.vecchia:
                v.pezzi = []
                for p in v.vecchia.pezzi:
                    c = self.carattere(pagina, p, p.testo)
                    naturale = c.larghezza(p.testo, p.corpo)
                    v.pezzi.append((p.testo, p, c, (p.x1 - p.x0) / naturale if naturale > 0 else 1))
            simili = simili or any(not c.esatto for _, _, c, _ in v.pezzi)
            v.pezzi = [(t, p, c, s, p.corpo * scala) for t, p, c, s in v.pezzi]
        avvisi = []
        if scala < 0.97:
            avvisi.append(t("Per farlo stare nella riga l'ho scritto un po' più piccolo.",
                            "I made it slightly smaller so it fits on the line."))
        if simili:
            avvisi.append(t("Il carattere originale non è disponibile: ne ho usato uno simile.",
                            "The original font is not available: I used a similar one."))
        return voci, avvisi

    @staticmethod
    def al_suo_posto(voci, riga):
        """True se le parole nuove entrano nello spazio delle vecchie senza spostare le altre."""
        prova = [Voce(None, v.larghezza, v.spazio, v.vecchia) for v in voci]
        Documento.disponi(prova, riga, "sinistra")
        ultima = prova[-1]
        return all(abs(v.x - v.vecchia.x0) < 0.3 for v in prova if v.vecchia) and \
            abs(ultima.x + ultima.larghezza - riga.x1) < riga.corpo * 0.5

    @staticmethod
    def disponi(voci, riga, lato, ferme=True):
        """Decide la posizione delle parole. Quelle non cambiate restano ferme se possono."""
        def ferma(v, x, verso):
            if not (ferme and v.vecchia):
                return x
            stringe = (x - v.vecchia.x0) * verso  # di quanto si avvicina alla parola già sistemata
            va_bene = -riga.corpo * 0.12 <= stringe <= max(v.spazio - SPAZIO_MINIMO * riga.corpo, 0.3)
            return v.vecchia.x0 if va_bene else x

        if lato == "destra":
            x = riga.x1
            for v in reversed(voci):
                v.x = ferma(v, x - v.larghezza, -1)
                x = v.x - v.spazio
            return
        x = riga.x0
        if lato == "centro":
            x = riga.centro - sum(v.larghezza + v.spazio for v in voci) / 2
        for v in voci:
            v.x = x + v.spazio
            if lato == "sinistra":
                v.x = ferma(v, v.x, 1)
            x = v.x + v.larghezza

    @staticmethod
    def stesso_verso(riga, righe):
        return [r for r in righe if r is not riga and r.direzione == riga.direzione]

    def allineamento(self, pagina, riga, righe):
        """('sinistra' | 'destra' | 'centro', giustificata), guardando le righe intorno."""
        riga.centro = (riga.x0 + riga.x1) / 2
        altre = [r for r in self.stesso_verso(riga, righe) if abs(r.base - riga.base) > riga.corpo * 0.5]
        sinistra = sum(abs(r.x0 - riga.x0) < 1 for r in altre)
        destra = sum(abs(r.x1 - riga.x1) < 1 for r in altre)
        foglio = pagina.rect * pagina.derotation_matrix * riga.giro
        nel_mezzo = abs(riga.centro - (foglio.x0 + foglio.x1) / 2) < 1.5
        centro = sum(abs((r.x0 + r.x1) / 2 - riga.centro) < 1 and abs(r.x0 - riga.x0) > 2 for r in altre) + nel_mezzo
        if destra and (destra > sinistra or destra == sinistra and NUMERO.fullmatch(riga.testo)):
            return "destra", False
        if centro > sinistra:
            return "centro", False
        return "sinistra", bool(sinistra and destra)

    def limiti(self, pagina, riga, righe, bordi):
        """Da dove a dove si può scrivere senza finire su altro testo, bordi o fuori dal foglio."""
        foglio = pagina.rect * pagina.derotation_matrix * riga.giro
        altre = self.stesso_verso(riga, righe)
        margine = max(min([r.x0 for r in altre] + [riga.x0]) - foglio.x0, 15)
        minimo = min([r.x0 for r in altre] + [foglio.x0 + margine])
        massimo = max([r.x1 for r in altre] + [foglio.x1 - margine])
        minimo, massimo = max(minimo, foglio.x0 + 10), min(massimo, foglio.x1 - 10)
        aria = riga.corpo * 0.3
        for r in altre:
            if r.base - r.corpo < riga.base and r.base > riga.base - riga.corpo:
                if r.x0 >= riga.x1 - 1:
                    massimo = min(massimo, r.x0 - aria)
                elif r.x1 <= riga.x0 + 1:
                    minimo = max(minimo, r.x1 + aria)
        for x in verticali(bordi, riga.giro, riga.base, riga.corpo):
            if x >= riga.x1 - 1:
                massimo = min(massimo, x - min(aria, 2))
            elif x <= riga.x0 + 1:
                minimo = max(minimo, x + min(aria, 2))
        return min(minimo, riga.x0), max(massimo, riga.x1)

    def applica(self, pagina, riga, voci):
        """Toglie le parole vecchie e scrive le nuove, poi controlla il risultato."""
        n = pagina.number
        ferme = {id(v.vecchia) for v in voci if v.pezzi is None}
        giro_pagina = pagina.rotation
        if giro_pagina:
            pagina.set_rotation(0)
        try:
            # rettangoli sottili a metà delle lettere: le righe sopra e sotto non vengono toccate
            zone, aperta = [], None
            for p in riga.parole:
                if id(p) in ferme:
                    aperta = None
                    continue
                if aperta is None:
                    aperta = [p.x0, p.x1]
                    zone.append(aperta)
                aperta[1] = p.x1
            zone = [(a + 0.05 * riga.corpo, b - 0.05 * riga.corpo) for a, b in zone]
            prima = self.posizioni(pagina)
            self.togli(pagina, [riga.sulla_pagina(a, riga.base - riga.corpo * 0.3, b, riga.base - riga.corpo * 0.15)
                                for a, b in zone])
            pagina = self.doc.reload_page(pagina)
            if not pagina.is_wrapped:  # le misure lasciate a metà dal resto della pagina non devono contare
                pagina.wrap_contents()
            restano = self.posizioni(pagina)
            tolte = self.mancano(prima, restano)
            via = Counter(c for p in riga.parole if id(p) not in ferme for c in normale(p.testo))
            if tolte is None or via - Counter(c for c, _ in tolte) or any(
                    c not in via or abs((p * riga.giro).y - riga.base) > riga.corpo * 0.5 for c, p in tolte):
                raise NonSiPuo(t("Non riesco a togliere questo testo senza rovinare quello vicino.",
                                 "I can't remove this text without damaging the text next to it."))

            for i, v in enumerate(voci):
                x = v.x
                for k, (testo, p, c, stiramento, corpo) in enumerate(v.pezzi or []):
                    self.scritte.update(testo)
                    lungo = c.larghezza(testo, corpo) * stiramento
                    ultimo = k == len(v.pezzi) - 1
                    if ultimo and i < len(voci) - 1 and c.font.has_glyph(32):
                        testo += " "  # così cercando e copiando le parole restano separate
                    self.scrivi(pagina, riga, testo, x, p, c, stiramento, corpo)
                    x += lungo
            pagina = self.doc.reload_page(pagina)
            tutte = self.posizioni(pagina)
            nuove = Counter(c for c, _ in tutte[len(restano):])
            attese = Counter(c for v in voci for t, *_ in v.pezzi or [] for c in normale(t))
            if self.mancano(restano, tutte[:len(restano)]) != [] or nuove != attese \
                    or not self.al_posto_giusto(tutte[len(restano):], riga, voci):
                raise NonSiPuo(t("Non riesco a riscrivere bene questo testo.",
                                 "I can't rewrite this text properly."))
        finally:
            if giro_pagina:
                self.doc[n].set_rotation(giro_pagina)

    @staticmethod
    def posizioni(pagina):
        """[(lettera, punto)] di tutta la pagina, spazi esclusi, nell'ordine in cui sono scritte."""
        return [(n, origine) for _, contenuto in lettere(pagina) for c, _, origine, _ in contenuto for n in normale(c)]

    @staticmethod
    def mancano(prima, dopo):
        """Le lettere di 'prima' che non ci sono più. None se in 'dopo' qualcosa è nuovo o si è mosso."""
        rimaste = {}
        for c, p in dopo:
            rimaste.setdefault(c, []).append(p)
        tolte = []
        for c, p in prima:
            vicina = next((q for q in rimaste.get(c, []) if abs(q - p) < 0.5), None)
            if vicina is None:
                tolte.append((c, p))
            else:
                rimaste[c].remove(vicina)
        return None if any(rimaste.values()) else tolte

    @staticmethod
    def al_posto_giusto(nuove, riga, voci):
        """True se ogni parola scritta si trova dove doveva andare."""
        inizi = [p * riga.giro for _, p in nuove]
        return all(any(abs(o.x - v.x) < 1 and abs(o.y - v.pezzi[0][1].base) < 1 for o in inizi)
                   for v in voci if v.pezzi)

    def togli(self, pagina, zone):
        if not zone:
            return
        # togliendo il testo si perderebbero anche i collegamenti che ci passano sopra: si rimettono
        tipo, note = self.doc.xref_get_key(pagina.xref, "Annots")
        elenco = int(note.split()[0]) if tipo == "xref" else 0
        contenuto = self.doc.xref_object(elenco) if elenco else note
        for z in zone:
            pagina.add_redact_annot(z, fill=False, cross_out=False)
        pagina.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE, graphics=pymupdf.PDF_REDACT_LINE_ART_NONE,
                                text=pymupdf.PDF_REDACT_TEXT_REMOVE)
        if elenco:
            self.doc.update_object(elenco, contenuto)
            self.doc.xref_set_key(pagina.xref, "Annots", note)
        elif tipo == "array":
            self.doc.xref_set_key(pagina.xref, "Annots", note)

    def scrivi(self, pagina, riga, testo, x, pezzo, carattere, stiramento, corpo):
        punto = pymupdf.Point(x, pezzo.base) * ~riga.giro
        dx, dy = riga.direzione
        # Si scrive nell'origine del PDF e si porta al posto giusto con la matrice: PyMuPDF sbaglia
        # posizione nelle pagine ritagliate (somma lo spostamento 'cm' che qui si toglie)
        penna = pymupdf.TextWriter(pagina.rect)
        penna.append(pymupdf.Point(0, 0) * penna.ctm, testo, font=carattere.font, fontsize=corpo)
        nel_pdf = punto * ~pagina.transformation_matrix
        ritaglio = pagina.cropbox_position
        matrice = pymupdf.Matrix(dx * stiramento, -dy * stiramento, dy, dx,
                                 nel_pdf.x - ritaglio.x, nel_pdf.y - ritaglio.y - pagina.mediabox.y0)
        penna.write_text(pagina, color=pymupdf.sRGB_to_pdf(pezzo.colore), opacity=pezzo.alfa, matrix=matrice)
        # si ricorda con che nome il PDF chiama questo carattere, per le correzioni successive
        stile = pezzo.stile
        if stile[0] in self.caratteri.nostri:
            stile = self.caratteri.nostri[stile[0]][1]
        for traccia in reversed(pagina.get_texttrace()):
            if traccia["chars"]:
                self.caratteri.nostri[senza_prefisso(traccia["font"])] = (carattere, stile)
                break

    # ------------------------------------------------------------ salvataggio
    def salva(self):
        """Salva una copia accanto all'originale e ne restituisce il percorso."""
        out = nome_libero(self.file.parent, t(f"{self.file.stem} (corretto)", f"{self.file.stem} (edited)"), ".pdf")
        with pymupdf.open("pdf", self.doc.tobytes()) as copia:
            alleggerisci(copia, self.primo_nuovo, self.scritte | {" "})
            copia.save(out, garbage=3, deflate=True)
        return out


def schermata(app, padre, iniziali):
    from schermata_correggi import SchermataCorreggi

    return SchermataCorreggi(app, padre, iniziali)


STRUMENTO = Strumento(
    nome=Doppia("Correggi testo", "Edit text"),
    descrizione=Doppia("Clicca una parola nel PDF, riscrivila e salva una copia",
                       "Click a word in the PDF, rewrite it and save a copy"),
    estensioni=PDF,
    esegui=None,
    schermata=schermata,
)
