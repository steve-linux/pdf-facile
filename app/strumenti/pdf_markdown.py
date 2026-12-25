"""Trasforma un PDF in un file Markdown: titoli, elenchi, tabelle e collegamenti."""
import re
from collections import Counter, defaultdict

import pymupdf

from comune import PDF, apri_pdf, cartella_risultati, nome_libero
from lingua import Doppia, t
from ocr import ocr, ocr_disponibile
from strumenti import Opzione, Strumento
from strumenti.pdf_testo import _da_leggere, _testo

SOLO_TESTO = Doppia("Lasciale fuori", "Leave them out")
CON_IMMAGINI = Doppia("Salvale in una cartella", "Save them in a folder")
PUNTO = re.compile(r"^\s*[•●○◦▪■□‣⁃∙·\uf0b7\uf0a7\uf0d8\uf06f\uf076–—*-](?:\s+|$)|^\s*o\s+(?=\S)")
NUMERO = re.compile(r"^\s*(\d{1,3})[.)](?:\s+|$)")
CORSIVO, FISSO, GRASSETTO = 2, 8, 16


class Riga:
    """Una riga di testo della pagina, come la si vede."""

    def __init__(self, area, base, pezzi, dritta):
        self.area, self.base, self.dritta = area, base, dritta
        self.pezzi = pezzi  # [testo, grassetto, corsivo, fisso, corpo, collegamento]
        self.blocco = 0
        self.celle = [[area, pezzi]]  # più di una se nella riga ci sono spazi larghi, come in una tabella

    @property
    def testo(self):
        return "".join(p[0] for p in self.pezzi)

    @property
    def corpo(self):
        conta = Counter()
        for p in self.pezzi:
            conta[round(p[4] * 2) / 2] += len(p[0].strip())
        return conta.most_common(1)[0][0]

    def tutta(self, quale):
        return all(p[quale] for p in self.pezzi if p[0].strip())


def _righe(pagina):
    giro = pagina.rotation_matrix
    collegamenti = [(pymupdf.Rect(k["from"]), k["uri"]) for k in pagina.get_links() if k.get("uri")]
    righe = []
    for b, blocco in enumerate(pagina.get_text("dict", flags=pymupdf.TEXT_MEDIABOX_CLIP)["blocks"]):
        for linea in blocco.get("lines", []):
            pezzi = []
            for sp in linea["spans"]:
                if not sp["text"]:
                    continue
                nome = sp["font"].lower()
                area = pymupdf.Rect(sp["bbox"])
                uri = next((u for r, u in collegamenti if abs(r & area) > abs(area) * .5), "")
                pezzi.append([sp["text"], bool(sp["flags"] & GRASSETTO or "bold" in nome or "black" in nome),
                              bool(sp["flags"] & CORSIVO or "italic" in nome or "oblique" in nome),
                              bool(sp["flags"] & FISSO or "mono" in nome or "courier" in nome), sp["size"], uri])
            if not "".join(p[0] for p in pezzi).strip():
                continue
            verso = pymupdf.Point(linea["dir"]) * pymupdf.Matrix(giro.a, giro.b, giro.c, giro.d, 0, 0)
            area = pymupdf.Rect(linea["bbox"]) * giro
            riga = Riga(area, (pymupdf.Point(linea["spans"][0]["origin"]) * giro).y, pezzi, verso.x > .99)
            riga.blocco = b
            prima = righe[-1] if righe else None
            # il segno di un elenco e il suo testo spesso sono due righe alla stessa altezza
            if (prima and prima.dritta and riga.dritta and abs(prima.base - riga.base) < riga.corpo * .3
                    and riga.area.x0 >= prima.area.x1 - 1):
                segno = PUNTO.match(prima.testo + " ") or re.fullmatch(r"\s*\d+[.)]\s*", prima.testo)
                if riga.area.x0 - prima.area.x1 > riga.corpo * 1.2 and not (segno and len(prima.celle) == 1):
                    prima.celle.append([riga.area, riga.pezzi])
                else:
                    ultima = prima.celle[-1]
                    ultima[:] = [ultima[0] | riga.area, ultima[1] + [[" ", *ultima[1][-1][1:]]] + riga.pezzi]
                prima.pezzi = prima.pezzi + [[" ", *prima.pezzi[-1][1:]]] + riga.pezzi
                prima.area |= riga.area
            else:
                righe.append(riga)
    return righe


