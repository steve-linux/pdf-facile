"""Colori e carattere della finestra."""
import linux

BLU = "#2b6cb0"
BLU_SCURO = "#1f4f85"
SFONDO = "#f4f6f9"
RIQUADRO = "#ffffff"
RIQUADRO_SOPRA = "#e8f0fb"
GRIGIO = "#5f6b7a"
SPENTO = "#cbd2db"
if linux.QUI:
    FONT, FONT_FISSO = linux.carattere(), "monospace"
else:
    FONT, FONT_FISSO = "Segoe UI", "Consolas"
