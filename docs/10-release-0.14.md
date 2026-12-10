# Official build — LesBin 0.14

**LesBin 0.14 is the latest published build.** This document freezes its
identity.

## Image

| Field | Value |
|---|---|
| Name | `lesbin-0.14-x86_64.iso` |
| Size | ≈ 4.1 GiB (4,342,947,840 bytes) |
| Date | 3 December 2026 |
| SHA-256 | `f80ba931847464ccb5d094ea759a7cab1eb4323eda01cde543efa5a5539cb95d` |

The image is not versioned in this repository (it exceeds the GitHub limit). It
is kept on the server, in `share/LesBin/`.

## System identity

| Item | Value |
|---|---|
| Distribution | LesBin |
| Version | 0.14 |
| Base | Void Linux (glibc, x86_64) |
| Init | runit |
| Packages | XBPS 0.60.7, ~970 packages |
| Desktop | Cinnamon 6.6.7 (X11) |
| Session | LightDM + GTK greeter |
| Kernel | 6.18.x |
| Boot | UEFI + Limine |
| Audio | PipeWire / WirePlumber + 2-band equalizer |

## Contents

- full branding (`os-release`, `issue`, logo, splash, wallpapers);
- desktop locked through dconf / GSettings;
- home-grown tools: `lesbin-webapp`, `lesbin-pin-desktop`,
  `lesbin-desktop-font`, `lesbin-font-integrate`, `lesbin-folder-color`,
  `limine-update`, `lesbin-pipewire`, `lesbin_eq.py`;
- 4 local packages: `waterfox`, `webapp-manager`, `conky-manager2`,
  `lesbin-luacheck`;
- `/etc/skel` ready to use (Cinnamon, Conky, Claude, containers).

## Verify the image

```sh
sha256sum lesbin-0.14-x86_64.iso
# f80ba931847464ccb5d094ea759a7cab1eb4323eda01cde543efa5a5539cb95d
```

## History

- **0.14** — latest published build (this document).
- Earlier builds and the contents of the former GitHub repository are kept in
  the `legacy-2026-12-02` branch.
