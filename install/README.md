# install/

## `install.sh`

Applique `rootfs/` sur `/`.

| Option | Effet |
|---|---|
| *(aucune)* | copie + sauvegarde des fichiers écrasés |
| `--dry-run` | liste les fichiers, ne modifie rien |
| `--seed-user LOGIN` | copie `rootfs/etc/skel` dans le home (sans écraser) |
| `--no-backup` | pas de sauvegarde |

Sauvegardes : `/var/backups/lesbin-<date>/`.

## Sécurité

- refuse de tourner sans root ;
- vérifie `ID=void` (avertit seulement) ;
- ne touche pas aux services runit (à activer manuellement) ;
- ne modifie pas `fstab` ni `limine.conf` (modèles dans `examples/`).

## Après installation

```sh
sudo glib-compile-schemas /usr/share/glib-2.0/schemas
sudo dconf update
sudo limine-update
sudo reboot
```

Voir `../docs/06-install.md`.
