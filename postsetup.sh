#!/bin/sh
# mklive -x hook: system settings rootless podman needs. $1 = rootfs
set -eu
r=$1
# the overlay may have been checked out with a 002 umask
(cd "$(dirname "$0")/overlay" && find . ! -type l) | while read -r p; do chmod go-w "$r/$p"; done
sed -i 's/^#*CGROUP_MODE=.*/CGROUP_MODE=unified/' "$r/etc/rc.conf"
grep -q '^CGROUP_MODE=unified' "$r/etc/rc.conf" || echo CGROUP_MODE=unified >> "$r/etc/rc.conf"
echo 'mount --make-rshared /' >> "$r/etc/rc.local"
# useradd only allocates subordinate ids when these files exist
touch "$r/etc/subuid" "$r/etc/subgid"
chmod u+s "$r/usr/bin/newuidmap" "$r/usr/bin/newgidmap"
# keep xdeb, distrobox and the launcher executable
chmod 755 "$r"/usr/local/bin/* "$r/usr/local/sbin/limine-update" "$r"/etc/kernel.d/*/60-limine "$r/usr/local/libexec/void-boot-check"
echo 'export PATH="$HOME/.local/bin:$PATH"' > "$r/etc/profile.d/local-bin.sh"
chroot "$r" ldconfig
mkdir -p "$r/etc/xdg"
for m in application/vnd.debian.binary-package application/x-deb; do
	echo "$m=deb-install.desktop"
