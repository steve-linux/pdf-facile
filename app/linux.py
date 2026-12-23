"""Quello che su Linux va fatto in modo diverso: finestre per scegliere i file, voce nel menu, AppImage."""
import filecmp
import os
import shutil
import subprocess
import sys
import time
import tkinter as tk
from pathlib import Path

from lingua import attuale

QUI = sys.platform.startswith("linux")
NOME = "pdf-facile"
# Variabili che servono solo a PDF Facile: gli altri programmi non le devono ereditare
PROPRIE = ("APPDIR", "APPIMAGE", "ARGV0", "OWD", "TCL_LIBRARY", "TK_LIBRARY", "FONTCONFIG_FILE", "XLOCALEDIR",
           "APPIMAGE_EXTRACT_AND_RUN")
CARATTERI = ("Noto Sans", "Ubuntu", "Open Sans", "Cantarell", "DejaVu Sans", "Liberation Sans")
di_prima = {}


def prepara():
    """Nell'AppImage: usa i caratteri e la tastiera del sistema. Va chiamata prima di aprire la finestra."""
    if QUI and getattr(sys, "frozen", False):
        for nome, cartella in (("FONTCONFIG_FILE", "/etc/fonts/fonts.conf"),
                               ("XLOCALEDIR", "/usr/share/X11/locale")):
            if nome in os.environ:
                di_prima[nome] = os.environ[nome]
            elif Path(cartella).exists():
                os.environ[nome] = cartella


def carattere():
    """Un carattere leggibile tra quelli installati (con "sans-serif" il grassetto può uscire con le grazie)."""
    prepara()
    try:
        prova = tk.Tk(className=NOME)
    except tk.TclError:  # senza schermo
        return "sans-serif"
    try:
        prova.withdraw()
        ci_sono = set(prova.tk.splitlist(prova.tk.call("font", "families")))
    finally:
        prova.destroy()
    return next((c for c in CARATTERI if c in ci_sono), "sans-serif")


def ambiente():
    """Le variabili per avviare gli altri programmi: senza, userebbero le librerie dell'AppImage."""
    env = dict(os.environ)
    if getattr(sys, "frozen", False):
        for nome in PROPRIE:
            env.pop(nome, None)
        env.pop("LD_LIBRARY_PATH", None)
        if originale := env.pop("LD_LIBRARY_PATH_ORIG", None):
            env["LD_LIBRARY_PATH"] = originale
        env.update(di_prima)
    return env


def finestre_in_lingua(root):
    """I pulsanti delle finestre di Tk (Sì, No, Annulla) nella lingua del programma."""
    try:
        root.tk.eval(f"package require msgcat; ::msgcat::mclocale {attuale()}; "
                     "::msgcat::mcload [file join $::tk_library msgs]")
    except tk.TclError:
        pass


# ------------------------------------------------------------ scelta dei file
def con_maiuscole(tipi):
    """Su Linux "*.jpg" non trova "FOTO.JPG": aggiunge anche le maiuscole."""
    return [(nome, " ".join(dict.fromkeys(m for e in modelli.split() for m in (e, e.upper()))))
            for nome, modelli in tipi]


def _comando(titolo, tipi, cartella, piu_di_uno):
    """La finestra del sistema (KDE o GNOME e simili), se c'è: è quella che la persona conosce già."""
    kde = "KDE" in os.environ.get("XDG_CURRENT_DESKTOP", "").upper()
    for programma in ("kdialog", "zenity") if kde else ("zenity", "kdialog"):
        if not shutil.which(programma):
            continue
        if programma == "zenity":
            c = ["zenity", "--file-selection", f"--title={titolo}", "--separator=\n"]
            c += ["--directory"] if cartella else []
            c += ["--multiple"] if piu_di_uno else []
            return c + [f"--file-filter={nome} | {'*' if m == '*.*' else m}" for nome, m in tipi]
        c = ["kdialog", "--title", titolo]
        if cartella:
            return c + ["--getexistingdirectory", str(Path.home())]
        if piu_di_uno:
            c += ["--multiple", "--separate-output"]
        return c + ["--getopenfilename", str(Path.home()),
                    "\n".join(f"{'*' if m == '*.*' else m}|{nome}" for nome, m in tipi)]
    return None


