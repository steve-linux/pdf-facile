#!/bin/bash
# Crea dist/PDF-Facile-x86_64.AppImage: un file solo, con Python, componenti e dati OCR.
# Uso (su Linux x86_64, dalla cartella principale): bash installatore/crea_appimage.sh
#
# Python e Tk vengono da conda-forge perché funzionano anche sulle distribuzioni meno recenti;
# quelli del sistema legherebbero il file alla distribuzione su cui è stato creato.
set -euo pipefail
cd "$(dirname "$0")/.."
LAVORO=$PWD/build/appimage
AMBIENTE=$LAVORO/ambiente
APPDIR=$LAVORO/AppDir
RISULTATO=dist/PDF-Facile-x86_64.AppImage
GLIBC_MASSIMA=2.28   # Debian 10, Ubuntu 20.04, Fedora 29 e successive
MICROMAMBA=https://conda.anaconda.org/conda-forge/linux-64/micromamba-2.10.0-1.tar.bz2
AVVIO=https://github.com/AppImage/type2-runtime/releases/download/${VERSIONE_AVVIO:-20251108}/runtime-x86_64
OCR=https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/4.1.0
mkdir -p "$LAVORO" app/tessdata dist

for l in ita eng; do
    [ -s app/tessdata/$l.traineddata ] || curl -fsSL --retry 6 --retry 3 -o app/tessdata/$l.traineddata $OCR/$l.traineddata
done
[ -s "$LAVORO/avvio" ] || curl -fsSL --retry 6 --retry 3 -o "$LAVORO/avvio" "$AVVIO"

if [ ! -x "$AMBIENTE/bin/mksquashfs" ]; then
    curl -fsSL --retry 6 --retry 3 "$MICROMAMBA" | tar xj -C "$LAVORO" bin/micromamba
    # "xft": senza, le scritte della finestra sono sgranate
    "$LAVORO/bin/micromamba" create -y -q -r "$LAVORO/conda" -p "$AMBIENTE" --override-channels -c conda-forge \
        python=3.13 'tk=8.6=xft*' xorg-libx11 xorg-libxft xorg-libxcursor xorg-libxrender xorg-libxext \
        fontconfig freetype pip squashfs-tools binutils
fi
export PATH=$AMBIENTE/bin:$PATH PYTHONNOUSERSITE=1
python -m pip install -q -r requirements.txt pyinstaller
# LD_LIBRARY_PATH: prende le librerie dell'ambiente, non quelle (più recenti) di questo computer
LD_LIBRARY_PATH=$AMBIENTE/lib python -m PyInstaller --noconfirm --log-level WARN --workpath build/pyinstaller installatore/pdf_facile.spec

# Se un componente chiede un sistema più recente, meglio saperlo adesso
python - "$GLIBC_MASSIMA" <<'FINE'
import re, subprocess, sys
from pathlib import Path
massima = tuple(map(int, sys.argv[1].split(".")))
troppo = []
for f in Path("dist/PDF Facile").rglob("*"):
    if f.is_file() and not f.is_symlink() and f.open("rb").read(4) == b"\x7fELF":
        testo = subprocess.run(["objdump", "-T", f], capture_output=True, text=True).stdout
        serve = max((tuple(map(int, v.split("."))) for v in re.findall(r"GLIBC_(\d+\.\d+)", testo)), default=(0, 0))
        if serve > massima:
            troppo.append(f"{f.name}: glibc {serve[0]}.{serve[1]}")
if troppo:
    sys.exit("Non funzionerebbe sulle distribuzioni meno recenti:\n" + "\n".join(troppo))
FINE

rm -rf "$APPDIR"
mkdir -p "$APPDIR"
cp -a "dist/PDF Facile" "$APPDIR/programma"
rm "$APPDIR/programma/prova_pacchetto"   # serve solo alle prove
cat > "$APPDIR/AppRun" <<'FINE'
#!/bin/sh
qui=$(dirname "$(readlink -f "$0")")
exec "$qui/programma/PDF Facile" "$@"
FINE
chmod +x "$APPDIR/AppRun"
cat > "$APPDIR/pdf-facile.desktop" <<'FINE'
[Desktop Entry]
Type=Application
Name=PDF Facile
Comment=PDF tools that stay on your computer
Comment[it]=Strumenti PDF che restano sul tuo computer
Exec=AppRun %F
Icon=pdf-facile
Terminal=false
Categories=Office;
FINE
python -c 'import sys; from PIL import Image; Image.open("app/icona.ico").save(sys.argv[1])' "$APPDIR/pdf-facile.png"
ln -s pdf-facile.png "$APPDIR/.DirIcon"

mksquashfs "$APPDIR" "$LAVORO/contenuto" -noappend -root-owned -comp zstd -Xcompression-level ${COMPRESSIONE:-19} -quiet -no-progress
cat "$LAVORO/avvio" "$LAVORO/contenuto" > "$RISULTATO"
rm "$LAVORO/contenuto"
chmod +x "$RISULTATO"
ls -lh "$RISULTATO"
