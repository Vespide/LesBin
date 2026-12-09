# Installation

## Prérequis

- Void Linux installé (glibc, x86_64), **runit**, XBPS fonctionnel ;
- session graphique souhaitée : **Cinnamon** + **LightDM** ;
- UEFI + Limine pour le menu de boot (ou adapter à votre chargeur) ;
- accès root.

Paquets de base recommandés :

```sh
sudo xbps-install -S cinnamon cinnamon-settings-daemon nemo \
  lightdm lightdm-gtk-greeter \
  pipewire wireplumber \
  conky papirus-icon-theme papirus-folders \
  dconf gnome-terminal btop \
  waterfox webapp-manager
```

## 1. Récupérer le dépôt

```sh
git clone <votre-depot> lesbin
cd lesbin
```

## 2. Vérifier

```sh
sudo ./install/install.sh --dry-run
```

Le mode `--dry-run` liste les fichiers qui seraient copiés, sans rien modifier.

## 3. Appliquer

```sh
sudo ./install/install.sh
```

Le script :

1. vérifie qu'on est bien sur Void et qu'on est root ;
2. copie `rootfs/` sur `/` (avec sauvegarde des fichiers écrasés dans
   `/var/backups/lesbin-<date>/`) ;
3. recompile les schémas GSettings, met à jour dconf, les icônes, le cache de
   polices et la base MIME ;
4. lance `limine-update` si présent.

## 4. Adapter la machine

### fstab

Copier `examples/fstab.example` et remplacer les UUID :

```sh
blkid
sudo nano /etc/fstab
```

### Limine

```sh
sudo cp examples/limine.default /etc/default/limine
# remplacer <ROOT_PARTITION_UUID> et <EFI_PARTITION_GPT_GUID>
sudo limine-update
```

### hostname

```sh
sudo cp examples/hosts.example /etc/hosts
sudo nano /etc/hosts   # remplacer <HOSTNAME>
```

### Live (optionnel)

```sh
sudo mkdir -p /etc/lesbin
sudo cp examples/live.conf.example /etc/lesbin/live.conf
# renseigner le serial DMI de la machine de test
```

## 5. Compte utilisateur

`/etc/skel` ne s'applique qu'aux **nouveaux** comptes. Pour un compte existant :

```sh
sudo ./install/install.sh --seed-user <login>
```

Cette option copie le contenu de `rootfs/etc/skel/` dans le home de
l'utilisateur, sans écraser (`cp -an`).

## 6. Redémarrer

```sh
sudo reboot
```

Au premier boot, `rc.local` applique les patchs Cinnamon/Nemo.

## Désinstallation

Le dépôt ne fournit pas encore de désinstalleur automatique. Les fichiers
ajoutés sont listés par :

```sh
find rootfs -type f | sed 's|^rootfs||'
```

Les sauvegardes se trouvent dans `/var/backups/lesbin-*`.

## Dépannage

| Problème | Solution |
|---|---|
| Pas de menu Limine | vérifier `/etc/default/limine` puis `limine-update` |
| Touches de volume mortes | vérifier `pipewire.desktop` et `lesbin-pipewire` |
| Pas de bouton « Police du bureau » | lancer `lesbin-font-integrate` |
| Icônes redevenues bleues | lancer `lesbin-folder-color` |
| Conky absent | `~/.conky/conky-startup.sh` + session Cinnamon |
