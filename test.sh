#!/bin/sh
# Self-check for deb-install: fake xdeb/sudo, no system change. Run: ./test.sh
set -eu
here=$(cd "$(dirname "$0")" && pwd); t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
mkdir "$t/bin"; PATH="$t/bin:$PATH"; export T="$t"
cat > "$t/bin/xdeb" <<'X'
#!/bin/sh
[ -e "$T/refuse" ] && exit 1
echo "$@" >> "$T/args"
mkdir -p binpkgs datadir; : > binpkgs/demo-1.0_1.x86_64.xbps; : > datadir/postinst
X
printf '#!/bin/sh\necho "$@" >> "$T/log"\n' > "$t/bin/sudo"
chmod +x "$t/bin/"*; printf 'Package: demo\nVersion: 1:1.5.6-1ubuntu3\n' > "$t/control"
echo 2.0 > "$t/debian-binary"
tar -C "$t" -czf "$t/control.tar.gz" ./control
(cd "$t" && ar rc demo.deb debian-binary control.tar.gz && mv demo.deb "./-a b.deb")
di="$here/overlay/usr/local/bin/deb-install"
"$di" --native "$t/-a b.deb" "$t/-a b.deb" 2> "$t/err"
[ "$(grep -c 'binpkgs demo-1.0_1$' "$t/log")" = 2 ]
grep -q postinst "$t/err"
grep -q -- '--version=1.5.6 pkg.deb' "$t/args"
! "$di" --native "$t/none.deb" 2>/dev/null
: > "$t/refuse"; ! "$di" --native "$t/-a b.deb" 2>/dev/null
[ "$(grep -c xbps-install "$t/log")" = 2 ]
! "$di" --native 2>/dev/null
# default path: container created once, package handed to it, failure reported
printf '#!/bin/sh\n[ -e "$T/box" ]\n' > "$t/bin/podman"
cat > "$t/bin/distrobox" <<'X'
#!/bin/sh
echo "$1" >> "$T/dbx"
case $1 in
create) : > "$T/box" ;;
enter) for a; do :; done; [ -f "$a" ] && [ ! -e "$T/fail" ] ;;
esac
X
chmod +x "$t/bin/"*
"$di" "$t/-a b.deb" "$t/-a b.deb"
[ "$(tr '\n' ' ' < "$t/dbx")" = "create enter enter " ]
: > "$t/fail"; ! "$di" "$t/-a b.deb"
echo "test.sh: OK"
# limine-update: newest kernel first, kernels without initramfs skipped, Windows listed, /EFI/boot and ourselves not
b="$t/boot"; mkdir -p "$b/efi/EFI/Microsoft/Boot" "$b/efi/EFI/boot" "$b/efi/lesbin"
for f in "$b/efi/EFI/Microsoft/Boot/bootmgfw.efi" "$b/efi/EFI/boot/shimx64.efi" "$b/efi/lesbin/limine.efi" \
	"$b/vmlinuz-6.9.1_1" "$b/initramfs-6.9.1_1.img" "$b/vmlinuz-6.18.66_1" "$b/initramfs-6.18.66_1.img" "$b/vmlinuz-6.20.0_1"; do echo x > "$f"; done
