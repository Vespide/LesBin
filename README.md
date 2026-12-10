# LesBin (unofficial Void Linux derivative)

**Version 0.15** - `lesbin-0.15-x86_64.iso`, 4 308 885 504 bytes, SHA-256
`f7832aef5846f69fad793795641e4f565df79b536456d4dde361ac2c466db6af`.
Build it with `./build-in-void.sh` (see *Rebuild* below); the checksum file
is attached to the `v0.15` release, the 4.3 GiB image is not, because GitHub
caps a release asset at 2 GiB.

Void Linux x86_64 glibc + Cinnamon, able to install Debian/Ubuntu `.deb` packages.
Steam, 32-bit libraries, Vulkan and the NVIDIA 580 driver (DKMS) are included; nouveau is disabled.
Unofficial derivative, not affiliated with the Void Linux project or Canonical.

## Usage
- Live account: `anon` / `voidlinux` (root: `voidlinux`). SSH is off in the live system; `vm/boot.sh` turns it on for the tests (DMI serial `lesbin-ssh-test`, live only).
- Install to disk: **Install LesBin** icon (Calamares). Text fallback: `sudo void-installer`, **Local** source.
  Next to another system: "Replace a partition" (free space or a partition you can lose) or "Manual", never "Erase disk".
- `deb-install file.deb` (or double-click): Ubuntu 24.04 container, apt, postinst. Needs Internet;
  in the live system the container lives in RAM and, with Steam on top, the live space fills up. Install to disk to play games.
- Not tested: NVIDIA on real hardware, games, Proton, sound, Wi-Fi.
- Installed system: boots with **Limine** (menu: LesBin, Windows, other Linux systems). Regenerate it with `sudo limine-update`.
  Manual partitioning: a 2 GiB FAT32 `/boot` is required; GPT disk in UEFI mode, MBR in BIOS mode.
  In BIOS mode, Limine goes to the disk holding `/boot` (the choice on screen is ignored).
  The live system and `void-installer` (fallback) still use GRUB/isolinux.
- Wallpapers: `/usr/share/backgrounds/void-deb`. Menu settings: `/etc/skel/.config/cinnamon`.
- Default language: English (can be changed in the installer). Otis theme (GPL-3), Yaru-magenta icons, Bibata-Modern-Amber cursor.
- Panel: Settings, Terminal, Files, Waterfox. Printers: menu > Print Settings (CUPS).
- Sublime Text 4 is the default text editor, Waterfox the default browser. Conky Manager 2 is included.
- Waterfox and Conky Manager 2 are local packages: **they do not update by themselves**. To update Waterfox, change the
  version and the SHA512 in `build-extras.sh`, and the package file name in `build-in-void.sh`, then rebuild.
- Desktop font tool (`lesbin-desktop-font`): desktop right-click menu, Customize window, Settings > Desktop and > Font Selection.
  `lesbin-font-integrate` restores this integration at every boot, because package updates overwrite it.
- "Make file as exe" in the Nemo right-click menu.
- QWERTY keyboard (`us`) by default, **Super+Space** switches to `fr`. Panel on the left.
- Installed system: root locked (use `sudo`), SSH off, no `anon` account and no autologin.
- `deb-install --native file.deb`: xdeb conversion, without postinst, for simple packages.
- Limits: drivers, kernels and systemd services do not work. Only open .deb files you trust.

## Rebuild (root, Void x86_64)
About 30 GB of free space needed, and Internet access (packages, Waterfox archive).

`build-calamares.sh` builds Calamares 3.4.3 (GPL-3) from `calamares-src/`; `build-extras.sh` packages Waterfox and builds
Conky Manager 2 (GPL-3) from `conky-src/`. Archives are checked against pinned checksums.

    ./build-in-void.sh /path/to/void-mklive /path/to/output

void-mklive 92e580a90a5e806649f95b772650f03a598c9f35, xdeb v1.5 (MIT), distrobox 1.8.2.6 (GPL-3).
`./test.sh`: self-checks for deb-install, limine-update and lesbin-font-integrate.
`mkicon.py` draws the penguin icon, `mksplash.py` the boot logos.
`script/`: the original scripts (labels translated). `vm/`: helpers used to build and test in QEMU.
