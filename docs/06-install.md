# Installation

## Requirements

- Void Linux installed (glibc, x86_64), **runit**, working XBPS;
- the desktop session you want: **Cinnamon** + **LightDM**;
- UEFI + Limine for the boot menu (or adapt to your bootloader);
- root access.

Recommended base packages:

```sh
sudo xbps-install -S cinnamon cinnamon-settings-daemon nemo \
  lightdm lightdm-gtk-greeter \
  pipewire wireplumber \
  conky papirus-icon-theme papirus-folders \
  dconf gnome-terminal btop \
  waterfox webapp-manager
```

## 1. Get the repository

```sh
git clone <your-repository> lesbin
cd lesbin
```

## 2. Check

```sh
sudo ./install/install.sh --dry-run
```

`--dry-run` lists the files that would be copied without changing anything.

## 3. Apply

```sh
sudo ./install/install.sh
```

The script:

1. checks that this is Void and that it runs as root;
2. copies `rootfs/` onto `/` (backing up overwritten files to
   `/var/backups/lesbin-<date>/`);
3. recompiles the GSettings schemas and updates dconf, the icon cache, the font
   cache and the MIME database;
4. runs `limine-update` if present.

## 4. Adapt the machine

### fstab

Copy `examples/fstab.example` and replace the UUIDs:

```sh
blkid
sudo nano /etc/fstab
```

### Limine

```sh
sudo cp examples/limine.default /etc/default/limine
# replace <ROOT_PARTITION_UUID> and <EFI_PARTITION_GPT_GUID>
sudo limine-update
```

### hostname

```sh
sudo cp examples/hosts.example /etc/hosts
sudo nano /etc/hosts   # replace <HOSTNAME>
```

### Live (optional)

```sh
sudo mkdir -p /etc/lesbin
sudo cp examples/live.conf.example /etc/lesbin/live.conf
# fill in the DMI serial of the test machine
```

## 5. User account

`/etc/skel` only applies to **new** accounts. For an existing account:

```sh
sudo ./install/install.sh --seed-user <login>
```

This option copies the contents of `rootfs/etc/skel/` into the user's home
without overwriting anything (`cp -an`).

## 6. Reboot

```sh
sudo reboot
```

On first boot, `rc.local` applies the Cinnamon/Nemo patches.

## Uninstalling

The repository does not provide an automatic uninstaller yet. The files that
were added are listed by:

```sh
find rootfs -type f | sed 's|^rootfs||'
```

Backups are stored in `/var/backups/lesbin-*`.

## Troubleshooting

| Problem | Solution |
|---|---|
| No Limine menu | check `/etc/default/limine` then run `limine-update` |
| Dead volume keys | check `pipewire.desktop` and `lesbin-pipewire` |
| No "Desktop font" button | run `lesbin-font-integrate` |
| Icons turned blue again | run `lesbin-folder-color` |
| Conky missing | `~/.conky/conky-startup.sh` + Cinnamon session |
