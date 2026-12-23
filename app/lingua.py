"""La lingua del programma: italiano o inglese.

Ogni scritta sta nel codice nelle due lingue, una accanto all'altra:

    t("Avvia", "Start")                         quando la scritta si usa subito
    Doppia("Unisci PDF", "Merge PDF")           quando si prepara una volta sola (nomi, opzioni);
                                                poi mostra(...) la dà nella lingua giusta

Una Doppia vale come la sua scritta italiana: è quella che gli strumenti ricevono come opzione scelta,
qualunque sia la lingua. All'inizio la lingua è quella del sistema; se si cambia, la scelta resta.
"""
import os
import sys
from pathlib import Path

LINGUE = {"it": "Italiano", "en": "English"}


class Doppia(str):
    """Una scritta italiana che porta con sé quella inglese."""

    def __new__(cls, italiano, inglese):
        testo = super().__new__(cls, italiano)
        testo.inglese = inglese
        return testo


def t(italiano, inglese):
    return inglese if _attuale == "en" else italiano


def mostra(testo):
    return t(str(testo), getattr(testo, "inglese", testo))


def quante(n, cosa):
    """Plurale inglese: '1 page', '3 pages'."""
    return f"{n} {cosa}{'' if n == 1 else 's'}"


def attuale():
    return _attuale


def altra():
    return "it" if _attuale == "en" else "en"


def imposta(lingua, ricorda=False):
    global _attuale
    _attuale = lingua
    if ricorda:
        try:
            _file().parent.mkdir(parents=True, exist_ok=True)
            _file().write_text(lingua, encoding="utf-8")
        except OSError as e:  # vale comunque finché il programma è aperto
            print(f"Lingua non salvata: {e}", file=sys.stderr)


def _file():
    """Fuori dalla cartella del programma, che cambia a ogni aggiornamento."""
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA") or Path.home()) / "PDF Facile" / "lingua.txt"
    base = os.environ.get("XDG_CONFIG_HOME", "")
    return (Path(base) if os.path.isabs(base) else Path.home() / ".config") / "pdf-facile" / "lingua.txt"


def del_sistema():
    """Italiano se il sistema è in italiano (o non dice niente), altrimenti inglese."""
    if sys.platform == "win32":
        import ctypes

        return "it" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x10 else "en"
    locale = next((v for n in ("LC_ALL", "LC_MESSAGES", "LANG") if (v := os.environ.get(n))), "C")
    if locale.split(".")[0] in ("C", "POSIX"):
        return "it"
    return "it" if (os.environ.get("LANGUAGE") or locale).lower().startswith("it") else "en"


def iniziale():
    try:
        scelta = _file().read_text(encoding="utf-8").strip()
    except (OSError, ValueError, RuntimeError):
        scelta = ""
    return scelta if scelta in LINGUE else del_sistema()


_attuale = iniziale()
