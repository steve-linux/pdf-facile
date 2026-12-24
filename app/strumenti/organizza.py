"""Mette le pagine di un PDF in un altro ordine e toglie quelle che non servono."""
from comune import PDF, apri_pdf, nome_libero
from lingua import Doppia, quante, t
from strumenti import Strumento


def esegui(file, opzioni, ctx):
    """opzioni["pagine"]: gli indici, da 0, delle pagine che restano, nell'ordine voluto."""
    pagine = list(opzioni["pagine"])
    creati = []
    for i, f in enumerate(file):
        ctx.controlla()
        with apri_pdf(f) as doc:
            tolte = doc.page_count - len(pagine)
            doc.select(pagine)  # segnalibri e collegamenti seguono le loro pagine
            out = nome_libero(f.parent, t(f"{f.stem} (organizzato)", f"{f.stem} (organized)"), ".pdf")
            doc.save(out, garbage=3, deflate=True)
        ctx.log(t(f"{f.name}: {len(pagine)} pagine, {tolte} tolte -> {out.name}",
                  f"{f.name}: {quante(len(pagine), 'page')}, {tolte} removed -> {out.name}"))
        creati.append(out)
        ctx.avanzamento(i + 1, len(file))
    return creati


def schermata(app, padre, iniziali):
    from schermata_organizza import SchermataOrganizza

    return SchermataOrganizza(app, padre, iniziali)


STRUMENTO = Strumento(
    nome=Doppia("Organizza pagine", "Organize pages"),
    descrizione=Doppia("Sposta le pagine ed elimina quelle che non servono", "Moves pages and deletes the ones you don't need"),
    estensioni=PDF,
    esegui=esegui,
    schermata=schermata,
)
