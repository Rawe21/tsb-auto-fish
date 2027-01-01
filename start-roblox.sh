#!/bin/sh
# Opens Roblox through X11 for this one time, so the app can see it. Needed on Wayland
# desktops. It doesn't change the settings of Sober or Nightcap.
#
#   ./start-roblox.sh                     finds Sober or Nightcap by itself
#   ./start-roblox.sh sober               or say which one
#   ./start-roblox.sh nightcap
#   ./start-roblox.sh Nightcap.AppImage   or give the Nightcap file you downloaded

SOBER=org.vinegarhq.Sober
NIGHTCAP=io.github.CoderDayton.nightcap-mac

has_flatpak() { command -v flatpak >/dev/null 2>&1 && flatpak info "$1" >/dev/null 2>&1; }

player="$1"
if [ -z "$player" ]; then
    if command -v nightcap >/dev/null 2>&1 || has_flatpak "$NIGHTCAP"; then
        player=nightcap
    elif has_flatpak "$SOBER"; then
        player=sober
    else
        echo "Couldn't find Sober or Nightcap."
        echo "If you use the Nightcap AppImage, give its file:"
        echo "  ./start-roblox.sh /path/to/Nightcap-Mac-x86_64.AppImage"
        exit 1
    fi
fi

export SDL_VIDEO_DRIVER=x11
case "$player" in
sober)
    echo "Opening Sober"
    exec flatpak run --nosocket=wayland --nosocket=fallback-x11 --socket=x11 "$SOBER"
    ;;
nightcap)
    echo "Opening Nightcap"
    if command -v nightcap >/dev/null 2>&1; then
        exec nightcap
    fi
    exec flatpak run --socket=x11 --env=SDL_VIDEO_DRIVER=x11 "$NIGHTCAP"
    ;;
*)
    if [ ! -x "$player" ]; then
        echo "Can't run $player. Check the path, and that the file is allowed to run (chmod +x)."
        exit 1
    fi
    case "$player" in */*) ;; *) player="./$player" ;; esac
    echo "Opening $player"
    exec "$player"
    ;;
esac
