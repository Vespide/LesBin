# Outils LesBin

Tous les outils sont dans `rootfs/usr/local/`. Ils sont écrits en POSIX sh ou
Python 3 et n'ont pas de dépendance exotique.

## Utilisateur (`/usr/local/bin`)

### `lesbin-webapp CODENAME ICON URL`

Lance une **web-app Waterfox** avec un profil isolé, créé au premier lancement
(car `/etc/skel` ne peut pas contenir de chemins absolus).

```sh
lesbin-webapp Claude1003 lesbin-webapp-claude https://claude.ai/
```

Utilisé par les lanceurs `~/.local/share/applications/WebApp-*.desktop`
(Claude, Discord, GitHub, Gmail, Telegram, Drive).

### `lesbin-pin-desktop [file://URI | chemin]...`

Épingle fichiers, dossiers et lanceurs sur le bureau :

- les lanceurs `.desktop` sont **copiés** ;
- le reste est **lié** (symlink) ;
- rien n'est jamais écrasé (`nom (2).ext`) ;
- un `.desktop` n'est rendu exécutable que s'il est déjà installé/exécutable.

Appelé par Nemo (« Épingler au bureau »).

### `lesbin-desktop-font`

Sélecteur de police du bureau Nemo (Tkinter + `gsettings`). Ajouté aux Réglages
Cinnamon par `lesbin-font-integrate`.

### `docker` (shim)

Nomme les conteneurs sans `--name` d'après l'utilisateur (`login`, `login-2`…),
y compris sous `sudo` (via `SUDO_USER`). Tout le reste passe à `/usr/bin/docker`.

### `claude`

Lanceur système de Claude Code : pas d'auto-update, plugins préchargés depuis
`/opt/lesbin-claude/seed`.

### `deb-install` / `deb-install-gui`

Installe un `.deb` sur Void :

- par défaut : vrai `apt` dans un conteneur Ubuntu, export des menus/commandes ;
- `--native` : conversion en paquet XBPS via `xdeb`.

`deb-install-gui` garde le terminal ouvert pour lire le résultat.

## Système (`/usr/local/sbin`)

### `lesbin-font-integrate`

Ajoute « Police du bureau… » dans **Réglages → Polices**, **Réglages →
Bureau** et la fenêtre de personnalisation Nemo. Idempotent, rejoué au boot.

### `lesbin-folder-color`

Restaure la couleur Papirus enregistrée dans `/var/lib/papirus-folders/keep`
après une mise à jour de `papirus-icon-theme`.

### `limine-update`

Génère le menu Limine multi-OS (voir `02-boot.md`).

## Ressources (`/usr/local/share/lesbin`)

| Fichier | Rôle |
|---|---|
| `lesbin_eq.py` | égaliseur 2 bandes pour Cinnamon/WirePlumber |
| `nemo-desktop-overlay.glade` | overlay de la fenêtre « Personnaliser » de Nemo |

## Lancement précoce (`/usr/local/libexec`)

| Fichier | Rôle |
|---|---|
| `lesbin-pipewire` | démarre PipeWire avant `csd-media-keys` (sinon touches volume mortes) |

## Ajouter un outil

1. déposer le script dans `rootfs/usr/local/bin/` (ou `sbin/`) ;
2. `chmod +x` ;
3. documenter ici ;
4. si l'outil dépend d'un paquet, l'ajouter à `packages/README.md`.
