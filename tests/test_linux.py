"""Le parti che servono solo su Linux: finestre di scelta, voce nel menu, avvio di altri programmi."""
import os
import stat
import sys
import tkinter as tk

import pytest

import app as modulo
import linux

pytestmark = pytest.mark.skipif(not linux.QUI, reason="solo per Linux")


@pytest.fixture
def casa(tmp_path, monkeypatch):
    """Una cartella personale vuota e una finta AppImage scaricata."""
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "dati di prova"))
    scaricata = tmp_path / "Scaricati" / "PDF-Facile-x86_64.AppImage"
    scaricata.parent.mkdir()
    scaricata.write_bytes(b"versione 1")
    monkeypatch.setenv("APPIMAGE", str(scaricata))
    return tmp_path


def programma(cartella, nome, righe):
    f = cartella / nome
    f.write_text("#!/bin/sh\n" + righe)
    f.chmod(0o755)


@pytest.fixture
def root():
    try:
        r = tk.Tk()
    except tk.TclError:
        pytest.skip("nessuno schermo disponibile")
    yield r
    r.destroy()


def test_menu_aggiungi_aggiorna_togli(casa, monkeypatch):
    assert linux.stato_menu() == "assente"
    linux.aggiungi_al_menu(modulo.ICONA)
    copia, png, voce = linux._posti()
    assert copia.read_bytes() == b"versione 1" and copia.stat().st_mode & stat.S_IXUSR
    assert f'Exec="{copia}" %F' in voce.read_text(encoding="utf-8") and png.is_file()
    assert linux.stato_menu() == "presente"

    linux.appimage().write_bytes(b"versione 2")
    assert linux.stato_menu() == "altra"
    linux.aggiungi_al_menu(modulo.ICONA)
    assert copia.read_bytes() == b"versione 2" and linux.stato_menu() == "presente"

    monkeypatch.setenv("APPIMAGE", str(copia))  # aperto dal menu
    linux.aggiungi_al_menu(modulo.ICONA)
    assert copia.read_bytes() == b"versione 2"
    linux.togli_dal_menu()
    assert not any(f.exists() for f in (copia, png, voce, copia.parent))
    assert (casa / "Scaricati" / "PDF-Facile-x86_64.AppImage").exists()


def test_niente_menu_fuori_dall_appimage(monkeypatch):
    monkeypatch.delenv("APPIMAGE", raising=False)
    assert linux.stato_menu() is None


def test_gli_altri_programmi_non_usano_le_nostre_librerie(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setenv("LD_LIBRARY_PATH", "/tmp/.mount_PDF/programma")
    monkeypatch.setenv("APPDIR", "/tmp/.mount_PDF")
    monkeypatch.delenv("LD_LIBRARY_PATH_ORIG", raising=False)
    assert "LD_LIBRARY_PATH" not in linux.ambiente() and "APPDIR" not in linux.ambiente()
    monkeypatch.setenv("LD_LIBRARY_PATH_ORIG", "/opt/mie")
    assert linux.ambiente()["LD_LIBRARY_PATH"] == "/opt/mie"


@pytest.mark.parametrize("nome, scrivania", [("zenity", "GNOME"), ("kdialog", "KDE")])
def test_scelta_dei_file(root, tmp_path, monkeypatch, nome, scrivania):
    programma(tmp_path, nome, f'printf "%s\\n" "$@" > {tmp_path}/argomenti\nprintf "/a/uno è.pdf\\n/a/DUE.PDF\\n"\n')
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", scrivania)
    scelti = linux.scegli(root, "Scegli", [("PDF", "*.pdf"), ("Tutti i file", "*.*")], piu_di_uno=True)
    assert scelti == ["/a/uno è.pdf", "/a/DUE.PDF"]
    argomenti = (tmp_path / "argomenti").read_text()
    assert "*.pdf *.PDF" in argomenti and "*.*" not in argomenti


def test_scelta_annullata_o_non_riuscita(root, tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "GNOME")
    programma(tmp_path, "zenity", "exit 1\n")
    assert linux.scegli(root, "Scegli", cartella=True) == []
    programma(tmp_path, "zenity", "exit 255\n")
    assert linux.scegli(root, "Scegli", cartella=True) is None
    monkeypatch.setattr(linux.shutil, "which", lambda c: None)
    assert linux.scegli(root, "Scegli") is None


def test_chiuso_mentre_si_sceglie(tmp_path, monkeypatch):
    try:
        r = tk.Tk()
    except tk.TclError:
        pytest.skip("nessuno schermo disponibile")
    programma(tmp_path, "zenity", "exec sleep 30\n")
    monkeypatch.setenv("PATH", f"{tmp_path}:{os.environ['PATH']}")
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "GNOME")
    r.after(200, r.destroy)
    assert linux.scegli(r, "Scegli") == []
