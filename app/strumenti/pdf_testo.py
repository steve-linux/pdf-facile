"""Salva in un file .txt il testo di PDF, scansioni e foto."""
import sys

import pymupdf

from comune import IMMAGINI, PDF, apri_come_pdf, nome_libero
from ocr import e_scansione, ocr, ocr_disponibile, sembra_testo
from strumenti import Strumento


def _da_leggere(pagina):
    """Scansioni e foto, ma anche pagine con le scritte trasformate in disegno."""
    return e_scansione(pagina) or (not pagina.get_text().strip() and bool(pagina.get_drawings()))


def _pezzi(pagina):
    """Pezzi di testo nell'ordine di lettura: (direzione, riga, inizio, fine, altezza, testo).

    'riga', 'inizio' e 'fine' sono misurati lungo la direzione della scritta,
    così il risultato è giusto anche per le pagine ruotate.
    """
    pezzi = []
    for blocco in pagina.get_text("dict", flags=pymupdf.TEXT_MEDIABOX_CLIP)["blocks"]:
        for linea in blocco.get("lines", []):
            dx, dy = linea["dir"]
            for sp in linea["spans"]:
                if not sp["text"].strip():
                    continue
                x, y = sp["origin"]
                x0, y0, x1, y1 = sp["bbox"]
                inizio = min(x0 * dx, x1 * dx) + min(y0 * dy, y1 * dy)
                fine = max(x0 * dx, x1 * dx) + max(y0 * dy, y1 * dy)
                pezzi.append(((round(dx, 1), round(dy, 1)), y * dx - x * dy, inizio, fine, sp["size"], sp["text"]))
    return pezzi


def _testo(pagina, da_ocr=False):
    """Testo della pagina: le celle di una riga restano sulla stessa riga,
    separate da una tabulazione; una riga vuota divide i paragrafi."""
    righe = []  # [direzione, posizione, testo, altezza]
    prec = None
    for pezzo in _pezzi(pagina):
        direzione, riga, inizio, fine, altezza, testo = pezzo
        if (prec and direzione == prec[0] and abs(riga - prec[1]) < altezza * 0.5
                and inizio > prec[3] - altezza * 0.5):
            spazio = inizio - prec[3]  # con l'OCR ogni pezzo è una parola intera
            if spazio > altezza * 1.2:
                righe[-1][2] = righe[-1][2].rstrip() + "\t" + testo.lstrip()
            elif (da_ocr or spazio > altezza * 0.15) and not righe[-1][2].endswith(" ") and not testo.startswith(" "):
                righe[-1][2] += " " + testo
            else:
                righe[-1][2] += testo
        else:
            righe.append([direzione, riga, testo, altezza])
        prec = pezzo
    if da_ocr and righe:  # toglie macchie e bordi della foto letti come segni o lettere enormi
        for r in righe:  # e i bordi letti come "|" accanto al testo
            r[2] = "\t".join(c for c in r[2].split("\t") if any(x.isalnum() or x in "€$£%+-–" for x in c))
        tipica = sorted(r[3] for r in righe)[len(righe) // 2]
        righe = [r for r in righe if r[2] and sembra_testo(r[2]) and r[3] <= tipica * 3]
    salti = [b[1] - a[1] if a[0] == b[0] else -1 for a, b in zip(righe, righe[1:])]
    normali = sorted(s for s in salti if s > 0)
    interlinea = normali[len(normali) // 2] if normali else 0
    uscita = []
    for r, salto in zip(righe, [0] + salti):
        if salto < 0 or salto > interlinea * 1.5:
            uscita.append("")
        uscita.append(r[2].strip())
    return "\n".join(uscita)


def esegui(file, opzioni, ctx):
    creati = []
    for i, f in enumerate(file):
        ctx.controlla()
        ctx.log(f"Leggo {f.name}")
        testi, lette, saltate = [], 0, []
        with apri_come_pdf(f) as doc:
            for n, pagina in enumerate(doc, 1):
                ctx.controlla()
                if not _da_leggere(pagina):
                    testi.append(_testo(pagina))
                elif ocr_disponibile():
                    ctx.log(f"   Pagina {n} di {doc.page_count}: leggo il testo con l'OCR...")
                    doc_ocr, pagina_ocr, _ = ocr(pagina)
                    testi.append(_testo(pagina_ocr, da_ocr=True))
                    doc_ocr.close()
                    lette += 1
                else:
                    saltate.append(str(n))
                ctx.avanzamento(i + n / doc.page_count, len(file))
        testo = "\n\n".join(t for t in testi if t.strip())
        if not testo:
            if saltate:
                raise ValueError("per leggerlo serve l'OCR, che non è installato. Rilancia l'installazione")
            raise ValueError("non ho trovato testo da leggere")
        if saltate:
            ctx.avviso(f"{f.name}: pagine {', '.join(saltate)} non lette, sono scansioni e l'OCR non è installato. "
                       "Rilancia l'installazione.")
        out = nome_libero(f.parent, f.stem, ".txt")
        # utf-8-sig: accenti ed euro giusti anche nelle versioni meno recenti di Blocco note e in Word
        out.write_text(testo + "\n", encoding="utf-8-sig", errors="replace")
        ctx.log(f"   Creato {out.name}")
        if lette:
            ctx.log("   Rileggi il testo: l'OCR può sbagliare qualche carattere.")
        creati.append(out)
    return creati


STRUMENTO = Strumento(
    nome="Foto e PDF in testo",
    descrizione="Ricava il testo da foto, scansioni e PDF e lo salva in un file .txt",
    estensioni=PDF | IMMAGINI,
    esegui=esegui,
    nota="Ottieni solo il testo, da aprire con "
         + ("Blocco note" if sys.platform == "win32" else "un editor di testo") + " e copiare dove vuoi. "
         "Foto e scansioni vengono lette con l'OCR: rileggi sempre il risultato.",
)