def _ripetute(pagine, altezze):
    """Le righe in cima e in fondo che tornano quasi in ogni pagina: intestazioni e numeri di pagina."""
    def chiave(r, alta):
        if alta * .09 < r.base < alta * .92:
            return None
        return round(r.base / 4), re.sub(r"\d+", "#", r.testo.strip())

    conta = Counter(k for righe, alta in zip(pagine, altezze) if righe for k in {chiave(r, alta) for r in righe} if k)
    piene = sum(1 for righe in pagine if righe)
    return lambda r, alta: piene >= 3 and conta.get(chiave(r, alta), 0) > piene / 2


def _protetto(testo):
    """I segni che in Markdown vogliono dire altro."""
    testo = re.sub(r"([\\*`])", r"\\\1", testo)
    testo = re.sub(r"(?<!\w)_|_(?!\w)", r"\\_", testo)
    return re.sub(r"<(?=[A-Za-z/!])", r"\\<", testo)


def _con_stile(pezzi, stile=True):
    """Il testo dei pezzi con grassetto, corsivo e collegamenti."""
    uniti = []
    for testo, grassetto, corsivo, fisso, corpo, uri in pezzi:
        come = (stile and grassetto, stile and corsivo, uri)
        if uniti and (uniti[-1][1] == come or not testo.strip()):
            uniti[-1][0] += testo
        else:
            uniti.append([testo, come])
    fuori = ""
    for testo, (grassetto, corsivo, uri) in uniti:
        nudo = testo.strip()
        if not nudo:
            fuori += testo
            continue
        prima, dopo = testo[:len(testo) - len(testo.lstrip())], testo[len(testo.rstrip()):]
        segno = "*" * (2 * grassetto + corsivo) if any(c.isalnum() for c in nudo) else ""
        scritto = _protetto(nudo)
        if uri:
            scritto = f"[{scritto}]({uri.replace(' ', '%20').replace(')', '%29')})"
        fuori += f"{prima}{segno}{scritto}{segno}{dopo}"
    return re.sub(r"[ \t\xa0]+", " ", fuori).strip()


def _inizio_protetto(testo):
    return re.sub(r"^(#+\s|>|\+\s)", r"\\\1", testo)


def _griglia(pagina):
    """Le linee che possono formare una tabella. Se le cerca PyMuPDF fra tutti i disegni, nella versione web
    una pagina piena di cornici e icone richiede anche mezzo minuto."""
    orizzontali, verticali = set(), set()
    for disegno in pagina.get_cdrawings():
        for voce in disegno["items"]:
            if voce[0] == "re":
                x0, y0, x1, y1 = voce[1]
            elif voce[0] == "qu":
                punti = voce[1]
                x0, x1 = min(p[0] for p in punti), max(p[0] for p in punti)
                y0, y1 = min(p[1] for p in punti), max(p[1] for p in punti)
            elif voce[0] == "l":
                (xa, ya), (xb, yb) = voce[1:3]
                if min(abs(xa - xb), abs(ya - yb)) > 1:
                    continue
                x0, x1, y0, y1 = min(xa, xb), max(xa, xb), min(ya, yb), max(ya, yb)
            else:
                continue
            x0, y0, x1, y1 = (round(v, 1) for v in (x0, y0, x1, y1))
            if x1 - x0 >= 10:
                orizzontali |= {(y0, x0, x1), (y1, x0, x1)}
            if y1 - y0 >= 6:
                verticali |= {(x0, y0, y1), (x1, y0, y1)}
    # due righe hanno almeno tre linee orizzontali, attraversate dalle stesse verticali
    toccate, lunghe = defaultdict(set), {}
    for x, y0, y1 in verticali:
        toccate[x].update(o for o in orizzontali if o[1] - 4 <= x <= o[2] + 4 and y0 - 4 <= o[0] <= y1 + 4)
        prima = lunghe.get(x, (y0, y1))
        lunghe[x] = min(y0, prima[0]), max(y1, prima[1])
    zona = pymupdf.EMPTY_RECT()
    for x, linee in toccate.items():
        if len({y for y, _, _ in linee}) >= 3:
            for y, x0, x1 in linee:
                zona |= pymupdf.Rect(min(x, x0), min(y, lunghe[x][0]), max(x, x1), max(y, lunghe[x][1]))
    if zona.is_empty:
        return []
    zona += (-4, -4, 4, 4)
    return ([((x0, y), (x1, y)) for y, x0, x1 in orizzontali if pymupdf.Point(x0, y) in zona and pymupdf.Point(x1, y) in zona]
            + [((x, y0), (x, y1)) for x, y0, y1 in verticali if pymupdf.Point(x, y0) in zona and pymupdf.Point(x, y1) in zona])


