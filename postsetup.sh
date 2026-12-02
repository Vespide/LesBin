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
