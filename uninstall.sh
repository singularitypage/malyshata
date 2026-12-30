#!/usr/bin/env bash
# Удаление Linux-версии «Малышат», установленной install.sh.
set -euo pipefail

APP_ID="malyshata"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [ -n "${MALYSHATA_INSTALL_DIR:-}" ]; then
    INSTALL_DIR="$MALYSHATA_INSTALL_DIR"
elif [ -f "$SCRIPT_DIR/.malyshata-install" ]; then
    INSTALL_DIR="$SCRIPT_DIR"
else
    INSTALL_DIR="$HOME/.local/opt/malyshata"
fi
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"

case "$INSTALL_DIR" in
    "/"|"$HOME"|"") echo "Некорректный путь установки: '$INSTALL_DIR'" >&2; exit 1 ;;
esac

if [ -f "$DATA_HOME/applications/$APP_ID.desktop" ]; then
    rm -f "$DATA_HOME/applications/$APP_ID.desktop"
fi
if [ -f "$DATA_HOME/icons/hicolor/512x512/apps/$APP_ID.png" ]; then
    rm -f "$DATA_HOME/icons/hicolor/512x512/apps/$APP_ID.png"
fi
if [ -L "$HOME/.local/bin/$APP_ID" ]; then
    TARGET="$(readlink "$HOME/.local/bin/$APP_ID")"
    case "$TARGET" in
        "$INSTALL_DIR"/*) rm -f "$HOME/.local/bin/$APP_ID" ;;
    esac
fi
if [ -f "$CONFIG_HOME/autostart/$APP_ID.desktop" ]; then
    rm -f "$CONFIG_HOME/autostart/$APP_ID.desktop"
fi

if [ -d "$INSTALL_DIR" ]; then
    if [ -f "$INSTALL_DIR/Malyshata" ]; then
        rm -rf -- "$INSTALL_DIR"
    else
        echo "В $INSTALL_DIR нет установленной игры — папку не трогаю." >&2
    fi
fi

command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$DATA_HOME/applications" >/dev/null 2>&1 || true
command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -q -t "$DATA_HOME/icons/hicolor" >/dev/null 2>&1 || true

echo "Малышата удалены. Настройки и фото остались в $CONFIG_HOME/Malyshata — их можно удалить вручную."
