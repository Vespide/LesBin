# install/

## `install.sh`

Applies `rootfs/` onto `/`.

| Option | Effect |
|---|---|
| *(none)* | copy + back up overwritten files |
| `--dry-run` | list the files, change nothing |
| `--seed-user LOGIN` | copy `rootfs/etc/skel` into the home (no overwrite) |
| `--no-backup` | no backup |

Backups: `/var/backups/lesbin-<date>/`.

## Safety

- refuses to run without root;
- checks `ID=void` (warning only);
- does not touch runit services (enable them manually);
- does not modify `fstab` or `limine.conf` (templates in `examples/`).

## After installation

```sh
sudo glib-compile-schemas /usr/share/glib-2.0/schemas
sudo dconf update
sudo limine-update
sudo reboot
```

See `../docs/06-install.md`.
