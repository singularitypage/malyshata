#!/usr/bin/env bash
# Установка Linux-версии «Малышат» в домашний каталог пользователя (без root).
set -euo pipefail

DISPLAY_NAME="Малышата"
APP_ID="malyshata"
SOURCE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INSTALL_DIR="${MALYSHATA_INSTALL_DIR:-$HOME/.local/opt/malyshata}"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
BIN_DIR="$HOME/.local/bin"
APPS_DIR="$DATA_HOME/applications"
ICON_DIR="$DATA_HOME/icons/hicolor/512x512/apps"
NO_LAUNCH=0

usage() {
    echo "Установка $DISPLAY_NAME для Linux"
    echo
    echo "  ./install.sh [--no-launch]"
    echo "  MALYSHATA_INSTALL_DIR=/путь ./install.sh"
    echo
    echo "Ставит игру в ~/.local/opt/malyshata, создаёт ярлык в меню приложений"
    echo "и команду malyshata в ~/.local/bin. Root не нужен."
}

for arg in "$@"; do
    case "$arg" in
        --no-launch) NO_LAUNCH=1 ;;
        -h|--help) usage; exit 0 ;;
        *) echo "Неизвестный аргумент: $arg" >&2; usage >&2; exit 2 ;;
    esac
done

if [ ! -f "$SOURCE/Malyshata" ]; then
    echo "Не найден исполняемый файл Malyshata рядом с install.sh." >&2
    echo "Распакуй архив целиком и запусти install.sh из папки Malyshata." >&2
    exit 1
fi
case "$INSTALL_DIR" in
    "/"|"$HOME"|"") echo "Некорректный путь установки: '$INSTALL_DIR'" >&2; exit 1 ;;
esac

SRC_REAL="$(realpath -m "$SOURCE")"
DST_REAL="$(realpath -m "$INSTALL_DIR")"
if [ "$SRC_REAL" = "$DST_REAL" ]; then
    echo "Приложение уже установлено в этой папке. Запусти ./Malyshata."
    exit 0
fi

PARENT="$(dirname "$INSTALL_DIR")"
BASE="$(basename "$INSTALL_DIR")"
mkdir -p "$PARENT"
TMP="$(mktemp -d "$PARENT/$BASE.new.XXXXXX")"
cleanup() {
    if [ -n "${TMP:-}" ] && [ -d "$TMP" ]; then rm -rf -- "$TMP"; fi
}
trap cleanup EXIT
cp -a "$SOURCE/." "$TMP/"
chmod +x "$TMP/Malyshata" "$TMP/install.sh" "$TMP/uninstall.sh" 2>/dev/null || true
# Маркер: по нему uninstall.sh понимает, что запущен из установленной копии,
# даже если игра стоит не в ~/.local/opt/malyshata.
printf 'installed\n' > "$TMP/.malyshata-install"

BACKUP=""
if [ -e "$INSTALL_DIR" ]; then
    BACKUP="$(mktemp -d "$PARENT/$BASE.old.XXXXXX")"
    rmdir "$BACKUP"
    mv "$INSTALL_DIR" "$BACKUP"
fi
if ! mv "$TMP" "$INSTALL_DIR"; then
    [ -n "$BACKUP" ] && mv "$BACKUP" "$INSTALL_DIR"
    echo "Не удалось установить приложение." >&2
    exit 1
fi
[ -n "$BACKUP" ] && rm -rf -- "$BACKUP"

mkdir -p "$APPS_DIR" "$ICON_DIR" "$BIN_DIR"
ICON_SOURCE=""
for candidate in "$INSTALL_DIR/_internal/malyshata/assets/app_icon.png" "$INSTALL_DIR/malyshata/assets/app_icon.png"; do
    if [ -f "$candidate" ]; then ICON_SOURCE="$candidate"; break; fi
done
if [ -n "$ICON_SOURCE" ]; then
    cp -f "$ICON_SOURCE" "$ICON_DIR/$APP_ID.png"
fi

EXEC_ESC="$(printf '%s' "$INSTALL_DIR/Malyshata" | sed 's/[\\"`$]/\\&/g')"
cat > "$APPS_DIR/$APP_ID.desktop" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=Малышата
Name[en]=Malyshata
Comment=Пиксельные котята на рабочем столе
Comment[en]=Pixel kittens on your desktop
Exec="$EXEC_ESC"
Icon=$APP_ID
Terminal=false
Categories=Game;
StartupNotify=false
StartupWMClass=Malyshata
EOF
chmod 644 "$APPS_DIR/$APP_ID.desktop"

if [ ! -e "$BIN_DIR/$APP_ID" ] || [ -L "$BIN_DIR/$APP_ID" ]; then
    ln -sfn "$INSTALL_DIR/Malyshata" "$BIN_DIR/$APP_ID"
else
    echo "Предупреждение: $BIN_DIR/$APP_ID уже существует и не является ссылкой — не трогаю его." >&2
fi

command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true
command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -q -t "$DATA_HOME/icons/hicolor" >/dev/null 2>&1 || true

echo "Готово! $DISPLAY_NAME установлены в $INSTALL_DIR"
echo "Запуск: меню приложений → «Малышата», либо команда malyshata (если ~/.local/bin в PATH)."
if [ -d "$BIN_DIR" ] && ! printf '%s' ":$PATH:" | grep -q ":$BIN_DIR:"; then
    echo "Совет: добавь ~/.local/bin в PATH, чтобы команда malyshata работала из терминала."
fi

if [ "$NO_LAUNCH" -eq 0 ] && { [ -n "${DISPLAY:-}" ] || [ -n "${WAYLAND_DISPLAY:-}" ]; }; then
    nohup "$INSTALL_DIR/Malyshata" >/dev/null 2>&1 &
fi
