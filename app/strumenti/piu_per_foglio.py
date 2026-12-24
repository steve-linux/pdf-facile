"""Mette 2 o 4 pagine su ogni foglio A4, per stampare risparmiando carta."""
import fogli
from comune import PDF, apri_pdf, nome_libero
from lingua import Doppia, quante, t
from strumenti import Opzione, Strumento

QUANTE = {Doppia("2 pagine", "2 pages"): 2, Doppia("4 pagine", "4 pages"): 4}
SENZA = Doppia("Senza bordo", "No border")
CON = Doppia("Con un bordo sottile", "Thin border")
MARGINE = 14  # le stampanti non arrivano fino all'orlo del foglio
SPAZIO = 12   # tra una pagina e l'altra


def posti(quante_pagine, verticali):
    """(larga, alta, [aree]) del foglio, per pagine quasi tutte verticali od orizzontali."""
    if quante_pagine == 2:
        colonne, righe = (2, 1) if verticali else (1, 2)
        larga, alta = (fogli.LUNGO, fogli.CORTO) if verticali else (fogli.CORTO, fogli.LUNGO)
    else:
        colonne = righe = 2
        larga, alta = (fogli.CORTO, fogli.LUNGO) if verticali else (fogli.LUNGO, fogli.CORTO)
    w = (larga - 2 * MARGINE - (colonne - 1) * SPAZIO) / colonne
    h = (alta - 2 * MARGINE - (righe - 1) * SPAZIO) / righe
    aree = [(x, y, x + w, y + h) for y in (MARGINE + r * (h + SPAZIO) for r in range(righe))
            for x in (MARGINE + c * (w + SPAZIO) for c in range(colonne))]
    return larga, alta, aree


def _cornice(area, misura, altezza):
    """I comandi per disegnare il bordo della pagina rimpicciolita."""
    s = min((area[2] - area[0]) / misura[0], (area[3] - area[1]) / misura[1])
    w, h = misura[0] * s, misura[1] * s
    x, y = (area[0] + area[2] - w) / 2, altezza - (area[1] + area[3] + h) / 2
    return f"q 0.5 w 0.6 G {x:.3f} {y:.3f} {w:.3f} {h:.3f} re S Q"


def impagina(doc, insieme, bordo, ctx):
    """Le pagine del documento diventano fogli, ognuno con 'insieme' pagine."""
    doc.bake()  # commenti e campi compilati si stampano come il resto
    indice = doc.get_toc()
    doc.set_toc([])
    totale = doc.page_count
    pagine = []
    for n in range(totale):
        ctx.controlla()
        pagina = doc[n]
        pagine.append((*fogli.in_disegno(doc, pagina), (pagina.rect.width, pagina.rect.height)))
        ctx.avanzamento((n + 1) / totale, 2)
    verticali = sum(larga <= alta for _, _, (larga, alta) in pagine) * 2 >= totale
    larga, alta, aree = posti(insieme, verticali)
    for primo in range(0, totale, insieme):
        ctx.controlla()
        qui = list(zip(pagine[primo:primo + insieme], aree))
        fogli.disegna(doc, doc.new_page(width=larga, height=alta),
                      [(d, fogli.adatta(vista, misura, area, alta)) for (d, vista, misura), area in qui],
                      "\n".join(_cornice(area, misura, alta) for (_, _, misura), area in qui) if bordo else "")
        ctx.avanzamento(1 + (primo + insieme) / (totale + insieme), 2)
    # quello che parla delle vecchie pagine se ne va con loro, altrimenti resterebbero nascoste nel file
    fogli.togli_struttura(doc)
    for chiave in ("OpenAction", "PageLabels", "Dests", "Names", "Threads", "AcroForm"):
        doc.xref_set_key(doc.pdf_catalog(), chiave, "null")
    doc.select(range(totale, doc.page_count))
    if indice:
        doc.set_toc([[livello, titolo, max(pagina - 1, 0) // insieme + 1] for livello, titolo, pagina, *_ in indice])


def esegui(file, opzioni, ctx):
    insieme = QUANTE[opzioni["quante"]]
    creati = []
    for i, f in enumerate(file):
        ctx.controlla()
        with apri_pdf(f) as doc:
            prima = doc.page_count
            impagina(doc, insieme, opzioni["bordo"] == CON, ctx)
            out = nome_libero(f.parent, t(f"{f.stem} ({insieme} per foglio)", f"{f.stem} ({insieme} per sheet)"), ".pdf")
            doc.save(out, garbage=3, deflate=True)
            dopo = doc.page_count
        ctx.log(t(f"{f.name}: {prima} {'pagina' if prima == 1 else 'pagine'} su {dopo} {'foglio' if dopo == 1 else 'fogli'} -> {out.name}",
                  f"{f.name}: {quante(prima, 'page')} on {quante(dopo, 'sheet')} -> {out.name}"))
        creati.append(out)
        ctx.avanzamento(i + 1, len(file))
    return creati


STRUMENTO = Strumento(
    nome=Doppia("Più pagine per foglio", "Pages per sheet"),
    descrizione=Doppia("Mette 2 o 4 pagine su un A4, per risparmiare carta", "Puts 2 or 4 pages on one A4, to save paper"),
    estensioni=PDF,
    esegui=esegui,
    opzioni=[
        Opzione("quante", Doppia("Su ogni foglio", "On each sheet"), list(QUANTE), "2 pagine"),
        Opzione("bordo", Doppia("Attorno alle pagine", "Around the pages"), [SENZA, CON], SENZA),
    ],
    nota=Doppia("Le pagine vanno da sinistra a destra e dall'alto in basso. Quando stampi scegli il formato A4.",
                "Pages go from left to right and from top to bottom. When you print, choose A4 paper."),
)
