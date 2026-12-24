"""Pulisci dati nascosti: toglie da un PDF quello che non si vede sulla pagina ma parla di chi l'ha fatto.

Autore e altre proprietà, commenti, allegati, posizione e data delle foto, versioni precedenti del documento.
Quello che si legge sulla pagina non cambia: per cancellarne una parte c'è "Oscura dati riservati".
"""
import re
import zlib

import pymupdf
from PIL import Image, ImageDraw
from pymupdf import mupdf

from comune import PDF, apri_pdf, nome_libero
from lingua import Doppia, quante, t
from strumenti import Opzione, Strumento

TUTTI = Doppia("Togli tutti i commenti", "Remove all comments")
SOLO_NOTE = Doppia("Togli le note, lascia i segni", "Remove notes, keep marks")

RESTANO = {"Link", "Widget", "Watermark", "PrinterMark", "TrapNet"}
SENZA_DISEGNO = {"Text", "Popup", "FileAttachment", "Sound", "Movie", "Screen", "RichMedia", "3D", "Redact"}
SCRITTE = {"FreeText", "Ink", "Stamp"}  # a volte sono una firma o una risposta, e non un commento


def _togli(doc, xref, percorso):
    """Toglie una voce anche se per arrivarci si passa da altri oggetti. True se c'era."""
    *prima, ultima = percorso.split("/")
    qui = []
    for chiave in prima:
        tipo, valore = doc.xref_get_key(xref, "/".join([*qui, chiave]))
        if tipo == "xref":
            xref, qui = int(valore.split()[0]), []
        elif tipo == "dict":
            qui.append(chiave)
        else:
            return False
    chiave = "/".join([*qui, ultima])
    if doc.xref_get_key(xref, chiave)[0] == "null":
        return False
    doc.xref_set_key(xref, chiave, "null")
    return True


def proprieta(doc):
    """Quali proprietà del documento ci sono, come si chiamano a schermo."""
    dati = doc.metadata or {}
    nomi = [(("author",), t("autore", "author")), (("title",), t("titolo", "title")), (("subject",), t("argomento", "subject")),
            (("keywords",), t("parole chiave", "keywords")), (("creator", "producer"), t("programma usato", "program used")),
            (("creationDate", "modDate"), t("date", "dates"))]
    trovate = [nome for chiavi, nome in nomi if any(dati.get(c) for c in chiavi)]
    if not trovate and (doc.xref_get_key(-1, "Info")[0] != "null" or doc.get_xml_metadata()):
        trovate = [t("proprietà del documento", "document properties")]
    return trovate


def _senza_dati(jpeg):
    """La foto senza posizione, data, telefono e commenti. I punti dell'immagine restano gli stessi."""
    fuori, i = [jpeg[:2]], 2
    while i + 4 <= len(jpeg) and jpeg[i] == 0xFF and jpeg[i + 1] != 0xDA:
        if jpeg[i + 1] == 0xFF:  # riempitivo
            i += 1
            continue
        lungo = 2 + int.from_bytes(jpeg[i + 2:i + 4], "big")
        tipo, pezzo = jpeg[i + 1], jpeg[i:i + lungo]
        # restano: JFIF, colori (ICC) e Adobe, che servono per vedere la foto com'è
        if not (0xE0 <= tipo <= 0xEF or tipo == 0xFE) or tipo in (0xE0, 0xEE) or pezzo[4:15] == b"ICC_PROFILE":
            fuori.append(pezzo)
        i += lungo
    return b"".join(fuori) + jpeg[i:]


def _pulisci_foto(doc, xref):
    """True se nella foto c'erano dati nascosti."""
    filtro = doc.xref_get_key(xref, "Filter")[1].strip("[] ").split("/")[1:]
    filtro = [v.strip() for v in filtro]
    if filtro not in (["DCTDecode"], ["FlateDecode", "DCTDecode"]):
        return False
    prima = doc.xref_stream_raw(xref)
    try:
        if len(filtro) == 2:
            prima = zlib.decompress(prima)
        if prima[:2] != b"\xff\xd8":
            return False
        dopo = _senza_dati(prima)
    except zlib.error:
        return False
    if len(dopo) == len(prima):
        return False
    doc.update_stream(xref, dopo, compress=False)
    doc.xref_set_key(xref, "Filter", "/DCTDecode")
    if len(filtro) == 2:
        doc.xref_set_key(xref, "DecodeParms", "null")
    return True


