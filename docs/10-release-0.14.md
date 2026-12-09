# Build officiel — LesBin 0.14

**LesBin 0.14 est le dernier build publié.** Ce document fige son identité.

## Image

| Champ | Valeur |
|---|---|
| Nom | `lesbin-0.14-x86_64.iso` |
| Taille | ≈ 4,1 Gio (4 342 947 840 octets) |
| Date | 3 décembre 2026 |
| SHA-256 | `f80ba931847464ccb5d094ea759a7cab1eb4323eda01cde543efa5a5539cb95d` |

L'image n'est pas versionnée dans ce dépôt (dépasse la limite GitHub). Elle est
conservée sur le serveur, dans `partage/LesBin/`.

## Identité du système

| Élément | Valeur |
|---|---|
| Distribution | LesBin |
| Version | 0.14 |
| Base | Void Linux (glibc, x86_64) |
| Init | runit |
| Paquets | XBPS 0.60.7, ~970 paquets |
| Bureau | Cinnamon 6.6.7 (X11) |
| Session | LightDM + greeter GTK |
| Noyau | 6.18.x |
| Boot | UEFI + Limine |
| Audio | PipeWire / WirePlumber + égaliseur 2 bandes |

## Contenu

- branding complet (`os-release`, `issue`, logo, splash, fonds d'écran) ;
- bureau verrouillé par dconf / GSettings ;
- outils maison : `lesbin-webapp`, `lesbin-pin-desktop`,
  `lesbin-desktop-font`, `lesbin-font-integrate`, `lesbin-folder-color`,
  `limine-update`, `lesbin-pipewire`, `lesbin_eq.py` ;
- 4 paquets locaux : `waterfox`, `webapp-manager`, `conky-manager2`,
  `lesbin-luacheck` ;
- `/etc/skel` prêt à l'emploi (Cinnamon, Conky, Claude, conteneurs).

## Vérifier l'image

```sh
sha256sum lesbin-0.14-x86_64.iso
# f80ba931847464ccb5d094ea759a7cab1eb4323eda01cde543efa5a5539cb95d
```

## Historique

- **0.14** — dernier build publié (ce document).
- Les builds antérieurs et le contenu de l'ancien dépôt GitHub sont conservés
  dans la branche `legacy-2026-12-02`.
