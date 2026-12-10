# Audit — LesBin 0.14

Summary of the analysis of version 0.14 (without the reference machine).

## Identity

| Item | Value |
|---|---|
| Name | LesBin |
| Version | 0.14 |
| Base | Void Linux (unofficial) |
| Init | runit |
| Packages | XBPS 0.60.7 |
| Desktop | Cinnamon 6.6.7 (X11) |
| Kernel | 6.18.x |
| Boot | UEFI + Limine |

## Architecture

- filesystem overlay, not a fork;
- identity protected by `noextract=/etc/os-release`;
- 4 local packages, everything else comes from Void;
- Cinnamon/Nemo patches replayed at boot.

## Strengths

- consistent branding and experience;
- genuinely useful tools (isolated web-apps, equalizer, pinning, multi-OS menu);
- light and fast Void base;
- workstation preconfigured for AI and containers;
- reproducible `/etc/skel`.

## Weaknesses

1. **No versioned LesBin repository**: the local packages and patches cannot be
   distributed cleanly.
2. **Fragile boot patches**: they depend on Cinnamon's internal files.
3. **Rolling release without pinning**: limited reproducibility.
4. **No firewall** and active network services.
5. **Small swap** on high-RAM configurations.
6. **Mixed legacy** (hardware scripts, user themes).
7. **Third-party assets** to check before release.

## Recommendations

1. Create a repository (Forgejo/GitHub) with `rootfs/` + packages + a
   `lesbin-base` meta-package.
2. Replace the boot patches with packages that ship the modified files, or with
   XBPS hooks.
3. Pin kernel / NVIDIA / Cinnamon or keep a repository snapshot.
4. Add `nftables` and harden SSH.
5. Document every version (this repository).
6. Test the ISO in a VM before distributing it.

## One-page summary

> LesBin 0.14 — Void Linux remix (runit, XBPS, glibc, x86_64) with Cinnamon,
> full branding, ~970 packages including 4 local builds, and a home-grown tool
> layer (Waterfox web-apps, PipeWire equalizer, self-repairing Cinnamon patches,
> Conky, multi-OS Limine menu). A coherent and functional project, still
> hand-crafted.
