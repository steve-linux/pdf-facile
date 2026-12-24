"""Le pagine di un PDF in piccolo, per le schermate e per la pagina web."""
import pymupdf

from comune import apri_pdf
from lingua import t


class Pagine:
    """Le pagine di un PDF da mostrare in piccolo. Il file non viene mai modificato."""

    def __init__(self, file):
        self.file = file
        self.doc = apri_pdf(file)
        if not self.doc.page_count:
            self.doc.close()
            raise ValueError(t("il PDF non ha pagine", "the PDF has no pages"))
        self.misure = [self._misura(n) for n in range(self.doc.page_count)]

    def _misura(self, n):
        try:
            r = self.doc[n].rect
            if r.width > 0 and r.height > 0:
                return r.width, r.height
        except Exception:  # pagina rovinata: resta un foglio bianco
            pass
        return 595, 842

    def miniatura(self, n, lato):
        """La pagina n disegnata in un quadrato di 'lato' punti dello schermo."""
        larga, alta = self.misure[n]
        scala = lato / max(larga, alta)
        try:
            return self.doc[n].get_pixmap(matrix=pymupdf.Matrix(scala, scala), alpha=False)
        except Exception:
            bianca = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, max(round(larga * scala), 1),
                                                                 max(round(alta * scala), 1)), False)
            bianca.clear_with(255)
            return bianca

    def chiudi(self):
        self.doc.close()
