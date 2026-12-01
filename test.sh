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
b="$t/boot"; mkdir -p "$b/efi/EFI/Microsoft/Boot" "$b/efi/EFI/boot" "$b/efi/EFI/limine"
for f in "$b/efi/EFI/Microsoft/Boot/bootmgfw.efi" "$b/efi/EFI/boot/shimx64.efi" "$b/efi/EFI/limine/grubx64.efi" \
	"$b/vmlinuz-6.9.1_1" "$b/initramfs-6.9.1_1.img" "$b/vmlinuz-6.18.66_1" "$b/initramfs-6.18.66_1.img" "$b/vmlinuz-6.20.0_1"; do echo x > "$f"; done
printf '#!/bin/sh\necho /dev/z1 c12a7328-f81f-11d2-ba4b-00a0c93ec93b abcd\n' > "$t/bin/lsblk"
printf '#!/bin/sh\necho "%s/efi"\n' "$b" > "$t/bin/findmnt"; chmod +x "$t/bin/"*
printf 'FIRMWARE=uefi\nCMDLINE="root=UUID=1 ro"\nCONF=%s/c\nKPATH="guid(k)"\nBOOT=%s\n' "$b" "$b" > "$t/def"
lu="$here/overlay/usr/local/sbin/limine-update"
LIMINE_DEFAULT="$t/def" "$lu"
[ "$(grep '^/' "$b/c" | tr '\n' ,)" = "/LesBin 6.18.66_1,/LesBin 6.9.1_1,/Windows," ]
grep -q 'path: guid(abcd):/EFI/Microsoft/Boot/bootmgfw.efi$' "$b/c"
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
