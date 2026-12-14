#!/usr/bin/env bash
# ./install.sh: build and put the minihud command into ~/.local/bin (a link to this folder; replaces the link of another version). ./install.sh remove: undo.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
L=~/.local/bin/minihud; D=~/.local/share/applications/minihud-settings.desktop
for l in "$L" "$L-settings"; do if [ -e "$l" ] && [ ! -L "$l" ]; then echo "$l is not a link, stop"; exit 1; fi; done
if [ "${1:-}" = remove ]; then rm -f "$L" "$L-settings" "$D" libminihud.so; echo "removed"; exit; fi
gcc -O2 -Wall -Wextra -shared -fPIC -fvisibility=hidden -I. layer.c -o libminihud.so.new
mv libminihud.so.new libminihud.so # a running game keeps the old file
chmod +x minihud; ./minihud --test
mkdir -p ~/.local/bin; ln -sfn "$PWD/minihud" "$L"; ln -sfn "$PWD/minihud-settings" "$L-settings"
mkdir -p "${D%/*}"
printf '%s\n' '[Desktop Entry]' Type=Application 'Name=minihud settings' "Exec=\"$L-settings\"" Icon=preferences-system 'Categories=Settings;' > "$D"
echo "OK. Run: minihud <game> [args], minihud-settings"