def _tabella(righe, pronte=False):
    """pronte: le caselle sono già scritte in Markdown."""
    righe = [[re.sub(r"\s*\n\s*", "<br>", c if pronte else _protetto((c or "").strip())).replace("|", "\\|") for c in r]
             for r in righe]
    piene = [any(r[i] for r in righe) for i in range(len(righe[0]))]
    righe = [[c for c, p in zip(r, piene) if p] for r in righe if any(r)]
    if len(righe) < 2 or len(righe[0]) < 2:
        return None
    return "\n".join(f"| {' | '.join(r)} |" for r in [righe[0], ["---"] * len(righe[0]), *righe[1:]])


def _tabelle_senza_bordi(righe):
    """Le righe con gli stessi spazi larghi, una sotto l'altra, diventano una tabella (una stringa)."""
    def in_colonna(a, b):
        return abs(a.x0 - b.x0) < 8 or abs(a.x1 - b.x1) < 8

    fuori, i = [], 0
    while i < len(righe):
        r = righe[i]
        tabella, j = [[c[1] for c in r.celle]], i + 1
        if len(r.celle) > 1 and r.dritta:
            basi = [r.base] * len(r.celle)
            while j < len(righe) and righe[j].dritta:
                q = righe[j]
                salto = q.base - max(basi)
                if len(q.celle) == len(r.celle) and 0 < salto < q.corpo * 4 and all(
                        in_colonna(a[0], b[0]) for a, b in zip(q.celle, r.celle)):
                    tabella.append([c[1] for c in q.celle])
                    basi = [q.base] * len(basi)
                else:  # una casella che va a capo
                    k = next((k for k, c in enumerate(r.celle) if len(q.celle) == 1 and abs(c[0].x0 - q.area.x0) < 3), None)
                    if k is None or not 0 < q.base - basi[k] < q.corpo * 1.6:
                        break
                    tabella[-1][k] = tabella[-1][k] + [[" ", *q.pezzi[0][1:]]] + q.pezzi
                    basi[k] = q.base
                j += 1
        if len(tabella) > 1:
            fuori.append(_tabella([[_con_stile(c, stile=n > 0) for c in t] for n, t in enumerate(tabella)], pronte=True))
        else:
            j = i + 1
            fuori.append(r)
        i = j
    return fuori


def _senza_segno(pezzi, quanti):
    """I pezzi senza le prime 'quanti' lettere."""
    resto = []
    for p in pezzi:
        via = min(quanti, len(p[0]))
        quanti -= via
        if p[0][via:]:
            resto.append([p[0][via:], *p[1:]])
    return resto


