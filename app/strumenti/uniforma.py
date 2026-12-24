"""Porta tutte le pagine di un PDF alla misura di un foglio A4."""
import re

import pymupdf
from pymupdf import mupdf

import fogli
from comune import PDF, apri_pdf, nome_libero
from lingua import Doppia, quante, t
from strumenti import Opzione, Strumento

INGRANDISCI = Doppia("Ingrandiscile", "Enlarge them")
LASCIA = Doppia("Lasciale della loro misura", "Keep their size")


def _sposta_note(doc, pagina, m):
    """Collegamenti, commenti e campi dei moduli seguono la pagina."""
    pdf = mupdf.pdf_document_from_fz_document(doc.this)
    note = mupdf.pdf_dict_gets(mupdf.pdf_lookup_page_obj(pdf, pagina.number), "Annots")

    def punti(elenco):
        for j in range(0, mupdf.pdf_array_len(elenco) - 1, 2):
            p = pymupdf.Point(*(mupdf.pdf_array_get_real(elenco, j + k) for k in (0, 1))) * m
            for k in (0, 1):
                mupdf.pdf_array_put(elenco, j + k, mupdf.pdf_new_real(p[k]))

    for i in range(mupdf.pdf_array_len(note)):
        nota = mupdf.pdf_array_get(note, i)
        for chiave in ("Rect", "QuadPoints", "Vertices", "L", "CL"):
            punti(mupdf.pdf_dict_gets(nota, chiave))
        tratti = mupdf.pdf_dict_gets(nota, "InkList")
        for j in range(mupdf.pdf_array_len(tratti)):
            punti(mupdf.pdf_array_get(tratti, j))
        aspetto = mupdf.pdf_dict_gets(nota, "DA")
        if mupdf.pdf_is_string(aspetto):  # quanto è grande la scritta di un campo
            nuovo = re.sub(r"([\d.]+)(\s+Tf)", lambda c: f"{float(c[1]) * m.a:.2f}{c[2]}", mupdf.pdf_to_text_string(aspetto))
            mupdf.pdf_dict_puts(nota, "DA", mupdf.pdf_new_text_string(nuovo))


def uniforma(doc, pagina, ingrandisci=True):
    """La pagina diventa A4, nel suo verso. False se lo era già."""
    if fogli.e_a4(pagina.rect.width, pagina.rect.height):
        return False
    giro = pagina.rotation
    pagina.set_rotation(0)
    misura = pagina.rect.width, pagina.rect.height
    larga, alta = fogli.misure_a4(*misura)
    disegno, vista = fogli.in_disegno(doc, pagina)
    scala = min(larga / misura[0], alta / misura[1])
    m = fogli.adatta(vista, misura, (0, 0, larga, alta), alta, scala if ingrandisci else min(scala, 1))
    fogli.disegna(doc, pagina, [(disegno, m)])
    _sposta_note(doc, pagina, m)
    for chiave in ("MediaBox", "CropBox"):
        doc.xref_set_key(pagina.xref, chiave, f"[0 0 {larga} {alta}]")
    for chiave in ("BleedBox", "TrimBox", "ArtBox", "UserUnit", "Thumb", "StructParents"):
        doc.xref_set_key(pagina.xref, chiave, "null")
    pagina.set_rotation(giro)
    return True


def esegui(file, opzioni, ctx):
    ingrandisci = opzioni["piccole"] == INGRANDISCI
    creati = []
    for i, f in enumerate(file):
        ctx.controlla()
        with apri_pdf(f) as doc:
            cambiate, totale = 0, doc.page_count
            for n in range(totale):
                ctx.controlla()
                cambiate += uniforma(doc, doc[n], ingrandisci)
                ctx.avanzamento(i + (n + 1) / totale, len(file))
            if not cambiate:
                ctx.log(t(f"{f.name}: le pagine sono già tutte A4", f"{f.name}: every page is already A4"))
                continue
            fogli.togli_struttura(doc)
            out = nome_libero(f.parent, f"{f.stem} (A4)", ".pdf")
            doc.save(out, garbage=3, deflate=True)
        ctx.log(t(f"{f.name}: portate in A4 {cambiate} pagine su {totale} -> {out.name}",
                  f"{f.name}: {cambiate} of {quante(totale, 'page')} changed to A4 -> {out.name}"))
        creati.append(out)
    return creati


STRUMENTO = Strumento(
    nome=Doppia("Uniforma in A4", "Make all pages A4"),
    descrizione=Doppia("Porta pagine di misure diverse tutte in A4", "Turns pages of different sizes into A4"),
    estensioni=PDF,
    esegui=esegui,
    opzioni=[Opzione("piccole", Doppia("Pagine più piccole di un A4", "Pages smaller than A4"), [INGRANDISCI, LASCIA], INGRANDISCI)],
    nota=Doppia("Utile con scansioni e foto di misure diverse. Le pagine non vengono tagliate né deformate: se le proporzioni "
                "sono diverse resta un po' di bianco ai lati.",
                "Useful with scans and photos of different sizes. Pages are never cut or stretched: if the proportions are "
                "different, some white is left at the sides."),
)
