"""Pagine intere da rimpicciolire, ingrandire e mettere su un foglio: per "Uniforma in A4" e "Più pagine per foglio".

La pagina diventa un disegno unico (un "Form XObject") che si mette dove si vuole: così anche le sfumature e i
motivi ripetuti cambiano misura insieme al resto, e il testo resta testo.
"""
import pymupdf

from comune import A4_CORTO, A4_LUNGO

# le misure esatte: quelle di comune.py sono arrotondate
CORTO, LUNGO = 595.276, 841.89


def misure_a4(larga, alta):
    """Il foglio nel verso di una pagina larga e alta così."""
    return (LUNGO, CORTO) if larga > alta else (CORTO, LUNGO)


def e_a4(larga, alta):
    return abs(min(larga, alta) - A4_CORTO) < 2 and abs(max(larga, alta) - A4_LUNGO) < 2


def ereditata(doc, xref, chiave):
    """Il valore di una pagina, anche quando è scritto una volta sola per tutto il gruppo. "null" se manca."""
    for _ in range(50):
        tipo, valore = doc.xref_get_key(xref, chiave)
        if tipo != "null":
            return valore
        tipo, padre = doc.xref_get_key(xref, "Parent")
        if tipo != "xref":
            break
        xref = int(padre.split()[0])
    return "null"


def in_disegno(doc, pagina):
    """(numero del disegno, matrice che lo porta nella pagina come la si vede, con lo zero in alto a sinistra)."""
    giro = pagina.rotation
    pagina.set_rotation(0)  # se la pagina è ruotata, PyMuPDF dimentica dove comincia il foglio
    vista = pagina.transformation_matrix
    pagina.set_rotation(giro)
    vista = vista * pagina.rotation_matrix
    r = pagina.rect * ~vista  # quello che sta fuori non si vedeva, e non deve ricomparire sul foglio
    risorse = ereditata(doc, pagina.xref, "Resources")
    contenuto = b"\n".join(doc.xref_stream(x) or b"" for x in pagina.get_contents())
    xref = doc.get_new_xref()
    doc.update_object(xref, f"<</Type/XObject/Subtype/Form/BBox[{r.x0:.4f} {r.y0:.4f} {r.x1:.4f} {r.y1:.4f}]"
                            f"/Resources {'<<>>' if risorse == 'null' else risorse}>>")
    doc.update_stream(xref, contenuto or b" ")
    return xref, vista


def disegna(doc, pagina, pezzi, altro=""):
    """La pagina mostra solo questi disegni: [(numero, matrice)], in coordinate del PDF. altro: comandi in più."""
    comandi = [f"q {' '.join(f'{v:.6f}' for v in m)} cm /P{i} Do Q" for i, (_, m) in enumerate(pezzi)]
    contenuto = doc.get_new_xref()
    doc.update_object(contenuto, "<<>>")
    doc.update_stream(contenuto, "\n".join([*comandi, altro]).encode())
    nomi = "".join(f"/P{i} {xref} 0 R" for i, (xref, _) in enumerate(pezzi))
    doc.xref_set_key(pagina.xref, "Resources", f"<</XObject<<{nomi}>>>>")
    doc.xref_set_key(pagina.xref, "Contents", f"{contenuto} 0 R")


def adatta(vista, misura, area, altezza, scala=None):
    """La matrice che centra una pagina di quella misura (larga, alta) nell'area di un foglio alto così.
    scala: di quanto ingrandirla; se manca riempie l'area."""
    area = pymupdf.Rect(area)
    s = scala or min(area.width / misura[0], area.height / misura[1])
    x = area.x0 + (area.width - misura[0] * s) / 2
    y = area.y0 + (area.height - misura[1] * s) / 2
    return vista * pymupdf.Matrix(s, 0, 0, -s, x, altezza - y)


def togli_struttura(doc):
    """L'elenco delle parti per i lettori di schermo parla delle pagine di prima: sbagliato è peggio che assente."""
    for chiave in ("StructTreeRoot", "MarkInfo"):
        doc.xref_set_key(doc.pdf_catalog(), chiave, "null")