printf '#!/bin/sh\necho /dev/z1 c12a7328-f81f-11d2-ba4b-00a0c93ec93b abcd\n' > "$t/bin/lsblk"
printf '#!/bin/sh\necho "%s/efi"\n' "$b" > "$t/bin/findmnt"; chmod +x "$t/bin/"*
printf 'FIRMWARE=uefi\nCMDLINE="root=UUID=1 ro"\nCONF=%s/c\nKPATH="guid(k)"\nBOOT=%s\n' "$b" "$b" > "$t/def"
lu="$here/overlay/usr/local/sbin/limine-update"
export DKMS_DIR="$t/dk" MODULES_DIR="$t/mod"
LIMINE_DEFAULT="$t/def" "$lu"
[ "$(grep '^/' "$b/c" | tr '\n' ,)" = "/LesBin 0.15 6.18.66_1,/LesBin 0.15 6.9.1_1,/Windows," ]
grep -q 'path: guid(abcd):/EFI/Microsoft/Boot/bootmgfw.efi$' "$b/c"
# NVIDIA DKMS: only the kernel with a built module is listed; none built -> every kernel stays
mkdir -p "$t/dk/nvidia" "$t/mod/6.9.1_1"; : > "$t/mod/6.9.1_1/nvidia.ko"
LIMINE_DEFAULT="$t/def" "$lu" 2>/dev/null
[ "$(grep '^/LesBin' "$b/c" | tr '\n' ,)" = "/LesBin 0.15 6.9.1_1," ]
rm "$t/mod/6.9.1_1/nvidia.ko"; LIMINE_DEFAULT="$t/def" "$lu" 2>/dev/null
[ "$(grep -c '^/LesBin' "$b/c")" = 2 ]; rm -r "$t/dk"; LIMINE_DEFAULT="$t/def" "$lu"
cp "$b/c" "$t/old"; rm "$b"/initramfs-*
! LIMINE_DEFAULT="$t/def" "$lu" 2>/dev/null; cmp "$b/c" "$t/old"
echo "limine-update: OK"
# lesbin-font-integrate: patched modules stay valid Python, unknown upstream text is left alone
python3 - "$here/overlay/usr/local/sbin/lesbin-font-integrate" <<'P'
import sys
m = {"__name__": "x"}
exec(open(sys.argv[1]).read(), m)
f = "class M:\n    def on(self):\n        if 1:\n" + m["FONTS_ANCHOR"]
d = "def on(self):\n        page = 1\n" + m["DESK_ANCHOR"]
for text, patch in ((f, m["patch_fonts"]), (d, m["patch_desktop"])):
    new = patch(text)
    compile(new, "t", "exec")
    assert m["MARK"] in new and patch("nothing") == "nothing"
g = '<child><object id="view_prefs_link_button"/><packing></packing></child><x/>'
assert m["patch_glade"](g) == g[:-4] + m["LINK"] + "<x/>" and m["patch_glade"]("<a/>") == "<a/>"
P
echo "lesbin-font-integrate: OK"
# menu icons: every icon offered in the LesBin section, and the default one, is shipped
python3 - "$here/overlay" <<'P'
import json, pathlib, re, sys
o = pathlib.Path(sys.argv[1]); apps = o / "usr/share/icons/hicolor/scalable/apps"
m = json.load(open(o / "usr/share/cinnamon/applets/menu@cinnamon.org/settings-override.json"))["menu-icon"]
assert m["default_category"] == m["icon_categories"][0]["name"]
s = (o / "usr/share/glib-2.0/schemas/90_void-deb.gschema.override").read_text()
names = m["icon_categories"][0]["icons"]
for n in names: assert (apps / f"{n}.svg").is_file(), n
assert m["default"] in names and re.search(r"app-menu-icon-name='(.*)'", s)[1] in names
P
echo "menu icons: OK"
# folder color: restored only when an update has put another color back
f="$t/ic/Papirus/48x48/places"; mkdir -p "$f"; printf '#!/bin/sh\necho "$@" >> "$T/pf"\n' > "$t/bin/papirus-folders"; chmod +x "$t/bin/papirus-folders"
fc() { ICONS="$t/ic" KEEP="$t/keep" sh "$here/overlay/usr/local/sbin/lesbin-folder-color"; }
ln -s folder-blue.svg "$f/folder.svg"; fc; [ ! -e "$t/pf" ]
echo color=magenta > "$t/keep"; fc; [ "$(cat "$t/pf")" = "-u -R" ]
ln -sf folder-magenta.svg "$f/folder.svg"; fc; [ "$(wc -l < "$t/pf")" = 1 ]
echo "folder color: OK"
# Claude Code in skel: valid settings, plugins all enabled from declared sources, no account data
python3 - "$here/overlay/etc/skel" <<'P'
import json, pathlib, sys
k = pathlib.Path(sys.argv[1]); s = json.load(open(k / ".claude/settings.json"))
for p in s["enabledPlugins"]: assert p.split("@")[1] in s["extraKnownMarketplaces"], p
assert list(json.load(open(k / ".claude.json"))) == ["mcpServers"]
assert sorted(x.name for x in (k / ".claude").iterdir()) == ["CLAUDE.md", "settings.json", "skills"]
for n in "graphify", "reverse-engineer-anything": assert (k / ".claude/skills" / n / "SKILL.md").is_file()
P
echo "claude skel: OK"
# web app presets: read as valid by the rules of WebApp Manager, icons shipped, launcher starts Waterfox on its own profile
python3 - "$here/overlay" <<'P'
import configparser, pathlib, sys
o = pathlib.Path(sys.argv[1]); l = sorted((o / "etc/skel/.local/share/applications").glob("WebApp-*.desktop"))
assert len(l) == 6
for f in l:
    c = configparser.RawConfigParser(); c.optionxform = str; c.read(f); d = c["Desktop Entry"]; code = f.stem[7:]
    assert d["StartupWMClass"] == f"WebApp-{code}" and d["Exec"] == f"lesbin-webapp {code} {d['Icon']} {d['X-WebApp-URL']}"
    assert (o / "usr/share/icons/hicolor/scalable/apps" / (d["Icon"] + ".svg")).is_file()