done | { echo '[Default Applications]'; cat; } >> "$r/etc/xdg/mimeapps.list"
ln -s /etc/sv/cupsd "$r/etc/runit/runsvdir/default/cupsd"
# Void logos out of the icon chooser (noextract in xbps.d keeps them out after updates)
rm -f "$r"/usr/share/icons/hicolor/*/apps/void-logo*
chroot "$r" gtk-update-icon-cache -q -f /usr/share/icons/hicolor
chroot "$r" glib-compile-schemas /usr/share/glib-2.0/schemas
# the installer copies the live system: drop live-only sshd and autologin from the target
i=$r/usr/bin/void-installer
sed -i '/rm -f \$TARGETDIR\/etc\/sudoers.d\/99-void-live/a\
        rm -f $TARGETDIR/etc/runit/runsvdir/default/sshd\
        sed -i "/^autologin-/d" $TARGETDIR/etc/lightdm/lightdm.conf' "$i"
# fail the build if upstream changed the line the patch hangs on
[ "$(grep -cE 'default/sshd$|\^autologin-/d' "$i")" = 2 ]
bash -n "$i"
# Calamares: every library resolvable in the image, target script executable
chmod 755 "$r/usr/local/libexec/void-target-setup" "$r/usr/local/bin/void-live-icon"
if chroot "$r" sh -c 'ldd /usr/bin/calamares /usr/lib/libcalamares*.so $(find /usr/lib/calamares -name "*.so")' 2>&1 | grep 'not found'; then
	echo "Calamares: unresolved libraries" >&2; exit 1
fi
# LesBin: name, default applications, desktop font tool
for f in /etc/os-release /usr/lib/os-release; do [ ! -e "$r$f" ] || { rm "$r$f"; cp "$(dirname "$0")/lesbin-os-release" "$r$f"; chmod 644 "$r$f"; }; done
grep -q LesBin "$r/etc/os-release"
for m in plain x-python x-python3 x-csrc x-chdr x-c++src x-c++hdr x-java x-log x-makefile x-shellscript markdown css csv x-tex x-patch x-diff; do echo "text/$m=sublime_text.desktop"; done >> "$r/etc/xdg/mimeapps.list"
for m in x-shellscript json xml javascript x-yaml yaml toml x-desktop x-php x-perl x-ruby; do echo "application/$m=sublime_text.desktop"; done >> "$r/etc/xdg/mimeapps.list"
for m in text/html application/xhtml+xml x-scheme-handler/http x-scheme-handler/https x-scheme-handler/about; do echo "$m=waterfox.desktop"; done >> "$r/etc/xdg/mimeapps.list"
echo "x-scheme-handler/lesbin-font=lesbin-desktop-font.desktop" >> "$r/etc/xdg/mimeapps.list"
for d in sublime_text waterfox conky-manager2 lesbin-desktop-font; do [ -f "$r/usr/share/applications/$d.desktop" ] || { echo "missing $d.desktop" >&2; exit 1; }; done
[ ! -e "$r/usr/bin/firefox" ]
chroot "$r" update-desktop-database -q
chroot "$r" fc-cache -f
chmod 755 "$r/usr/local/sbin/lesbin-font-integrate"
chroot "$r" /usr/local/sbin/lesbin-font-integrate
echo '/usr/local/sbin/lesbin-font-integrate 2>/dev/null &' >> "$r/etc/rc.local"
# every command Conky Manager 2 checks for at start
for c in conky rsync killall 7za import; do chroot "$r" sh -c "command -v $c" >/dev/null || { echo "conky-manager2: $c missing" >&2; exit 1; }; done
if chroot "$r" env LD_LIBRARY_PATH=/usr/lib/waterfox ldd /usr/bin/conky-manager2 /usr/lib/waterfox/waterfox /usr/lib/waterfox/libxul.so | grep 'not found'; then exit 1; fi
# icon packs (icons-src/pack.py builds the archive), Papirus with magenta folders by default
(cd "$(dirname "$0")/icons-src" && sha256sum -c icon-packs.sha256)
# tar and xz of the image: the build host has no xz
chroot "$r" tar -xJf - -C /usr/share/icons --no-same-owner --skip-old-files < "$(dirname "$0")/icons-src/icon-packs.tar.xz"
chmod 755 "$r/usr/share/icons" "$r/usr/local/sbin/lesbin-folder-color"
# SUDO_USER comes from a build host that calls this script through sudo; it names an
# account the image does not have, and papirus-folders exits 2 when getent cannot
# resolve it. Unset it so the script resolves root inside the chroot.
for t in Papirus Papirus-Dark; do
	chroot "$r" env -u SUDO_USER -u PKEXEC_UID USER_HOME=/root XDG_DATA_DIRS=/usr/share papirus-folders -C magenta -t $t ||
		{ echo "papirus-folders: echec sur le theme $t" >&2; exit 1; }
done
l=$(readlink "$r/usr/share/icons/Papirus/48x48/places/folder.svg")
[ "$l" = folder-magenta.svg ] || { echo "papirus-folders: folder.svg pointe sur '$l'" >&2; exit 1; }
grep -qx color=magenta "$r/var/lib/papirus-folders/keep"
for t in Papirus-Dark Flat-Remix-Magenta-Dark Delft Fluent kora-chameleon Newaita-reborn Rowaita Bloom manasarovar DamaDamas Adwaita++; do [ -f "$r/usr/share/icons/$t/index.theme" ] || { echo "missing icon theme $t" >&2; exit 1; }; done
echo '/usr/local/sbin/lesbin-folder-color >/dev/null 2>&1 &' >> "$r/etc/rc.local"
# Claude Code, its skills and plugins, and the Lua tools for BeamNG mods (claude-src/pack.sh builds the archive; no account data in it)
(cd "$(dirname "$0")/claude-src" && sha256sum -c claude-code.sha256)
chroot "$r" tar -xJf - -C / --no-same-owner < "$(dirname "$0")/claude-src/claude-code.tar.xz"
chmod 755 "$r/opt" "$r/usr/local/bin/claude"
for l in graphify graphify-mcp; do ln -sf /opt/lesbin-claude/bin/$l "$r/usr/local/bin/$l"; done
ln -sf /opt/lesbin-claude/rea-agents/scripts/rea.mjs "$r/usr/local/bin/rea"
ln -sf /opt/lesbin-claude/ccusage/src/cli.js "$r/usr/local/bin/ccusage"
for f in "$r/opt/lesbin-claude/rea-agents/scripts/rea.mjs" "$r/opt/lesbin-claude/ccusage/src/cli.js"; do chmod 755 "$f"; done
chroot "$r" sh -e <<'C'
export PATH=/usr/local/bin:/usr/bin:/bin HOME=/tmp/cc
mkdir -p $HOME; cd /tmp
claude --version; graphify --version; rea --version
echo 'print(1)' > a.lua; luacheck a.lua; luajit a.lua; lua5.1 a.lua
for c in lua-language-server jq fd entr gh git zip unzip curl node; do command -v $c; done
rm -rf /tmp/cc /tmp/a.lua
C
# Python bytecode of the modules must not ship: the test suite recreates it in
# the working tree and mklive copies the overlay as it is.
find "$r/usr/libexec/lesbin" -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null || true
[ -z "$(find "$r/usr/libexec/lesbin" -name '*.pyc' -print -quit)" ] || { echo "bytecode Python dans /usr/libexec/lesbin" >&2; exit 1; }
# nothing personal may ship
for f in .credentials.json history.jsonl projects; do [ ! -e "$r/etc/skel/.claude/$f" ] || { echo "personal file in skel: $f" >&2; exit 1; }; done
# web apps: presets in skel, Signal as a real program (it has no web version)
chmod 755 "$r/usr/local/bin/lesbin-webapp"
[ -f "$r/usr/share/webapp-manager/firefox/profile/user.js" ]
chroot "$r" test -x /usr/bin/signal-desktop # absolute link, must be followed inside the image
chroot "$r" python3 -c 'import setproctitle, tldextract, requests, PIL, bs4, configobj, gi; gi.require_version("XApp", "1.0"); from gi.repository import XApp'
# btop++ as task manager: menu entry and Ctrl+Shift+Esc (dconf default)
chroot "$r" dconf update
chroot "$r" test -s /etc/dconf/db/local
chroot "$r" sh -c 'command -v btop && command -v gnome-terminal' >/dev/null
# PipeWire first in the session (see lesbin-pipewire); the live build links the stock entry here
chmod 755 "$r/usr/local/libexec/lesbin-pipewire"
rm -f "$r/etc/xdg/autostart/pipewire.desktop"
cp "$(dirname "$0")/pipewire.desktop" "$r/etc/xdg/autostart/pipewire.desktop"; chmod 644 "$r/etc/xdg/autostart/pipewire.desktop"
grep -q lesbin_eq "$r/usr/share/cinnamon/cinnamon-settings/modules/cs_sound.py"
[ -f "$r/usr/share/nemo-python/extensions/lesbin-sidebar.py" ] && chroot "$r" sh -c "ls /usr/lib/nemo/extensions-3.0/libnemo-python.so" >/dev/null
# Docker at boot (root or sudo: nobody is put in the docker group), KDE Connect
for s in containerd docker; do chroot "$r" test -f /etc/sv/$s/run; ln -s /etc/sv/$s "$r/etc/runit/runsvdir/default/$s"; done
for c in docker dockerd containerd runc kdeconnect-cli; do chroot "$r" sh -c "command -v $c" >/dev/null || { echo "$c missing" >&2; exit 1; }; done
chroot "$r" docker compose version
chroot "$r" docker buildx version
chroot "$r" test -f /etc/xdg/autostart/org.kde.kdeconnect.daemon.desktop
# Bluetooth: BlueZ started at boot, plus the tools the clipboard applet and pairing need
chroot "$r" test -f /etc/sv/bluetoothd/run
ln -sfn /etc/sv/bluetoothd "$r/etc/runit/runsvdir/default/bluetoothd"
for c in bluetoothctl yad xclip xdotool; do chroot "$r" sh -c "command -v $c" >/dev/null || { echo "$c missing" >&2; exit 1; }; done
[ -n "$(find "$r/usr/lib" -name 'libspa-bluez5.so' -print -quit)" ] || { echo "libspa-bluetooth: plugin bluez5 absent" >&2; exit 1; }
# clipboard applet shipped system-wide, enabled by the panel default in the gschema override
[ -f "$r/usr/share/cinnamon/applets/spicy-clipboard-applet@Twilight0/metadata.json" ] || { echo "applet spicy clipboard absent" >&2; exit 1; }
# colord 1.4.7 aborts (free(): invalid pointer) when it creates storage.db itself: ship it empty, same schema
chroot "$r" python3 -I - <<'P'
import os, shutil, sqlite3
p = '/var/lib/colord/storage.db'
c = sqlite3.connect(p)
c.execute('CREATE TABLE IF NOT EXISTS devices (device_id TEXT PRIMARY KEY,device TEXT)')
c.execute('CREATE TABLE IF NOT EXISTS properties_v2 (device_id TEXT,property TEXT,value TEXT,PRIMARY KEY (device_id, property))')
c.execute('CREATE TABLE IF NOT EXISTS properties_pu (profile_id TEXT,property TEXT,uid INTEGER,value TEXT,PRIMARY KEY (profile_id, property, uid))')
c.commit(); c.close()
shutil.chown(p, 'colord', 'colord'); os.chmod(p, 0o644)
P
[ "$(chroot "$r" stat -c %U:%a /var/lib/colord/storage.db)" = colord:644 ]
# NVIDIA: the proprietary driver runs on its own stack; KFENCE samples an allocation there and DEBUG_PREEMPT
# logs "BUG: using __this_cpu_read()". Sampling off on machines with an NVIDIA card, before Xorg starts.
cat >> "$r/etc/rc.local" <<'K'
if grep -qs 0x10de /sys/bus/pci/devices/*/vendor && [ -w /sys/module/kfence/parameters/sample_interval ]; then echo 0 > /sys/module/kfence/parameters/sample_interval; fi
K
sh -n "$r/etc/rc.local"
grep -q kfence "$r/etc/rc.local"
# SSH off in the live system: its password is public and anon has sudo without password. mklive enabled it just before.
# The VM tests (vm/boot.sh) turn it on with a DMI serial number, which only the host of the VM can set.
rm -f "$r/etc/runit/runsvdir/default/sshd"
cat >> "$r/etc/rc.local" <<'S'
if grep -q 'root=live:' /proc/cmdline && [ "$(cat /sys/class/dmi/id/product_serial 2>/dev/null)" = lesbin-ssh-test ]; then ln -sfn /etc/sv/sshd /etc/runit/runsvdir/default/sshd; fi
S
sh -n "$r/etc/rc.local"
[ ! -e "$r/etc/runit/runsvdir/default/sshd" ] && [ ! -L "$r/etc/runit/runsvdir/default/sshd" ]
# Roadmap: fonts listed in fonts-removed.txt (one fc-scan family string per line) are not shipped; stale caches go with them.
# The packages stay installed: /etc/xbps.d/90-lesbin-fonts.conf (noextract) keeps xbps-pkgdb clean and stops updates from restoring the files.
find "$r/usr/share/fonts" -type f -print0 | xargs -0 fc-scan --format '%{file}\t%{family}\n' | while IFS="$(printf '\t')" read -r f fam; do
	grep -qxF -- "$fam" "$r/usr/share/lesbin/fonts-removed.txt" && rm -f -- "$f"
done
rm -f "$r"/var/cache/fontconfig/*
! find "$r/usr/share/fonts" -type f -print0 | xargs -0 fc-scan --format '%{family}\n' | grep -qxFf "$r/usr/share/lesbin/fonts-removed.txt"
xbps-pkgdb -r "$r" -C "$r/etc/xbps.d" cantarell-fonts dejavu-fonts-ttf gsfonts liberation-fonts-ttf
