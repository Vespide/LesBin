# Démarrage

## Chaîne de boot

| Élément | Choix LesBin |
|---|---|
| Firmware | UEFI |
| Chargeur | **Limine** |
| Configuration | `/etc/default/limine` → menu écrit dans `/efi/lesbin/limine.conf` |
| Noyau | série `linux6.18` |
| Init | **runit** |
| Carte graphique | Xorg (session Cinnamon) |

### Particularité : pas de partition `/boot`

Le noyau et l'initramfs vivent dans `/efi/lesbin`, et `/boot` est un **bind
mount** de ce dossier :

```
/efi/lesbin  /boot  none  bind  0 0
```

Cela simplifie l'ESP unique mais impose de dimensionner correctement la
partition EFI (plusieurs noyaux + initramfs).

## `limine-update`

Script : `/usr/local/sbin/limine-update`.

Il :

1. lit `/etc/default/limine` (`FIRMWARE`, `CMDLINE`, `CONF`, `KPATH`, `BOOT`) ;
2. liste les `vmlinuz-*` de `$BOOT` et écrit une entrée `LesBin 0.14 <version>` ;
3. copie `splash.png` sur l'ESP et règle le fond du menu ;
4. **scanne tous les ESP** et ajoute les autres systèmes (Windows, Mint, autres
   Limine) en EFI ou en chainload BIOS ;
5. remplace le menu de façon atomique (`*.new` → `mv`).

À lancer après chaque mise à jour du noyau :

```sh
sudo limine-update
```

## Modèle de configuration

`rootfs/etc/default/limine` contient des **placeholders** :

```sh
FIRMWARE=uefi
CMDLINE="root=UUID=<ROOT_PARTITION_UUID> ro loglevel=4"
CONF=/efi/lesbin/limine.conf
KPATH="guid(<EFI_PARTITION_GPT_GUID>):/lesbin"
BOOT=/boot
```

Remplacer les valeurs avec `blkid` / `lsblk -o PARTUUID`, puis lancer
`limine-update`.

## `rc.local`

`/etc/rc.local` est exécuté par runit avant les services. Il assure :

- `mount --make-rshared /` (nécessaire aux conteneurs) ;
- `lesbin-font-integrate` et `lesbin-folder-color` (patchs rejoués au boot) ;
- désactivation de l'échantillonnage **kfence** sur NVIDIA ;
- activation optionnelle de `sshd` sur l'ISO live (via `/etc/lesbin/live.conf`).

## ISO live

Les traces dans `rc.local` (`root=live:`) et le splash indiquent que LesBin est
aussi produit comme **image live**. Voir `07-build-iso.md` pour la procédure
recommandée.

## Dépannage

| Symptôme | Piste |
|---|---|
| Menu Limine vide | `$BOOT` sans `vmlinuz-*` / `initramfs-*`, ou `KPATH` faux |
| Noyau non listé | lancer `limine-update` après la MAJ |
| `/boot` absent | bind mount `/efi/lesbin` manquant dans `fstab` |
| Écran noir NVIDIA | vérifier le module propriétaire et `kfence` |
