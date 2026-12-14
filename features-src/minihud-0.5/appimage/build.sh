#!/usr/bin/env bash
# build.sh: makes ../minihud-0.5-x86_64.AppImage from the files of minihud 0.5 (the layer must be built already: ../install.sh or gcc). Needs mksquashfs; runtime-x86_64 = AppImage type2 runtime (continuous, sha256 617aa773...).
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"; V=0.5; OUT=../minihud-$V-x86_64.AppImage
echo "617aa77314d57c8b8e4fae9c3f0b35af7b30d5529cb69e98f64f92510ed98a46  runtime-x86_64" | sha256sum -c --quiet
rm -rf AppDir; mkdir -p AppDir/usr/lib/minihud
cp ../minihud ../minihud-settings ../minihud_config.py ../minihud_font.py ../libminihud.so ../minihud_layer.json AppDir/usr/lib/minihud/
(cd .. && ./minihud --test >/dev/null) # the files that go in must pass their own test
cat > AppDir/AppRun <<'R'
#!/bin/sh
# minihud AppImage. First start: installs minihud into ~/.local/share/minihud (commands minihud and minihud-settings, menu entry);
# when this version is installed already, nothing is installed. Then: no arguments = the settings window; GAME [ARGS] = the game with minihud;
# --test = self-check; --help.
V=0.5
HERE="$(dirname "$(readlink -f "$0")")"; L="$HERE/usr/lib/minihud"; export PYTHONDONTWRITEBYTECODE=1
D="$HOME/.local/share/minihud"; B="$HOME/.local/bin"; A="$HOME/.local/share/applications/minihud-settings.desktop"
say() { echo "minihud: $*" >&2; }
command -v python3 >/dev/null || { say "needs python3"; exit 1; }
case "${1:-}" in -h|--help) echo "${APPIMAGE:-$0} [GAME ARGS | --settings | --test]: installs minihud $V once, then opens the settings or runs the game with minihud"; exit 0 ;;
                 --test) exec python3 "$L/minihud" --test ;; esac
installed() { [ "$(cat "$D/version" 2>/dev/null)" = "$V" ] && [ -x "$D/$V/minihud" ] && [ "$(readlink -f "$B/minihud")" = "$(readlink -f "$D/$V/minihud")" ]; }
install_it() {
  for f in "$B/minihud" "$B/minihud-settings"; do
    if [ -e "$f" ] && [ ! -L "$f" ]; then say "$f is a file, not a link: not installing over it"; return 1; fi
  done
  mkdir -p "$D/$V.new" "$B" "${A%/*}" "$HOME/.local/share/icons/hicolor/scalable/apps" || return 1
  cp "$L"/* "$D/$V.new/" && rm -rf "$D/$V" && mv "$D/$V.new" "$D/$V" || return 1
  { echo "$(date '+%F %T') before $V:"; for f in "$B/minihud" "$B/minihud-settings"; do echo "$f -> $(readlink "$f" 2>/dev/null)"; done; } >> "$D/install.log"
  ln -sfn "$D/$V/minihud" "$B/minihud" && ln -sfn "$D/$V/minihud-settings" "$B/minihud-settings" || return 1
  cp "$HERE/minihud.svg" "$HOME/.local/share/icons/hicolor/scalable/apps/minihud.svg"
  printf '%s\n' '[Desktop Entry]' Type=Application 'Name=minihud settings' 'Comment=FPS, GPU and CPU inside Vulkan games' \
    "Exec=\"$B/minihud-settings\"" Icon=minihud 'Categories=Settings;Game;' > "$A"
  echo "$V" > "$D/version"; say "minihud $V installed ($B/minihud, $B/minihud-settings)"
}
if installed || install_it; then L="$D/$V"; else say "runs from the AppImage, not installed"; fi
case "${1:-}" in
  ""|--settings) [ $# -gt 0 ] && shift; exec python3 "$L/minihud-settings" "$@" ;;
  *) exec python3 "$L/minihud" "$@" ;;
esac
R
chmod +x AppDir/AppRun AppDir/usr/lib/minihud/minihud AppDir/usr/lib/minihud/minihud-settings
printf '%s\n' '[Desktop Entry]' Type=Application Name=minihud 'Comment=FPS, GPU and CPU inside Vulkan games' Exec=minihud Icon=minihud 'Categories=Utility;' Terminal=false > AppDir/minihud.desktop
cat > AppDir/minihud.svg <<'R'
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="10" fill="#111"/><text x="32" y="27" font-family="monospace" font-weight="bold" font-size="20" fill="#ff69b4" text-anchor="middle">FPS</text><text x="32" y="50" font-family="monospace" font-weight="bold" font-size="18" fill="#00ff00" text-anchor="middle">GPU</text></svg>
R
ln -s minihud.svg AppDir/.DirIcon
desktop-file-validate AppDir/minihud.desktop
rm -f fs.squashfs; mksquashfs AppDir fs.squashfs -root-owned -noappend -comp gzip -quiet
cat runtime-x86_64 fs.squashfs > "$OUT.new"; chmod +x "$OUT.new"; mv "$OUT.new" "$OUT"; rm fs.squashfs
ls -la "$OUT"; sha256sum "$OUT"
