#!/bin/sh
# Opens TSB Auto Fish. It installs nothing: if something is missing, it says what.
cd "$(dirname "$0")/app" || exit 1

missing=""
command -v python3 >/dev/null 2>&1 || missing="python3"
if [ -z "$missing" ]; then
    python3 -c 'import tkinter' >/dev/null 2>&1 || missing="$missing tkinter"
    python3 -c 'import numpy' >/dev/null 2>&1 || missing="$missing numpy"
    python3 -c 'import ctypes; ctypes.CDLL("libX11.so.6"); ctypes.CDLL("libXtst.so.6")' \
        >/dev/null 2>&1 || missing="$missing libXtst"
fi

if [ -n "$missing" ]; then
    echo "TSB Auto Fish needs: $missing"
    echo
    echo "Install it with the line for your system, then run ./start.sh again:"
    echo "  Ubuntu, Mint, Debian:  sudo apt install python3 python3-tk python3-numpy libxtst6"
    echo "  Fedora:                sudo dnf install python3 python3-tkinter python3-numpy libXtst"
    echo "  Arch, Manjaro:         sudo pacman -S --needed python tk python-numpy libxtst"
    exit 1
fi

if [ "$1" = "--check" ]; then
    exec python3 -B check.py
fi
exec python3 -B fish_app.py
