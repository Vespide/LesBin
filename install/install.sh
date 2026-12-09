#!/bin/sh
# LesBin overlay installer
# Applies rootfs/ onto a Void Linux system.
#
#   sudo ./install/install.sh --dry-run
#   sudo ./install/install.sh
#   sudo ./install/install.sh --seed-user <login>
#
set -eu

ROOT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
SRC="$ROOT_DIR/rootfs"
DRY=0
SEED_USER=""
BACKUP=1

usage() {
	cat <<'EOF'
Usage: install.sh [options]

  --dry-run          list files that would be installed, change nothing
  --seed-user LOGIN  copy rootfs/etc/skel into LOGIN's home (no overwrite)
  --no-backup        do not back up overwritten files
  -h, --help         show this help
EOF
}

while [ $# -gt 0 ]; do
	case "$1" in
		--dry-run)   DRY=1 ;;
		--seed-user) shift; SEED_USER="${1:?--seed-user needs a login}" ;;
		--no-backup) BACKUP=0 ;;
		-h|--help)   usage; exit 0 ;;
		*) echo "unknown option: $1" >&2; usage; exit 1 ;;
	esac
	shift
done

[ "$(id -u)" -eq 0 ] || { echo "error: run as root" >&2; exit 1; }
[ -d "$SRC" ] || { echo "error: $SRC not found" >&2; exit 1; }

if [ -r /etc/os-release ]; then
	. /etc/os-release
	[ "${ID:-}" = void ] || echo "warning: detected ID='${ID:-?}', expected 'void'" >&2
fi

# --- seed an existing user -------------------------------------------------
if [ -n "$SEED_USER" ]; then
	home=$(getent passwd "$SEED_USER" | cut -d: -f6)
	[ -n "$home" ] && [ -d "$home" ] || { echo "error: no home for $SEED_USER" >&2; exit 1; }
	if [ "$DRY" -eq 1 ]; then
		echo "would copy $SRC/etc/skel/. -> $home/ (no overwrite)"
	else
		cp -an "$SRC/etc/skel/." "$home/"
		chown -R "$SEED_USER:$SEED_USER" "$home" 2>/dev/null || true
		echo "seeded $home"
	fi
	exit 0
fi

# --- dry run ---------------------------------------------------------------
if [ "$DRY" -eq 1 ]; then
	( cd "$SRC" && find . -type f | sed 's|^\.||' | sort )
	exit 0
fi

# --- backup ----------------------------------------------------------------
if [ "$BACKUP" -eq 1 ]; then
	bak="/var/backups/lesbin-$(date +%Y%m%d-%H%M%S)"
	( cd "$SRC" && find . -type f ) | while IFS= read -r f; do
		if [ -e "/$f" ]; then
			mkdir -p "$bak/$(dirname "$f")"
			cp -a "/$f" "$bak/$f"
		fi
	done
	echo "backup of overwritten files: $bak"
fi

# --- install ---------------------------------------------------------------
echo "copying $SRC -> /"
cp -a "$SRC/." /

# --- refresh caches --------------------------------------------------------
glib-compile-schemas /usr/share/glib-2.0/schemas 2>/dev/null || true
dconf update 2>/dev/null || true
gtk-update-icon-cache -f -t /usr/share/icons/hicolor 2>/dev/null || true
update-desktop-database /usr/share/applications 2>/dev/null || true
update-mime-database /usr/share/mime 2>/dev/null || true
fc-cache -f 2>/dev/null || true
if command -v limine-update >/dev/null 2>&1; then
	limine-update 2>/dev/null || true
fi

cat <<'EOF'

LesBin overlay installed.

Next steps:
  - adapt /etc/fstab        (examples/fstab.example)
  - adapt /etc/default/limine then run: limine-update
  - adapt /etc/hosts        (examples/hosts.example)
  - for an existing user:  sudo ./install/install.sh --seed-user <login>
  - reboot
EOF
