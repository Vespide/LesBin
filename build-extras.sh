#!/bin/sh
# Builds waterfox and conky-manager2 as local xbps packages. usage: build-extras.sh REPO_DIR (root, Void x86_64)
set -eu
here=$(cd "$(dirname "$0")" && pwd); repo=$1; w=$(mktemp -d "${LESBIN_BUILD_TMP:-/root}/extra.XXXX"); mkdir -p "$repo"
wv=6.7.9
w512=df3b1178ba968665b7fb116c40d7922d8331eea1090811df7662424290bc7f0e353c02146b35c90e7237b0d6968a4ffcc5ead9685d59c4ad42dfe5d23409a0ae
cm256=d9b2f795e9b0f2a27ffef8d4ecc86b5b954721dc4d99272c25e9491b71d73464
xbps-install -Sy curl tar bzip2 gcc vala pkg-config gettext glib-devel gtk+3-devel libgee-devel json-glib-devel
# Waterfox: official build, checksum pinned
curl -fL --retry 3 -o "$w/w.tar.bz2" "https://cdn.waterfox.com/waterfox/releases/$wv/Linux_x86_64/waterfox-$wv.tar.bz2"
echo "$w512  $w/w.tar.bz2" | sha512sum -c
d=$w/wf; mkdir -p "$d/usr/lib" "$d/usr/bin" "$d/usr/share/applications"
tar -xf "$w/w.tar.bz2" -C "$d/usr/lib" --no-same-owner; [ -x "$d/usr/lib/waterfox/waterfox" ]
ln -s ../lib/waterfox/waterfox "$d/usr/bin/waterfox"
for s in 16 32 48 64 128; do
	i=$d/usr/lib/waterfox/browser/chrome/icons/default/default$s.png
	[ ! -f "$i" ] || install -Dm644 "$i" "$d/usr/share/icons/hicolor/${s}x$s/apps/waterfox.png"
done
cat > "$d/usr/share/applications/waterfox.desktop" <<'D'
[Desktop Entry]
Type=Application
Name=Waterfox
GenericName=Web Browser
Exec=waterfox %u
Icon=waterfox
Terminal=false
StartupNotify=true
StartupWMClass=waterfox
Categories=Network;WebBrowser;
MimeType=text/html;application/xhtml+xml;x-scheme-handler/http;x-scheme-handler/https;x-scheme-handler/about;
D
# Conky Manager 2
echo "$cm256  $here/conky-src/conky-manager2-e718518.tar.gz" | sha256sum -c
tar -xf "$here/conky-src/conky-manager2-e718518.tar.gz" -C "$w" --no-same-owner; c=$w/conky-manager2; d2=$w/cm
(cd "$c/src" && valac -X -w -X -std=gnu11 -X -fpermissive -X '-DGETTEXT_PACKAGE="conky-manager2"' -X -lm \
	AboutWindow.vala GeneratePreviewWindow.vala Main.vala MainWindow.vala SettingsWindow.vala DonationWindow.vala EditThemeWindow.vala Utility.vala EditWidgetWindow.vala \
	-o conky-manager2 --pkg glib-2.0 --pkg gio-unix-2.0 --pkg posix --pkg gtk+-3.0 --pkg gee-0.8 --pkg json-glib-1.0)
install -Dm755 "$c/src/conky-manager2" "$d2/usr/bin/conky-manager2"
install -Dm644 "$c/src/conky-manager2.desktop" "$d2/usr/share/applications/conky-manager2.desktop"
install -Dm644 "$c/COPYING" "$d2/usr/share/licenses/conky-manager2/COPYING"
ln -s 7zip "$d2/usr/bin/7za" # Void names it 7zip
cp -r "$c/src/share/." "$d2/usr/share/"
for p in "$c"/po/*.po; do l=$(basename "$p" .po); mkdir -p "$d2/usr/share/locale/$l/LC_MESSAGES"; msgfmt -o "$d2/usr/share/locale/$l/LC_MESSAGES/conky-manager2.mo" "$p" || rmdir "$d2/usr/share/locale/$l/LC_MESSAGES"; done
chmod -R u=rwX,go=rX "$d" "$d2"; cd "$repo"
xbps-create -A x86_64 -n "waterfox-${wv}_1" -s "Waterfox web browser (local package)" -m "local build" -l MPL-2.0 -H https://www.waterfox.com \
	-D "gtk+3>=0 dbus-glib>=0 alsa-lib>=0 libXt>=0 nss>=0 libpulseaudio>=0 libavcodec6>=0 pciutils>=0 nspr>=0 hicolor-icon-theme>=0 desktop-file-utils>=0" "$d"
xbps-create -A x86_64 -n conky-manager2-2.7_1 -s "Conky theme manager (local build)" -m "local build" -l GPL-3.0-only -H https://github.com/zcot/conky-manager2 \
	-D "conky>=0 rsync>=0 psmisc>=0 7zip>=0 ImageMagick>=0 procps-ng>=0 gtk+3>=0 libgee>=0 json-glib>=0" "$d2"
# luacheck and its two modules, for Lua 5.1 (what BeamNG mods are checked with)
xbps-install -Sy lua51 lua51-devel
(cd "$here/lua-src" && sha256sum -c SHA256)
for t in luacheck lfs argparse; do tar -xzf "$here/lua-src/$t.tgz" -C "$w" --no-same-owner; done
d3=$w/lc; L=$d3/usr/share/lua/5.1; mkdir -p "$L" "$d3/usr/lib/lua/5.1" "$d3/usr/bin"
cp -r "$w/luacheck-1.1.2/src/luacheck" "$L/"; cp "$w/argparse-0.7.1/src/argparse.lua" "$L/"
cc -O2 -fPIC -shared -I/usr/include/lua5.1 -o "$d3/usr/lib/lua/5.1/lfs.so" "$w/luafilesystem-1_8_0/src/lfs.c"
printf '#!/usr/bin/lua5.1\nrequire "luacheck.main"\n' > "$d3/usr/bin/luacheck"; chmod 755 "$d3/usr/bin/luacheck"
chmod -R u=rwX,go=rX "$d3"
xbps-create -A x86_64 -n lesbin-luacheck-1.1.2_1 -s "luacheck, lfs and argparse for Lua 5.1 (local build)" -m "local build" -l MIT -H https://github.com/lunarmodules/luacheck \
	-D "lua51>=0" "$d3"
# WebApp Manager (Linux Mint), Python only
(cd "$here/webapp-src" && sha256sum -c SHA256)
tar -xzf "$here/webapp-src/webapp-manager-1.4.6.tar.gz" -C "$w" --no-same-owner
d4=$w/wam; mkdir -p "$d4"; cp -r "$w/webapp-manager-1.4.6/usr" "$w/webapp-manager-1.4.6/etc" "$d4/"
chmod -R u=rwX,go=rX "$d4"; chmod 755 "$d4/usr/bin/webapp-manager" "$d4/usr/lib/webapp-manager/webapp-manager.py"
xbps-create -A x86_64 -n webapp-manager-1.4.6_1 -s "Web application manager (local build)" -m "local build" -l GPL-3.0-only -H https://github.com/linuxmint/webapp-manager \
	-D "python3-gobject>=0 python3-Pillow>=0 python3-requests>=0 python3-BeautifulSoup4>=0 python3-configobj>=0 python3-setproctitle>=0 python3-tldextract>=0 xapp>=0 dconf>=0" "$d4"
xbps-rindex -a "$repo"/*.xbps; rm -rf "$w"