def _togli_commenti(doc, tutti):
    """(commenti tolti, quanti erano scritte o firme, collegamenti a file del computer, True se restano dei segni)"""
    pdf = mupdf.pdf_document_from_fz_document(doc.this)
    commenti = scritte = collegamenti = 0
    segni = False
    for n in range(doc.page_count):
        note = mupdf.pdf_dict_gets(mupdf.pdf_lookup_page_obj(pdf, n), "Annots")
        for i in reversed(range(mupdf.pdf_array_len(note))):
            nota = mupdf.pdf_array_get(note, i)
            tipo = mupdf.pdf_to_name(mupdf.pdf_dict_gets(nota, "Subtype"))
            if tipo == "Link":
                azione = mupdf.pdf_dict_gets(nota, "A")
                verbo = mupdf.pdf_to_name(mupdf.pdf_dict_gets(azione, "S"))
                dove = mupdf.pdf_to_text_string(mupdf.pdf_dict_gets(azione, "URI")) if verbo == "URI" else ""
                if verbo in ("Launch", "GoToR", "GoToE") or dove.lower().startswith("file:"):
                    mupdf.pdf_array_delete(note, i)
                    collegamenti += 1
            elif tipo not in RESTANO:
                if tutti or tipo in SENZA_DISEGNO:
                    mupdf.pdf_array_delete(note, i)
                    commenti += tipo != "Popup"
                    scritte += tipo in SCRITTE
                else:
                    segni = True
    return commenti, scritte, collegamenti, segni


def _nascosto_ai_lati(doc):
    """Le pagine ritagliate dove, oltre il taglio, c'è ancora qualcosa."""
    trovate = []
    with pymupdf.open("pdf", doc.tobytes()) as copia:
        for pagina in copia:
            intera, vista = pagina.mediabox, pagina.cropbox
            if intera.width - vista.width < 2 and intera.height - vista.height < 2:
                continue
            pagina.set_rotation(0)
            dentro = pagina.rect * ~pagina.transformation_matrix
            copia.xref_set_key(pagina.xref, "CropBox", copia.xref_get_key(pagina.xref, "MediaBox")[1]
                               if copia.xref_get_key(pagina.xref, "MediaBox")[0] == "array"
                               else "[{} {} {} {}]".format(*intera))
            pagina = copia.reload_page(pagina)
            scala = pymupdf.Matrix(*[500 / max(pagina.rect.width, pagina.rect.height)] * 2)
            pix = pagina.get_pixmap(matrix=scala, colorspace=pymupdf.csGRAY, alpha=False)
            im = Image.frombytes("L", (pix.width, pix.height), pix.samples)
            taglio = dentro * pagina.transformation_matrix * scala + (-2, -2, 2, 2)
            ImageDraw.Draw(im).rectangle(tuple(taglio), fill=255)
            if im.getextrema()[0] < 245:
                trovate.append(pagina.number + 1)
    return trovate


def _salvato_piu_volte(file):
    """True se in fondo al file sono state aggiunte delle modifiche: prima c'è ancora com'era il documento."""
    return len(re.findall(rb"startxref\s+[1-9]", file.read_bytes())) > 1