def scegli(root, titolo, tipi=(), cartella=False, piu_di_uno=False):
    """Percorsi scelti ([] se si annulla), oppure None se manca la finestra del sistema."""
    comando = _comando(titolo, con_maiuscole(tipi), cartella, piu_di_uno)
    if comando is None:
        return None
    try:
        p = subprocess.Popen(comando, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=ambiente())
    except OSError:
        return None
    # intanto la finestra di PDF Facile si ridisegna, ma non risponde ai clic
    blocco = tk.Frame(root)
    blocco.place(x=0, y=0, width=1, height=1)
    try:
        root.update()
        blocco.grab_set()
        while p.poll() is None:
            root.update()
            time.sleep(0.02)
        blocco.destroy()
    except tk.TclError:  # PDF Facile è stato chiuso
        p.kill()
        p.communicate()
        return []
    uscita = p.communicate()[0]
    if p.returncode not in (0, 1):  # 1 = Annulla; il resto: non è riuscita ad aprirsi
        return None
    return [os.fsdecode(r) for r in uscita.split(b"\n") if r] if p.returncode == 0 else []


# ------------------------------------------------------------ voce nel menu
def _dati():
    base = os.environ.get("XDG_DATA_HOME", "")
    return Path(base) if os.path.isabs(base) else Path.home() / ".local/share"


def _posti():
    dati = _dati()
    return (dati / NOME / "PDF-Facile.AppImage", dati / "icons/hicolor/256x256/apps" / f"{NOME}.png",
            dati / "applications" / f"{NOME}.desktop")


def appimage():
    """Il file AppImage da cui è partito il programma, o None."""
    file = os.environ.get("APPIMAGE")
    return Path(file) if QUI and file and Path(file).is_file() else None


def stato_menu():
    """None (non è un'AppImage), "assente", "presente" o "altra" (nel menu c'è una versione diversa)."""
    questa = appimage()
    if questa is None:
        return None
    copia, _, voce = _posti()
    if not (copia.is_file() and voce.is_file()):
        return "assente"
    return "presente" if copia.samefile(questa) or filecmp.cmp(copia, questa, shallow=False) else "altra"


def _tra_virgolette(percorso):
    """Percorso come lo vuole la riga Exec dei file .desktop."""
    testo = str(percorso).replace("%", "%%")
    for c in '\\"`$':
        testo = testo.replace(c, "\\" + c)
    return '"' + testo.replace("\\", "\\\\") + '"'


def aggiungi_al_menu(icona):
    """Copia l'AppImage in un posto stabile e la mette nel menu, senza permessi di amministratore."""
    from PIL import Image

    copia, png, voce = _posti()
    for f in (copia, png, voce):
        f.parent.mkdir(parents=True, exist_ok=True)
    questa = appimage()
    if not (copia.exists() and copia.samefile(questa)):
        nuova = copia.with_suffix(".nuova")
        try:
            shutil.copyfile(questa, nuova)
            nuova.chmod(0o755)
            os.replace(nuova, copia)
        finally:
            nuova.unlink(missing_ok=True)
    with Image.open(icona) as im:
        im.save(png)
    voce.write_text(f"""[Desktop Entry]
Type=Application
Name=PDF Facile
Comment=PDF tools that stay on your computer
Comment[it]=Strumenti PDF che restano sul tuo computer
Exec={_tra_virgolette(copia)} %F
Icon={png}
Terminal=false
Categories=Office;
Keywords=pdf;merge;convert;word;excel;ocr;compress;
Keywords[it]=pdf;unisci;converti;word;excel;ocr;comprimi;
MimeType=application/pdf;
StartupWMClass=Pdf-facile
""", encoding="utf-8")
    _aggiorna_menu(voce.parent)


def togli_dal_menu():
    copia, png, voce = _posti()
    for f in (voce, png, copia):
        f.unlink(missing_ok=True)
    try:
        copia.parent.rmdir()
    except OSError:
        pass
    _aggiorna_menu(voce.parent)


def _aggiorna_menu(cartella):
    if shutil.which("update-desktop-database"):
        subprocess.run(["update-desktop-database", str(cartella)], env=ambiente(), check=False,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