def _componi(voci, corpo, titoli):
    """voci: righe, tabelle e immagini di una pagina, nell'ordine di lettura -> blocchi di Markdown."""
    blocchi = []       # [tipo, testo]
    prima = None       # l'ultima riga, se il blocco può continuare
    rientri = []       # dove cominciano gli elenchi aperti, dal più esterno
    destra = {}
    for r in voci:
        if isinstance(r, Riga):
            destra[r.blocco] = max(destra.get(r.blocco, 0), r.area.x1)

    for r in voci:
        if not isinstance(r, Riga):
            blocchi.append(["altro", r])
            prima, rientri = None, []
            continue
        testo = r.testo
        punto, numero = PUNTO.match(testo), NUMERO.match(testo)
        livello = titoli.get(r.corpo, 0)
        vicina = (prima and prima.dritta == r.dritta and abs(prima.corpo - r.corpo) < .6
                  and 0 < r.base - prima.base < r.corpo * 1.75)
        if livello and not punto:
            if vicina and blocchi[-1][0] == f"titolo{livello}":
                blocchi[-1][1] += " " + _con_stile(r.pezzi, stile=False)
            else:
                blocchi.append([f"titolo{livello}", "#" * livello + " " + _con_stile(r.pezzi, stile=False)])
            prima, rientri = r, []
            continue
        if r.tutta(3) and r.dritta:
            if blocchi and blocchi[-1][0] == "codice" and prima and r.base - prima.base < r.corpo * 2.5:
                blocchi[-1][1] += "\n" + testo.rstrip()
            else:
                blocchi.append(["codice", testo.rstrip()])
            prima, rientri = r, []
            continue
        if punto or (numero and (blocchi and blocchi[-1][0] == "elenco" or numero[1] == "1" or r.area.x0 > 90)):
            while rientri and r.area.x0 < rientri[-1] - 4:
                rientri.pop()
            if not rientri or r.area.x0 > rientri[-1] + 6:
                rientri.append(r.area.x0)
            trovato = punto or numero
            scritto = _con_stile(_senza_segno(r.pezzi, trovato.end()))
            segno = "-" if punto else f"{numero[1]}."
            blocchi.append(["elenco", "   " * (len(rientri) - 1) + f"{segno} {scritto}"])
            prima = r
            continue
        scritto = _con_stile(r.pezzi)
        if vicina and blocchi[-1][0] in ("elenco", "testo") and (blocchi[-1][0] == "testo" or r.area.x0 > rientri[-1] + 2):
            fatto = blocchi[-1][1]
            parola = len(testo.split()[0]) * r.corpo * .5
            if re.search(r"[a-zà-ù]-$", fatto) and scritto[:1].islower():
                blocchi[-1][1] = fatto[:-1] + scritto
            elif blocchi[-1][0] == "testo" and prima.area.x1 + parola * 1.3 + r.corpo < destra[prima.blocco]:
                blocchi[-1][1] += "  \n" + _inizio_protetto(scritto)  # la riga finiva lì apposta
            else:
                # il grassetto che continua a capo resta uno solo
                blocchi[-1][1] = re.sub(r"(?<=[^*\s])(\*{1,3}) \1(?=[^*\s])", " ", f"{fatto} {scritto}") \
                    if fatto.endswith("*") and scritto.startswith("*") else f"{fatto} {scritto}"
        else:
            blocchi.append(["testo", _inizio_protetto(scritto)])
            rientri = []
        prima = r
    return blocchi


def _unisci(blocchi):
    fuori, prima = "", None
    for tipo, testo in blocchi:
        if tipo == "codice":
            testo = f"```\n{testo}\n```"
        if fuori:
            fuori += "\n" if tipo == prima == "elenco" else "\n\n"
        fuori += testo
        prima = tipo
    return fuori


def _figure(pagina, cartella, conta):
    """Salva le immagini della pagina: [(area, Markdown)]"""
    trovate = []
    for info in pagina.get_image_info():
        area = (pymupdf.Rect(info["bbox"]) * pagina.rotation_matrix) & pagina.rect
        if min(area.width, area.height) < 40 or any(abs(area & a) > abs(area) * .8 for a, _ in trovate):
            continue
        conta[0] += 1
        nome = t(f"immagine-{conta[0]}.jpg", f"image-{conta[0]}.jpg")
        dpi = min(max(info["width"] / area.width * 72, 72), 200)
        (cartella / nome).write_bytes(pagina.get_pixmap(clip=area, dpi=round(dpi), alpha=False).tobytes("jpeg", jpg_quality=88))
        trovate.append((area, f"![{nome.removesuffix('.jpg')}]({nome})"))
    return trovate


def _metti(voci, area, cosa):
    """Una tabella o un'immagine va dopo l'ultima riga che le sta sopra nella stessa colonna."""
    posto = 0
    for i, v in enumerate(voci):
        a = v.area if isinstance(v, Riga) else None
        if a and a.y1 <= area.y0 + 4 and a.x0 < area.x1 and a.x1 > area.x0:
            posto = i + 1
    while posto < len(voci) and not isinstance(voci[posto], Riga):  # le figure già messe lì vengono prima
        posto += 1
    voci.insert(posto, cosa)