def pulisci(doc, file, tutti=True):
    """(quello che è stato tolto, avvisi)"""
    radice = doc.pdf_catalog()
    tolto, avvisi = [], []
    trovate = proprieta(doc)
    if trovate:
        tolto.append(", ".join(trovate))
    allegati = doc.embfile_count()
    lati = _nascosto_ai_lati(doc)

    commenti, scritte, collegamenti, segni = _togli_commenti(doc, tutti)
    if segni:
        doc.bake(annots=True, widgets=False)  # restano sulla pagina, senza il nome di chi li ha fatti
    if commenti:
        tolto.append(t(f"{commenti} {'commento' if commenti == 1 else 'commenti'}", quante(commenti, "comment")))
    if segni:
        tolto.append(t("nomi e testi nascosti nei segni sulle pagine", "names and hidden text in the marks on the pages"))

    # anche le singole parti del file possono avere proprietà, allegati e dati del programma che le ha fatte
    foto, firmato = 0, False
    for x in range(1, doc.xref_length()):
        try:
            chiavi = set(doc.xref_get_keys(x))
            for chiave in chiavi & {"PieceInfo", "LastModified", "AF", "Metadata", "Thumb"}:
                doc.xref_set_key(x, chiave, "null")
            if "Subtype" in chiavi and doc.xref_get_key(x, "Subtype")[1] == "/Image":
                foto += _pulisci_foto(doc, x)
            elif "Type" in chiavi and doc.xref_get_key(x, "Type")[1] == "/Metadata":
                doc.update_stream(x, b" ")
            elif "FT" in chiavi and doc.xref_get_key(x, "FT")[1] == "/Sig" and "V" in chiavi:
                doc.xref_set_key(x, "V", "null")
                firmato = True
        except Exception:  # un oggetto rovinato: il salvataggio lo lascia fuori
            continue
    for percorso in ("Names/EmbeddedFiles", "Collection", "Perms", "DSS", "AcroForm/SigFlags", "SpiderInfo"):
        _togli(doc, radice, percorso)
    if any(p.first_widget for p in doc):
        _togli(doc, radice, "AcroForm/XFA")  # la seconda copia di quello che c'è scritto nei campi
    doc.set_metadata({})
    if allegati:
        tolto.append(t(f"{allegati} {'allegato' if allegati == 1 else 'allegati'}", quante(allegati, "attachment")))
    if foto:
        tolto.append(t(f"dati nascosti di {foto} foto (come luogo, data e telefono)",
                       f"hidden data in {quante(foto, 'photo')} (such as place, date and phone)"))
    if collegamenti:
        tolto.append(t(f"{collegamenti} {'collegamento' if collegamenti == 1 else 'collegamenti'} a file del computer",
                       f"{quante(collegamenti, 'link')} to files on the computer"))
    if _salvato_piu_volte(file):
        tolto.append(t("versioni precedenti del documento", "earlier versions of the document"))

    if scritte:
        quali = t("c'è una scritta, un disegno o un timbro" if scritte == 1 else f"ci sono {scritte} scritte, disegni o timbri",
                  "is a text, drawing or stamp" if scritte == 1 else f"are {scritte} texts, drawings or stamps")
        avvisi.append(t(f"Tra i commenti tolti {quali}: controlla che non manchi una firma. Per tenerli scegli \"{SOLO_NOTE}\".",
                        f"Among the removed comments there {quali}: check that no signature is missing. "
                        f"To keep them choose \"{SOLO_NOTE.inglese}\"."))
    if firmato:
        tolto.append(t("firma digitale", "digital signature"))
        avvisi.append(t("Il PDF aveva una firma digitale: nella copia non c'è più, perché contiene il nome di chi firma.",
                        "The PDF had a digital signature: it's not in the copy, because it holds the signer's name."))
    if lati:
        avvisi.append(t(f"Nelle pagine ritagliate ({', '.join(map(str, lati[:8]))}{'...' if len(lati) > 8 else ''}) c'è ancora qualcosa oltre il taglio: "
                        "non l'ho tolto. Se è riservato, usa \"PDF in immagini\" e poi \"Immagini in PDF\".",
                        f"The cropped pages ({', '.join(map(str, lati[:8]))}{'...' if len(lati) > 8 else ''}) still have something beyond the crop: "
                        "I didn't remove it. If it's private, use \"PDF to images\" and then \"Images to PDF\"."))
    if any(not v["on"] for v in doc.get_ocgs().values()):
        avvisi.append(t("Il PDF ha dei livelli spenti: non si vedono, ma ci sono ancora.",
                        "The PDF has layers that are switched off: you can't see them, but they're still there."))
    return tolto, avvisi


def esegui(file, opzioni, ctx):
    creati = []
    for i, f in enumerate(file):
        ctx.controlla()
        with apri_pdf(f) as doc:
            tolto, avvisi = pulisci(doc, f, opzioni["commenti"] == TUTTI)
            for a in avvisi:
                ctx.avviso(f"{f.name}: {a}" if len(file) > 1 else a)
            if tolto:
                out = nome_libero(f.parent, t(f"{f.stem} (pulito)", f"{f.stem} (clean)"), ".pdf")
                doc.save(out, garbage=4, deflate=True)
                creati.append(out)
                ctx.log(t(f"{f.name}: tolti {'; '.join(tolto)} -> {out.name}", f"{f.name}: removed {'; '.join(tolto)} -> {out.name}"))
            else:
                ctx.log(t(f"{f.name}: non ho trovato dati nascosti", f"{f.name}: I found no hidden data"))
        ctx.avanzamento(i + 1, len(file))
    return creati


STRUMENTO = Strumento(
    nome=Doppia("Pulisci dati nascosti", "Remove hidden data"),
    descrizione=Doppia("Toglie autore, commenti e allegati prima di inviare", "Removes author, comments and attachments"),
    estensioni=PDF,
    esegui=esegui,
    opzioni=[Opzione("commenti", Doppia("Commenti", "Comments"), [TUTTI, SOLO_NOTE], TUTTI,
                     Doppia("I segni sono evidenziazioni, scritte, disegni e timbri aggiunti sulla pagina.",
                            "Marks are highlights, text, drawings and stamps added to the page."))],
    nota=Doppia("Toglie anche luogo e data dalle foto e le versioni precedenti del documento. Quello che si legge sulla pagina resta: "
                "per cancellare un nome o un numero usa \"Oscura dati riservati\".",
                "It also removes place and date from photos and earlier versions of the document. What you read on the page stays: "
                "to delete a name or a number use \"Redact private data\"."),
)
