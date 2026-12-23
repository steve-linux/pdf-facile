"""Trova un carattere con cui riscrivere un testo in un PDF.

In ordine: quello già dentro il PDF, lo stesso installato sul computer,
infine uno simile. I caratteri dentro i PDF di solito contengono solo le
lettere usate nel documento, quindi si controlla sempre che ci siano tutte.
"""
import io
import logging
import os
import re
import sys
import time
from functools import lru_cache
from pathlib import Path

import pymupdf
from pymupdf import mupdf

CORSIVO, GRAZIE, FISSO, GRASSETTO = 2, 4, 8, 16  # "flags" dei testi di PyMuPDF

# Stesse misure, nome diverso
EQUIVALENTI = {"helvetica": "arial", "arial": "liberationsans", "timesnewroman": "liberationserif",
               "times": "timesnewroman", "couriernew": "liberationmono", "courier": "couriernew",
               "calibri": "carlito", "cambria": "caladea"}
# Segni speciali che spesso hanno lo stesso disegno di uno comune
DOPPIONI = {0xA0: 0x20, 0xAD: 0x2D, 0x2010: 0x2D, 0x2011: 0x2D, 0x2219: 0xB7}
# Per le lettere che i caratteri comuni non hanno
DI_RISERVA = ["segoeui", "arial", "segoeuisymbol", "dejavusans"]

logging.getLogger("fontTools").setLevel(logging.ERROR)


def senza_prefisso(nome):
    """'ABCDEF+Calibri-Bold' -> 'Calibri-Bold'"""
    return re.sub(r"^[A-Z]{6}\+", "", nome or "")


def chiave(nome):
    """Uguale per 'Arial-BoldMT', 'Arial,Bold' e 'Arial Bold'."""
    nome = re.sub(r"[^a-z0-9]", "", re.sub(r"(PS)?MT\b|PS(?=-|$)", "", senza_prefisso(nome)).lower())
    return re.sub(r"regular|(?<!new)roman$|normal$|book$", "", nome).replace("oblique", "italic") or nome


