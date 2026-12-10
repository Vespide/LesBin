#!/bin/sh
# Builds calamares as a local xbps package. usage: build-calamares.sh REPO_DIR (root, Void x86_64)
set -eu
here=$(cd "$(dirname "$0")" && pwd); repo=$1; w=$(mktemp -d "${LESBIN_BUILD_TMP:-/root}/cala.XXXX")
echo "144cbbf6bdcebfb21685950db4f0777218519df095f62f4aa392f28348110d18  $here/calamares-src/calamares-3.4.3.tar.gz" | sha256sum -c
xbps-install -Sy gcc cmake ninja pkg-config extra-cmake-modules qt6-base-devel qt6-tools-devel qt6-tools qt6-svg-devel \
	yaml-cpp-devel kpmcore-devel libpwquality-devel python3-devel polkit-qt6-devel kf6-kcoreaddons-devel \
	boost-devel boost-python3 gettext kf6-kconfig-devel kf6-ki18n-devel kf6-kwidgetsaddons-devel libparted-devel libxcrypt-devel libxkbcommon-devel
tar -xf "$here/calamares-src/calamares-3.4.3.tar.gz" -C "$w" --strip-components=1
py=$(python3 -c 'import sys;print("python%d%d"%sys.version_info[:2])')
cmake -S "$w" -B "$w/b" -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr -DCMAKE_INSTALL_LIBDIR=lib \
	-DWITH_QT6=ON -DWITH_QML=OFF -DWITH_PYBIND11=OFF -DBOOSTPYTHON_COMPONENT="$py" -DBUILD_TESTING=OFF -DCMAKE_SHARED_LINKER_FLAGS=-Wl,--as-needed -DCMAKE_MODULE_LINKER_FLAGS=-Wl,--as-needed -DCMAKE_EXE_LINKER_FLAGS=-Wl,--as-needed \
	-DBUILD_SCHEMA_TESTING=OFF -DBUILD_CRASH_REPORTING=OFF -DINSTALL_CONFIG=OFF -DINSTALL_POLKIT=ON \
	-DSKIP_MODULES="webview packagechooserq welcomeq usersq summaryq localeq keyboardq finishedq notesqml zfs zfshostid plasmalnf tracking"
ninja -C "$w/b"; DESTDIR="$w/d" ninja -C "$w/b" install
# without KPMcore or Python, Calamares builds fine but cannot partition or install
for m in partition users mount unpackfs bootloader fstab shellprocess; do
	[ -d "$w/d/usr/lib/calamares/modules/$m" ] || { echo "module $m missing" >&2; exit 1; }
done
# the desktop icon of this edition is void-install.desktop
rm -f "$w/d/usr/share/applications/calamares.desktop"
mkdir -p "$repo"; cd "$repo"
ver=$(xbps-query -p pkgver boost-python3)
xbps-create -A x86_64 -n calamares-3.4.3_1 -s "Graphical installer (local build)" -m "local build" -l GPL-3.0-or-later -H https://calamares.io \
	-D "kpmcore>=0 yaml-cpp>=0 libpwquality>=0 qt6-base>=0 qt6-network>=0 qt6-xml>=0 qt6-widgets>=0 qt6-svg>=0 libparted>=0 kf6-ki18n>=0 kf6-kwidgetsaddons>=0 polkit-qt6>=0 kf6-kcoreaddons>=0 $ver python3>=0 boost-python3>=0 rsync>=0 efibootmgr>=0 dosfstools>=0 e2fsprogs>=0 os-prober>=0 parted>=0" "$w/d"
xbps-rindex -a "$repo"/*.xbps; rm -rf "$w"
