# Paquets

## Sources

LesBin n'a **pas de dépôt distant**. Les paquets viennent de :

| Source | Usage |
|---|---|
| `repo-default.voidlinux.org/current` | base |
| `.../current/multilib` | 32 bits (Steam, Wine…) |
| `.../current/nonfree` | pilotes propriétaires |
| `.../current/multilib/nonfree` | 32 bits nonfree |
| **dépôt local** | paquets construits pour LesBin |

Configuration de protection de l'identité : `rootfs/etc/xbps.d/lesbin.conf`.

## Dépôt local

Sur la machine de référence : `/root/localrepo`. Quatre paquets :

| Paquet | Version | Licence |
|---|---|---|
| `waterfox` | 6.7.9_1 | MPL-2.0 |
| `webapp-manager` | 1.4.6_1 | GPL-3.0 |
| `conky-manager2` | 2.7_1 | GPL-3.0 |
| `lesbin-luacheck` | 1.1.2_1 | MIT |

Voir `packages/localrepo.list` pour les métadonnées et
`packages/package-list.txt` pour l'ensemble des paquets de la version 0.14.

## Mettre en place le dépôt local

```sh
# 1. Construire les paquets avec void-packages / xbps-src
cd void-packages
./xbps-src pkg waterfox webapp-manager conky-manager2 lesbin-luacheck

# 2. Copier les .xbps dans le dépôt
mkdir -p /root/localrepo
cp hostdir/binpkgs/*.xbps /root/localrepo/

# 3. Indexer
xbps-rindex -a /root/localrepo/*.xbps
xbps-rindex -c /root/localrepo

# 4. Déclarer le dépôt
mkdir -p /etc/xbps.d
echo 'repository=/root/localrepo' | sudo tee /etc/xbps.d/10-localrepo.conf
sudo xbps-install -S
```

## Mettre à jour

```sh
sudo xbps-install -Su          # système
sudo xbps-remove -O            # purger les anciennes versions
```

Après une mise à jour :

```sh
sudo glib-compile-schemas /usr/share/glib-2.0/schemas
sudo dconf update
sudo limine-update             # si le noyau a changé
```

Les patchs Cinnamon/Nemo sont rejoués automatiquement au boot.

## Logiciels notables de la version 0.14

- **Bureau** : Cinnamon 6.6, Nemo, LightDM, PipeWire/WirePlumber
- **Web** : Waterfox 6.7, WebApp Manager
- **Conteneurs** : Docker 29, Podman 6, distrobox, containerd
- **Dev** : Python 3.14, Node 24, GCC 14, MesaLab 26.2
- **Système** : noyau 6.18, runit, XBPS 0.60
- **IA** : Claude Code, Graphify, REA (hors dépôt, voir `NOTICE.md`)

## Paquets matériels

Les pilotes (NVIDIA, firmware) et les paquets liés au matériel de la machine de
référence ne font pas partie de la couche LesBin : ils s'installent selon la
machine cible.
