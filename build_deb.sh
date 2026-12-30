#!/usr/bin/env bash
# Сборка .deb из готовой Linux-сборки (release-linux/Malyshata).
# Ожидается сборка, сделанная в Debian 12 (или совместимом окружении).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="${APP_DIR:-$ROOT/release-linux/Malyshata}"
OUT_DIR="${OUT_DIR:-$ROOT/release-linux}"
ARCH="${ARCH:-amd64}"
VERSION="$(sed -n 's/^__version__ = "\([^"]*\)"/\1/p' "$ROOT/malyshata/__init__.py")"
DEB_VERSION="${DEB_VERSION:-${VERSION}-1}"
MAINTAINER="${MAINTAINER:-ArtishaDev <artishadev@gmail.com>}"

if [ -z "$VERSION" ]; then
    echo "Не удалось определить версию из malyshata/__init__.py" >&2
    exit 1
fi
if [ ! -x "$APP_DIR/Malyshata" ] || [ ! -d "$APP_DIR/_internal" ]; then
    echo "Не найдена готовая сборка в $APP_DIR. Сначала запусти ./build_linux.sh." >&2
    exit 1
fi
if ! command -v dpkg-deb >/dev/null 2>&1; then
    echo "Нужен dpkg-deb." >&2
    exit 1
fi

STAGE="$ROOT/build-deb/malyshata_${DEB_VERSION}_${ARCH}"
rm -rf "$ROOT/build-deb"
mkdir -p "$STAGE/opt/malyshata" "$STAGE/usr/bin" "$STAGE/usr/share/applications" \
         "$STAGE/usr/share/icons/hicolor/512x512/apps" "$STAGE/usr/share/doc/malyshata" \
         "$STAGE/DEBIAN"

cp -a "$APP_DIR/Malyshata" "$APP_DIR/_internal" "$STAGE/opt/malyshata/"
if [ -f "$APP_DIR/CHANGELOG.md" ]; then
    cp -a "$APP_DIR/CHANGELOG.md" "$STAGE/opt/malyshata/CHANGELOG.md"
elif [ -f "$ROOT/CHANGELOG.md" ]; then
    cp -a "$ROOT/CHANGELOG.md" "$STAGE/opt/malyshata/CHANGELOG.md"
fi
ln -s /opt/malyshata/Malyshata "$STAGE/usr/bin/malyshata"

ICON_SRC="$APP_DIR/_internal/malyshata/assets/app_icon.png"
if [ -f "$ICON_SRC" ]; then
    cp -a "$ICON_SRC" "$STAGE/usr/share/icons/hicolor/512x512/apps/malyshata.png"
fi

cat > "$STAGE/usr/share/applications/malyshata.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Version=1.0
Name=Malyshata
Name[ru]=Малышата
Comment=Cozy pixel kittens living on your desktop
Comment[ru]=Пиксельные котята на рабочем столе
Exec=/opt/malyshata/Malyshata
Icon=malyshata
Terminal=false
Categories=Game;
StartupNotify=false
StartupWMClass=Malyshata
EOF
chmod 644 "$STAGE/usr/share/applications/malyshata.desktop"

cp -f "$ROOT/README_LINUX.md" "$STAGE/usr/share/doc/malyshata/README_LINUX.md"
gzip -9 -n -c "$ROOT/CHANGELOG.md" > "$STAGE/usr/share/doc/malyshata/changelog.gz"
cat > "$STAGE/usr/share/doc/malyshata/copyright" <<'EOF'
Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: Malyshata
Upstream-Contact: ArtishaDev <artishadev@gmail.com>
Source: https://github.com/singularitypage/malyshata
Comment: Unofficial binary package built from the upstream source archive.

Files: *
Copyright: ArtishaDev
License: proprietary
 All rights reserved by the author. The upstream repository does not
 contain a general public license file. Third-party components keep
 their own licenses.

Files: malyshata/assets/fonts/*
Copyright: The Nunito Project Authors; The Caveat Project Authors
License: SIL-Open-Font-License-1.1
 The full license texts are installed as
 /opt/malyshata/_internal/malyshata/assets/fonts/OFL-Nunito.txt and
 /opt/malyshata/_internal/malyshata/assets/fonts/OFL-Caveat.txt.

Files: malyshata/assets/sounds/*
Copyright: various authors
License: see CREDITS.md
 License and source details are in
 /opt/malyshata/_internal/malyshata/assets/sounds/CREDITS.md.
EOF

SIZE="$(du -sk --exclude=DEBIAN "$STAGE" | cut -f1)"
cat > "$STAGE/DEBIAN/control" <<EOF
Package: malyshata
Version: $DEB_VERSION
Section: games
Priority: optional
Architecture: $ARCH
Maintainer: $MAINTAINER
Installed-Size: $SIZE
Depends: libasyncns0, libblkid1, libbrotli1, libbsd0, libbz2-1.0, libc6 (>= 2.36), libcap2, libcom-err2, libdbus-1-3, libdrm2, libegl1, libexpat1, libffi8, libflac12 | libflac14, libfontconfig1, libfreetype6, libgbm1, libgcc-s1, libgcrypt20, libgl1, libglib2.0-0 | libglib2.0-0t64, libglvnd0, libglx0, libgpg-error0, libgssapi-krb5-2, libk5crypto3, libkeyutils1, libkrb5-3, libkrb5support0, liblz4-1, liblzma5, libmd0, libmount1, libmp3lame0, libmpg123-0 | libmpg123-0t64, libogg0, libopus0, libpcre2-8-0, libpng16-16 | libpng16-16t64, libpulse0, libselinux1, libsndfile1, libssl3 | libssl3t64, libstdc++6, libsystemd0, libvorbis0a, libvorbisenc2, libwayland-client0, libwayland-server0, libx11-6, libx11-xcb1, libxau6, libxcb-cursor0, libxcb-glx0, libxcb-icccm4, libxcb-image0, libxcb-keysyms1, libxcb-randr0, libxcb-render-util0, libxcb-render0, libxcb-shape0, libxcb-shm0, libxcb-sync1, libxcb-util1, libxcb-xfixes0, libxcb-xkb1, libxcb1, libxdmcp6, libxext6, libxkbcommon-x11-0, libxkbcommon0, libxrandr2, libxrender1, libzstd1, zlib1g, fontconfig, fonts-dejavu-core, hicolor-icon-theme
Recommends: xwayland
Homepage: https://github.com/singularitypage/malyshata
Description: cozy pixel kittens living on your desktop
 Malyshata is a desktop pet game: six fluffy pixel kittens walk around,
 sleep, play with a fishing rod, live in bowls and beds, and bring photo
 postcards.
 .
 This package installs the game into /opt/malyshata, adds a menu entry and
 the malyshata command. It requires X11 or XWayland (the application uses the
 xcb platform to draw its transparent click-through overlay).
EOF
chmod 644 "$STAGE/DEBIAN/control"

cat > "$STAGE/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e
if [ "$1" = "configure" ]; then
    if command -v update-desktop-database >/dev/null 2>&1; then
        update-desktop-database -q /usr/share/applications || true
    fi
    if command -v gtk-update-icon-cache >/dev/null 2>&1; then
        gtk-update-icon-cache -q -t /usr/share/icons/hicolor >/dev/null 2>&1 || true
    fi
fi
exit 0
EOF
chmod 755 "$STAGE/DEBIAN/postinst"

( cd "$STAGE" && find opt usr -type f -exec md5sum -- {} + > DEBIAN/md5sums )
chmod 644 "$STAGE/DEBIAN/md5sums"

mkdir -p "$OUT_DIR"
OUT="$OUT_DIR/malyshata_${DEB_VERSION}_${ARCH}.deb"
rm -f "$OUT"
dpkg-deb --root-owner-group --build "$STAGE" "$OUT"
echo "Готово: $OUT"