P
mkdir -p "$t/wam/firefox/profile" "$t/home"; : > "$t/wam/firefox/profile/user.js"
printf '#!/bin/sh\necho "$@" > "$T/wf"\n' > "$t/bin/waterfox"; chmod +x "$t/bin/waterfox"
HOME="$t/home" WAM="$t/wam" sh "$here/overlay/usr/local/bin/lesbin-webapp" X1 i https://x/
[ -f "$t/home/.local/share/ice/firefox/X1/user.js" ]
[ "$(cat "$t/wf")" = "--class WebApp-X1 --name WebApp-X1 --profile $t/home/.local/share/ice/firefox/X1 --no-remote https://x/" ]
echo "web apps: OK"
# conky: every file a widget loads is shipped, autostart points at the startup script
(cd "$here/overlay/etc/skel/.conky" && sh -n conky-startup.sh && [ "$(ls LesBin/lesbin.*.conf | wc -l)" = 7 ] &&
	for f in $(grep -ohE 'lesbin\.[a-z]+\.(lua|py|sh)|lesbin\.png' LesBin/*.conf | sort -u); do [ -f "LesBin/$f" ] || { echo "conky: $f missing" >&2; exit 1; }; done)
# conky: Lua syntax only, no setting that conky 1.25 removed or deprecated
(cd "$here/overlay/etc/skel/.conky/LesBin" && [ "$(grep -l '^conky.config = {' lesbin.*.conf | wc -l)" = 7 ] &&
	if grep -nE '^ *(own_window_(transparent|colour|argb_visual|argb_value)|out_to_(console|x)|xftalpha|xftfont|maximum_size)\b' lesbin.*.conf; then echo "conky: old setting" >&2; exit 1; fi)
echo "conky: OK"
# lesbin-pin-desktop: links files, copies launchers, pins twice only once, never overwrites
d="$t/pin"; mkdir -p "$d/Desktop" "$d/src"; printf '#!/bin/sh\necho "%s/Desktop"\n' "$d" > "$t/bin/xdg-user-dir"
printf '#!/bin/sh\n' > "$t/bin/notify-send"; chmod +x "$t/bin/"*
echo x > "$d/src/a b'\$(id).txt"; echo '[Desktop Entry]' > "$d/src/l.desktop"; chmod +x "$d/src/l.desktop"; echo '[Desktop Entry]' > "$d/src/dl.desktop"; echo old > "$d/Desktop/k.txt"; echo k > "$d/src/k.txt"
pd="$here/overlay/usr/local/bin/lesbin-pin-desktop"
for i in 1 2; do python3 "$pd" "file://$d/src/a%20b'%24%28id%29.txt" "$d/src/l.desktop" "$d/src/dl.desktop" "$d/src/k.txt"; done
[ "$(readlink "$d/Desktop/a b'\$(id).txt")" = "$d/src/a b'\$(id).txt" ] && [ -x "$d/Desktop/l.desktop" ] && [ ! -L "$d/Desktop/l.desktop" ]
[ "$(cat "$d/Desktop/k.txt")" = old ] && [ "$(ls "$d/Desktop" | wc -l)" = 5 ] && [ ! -x "$d/Desktop/dl.desktop" ] && [ ! -L "$d/Desktop/dl.desktop" ]
! python3 "$pd" "$d/none"
echo "pin to desktop: OK"
# Waterfox: uBlock Origin (Mozilla-signed file, pinned) and dark theme by default
(cd "$here/overlay/usr" && echo "5ffd52b863d5a02a639423e90252f7a7f8866c5599e360970f4d1f69dfc4b74a  share/lesbin/ublock-origin.xpi" | sha256sum -c - >/dev/null)
python3 -c 'import json, sys; p = json.load(open(sys.argv[1]))["policies"]; assert p["Extensions"]["Install"] == ["file:///usr/share/lesbin/ublock-origin.xpi"]' "$here/overlay/usr/lib/waterfox/distribution/policies.json"
grep -q 'firefox-compact-dark@mozilla.org' "$here/overlay/usr/lib/waterfox/lesbin.cfg"
echo "waterfox: OK"
# KFENCE off with an NVIDIA card: the line postsetup.sh puts in rc.local, on a fake /sys
kf=$(sed -n "/^cat >> .*rc.local.* <<'K'/,/^K$/p" "$here/postsetup.sh" | sed '1d;$d' | sed "s#/sys/#$t/sys/#g"); [ -n "$kf" ]
mkdir -p "$t/sys/module/kfence/parameters" "$t/sys/bus/pci/devices/a"; ki=$t/sys/module/kfence/parameters/sample_interval; kv=$t/sys/bus/pci/devices/a/vendor
echo 100 > "$ki"; echo 0x1002 > "$kv"; sh -ec "$kf"; [ "$(cat "$ki")" = 100 ]
echo 0x10de > "$kv"; sh -ec "$kf"; [ "$(cat "$ki")" = 0 ]
rm "$ki"; sh -ec "$kf"
echo "kfence: OK"
# live SSH off, on only in a live VM whose host sets the DMI serial
sf=$(sed -n "/^cat >> .*rc.local.* <<'S'/,/^S$/p" "$here/postsetup.sh" | sed '1d;$d' | sed "s#/proc/#$t/proc/#; s#/sys/class#$t/sys/class#; s#/etc/runit#$t/runit#"); [ -n "$sf" ]
grep -q '^rm -f "$r/etc/runit/runsvdir/default/sshd"$' "$here/postsetup.sh"
# work-ov has no vm/
[ ! -d "$here/vm" ] || grep -q -- '-smbios type=1,serial=lesbin-ssh-test' "$here/vm/boot.sh"
mkdir -p "$t/proc" "$t/sys/class/dmi/id" "$t/runit/runsvdir/default"; sl=$t/runit/runsvdir/default/sshd
ssh_case() { echo "$1" > "$t/proc/cmdline"; echo "$2" > "$t/sys/class/dmi/id/product_serial"; rm -f "$sl"; sh -ec "$sf"; }
ssh_case "root=live:CDLABEL=X ro" "Default string"; [ ! -L "$sl" ]
ssh_case "root=UUID=1 ro" lesbin-ssh-test; [ ! -L "$sl" ]
ssh_case "root=live:CDLABEL=X ro" lesbin-ssh-test; [ "$(readlink "$sl")" = /etc/sv/sshd ]
echo "live ssh: OK"
# btop++ as task manager: the menu entry and the shortcut start the same command
c='gnome-terminal --title=btop++ --geometry=120x36 -- btop'
grep -qx "Exec=$c" "$here/overlay/usr/local/share/applications/btop.desktop"
grep -qx "command='$c'" "$here/overlay/etc/dconf/db/local.d/00-lesbin-taskmanager"
grep -qx 'system-db:local' "$here/overlay/etc/dconf/profile/user"
echo "task manager: OK"
# sound: equalizer graph and file, Sound page patch, OSD extension enabled, overamplification on
python3 - "$here/overlay" "$t" <<'P'
import os, sys, configparser
o, t = sys.argv[1:]
os.environ["XDG_CONFIG_HOME"] = t + "/eq"; sys.dont_write_bytecode = True
sys.path.insert(0, o + "/usr/local/share/lesbin"); import lesbin_eq as e
assert e.load() == (0.0, 0.0)
e.save(6.0, -3.5); assert e.load() == (6.0, -3.5)
text = open(e.CONF).read()
assert '"Freq" = 25.0' in text and '"Freq" = 9000.0' in text and '"Mult" = 0.5012' in text and text.count("{") == text.count("}")
assert '"Mult" = 1.0000' in e.graph(-6, 0) and e.clean(99) == 12
open(e.CONF, "w").write("broken"); assert e.load() == (0.0, 0.0)
e.save(0, 0); assert not os.path.exists(e.CONF)
m = {"__name__": "x"}; exec(open(o + "/usr/local/sbin/lesbin-font-integrate").read(), m)
s = "class M:\n    def b(self):\n" + m["SOUND_ANCHOR"]; n = m["patch_sound"](s)
compile(n, "t", "exec"); assert m["MARK"] in n and "lesbin_eq" in n and m["patch_sound"]("x") == "x"
c = configparser.RawConfigParser(strict=True); c.read(o + "/usr/share/glib-2.0/schemas/90_void-deb.gschema.override")
assert c["org.cinnamon.desktop.sound"]["allow-amplified-volume"] == "true"
u = "OsdWithNumber@JosephMcc"
assert u in c["org.cinnamon"]["enabled-extensions"] and os.path.isfile(f"{o}/usr/share/cinnamon/extensions/{u}/extension.js")
assert "allow-amplified-volume" in open(f"{o}/usr/share/cinnamon/extensions/{u}/osdWithNumber.js").read()
P
sh -n "$here/overlay/usr/local/libexec/lesbin-pipewire"
echo "sound: OK"
python3 -c 'import sys; compile(open(sys.argv[1]).read(), "sidebar", "exec")' "$here/overlay/usr/share/nemo-python/extensions/lesbin-sidebar.py"
echo "nemo sidebar: OK"
# shortcuts, KDE Connect applet, Docker without the root-equivalent group
python3 - "$here/overlay" <<'P'
import json, pathlib, re, sys
o = pathlib.Path(sys.argv[1]); s = (o / "usr/share/glib-2.0/schemas/90_void-deb.gschema.override").read_text()
heads = re.findall(r"^\[.*\]$", s, re.M); assert len(heads) == len(set(heads)), "duplicate section"
assert "terminal=['<Alt>t', '<Primary><Alt>t']" in s
a = re.findall(r"'panel1:(\w+):(\d+):([^:']+):(\d+)'", re.search(r"^enabled-applets=.*$", s, re.M)[0])
assert len({(x[0], x[1]) for x in a}) == len(a) == len({x[3] for x in a})
assert max(int(x[3]) for x in a) < int(re.search(r"^next-applet-id=(\d+)", s, re.M)[1])
assert "kdecapplet@joejoetv" in [x[2] for x in a]
for u in "kdecapplet@joejoetv", "kdeccc@Severga": assert json.load(open(o / f"usr/share/cinnamon/applets/{u}/metadata.json"))["uuid"] == u
d = (o / "etc/dconf/db/local.d/01-lesbin-terminal").read_text()
assert "copy='<Primary>c'" in d and "paste='<Primary>v'" in d
assert "docker" not in re.search(r"defaultGroups:.*", (o / "etc/calamares/modules/users.conf").read_text())[0]
P
echo "shortcuts, kdeconnect, docker: OK"
# spicy clipboard: the applet ships system-wide, sits once on the left panel, and its tools are installed
python3 - "$here" <<'P'
import json, pathlib, re, sys
h = pathlib.Path(sys.argv[1]); u = "spicy-clipboard-applet@Twilight0"
assert json.load(open(h / "overlay/usr/share/cinnamon/applets" / u / "metadata.json"))["uuid"] == u
assert (h / "overlay/usr/share/cinnamon/applets" / u / "applet.js").is_file()
s = (h / "overlay/usr/share/glib-2.0/schemas/90_void-deb.gschema.override").read_text()
a = re.findall(r"'panel1:(\w+):(\d+):([^:']+):(\d+)'", re.search(r"^enabled-applets=.*$", s, re.M)[0])
assert [x for x in a if x[2] == u] == [("left", "2", u, "16")]
assert max(int(x[3]) for x in a) < int(re.search(r"^next-applet-id=(\d+)", s, re.M)[1])
b = (h / "build-in-void.sh").read_text()
for p in "bluez", "bluez-obex", "libspa-bluetooth", "yad", "xclip", "xdotool":
    assert re.search(r"(^|\s)" + p + r"(\s|$)", b, re.M), p
P
echo "spicy clipboard: OK"
# compositing: full-screen windows bypass the compositor, BlueZ starts at boot
d="$here/overlay/etc/dconf/db/local.d/02-lesbin-compositing"
grep -qx 'unredirect-fullscreen-windows=true' "$d"
grep -qx '\[org/cinnamon/muffin\]' "$d"
[ "$(sed -n '/^\[org\/cinnamon\/muffin\]/,/^\[/p' "$d" | grep -c '^unredirect-fullscreen-windows=true$')" = 1 ]
grep -q 'runsvdir/default/bluetoothd' "$here/postsetup.sh"
grep -q 'test -f /etc/sv/bluetoothd/run' "$here/postsetup.sh"
echo "compositing, bluetooth: OK"
