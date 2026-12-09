# Architecture

## Vue d'ensemble

```
                 ┌──────────────────────────────┐
                 │           LesBin             │
                 │  branding · dconf · outils   │
                 │  skel · paquets locaux       │
                 └──────────────┬───────────────┘
                                │ surcouche
                 ┌──────────────▼───────────────┐
                 │         Void Linux           │
                 │  noyau · runit · XBPS        │
                 │  Cinnamon · PipeWire · Xorg  │
                 └──────────────────────────────┘
```

LesBin est une **surcouche de système de fichiers** : le dépôt `rootfs/` est
copié sur `/`. Il n'y a pas de dépôt de paquets LesBin distant ; les paquets
viennent de Void (`current`, `multilib`, `nonfree`) et d'un dépôt local.

## Principes

1. **Ne pas forker Void.** On garde XBPS et les mises à jour upstream.
2. **Surcouche idempotente.** Les scripts qui modifient des fichiers de paquets
   (Cinnamon, Nemo) sont rejoués à chaque boot par `rc.local`.
3. **Identité protégée.** `noextract=/etc/os-release` empêche les paquets Void
   d'écraser l'identité LesBin.
4. **Machine-agnostique.** UUID, disques, matériel et comptes sont hors dépôt,
   remplacés par des modèles dans `examples/`.
5. **Poste prêt à l'emploi.** `/etc/skel` contient l'environnement complet
   (bureau, Conky, Claude, outils de dev).

## Arborescence fonctionnelle

| Chemin | Rôle |
|---|---|
| `/etc/os-release`, `/etc/issue` | identité |
| `/etc/xbps.d/lesbin.conf` | protection de l'identité |
| `/etc/dconf/db/local.d/` | réglages Cinnamon/GNOME verrouillés |
| `/etc/skel/` | profil utilisateur par défaut |
| `/usr/local/bin/lesbin-*` | outils utilisateur |
| `/usr/local/sbin/lesbin-*` | patchs système au boot |
| `/usr/local/share/lesbin/` | ressources des outils (Glade, égaliseur) |
| `/usr/local/libexec/lesbin-pipewire` | démarrage anticipé de PipeWire |
| `/usr/share/glib-2.0/schemas/90_void-deb.gschema.override` | défauts GSettings |
| `/usr/share/icons/hicolor/scalable/apps/lesbin-*` | icônes |
| `/usr/share/backgrounds/void-deb/` | fonds d'écran |

## Cycle de démarrage (résumé)

```
UEFI → Limine → noyau 6.18 → initramfs → runit
   → rc.local (patchs LesBin)
   → services (dbus, NetworkManager, lightdm…)
   → LightDM → Cinnamon → pipewire (autostart) → session
```

Détails dans `02-boot.md`.
