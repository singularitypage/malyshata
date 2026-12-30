#!/usr/bin/env bash
# Сборка Linux-версии «Малышат»: PyInstaller onedir + tar.gz с установщиком.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

PY="${PYTHON:-$ROOT/.venv/bin/python}"
if [ ! -x "$PY" ]; then
    echo "Не найден Python окружения: $PY" >&2
    echo "Создай .venv (python3 -m venv .venv) и установи requirements-dev.txt," >&2
    echo "либо запусти сборку с PYTHON=/путь/к/python ./build_linux.sh" >&2
    exit 1
fi
if ! "$PY" -c 'import PySide6, PyInstaller' >/dev/null 2>&1; then
    echo "Нужны PySide6 и PyInstaller: $PY -m pip install -r requirements-dev.txt" >&2
    exit 1
fi

VERSION="$("$PY" -c 'import malyshata; print(malyshata.__version__)')"
STAMP="Malyshata-${VERSION}-linux-x86_64"
# История обновлений внутри приложения должна совпадать с CHANGELOG.md.
cp -f "$ROOT/CHANGELOG.md" "$ROOT/malyshata/assets/changelog.md"
rm -rf "$ROOT/build-linux" "$ROOT/dist-linux"
rm -rf "$ROOT/release-linux/Malyshata"
rm -f "$ROOT/release-linux/$STAMP.tar.gz" "$ROOT/release-linux/$STAMP.tar.gz.sha256"

"$PY" -m PyInstaller --noconfirm --clean --windowed --onedir --name Malyshata \
    --add-data "$ROOT/malyshata/assets:malyshata/assets" \
    --hidden-import PySide6.QtMultimedia \
    --distpath "$ROOT/dist-linux" \
    --workpath "$ROOT/build-linux" \
    --specpath "$ROOT/build-linux" \
    "$ROOT/main.py"

# libmvec — часть glibc, её никогда не упаковываем: на целевой системе она уже есть.
rm -f "$ROOT/dist-linux/Malyshata/_internal/libmvec.so.1"
# libglib/libpixman тоже системные. На старых glibc (Debian 12) оставляем их в комплекте,
# чтобы не зависеть от имён пакетов, а на свежих хостах (PikaOS, glibc 2.44) убираем,
# чтобы пакет не требовал слишком новую glibc.
PRUNE_SYSTEM_LIBS=1
GLIBC_VERSION="$(ldd --version 2>/dev/null | head -1 | grep -oE '[0-9]+\.[0-9]+$' || true)"
if [ -n "$GLIBC_VERSION" ] && [ "$(printf '%s\n' "$GLIBC_VERSION" 2.38 | sort -V | tail -1)" = "$GLIBC_VERSION" ]; then
    PRUNE_SYSTEM_LIBS=0
fi
if [ "$PRUNE_SYSTEM_LIBS" -eq 1 ]; then
    for lib in libglib-2.0.so.0 libpixman-1.so.0; do
        rm -f "$ROOT/dist-linux/Malyshata/_internal/$lib"
    done
fi

RELEASE="$ROOT/release-linux/Malyshata"
mkdir -p "$RELEASE"
cp -a "$ROOT/dist-linux/Malyshata/." "$RELEASE/"
cp -f "$ROOT/README_LINUX.md" "$ROOT/README.md" "$ROOT/CHANGELOG.md" \
      "$ROOT/install.sh" "$ROOT/uninstall.sh" "$RELEASE/"
chmod +x "$RELEASE/Malyshata" "$RELEASE/install.sh" "$RELEASE/uninstall.sh"

tar -C "$ROOT/release-linux" -czf "$ROOT/release-linux/$STAMP.tar.gz" Malyshata
( cd "$ROOT/release-linux" && sha256sum "$STAMP.tar.gz" > "$STAMP.tar.gz.sha256" )
echo
echo "Готово: $ROOT/release-linux/$STAMP.tar.gz"
echo "Установка: tar -xzf $STAMP.tar.gz && cd Malyshata && ./install.sh"
