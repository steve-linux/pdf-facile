#!/bin/bash
# Prova dist/PDF-Facile-x86_64.AppImage su più distribuzioni, senza rete (servono Docker, Xvfb e xdotool).
# Uso (dalla cartella principale, dopo crea_appimage.sh): bash installatore/prova_appimage.sh [immagine...]
set -uo pipefail
cd "$(dirname "$0")/.."
[ $# -gt 0 ] || set -- ubuntu:20.04 debian:12 fedora:latest opensuse/leap:latest archlinux:latest
mkdir -p dist/immagini
SCHERMO=:87
Xvfb $SCHERMO -screen 0 1000x720x24 -ac >/dev/null 2>&1 & xvfb=$!
trap 'kill $xvfb' EXIT
sleep 2
errori=0
esito() { if [ "$1" = 0 ]; then echo "ok  $2"; else echo "NON RIUSCITO: $2"; errori=1; fi; }

for immagine; do
    docker pull -q "$immagine" >/dev/null
    # i contenitori non hanno caratteri: si usano quelli di questo computer
    opzioni=(--rm --network none -e DISPLAY=$SCHERMO -v "$PWD/dist:/dist:ro" -v /tmp/.X11-unix:/tmp/.X11-unix
             -v /etc/fonts:/etc/fonts:ro -v /usr/share/fonts:/usr/share/fonts:ro
             -v /usr/share/fontconfig:/usr/share/fontconfig:ro)
    docker run "${opzioni[@]}" "$immagine" "/dist/PDF Facile/prova_pacchetto" "/tmp/prova è" --senza-rete
    esito $? "$immagine: conversioni e OCR senza rete"

    registro=dist/immagini/$(tr ':/' '__' <<<"$immagine")
    docker run --name prova-finestra "${opzioni[@]}" "$immagine" \
        /dist/PDF-Facile-x86_64.AppImage --appimage-extract-and-run >"$registro.txt" 2>&1 &
    for _ in $(seq 60); do
        sleep 1
        DISPLAY=$SCHERMO xdotool search --onlyvisible --name '^PDF Facile$' >/dev/null 2>&1 && break
    done
    DISPLAY=$SCHERMO xdotool search --onlyvisible --name '^PDF Facile$' >/dev/null 2>&1
    esito $? "$immagine: la finestra si apre"
    sleep 2
    ! command -v import >/dev/null || import -display $SCHERMO -window root "$registro.png"
    docker stop -t 1 prova-finestra >/dev/null; wait $!
    ! grep -iE "Traceback|error" "$registro.txt"
    esito $? "$immagine: nessun errore nei messaggi"
done
exit $errori