def converti(doc, ctx, cartella=None):
    """(Markdown, pagine lette con l'OCR, pagine saltate). cartella: dove salvare le immagini."""
    pagine, altri, lette, saltate, conta = [], [], 0, [], [0]
    for n, pagina in enumerate(doc, 1):
        ctx.controlla()
        fuori = []  # [(area, Markdown)]
        if _da_leggere(pagina):
            pagine.append(None)
            if ocr_disponibile():
                ctx.log(t(f"   Pagina {n} di {doc.page_count}: leggo il testo con l'OCR...",
                          f"   Page {n} of {doc.page_count}: reading the text with OCR..."))
                doc_ocr, pagina_ocr, _ = ocr(pagina)
                testo = _protetto(_testo(pagina_ocr, da_ocr=True)).replace("\t", "  ").strip()
                fuori.append((pagina.rect, re.sub(r"(?<!\n)\n(?!\n)", "  \n", testo)))
                doc_ocr.close()
                lette += 1
            else:
                saltate.append(str(n))
        else:
            righe = _righe(pagina)
            griglia = [] if pagina.rotation else _griglia(pagina)
            if griglia:
                for tab in pagina.find_tables(paths=[], add_lines=griglia).tables:
                    if tab.col_count > 1 and tab.row_count > 1:
                        area = pymupdf.Rect(tab.bbox)
                        scritta = _tabella(tab.extract())
                        if scritta:
                            righe = [r for r in righe if (r.area.tl + r.area.br) / 2 not in area]
                            fuori.append((area, scritta))
            if cartella:
                fuori += _figure(pagina, cartella, conta)
            pagine.append(righe)
        altri.append(fuori)
        ctx.avanzamento(n, doc.page_count)

    altezze = [doc[n].rect.height for n in range(doc.page_count)]
    ripetuta = _ripetute(pagine, altezze)
    pagine = [[r for r in righe if not ripetuta(r, alta)] if righe else [] for righe, alta in zip(pagine, altezze)]
    corpi = Counter()
    for righe in pagine:
        for r in righe:
            corpi[r.corpo] += len(r.testo)
    corpo = corpi.most_common(1)[0][0] if corpi else 0
    grandi = sorted((c for c, quanto in corpi.items() if c > corpo * 1.12), reverse=True)
    titoli = {c: min(i, 4) for i, c in enumerate(grandi, 1)}
    blocchi = []
    for righe, fuori in zip(pagine, altri):
        voci = _tabelle_senza_bordi(righe)
        for area, cosa in fuori:
            _metti(voci, area, cosa)
        blocchi += _componi(voci, corpo, titoli)
    return _unisci([b for b in blocchi if b[1].strip()]), lette, saltate


def esegui(file, opzioni, ctx):
    creati = []
    for f in file:
        ctx.controlla()
        ctx.log(t(f"Leggo {f.name}", f"Reading {f.name}"))
        with apri_pdf(f) as doc:
            if opzioni["immagini"] == CON_IMMAGINI:
                with cartella_risultati(f.parent, f"{f.stem} - Markdown") as out:
                    testo, lette, saltate = converti(doc, ctx, out)
                    _controlla(testo, saltate)
                    (out / f"{f.stem}.md").write_text(testo + "\n", encoding="utf-8", errors="replace")
            else:
                testo, lette, saltate = converti(doc, ctx)
                _controlla(testo, saltate)
                out = nome_libero(f.parent, f.stem, ".md")
                out.write_text(testo + "\n", encoding="utf-8", errors="replace")
        ctx.log(t(f"   Creato {out.name}", f"   Created {out.name}"))
        if saltate:
            ctx.avviso(t(f"{f.name}: pagine {', '.join(saltate)} non lette, sono scansioni e l'OCR non è installato. "
                         "Rilancia l'installazione.",
                         f"{f.name}: pages {', '.join(saltate)} not read, they are scans and OCR is not installed. "
                         "Run the installer again."))
        if lette:
            ctx.log(t("   Rileggi il testo: l'OCR può sbagliare qualche carattere.",
                      "   Check the text: OCR can get some characters wrong."))
        creati.append(out)
    return creati


def _controlla(testo, saltate):
    if not testo and saltate:
        raise ValueError(t("per leggerlo serve l'OCR, che non è installato. Rilancia l'installazione",
                           "reading it needs OCR, which is not installed. Run the installer again"))
    if not testo:
        raise ValueError(t("non ho trovato testo da leggere", "I found no text to read"))


STRUMENTO = Strumento(
    nome=Doppia("PDF in Markdown", "PDF to Markdown"),
    descrizione=Doppia("Testo con titoli, elenchi e tabelle, per appunti e siti", "Text with headings, lists and tables, for notes and websites"),
    estensioni=PDF,
    esegui=esegui,
    opzioni=[Opzione("immagini", Doppia("Immagini", "Images"), [SOLO_TESTO, CON_IMMAGINI], SOLO_TESTO)],
    nota=Doppia("Il file .md è testo semplice con pochi segni: # per i titoli, - per gli elenchi. Titoli e paragrafi si "
                "riconoscono dalla grandezza e dalla posizione: con le pagine molto elaborate ricontrolla il risultato.",
                "The .md file is plain text with a few marks: # for headings, - for lists. Headings and paragraphs are "
                "worked out from size and position: with complex pages, check the result."),
)
