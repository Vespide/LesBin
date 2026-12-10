# Boot

## Boot chain

| Item | LesBin choice |
|---|---|
| Firmware | UEFI |
| Bootloader | **Limine** |
| Configuration | `/etc/default/limine` → menu written to `/efi/lesbin/limine.conf` |
| Kernel | `linux6.18` series |
| Init | **runit** |
| Graphics | Xorg (Cinnamon session) |

### Specifics: no `/boot` partition

The kernel and initramfs live in `/efi/lesbin`, and `/boot` is a **bind mount**
of that directory:

```
/efi/lesbin  /boot  none  bind  0 0
```

This simplifies the single ESP but requires sizing the EFI partition
correctly (several kernels + initramfs).

## `limine-update`

Script: `/usr/local/sbin/limine-update`.

It:

1. reads `/etc/default/limine` (`FIRMWARE`, `CMDLINE`, `CONF`, `KPATH`, `BOOT`);
2. lists the `vmlinuz-*` files in `$BOOT` and writes a `LesBin 0.14 <version>`
   entry;
3. copies `splash.png` to the ESP and sets the menu background;
4. **scans every ESP** and adds the other systems (Windows, Mint, other Limine
   installs) as EFI or BIOS chainload entries;
5. replaces the menu atomically (`*.new` → `mv`).

Run it after every kernel update:

```sh
sudo limine-update
```

## Configuration template

`rootfs/etc/default/limine` contains **placeholders**:

```sh
FIRMWARE=uefi
CMDLINE="root=UUID=<ROOT_PARTITION_UUID> ro loglevel=4"
CONF=/efi/lesbin/limine.conf
KPATH="guid(<EFI_PARTITION_GPT_GUID>):/lesbin"
BOOT=/boot
```

Replace the values using `blkid` / `lsblk -o PARTUUID`, then run
`limine-update`.

## `rc.local`

`/etc/rc.local` is run by runit before the services. It handles:

- `mount --make-rshared /` (needed by containers);
- `lesbin-font-integrate` and `lesbin-folder-color` (patches replayed at boot);
- disabling **kfence** sampling on NVIDIA;
- optional `sshd` activation on the live ISO (through `/etc/lesbin/live.conf`).

## Live ISO

The traces in `rc.local` (`root=live:`) and the splash show that LesBin is also
produced as a **live image**. See `07-build-iso.md` for the recommended
procedure.

## Troubleshooting

| Symptom | Lead |
|---|---|
| Empty Limine menu | `$BOOT` without `vmlinuz-*` / `initramfs-*`, or a wrong `KPATH` |
| Kernel not listed | run `limine-update` after the update |
| `/boot` missing | bind mount of `/efi/lesbin` missing from `fstab` |
| NVIDIA black screen | check the proprietary module and `kfence` |