def cartelle_di_sistema():
    if sys.platform == "win32":
        return [Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts",
                Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft/Windows/Fonts"]
    return [Path("/usr/share/fonts"), Path("/usr/local/share/fonts"), Path.home() / ".fonts",
            Path.home() / ".local/share/fonts", Path("/Library/Fonts"), Path("/System/Library/Fonts")]


@lru_cache(maxsize=1)
def di_sistema():
    """{chiave: file} dei caratteri installati che si possono mettere in un PDF."""
    from fontTools.ttLib import TTFont

    trovati = {}
    for cartella in cartelle_di_sistema():
        if not cartella.is_dir():
            continue
        for f in sorted(cartella.rglob("*")):
            if f.suffix.lower() not in (".ttf", ".otf"):
                continue
            try:
                with TTFont(f, lazy=True) as t:
                    vietato = "OS/2" in t and t["OS/2"].fsType & 0x000F == 2
                    nome = t["name"].getDebugName(6)
                if nome and not vietato and "fvar" not in t:
                    trovati.setdefault(chiave(nome), f)
            except Exception:  # file rovinato o non leggibile
                continue
    return trovati


def ha_disegno(font, c):
    """False se la lettera c'è solo di nome: chi riduce un carattere spesso svuota le lettere non usate.

    glyph_bbox non basta: con i caratteri OpenType (CFF) dà a tutte le lettere le misure dell'intero carattere.
    """
    contorno = mupdf.fz_outline_glyph(font.this, font.has_glyph(ord(c)), mupdf.FzMatrix())
    if not contorno.m_internal:
        return False
    r = mupdf.fz_bound_path(contorno, mupdf.FzStrokeState(), mupdf.FzMatrix())
    return r.x0 < r.x1


class Carattere:
    """Un carattere pronto per scrivere. esatto = uguale a quello del testo originale."""

    def __init__(self, font, esatto, lettere=None):
        self.font, self.esatto, self.lettere = font, esatto, lettere
        self.usate = set()

    def ha(self, testo):
        return all(self.ha_lettera(c) for c in testo)

    def ha_lettera(self, c):
        if not self.font.has_glyph(ord(c)):
            return False
        if c.isspace():
            return True
        if self.lettere is not None:
            return c in self.lettere
        return ha_disegno(self.font, c)

    def larghezza(self, testo, corpo):
        return self.font.text_length(testo, corpo)


def senza_doppioni(mappa):
    """Toglie lo spazio unificatore e simili se usano il disegno dello spazio o del trattino (come in Arial):
    altrimenti nel PDF si leggerebbero quelli, e cercando "12 marzo" non si troverebbe niente."""
    return {u: g for u, g in mappa.items() if g != mappa.get(DOPPIONI.get(u))}


@lru_cache(maxsize=64)
def installato(nome):
    from fontTools.ttLib import TTFont

    f = di_sistema().get(nome)
    if f is None:
        return None
    dati = f.read_bytes()
    try:
        t = TTFont(io.BytesIO(dati))
        tolte = t.getBestCmap().keys() - senza_doppioni(t.getBestCmap()).keys()
        if tolte:
            for tabella in t["cmap"].tables:
                for u in tolte:
                    getattr(tabella, "cmap", {}).pop(u, None)
            out = io.BytesIO()
            t.save(out)
            dati = out.getvalue()
    except Exception as e:
        print(f"Carattere {nome} usato com'è: {e}", file=sys.stderr)
    return pymupdf.Font(fontbuffer=dati)


@lru_cache(maxsize=16)
def incluso(flags):
    """Uno dei 12 caratteri di base che PyMuPDF ha già dentro."""
    famiglia = ("cour", "cobo", "coit", "cobi") if flags & FISSO else \
        ("tiro", "tibo", "tiit", "tibi") if flags & GRAZIE else ("helv", "hebo", "heit", "hebi")
    return pymupdf.Font(famiglia[bool(flags & GRASSETTO) + 2 * bool(flags & CORSIVO)])


def con_tabella(dati, glifi, nome):
    """(TrueType con la tabella lettera -> disegno, lettere che ci sono davvero).

    Molti programmi la tolgono: si ricostruisce da come il PDF usa le lettere.
    """
    from fontTools.ttLib import TTFont, newTable
    from fontTools.ttLib.tables._c_m_a_p import CmapSubtable

    t = TTFont(io.BytesIO(dati))
    ordine = t.getGlyphOrder()
    mappa = {}
    try:
        mappa = dict(t.getBestCmap() or {})
    except Exception:
        pass
    mappa.update({u: ordine[g] for u, g in glifi.items() if 0 < g < len(ordine)})
    mappa = senza_doppioni(mappa)
    # le lettere non usate nel documento spesso ci sono ma vuote
    piene = {u: g for u, g in mappa.items() if chr(u).isspace() or u in glifi
             or "glyf" in t and t["glyf"][g].numberOfContours != 0}
    sotto = CmapSubtable.newSubtable(12)
    sotto.platformID, sotto.platEncID, sotto.language, sotto.cmap = 3, 10, 0, piene
    sotto.format, sotto.reserved, sotto.length, sotto.nGroups = 12, 0, 0, 0
    t["cmap"] = newTable("cmap")
    t["cmap"].tableVersion, t["cmap"].tables = 0, [sotto]
    t["name"] = newTable("name")
    t["name"].names = []
    for n, valore in ((1, nome), (2, "Regular"), (4, nome), (6, nome)):
        t["name"].setName(valore, n, 3, 1, 0x409)
    out = io.BytesIO()
    t.save(out)
    return out.getvalue(), {chr(u) for u in piene}


class Caratteri:
    """I caratteri di un documento aperto."""

    def __init__(self, doc):
        self.doc = doc
        self.nostri = {}     # nome nel PDF -> (Carattere, stile originale) scritti da noi
        self.nel_pdf = {}    # (xref, lettere viste) -> Carattere

    def scegli(self, pagina, stile, testo):
        """Il Carattere migliore per scrivere 'testo' come 'stile' (nome, flags)."""
        nome, flags = stile
        if nome in self.nostri:
            carattere, (nome, flags) = self.nostri[nome]
            if carattere.ha(testo):
                return carattere
        carattere = self.del_pdf(self.doc[pagina.number], nome, testo)
        if carattere:
            return carattere
        k = chiave(nome)
        if "bold" in k or "black" in k:
            flags |= GRASSETTO
        if "italic" in k:
            flags |= CORSIVO
        prove = [(installato(k), True)]
        base = re.sub("bold|italic", "", k)
        stili = "bold" * bool(flags & GRASSETTO) + "italic" * bool(flags & CORSIVO)
        for _ in range(2):
            base = EQUIVALENTI.get(base)
            if base:
                prove.append((installato(base + stili), True))
        di_base = re.match("helvetica|arial|times|courier", k)
        prove.append((incluso(flags), bool(di_base)))
        prove += [(installato(r + s), False) for r in DI_RISERVA for s in dict.fromkeys((stili, ""))]
        for font, esatto in prove:
            if font is not None and Carattere(font, esatto).ha(testo):
                return self.nel_pdf.setdefault((id(font), esatto), Carattere(font, esatto))
        return None

    def del_pdf(self, pagina, nome, testo):
        """Il carattere incorporato nel PDF, se contiene tutte le lettere di 'testo'."""
        tutti = {f[0]: (f[1], senza_prefisso(f[3])) for f in pagina.get_fonts(full=True) if f[0]}
        uguali = {x: f for x, f in tutti.items() if f[1] == nome}
        if not uguali:  # il testo può riportare il nome scritto dentro il carattere, un po' diverso
            uguali = {x: f for x, f in tutti.items() if chiave(f[1]) == chiave(nome)}
        if len(uguali) != 1:  # due versioni ridotte con lo stesso nome: non si sa quale usa il testo
            return None
        (xref, (tipo, nome_nel_pdf)), = uguali.items()
        if tipo not in ("ttf", "otf", "cff"):
            return None
        try:
            dati = self.doc.extract_font(xref)[3]
            if tipo != "ttf":
                font = self.nel_pdf.get((xref, tipo))
                if font is None:
                    font = self.nel_pdf[xref, tipo] = Carattere(pymupdf.Font(fontbuffer=dati), True)
                return font if font.ha(testo) else None
            glifi = self.glifi(xref, nome, nome_nel_pdf, testo, pagina.number)
            k = (xref, frozenset(glifi))
            if k not in self.nel_pdf:
                nuovi, lettere = con_tabella(dati, glifi, nome)
                self.nel_pdf[k] = Carattere(pymupdf.Font(fontbuffer=nuovi), True, lettere)
            return self.nel_pdf[k] if self.nel_pdf[k].ha(testo) else None
        except Exception as e:  # carattere rovinato: se ne usa un altro
            print(f"Carattere {nome} non utilizzabile: {e}", file=sys.stderr)
            return None

    def glifi(self, xref, nome, nome_nel_pdf, testo, prima):
        """{lettera: numero del disegno} visti nel documento, cercando prima nella pagina 'prima'."""
        visti = {}
        mancano = {ord(c) for c in testo if not c.isspace()}
        fine = time.monotonic() + 2  # nei documenti enormi non si cerca all'infinito
        for n in sorted(range(self.doc.page_count), key=lambda n: abs(n - prima)):
            if n != prima and (mancano <= visti.keys() or time.monotonic() > fine):
                break
            stessi = [f[0] for f in self.doc.get_page_fonts(n, full=True)
                      if senza_prefisso(f[3]) == nome_nel_pdf]
            if set(stessi) != {xref}:
                continue
            for pezzo in self.doc[n].get_texttrace():
                if senza_prefisso(pezzo["font"]) == nome:
                    segni = [c[:2] for c in pezzo["chars"]]
                    for (lettera, glifo), (_, dopo) in zip(segni, segni[1:] + [(0, 0)]):
                        if glifo > 0 and dopo >= 0:  # -1 = continua una legatura: il disegno vale per due lettere
                            visti.setdefault(lettera, glifo)
        return visti


def alleggerisci(doc, primo_nuovo, lettere):
    """Toglie dai caratteri aggiunti da noi (xref da primo_nuovo in poi) le lettere mai usate."""
    from fontTools import subset
    from fontTools.ttLib import TTFont

    for xref in range(primo_nuovo, doc.xref_length()):
        tipo, valore = doc.xref_get_key(xref, "FontFile2")
        if tipo != "xref":
            continue
        try:
            file = int(valore.split()[0])
            dati = doc.xref_stream(file)
            if len(dati) < 60_000:
                continue
            t = TTFont(io.BytesIO(dati))
            scelte = subset.Options(retain_gids=True, notdef_outline=True, layout_features=[], hinting=False)
            s = subset.Subsetter(scelte)
            s.populate(unicodes=[ord(c) for c in lettere])
            s.subset(t)
            out = io.BytesIO()
            t.save(out)
            doc.update_stream(file, out.getvalue())
            doc.xref_set_key(file, "Length1", str(len(out.getvalue())))
        except Exception as e:  # resta intero: il PDF è solo più pesante
            print(f"Carattere non alleggerito: {e}", file=sys.stderr)
