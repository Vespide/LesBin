#!/bin/sh
# Run as root on Void x86_64 (glibc). usage: build-in-void.sh MKLIVE_DIR OUTPUT_DIR
# Needs about 30 GB free where MKLIVE_DIR lives.
set -eu
unset TMPDIR
here=$(cd "$(dirname "$0")" && pwd); mk=$1; out=$2
R=https://repo-default.voidlinux.org/current
# The package builds write several GB of temporary files. A build host whose
# root filesystem is small can point them at another mount; /root otherwise.
export LESBIN_BUILD_TMP=${LESBIN_BUILD_TMP:-/root}
[ -f /root/localrepo/x86_64-repodata ] || sh "$here/build-calamares.sh" /root/localrepo
[ -f /root/localrepo/waterfox-6.7.9_1.x86_64.xbps ] || sh "$here/build-extras.sh" /root/localrepo
cd "$mk"
# LesBin: name and Waterfox instead of Firefox in mklive (safe to run twice)
sed -i '/lightdm-gtk-greeter cinnamon /s/ firefox"/"/' mkiso.sh
sed -i 's/void-live >/lesbin-live >/' dracut/vmklive/adduser.sh
sed -i 's/Void Linux/LesBin/g; /voidlinux\.org/d' data/issue
grep -rl VOID_LIVE . | xargs -r sed -i 's/VOID_LIVE/LESBIN_LIVE/g'
! grep 'lightdm-gtk-greeter cinnamon ' mkiso.sh | grep -q firefox
# -K keeps the mklive build directory: set LESBIN_KEEP_BUILDDIR=1 to inspect a failure
keep=
[ -z "${LESBIN_KEEP_BUILDDIR:-}" ] || keep=-K
SPLASH_IMAGE="$here/splash.png" ./mkiso.sh -a x86_64 -b cinnamon -d deb-steam -- \
	$keep \
	-r /root/localrepo -r $R/nonfree -r $R/multilib -r $R/multilib/nonfree \
	-k us -l en_US.UTF-8 -T "LesBin" -s xz -i gzip \
	-p "void-repo-nonfree void-repo-multilib void-repo-multilib-nonfree
	podman crun shadow fuse-overlayfs passt binutils curl wget xz zstd tar file gettext bubblewrap rsync btrfs-progs
	bluez bluez-obex libspa-bluetooth yad xclip xdotool
	steam libgcc-32bit libstdc++-32bit libdrm-32bit libglvnd-32bit mesa-dri-32bit
	xkill gamemode libgamemode libgamemode-32bit
	mesa-dri mesa-vulkan-radeon mesa-vulkan-intel mesa-vulkan-radeon-32bit mesa-vulkan-intel-32bit
	vulkan-loader vulkan-loader-32bit Vulkan-Tools mesa-demos
	nvidia580 nvidia580-libs-32bit linux-headers
	calamares limine os-prober efibootmgr dosfstools xdg-user-dirs libpulseaudio-32bit
	papirus-icon-theme papirus-folders yaru gtk-engine-murrine cups cups-filters cups-pk-helper system-config-printer alsa-plugins-32bit
	sublime-text4 waterfox conky-manager2 python3-tkinter nemo-python desktop-file-utils fontconfig
	nodejs git github-cli lua51 LuaJIT lua-language-server lesbin-luacheck jq fd entr zip unzip
	webapp-manager Signal-Desktop btop docker docker-buildx docker-compose kdeconnect" \
	-I "$here/overlay" -x "$here/postsetup.sh"
[ "$(stat -c %s void-live-x86_64-deb-steam-cinnamon.iso)" -gt 1000000000 ] || { echo "incomplete ISO (loop devices?)" >&2; exit 1; }
mv void-live-x86_64-deb-steam-cinnamon.iso "$out/lesbin-0.15-x86_64.iso"
