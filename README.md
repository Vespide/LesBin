<p align="center">
  <img src="assets/lesbin-logo.svg" width="150" alt="Logo LesBin">
</p>

# LesBin

**LesBin** est une distribution *overlay* basée sur **Void Linux**, avec **Cinnamon** comme bureau par défaut et une couche d'outils maison. Ce dépôt contient toute la partie « LesBin » : branding, configuration système et bureau, scripts, réglages par défaut, icônes, fonds d'écran et manifeste des paquets.

> **Version :** 0.14
> **Base :** Void Linux (glibc, x86_64) · runit · XBPS
> **Bureau :** Cinnamon 6.6 / X11 / LightDM / PipeWire

---

## Notre approche

LesBin n'est pas un fork compilé de Void Linux. C'est une **surcouche reproductible** posée sur Void :

- Void fournit le noyau, les paquets, runit et XBPS ;
- LesBin fournit l'identité, les réglages, les outils et les correctifs ;
- les mises à jour restent celles de Void (`xbps-install -Su`) ;
- les personnalisations qui touchent des fichiers de paquets sont **réappliquées à chaque boot** par des scripts idempotents.

---

## Fonctionnalités

| Domaine | Détail |
|---|---|
| **Identité** | `os-release`, bannière, logo manchot, splash Limine, icônes d'applications web |
| **Boot** | UEFI + **Limine**, menu multi-OS généré par `limine-update`, noyau sur l'ESP via `/boot` en bind |
| **Bureau** | Cinnamon verrouillé par dconf : panneau, raccourcis, thème Otis, icônes Papirus-Dark, police du bureau |
| **Web-apps** | Profils Waterfox isolés (Claude, Discord, GitHub, Gmail, Telegram, Drive) via `lesbin-webapp` |
| **Audio** | Égaliseur 2 bandes (25 Hz / 9 kHz) intégré aux Réglages Cinnamon, via WirePlumber |
| **Nemo** | Overlay Glade, « Épingler au bureau », sélecteur de police du bureau |
| **Conky** | Suite de 7 modules (système, agents IA, audio, réseau, USB, VM, now-playing) |
| **Paquets** | 4 paquets locaux : Waterfox, WebApp Manager, Conky Manager 2, `lesbin-luacheck` |
| **Poste prêt à l'emploi** | `/etc/skel` préconfiguré (Claude, Graphify, REA, Docker, distrobox, Conky) |

---

## Contenu du dépôt

```
lesbin/
├── rootfs/            # arborescence à copier telle quelle sur /
│   ├── etc/           # os-release, dconf, xbps, lightdm, skel, rc.local…
│   └── usr/           # scripts /usr/local, icônes, schémas, fonds d'écran
├── assets/            # logo LesBin (SVG + PNG) utilisé par ce README
├── packages/          # manifeste des paquets + dépôt local
├── install/           # installateur de la surcouche
├── examples/          # fstab, hosts, limine, live.conf (à adapter)
└── docs/              # architecture, boot, bureau, outils, paquets, build, sécurité
```

Chaque fichier de `rootfs/` reflète son chemin réel sur le système (ex. `rootfs/etc/os-release` → `/etc/os-release`).

---

## Installation rapide

Sur une installation Void Linux neuve (UEFI, Cinnamon installé) :

```sh
git clone <votre-depot> lesbin
cd lesbin
sudo ./install/install.sh --dry-run   # vérifier
sudo ./install/install.sh             # appliquer
```

Puis adapter `examples/` (fstab, limine, hosts) et redémarrer. Voir `docs/06-install.md`.

---

## Ce qui n'est **pas** dans ce dépôt

Pour rester portable, la **machine de référence** est volontairement exclue :

- matériel, pilotes GPU, réglages NVIDIA, fréquences CPU ;
- UUID de partitions, GUID, `fstab` réel, `limine.conf` réel ;
- nom d'hôte, compte utilisateur, chemins `/home/...`, `/2tb` ;
- clés SSH, jetons, `.aws`, historiques, sauvegardes, jeux, AppImages ;
- binaires lourds (`/opt/lesbin-claude`, polices tierces, thème Conky externe).

Des **modèles** sont fournis dans `examples/` pour tout ce qui dépend de la machine.

---

## État et licence

- Projet public, en développement actif.
- **Dernier build : LesBin 0.14** (`lesbin-0.14-x86_64.iso`).
  SHA-256 : `f80ba931847464ccb5d094ea759a7cab1eb4323eda01cde543efa5a5539cb95d`
- Les scripts LesBin sont fournis pour ce projet.
- Les ressources tierces (fonds d'écran, polices, icônes, thème Conky, Cinnamon, Void) gardent **leurs licences respectives** — voir `NOTICE.md`.

---

## Documentation

| Fichier | Sujet |
|---|---|
| `docs/01-architecture.md` | Structure et principes |
| `docs/02-boot.md` | Limine, noyau, init, ISO live |
| `docs/03-desktop.md` | Cinnamon, dconf, thèmes, Conky |
| `docs/04-tools.md` | Outils `lesbin-*` |
| `docs/05-packages.md` | Paquets et dépôt local |
| `docs/06-install.md` | Installation pas à pas |
| `docs/07-build-iso.md` | Construction de l'ISO |
| `docs/08-security.md` | Sécurité et durcissement |
| `docs/09-audit-0.14.md` | Audit de la version 0.14 |
| `docs/10-release-0.14.md` | Build officiel 0.14 (ISO, empreinte) |
