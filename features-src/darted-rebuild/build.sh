#!/bin/sh
# build.sh: packs AppDir into ./darted.AppImage: the original Darted runtime (runtime, the first 944632 bytes of the old file) and a
# squashfs like the original one (zstd, 128 KiB blocks, every file root's). AppDir = the old AppImage plus usr/lib/compat/
# libdevmapper.so.1.02.1 and two lines in AppRun (03.12: the old one did not start on LesBin: libparted, built on Debian/Ubuntu,
# needs libdevmapper.so.1.02.1, Void names it libdevmapper.so.1.02). Needs mksquashfs: sudo xbps-install -S squashfs-tools
set -e
cd "$(dirname "$0")"
command -v mksquashfs >/dev/null || { echo "mksquashfs missing: sudo xbps-install -S squashfs-tools"; exit 1; }
rm -f image.sqfs darted.AppImage
mksquashfs AppDir image.sqfs -comp zstd -b 131072 -all-root -noappend -no-xattrs -quiet
cat runtime image.sqfs > darted.AppImage && chmod 755 darted.AppImage && rm -f image.sqfs
# self-check: the runtime finds the image where it ends, and the image has the library
[ "$(./darted.AppImage --appimage-offset)" = "$(stat -c %s runtime)" ] || { echo "FAILED: image offset"; exit 1; }
t=$(mktemp -d) && (cd "$t" && "$OLDPWD/darted.AppImage" --appimage-extract usr/lib/compat/libdevmapper.so.1.02.1 >/dev/null)
cmp -s "$t/squashfs-root/usr/lib/compat/libdevmapper.so.1.02.1" AppDir/usr/lib/compat/libdevmapper.so.1.02.1 || { rm -rf "$t"; echo "FAILED: library not in the image"; exit 1; }
rm -rf "$t"; echo "OK: $(pwd)/darted.AppImage ($(stat -c %s darted.AppImage) bytes)"
