"""Aggiunge alle pagine testo, immagini, spunte e tratti di evidenziatore.

Serve anche a compilare i moduli che non hanno campi: si scrive sopra le righe.
"""
import io
from pathlib import Path

import pymupdf

from comune import PDF, apri_pdf, immagine_pronta, immagine_trasparente, metti_sopra, nome_libero
from lingua import Doppia, quante, t
from strumenti import Strumento
from strumenti.firma import COLORI

EVIDENZIATORI = {Doppia("Giallo", "Yellow"): (1, .93, .2), Doppia("Verde", "Green"): (.6, .95, .5),
                 Doppia("Rosa", "Pink"): (1, .65, .8), Doppia("Azzurro", "Light blue"): (.6, .85, 1)}
INTERLINEA, SOPRA = 1.2, .95  # in altezze del carattere
FORME = {"spunta": [(.08, .55), (.38, .86), (.92, .14)], "croce": [(.14, .14), (.86, .86), None, (.86, .14), (.14, .86)]}


def _testo(doc, testo, misura, colore):
    righe = testo.rstrip().expandtabs(4).split("\n")
    if not testo.strip():
        raise ValueError(t("scrivi il testo da mettere sulla pagina", "write the text to put on the page"))
    normale = pymupdf.Font("helv")
    fonti = [normale if all(normale.has_glyph(ord(c)) for c in r) else pymupdf.Font("cjk") for r in righe]
    larga = max(f.text_length(r, misura) for f, r in zip(fonti, righe))
    pagina = doc.new_page(width=larga + misura * .1, height=len(righe) * INTERLINEA * misura)
    penna = pymupdf.TextWriter(pagina.rect, color=colore)
    for i, (font, riga) in enumerate(zip(fonti, righe)):
        if riga.strip():
            penna.append((misura * .05, (i * INTERLINEA + SOPRA) * misura), riga, font=font, fontsize=misura)
    penna.write_text(pagina)
    doc.subset_fonts()


def _immagine(doc, file):
    im = immagine_trasparente(file)
    if im.getchannel("A").getextrema()[0] == 255:  # una foto: resta com'è, senza diventare più pesante
        dati, larga, alta = immagine_pronta(file)
    else:
        buf = io.BytesIO()
        im.save(buf, "PNG")
        dati, (larga, alta) = buf.getvalue(), im.size
    pagina = doc.new_page(width=larga, height=alta)
    pagina.insert_image(pagina.rect, stream=dati)


def _evidenzia(doc, colore):
    """Il colore si mescola con quello che c'è sotto, come un evidenziatore vero: le lettere restano nere."""
    pagina = doc.new_page(width=100, height=100)
    pagina.draw_rect(pagina.rect, color=None, fill=colore)
    doc.xref_set_key(pagina.xref, "Resources", "<</ExtGState<</Mescola<</Type/ExtGState/BM/Multiply>>>>>>")
    contenuto = pagina.get_contents()[0]
    doc.update_stream(contenuto, b"/Mescola gs\n" + doc.xref_stream(contenuto))


def _forma(doc, quale, colore):
    pagina = doc.new_page(width=100, height=100)
    disegno = pagina.new_shape()
    tratto = []
    for p in [*FORME[quale], None]:
        if p:
            tratto.append(pymupdf.Point(p) * 100)
        else:
            disegno.draw_polyline(tratto)
            disegno.finish(color=colore, width=11, lineCap=1, lineJoin=1, closePath=False)
            tratto = []
    disegno.commit()


def crea(segno):
    """Il segno da solo, in un PDF di una pagina. segno: {"tipo": "testo", "testo", "misura" in punti, "colore"},
    {"tipo": "immagine", "file"}, {"tipo": "evidenzia", "colore"} o {"tipo": "spunta" oppure "croce", "colore"}."""
    doc = pymupdf.open()
    tipo = segno["tipo"]
    if tipo == "testo":
        _testo(doc, segno["testo"], segno["misura"], COLORI[segno["colore"]])
    elif tipo == "immagine":
        _immagine(doc, Path(segno["file"]))
    elif tipo == "evidenzia":
        _evidenzia(doc, EVIDENZIATORI[segno["colore"]])
    else:
        _forma(doc, tipo, COLORI[segno["colore"]])
    return doc


def immagine(segno, scala):
    """(PNG trasparente, larghezza e altezza del segno in punti): per vederlo sulla pagina.
    scala: quanti punti dello schermo per ogni punto del segno; per le immagini, quanto è largo sullo schermo."""
    with crea(segno) as doc:
        r = doc[0].rect
        if segno["tipo"] == "immagine":
            scala /= r.width
        return doc[0].get_pixmap(matrix=pymupdf.Matrix(scala, scala), alpha=True).tobytes("png"), r.width, r.height


def esegui(file, opzioni, ctx):
    """opzioni["posti"]: cosa va dove, ognuno {"segno": come lo vuole crea(), "pagina": da 0,
    "area": [x0, y0, x1, y1] in parti della pagina come la si vede}. Gli evidenziatori vanno per primi, sotto il resto."""
    creati = []
    posti = sorted(opzioni["posti"], key=lambda p: p["segno"]["tipo"] != "evidenzia")
    for i, f in enumerate(file):
        ctx.controlla()
        with apri_pdf(f) as doc:
            pronti = {}
            try:
                for n, posto in enumerate(posti):
                    chiave = tuple(sorted(posto["segno"].items()))
                    if chiave not in pronti:  # lo stesso segno più volte entra nel file una volta sola
                        pronti[chiave] = crea(posto["segno"])
                    pagina = doc[posto["pagina"]]
                    larga, alta = pagina.rect.width, pagina.rect.height
                    x0, y0, x1, y1 = posto["area"]
                    metti_sopra(pagina, (x0 * larga, y0 * alta, x1 * larga, y1 * alta), pronti[chiave],
                                riempi=posto["segno"]["tipo"] == "evidenzia")
                    ctx.avanzamento(n + 1, len(posti) + 1)
            finally:
                for s in pronti.values():
                    s.close()
            out = nome_libero(f.parent, t(f"{f.stem} (con aggiunte)", f"{f.stem} (with additions)"), ".pdf")
            doc.save(out, garbage=3, deflate=True)
        ctx.log(t(f"{f.name}: aggiunte {len(posti)} cose -> {out.name}",
                  f"{f.name}: added {quante(len(posti), 'item')} -> {out.name}"))
        creati.append(out)
        ctx.avanzamento(i + 1, len(file))
    return creati


def schermata(app, padre, iniziali):
    from schermata_aggiungi import SchermataAggiungi

    return SchermataAggiungi(app, padre, iniziali)


STRUMENTO = Strumento(
    nome=Doppia("Aggiungi testo e immagini", "Add text and images"),
    descrizione=Doppia("Scrive sulla pagina, evidenzia e mette spunte", "Writes on the page, highlights and adds ticks"),
    estensioni=PDF,
    esegui=esegui,
    schermata=schermata,
)
