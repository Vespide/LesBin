# Bureau

## Pile

| Élément | Choix |
|---|---|
| Environnement | **Cinnamon 6.6** |
| Serveur graphique | X11 (Xorg) |
| Gestionnaire de session | **LightDM** (greeter GTK) |
| Audio | **PipeWire / WirePlumber** |
| Fichiers | **Nemo** (patché) |
| Thème | **Otis** |
| Icônes | **Papirus-Dark** (`papirus-folders`) |
| Curseur | **Bibata-Modern-Amber** |
| Police système | Sans 9 |
| Police du bureau Nemo | Oswald 10 |
| Terminal | GNOME Terminal, police Oswald Code 12 |

## Réglages verrouillés (dconf)

`/etc/dconf/db/local.d/` :

| Fichier | Contenu |
|---|---|
| `00-lesbin-taskmanager` | `Ctrl+Shift+Esc` → btop++ |
| `01-lesbin-terminal` | `Ctrl+C` / `Ctrl+V` copier/coller |
| `10-lesbin-desktop` | panneau, applets, raccourcis, thèmes, polices, Nemo, gestes |

`/etc/dconf/profile/user` charge `user-db:user` puis `system-db:local` : les
valeurs LesBin sont des **défauts**, l'utilisateur peut les surcharger.

Appliquer après modification :

```sh
sudo dconf update
```

## Défauts GSettings

`/usr/share/glib-2.0/schemas/90_void-deb.gschema.override` fixe :

- sources clavier `us` + `fr` ;
- panneau unique à gauche, hauteur 37 px ;
- icône de menu `lesbin-penguin-hex-lisere` ;
- applets : menu, fenêtres groupées, systray, notifications, périphériques,
  clavier, favoris, KDE Connect, réseau, son, alimentation, calendrier, coin ;
- extension `OsdWithNumber` ;
- fond d'écran `penguin-linux-4k-83.jpg` (zoom) ;
- thème Otis, icônes Papirus-Dark, curseur Bibata ;
- Nemo : double-clic, dates ISO, lancement des fichiers exécutables…

Recompiler :

```sh
sudo glib-compile-schemas /usr/share/glib-2.0/schemas
```

## Patchs Cinnamon / Nemo

Trois éléments sont ajoutés à des fichiers de paquets, donc rejoués au boot :

1. **`lesbin-font-integrate`** — bouton « Police du bureau » dans Réglages →
   Polices, et lien dans la fenêtre « Personnaliser » de Nemo.
2. **`lesbin-folder-color`** — restaure la couleur Papirus après une MAJ de
   `papirus-icon-theme`.
3. **`lesbin-nemo`** — overlay Glade via `G_RESOURCE_OVERLAYS`
   (`/etc/profile.d/lesbin-nemo.sh`).

## PipeWire

`/etc/xdg/autostart/pipewire.desktop` lance `/usr/local/libexec/lesbin-pipewire`
en *EarlyInitialization* : PipeWire démarre avant `csd-media-keys`, sinon les
touches de volume restent mortes.

## Égaliseur

`/usr/local/share/lesbin/lesbin_eq.py` écrit
`~/.config/wireplumber/wireplumber.conf.d/60-lesbin-eq.conf` et pilote les
sorties actives via `pw-cli`. Deux bandes : 25 Hz et 9 kHz, ±12 dB, préampli
automatique pour éviter l'écrêtage.

## Conky

`/etc/skel/.conky/LesBin/` contient 7 modules autonomes :

| Module | Rôle |
|---|---|
| `lesbin.system` | CPU, RAM, température, gouverneur |
| `lesbin.agents` | processus IA (Claude, Codex…) |
| `lesbin.audio` | volume, sortie |
| `lesbin.net` | trafic, IP |
| `lesbin.usb` | périphériques USB |
| `lesbin.vm` | conteneurs / VM |
| `lesbin.nowplaying` | lecteur média |

Le dock externe `shor12NarrowDock44[purple-pink.X11]` **n'est pas inclus**
(ressources tierces, ~20 Mo) ; `conky-startup.sh` le lance seulement s'il est
présent.
