# Architecture

## Overview

```
                 ┌──────────────────────────────┐
                 │           LesBin             │
                 │  branding · dconf · tools    │
                 │  skel · local packages       │
                 └──────────────┬───────────────┘
                                │ overlay
                 ┌──────────────▼───────────────┐
                 │         Void Linux           │
                 │  kernel · runit · XBPS       │
                 │  Cinnamon · PipeWire · Xorg  │
                 └──────────────────────────────┘
```

LesBin is a **filesystem overlay**: the `rootfs/` tree is copied onto `/`.
There is no remote LesBin package repository; packages come from Void
(`current`, `multilib`, `nonfree`) and from a local repository.

## Principles

1. **Do not fork Void.** XBPS and upstream updates are kept.
2. **Idempotent overlay.** Scripts that modify package files (Cinnamon, Nemo)
   are replayed at every boot by `rc.local`.
3. **Protected identity.** `noextract=/etc/os-release` stops Void packages from
   overwriting the LesBin identity.
4. **Machine-agnostic.** UUIDs, disks, hardware and accounts stay out of the
   repository and are replaced by templates in `examples/`.
5. **Ready-to-use workstation.** `/etc/skel` holds the full environment
   (desktop, Conky, Claude, dev tools).

## Functional tree

| Path | Role |
|---|---|
| `/etc/os-release`, `/etc/issue` | identity |
| `/etc/xbps.d/lesbin.conf` | identity protection |
| `/etc/dconf/db/local.d/` | locked Cinnamon/GNOME settings |
| `/etc/skel/` | default user profile |
| `/usr/local/bin/lesbin-*` | user tools |
| `/usr/local/sbin/lesbin-*` | boot-time system patches |
| `/usr/local/share/lesbin/` | tool resources (Glade, equalizer) |
| `/usr/local/libexec/lesbin-pipewire` | early PipeWire startup |
| `/usr/share/glib-2.0/schemas/90_void-deb.gschema.override` | GSettings defaults |
| `/usr/share/icons/hicolor/scalable/apps/lesbin-*` | icons |
| `/usr/share/backgrounds/void-deb/` | wallpapers |

## Boot cycle (summary)

```
UEFI → Limine → kernel 6.18 → initramfs → runit
   → rc.local (LesBin patches)
   → services (dbus, NetworkManager, lightdm…)
   → LightDM → Cinnamon → pipewire (autostart) → session
```

Details in `02-boot.md`.
