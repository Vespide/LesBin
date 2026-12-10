# Building the ISO

> This procedure describes the recommended approach. Version 0.14 was produced
> from Void Linux + Limine + a live image; the original build scripts are not in
> this repository and have to be reconstructed.

## Principle

1. start from a Void rootfs (`void-mklive` or `xbps-install -r`);
2. apply this repository's `rootfs/` to it;
3. install Limine on the image;
4. enable live mode (`root=live:`), the splash and `rc.local`;
5. produce a hybrid ISO image.

## With void-mklive

```sh
git clone https://github.com/void-linux/void-mklive
cd void-mklive
sudo ./mklive.sh -a x86_64 -o lesbin.iso \
  -p "cinnamon cinnamon-settings-daemon nemo lightdm lightdm-gtk-greeter \
      pipewire wireplumber conky papirus-icon-theme papirus-folders \
      waterfox webapp-manager dconf gnome-terminal btop" \
  -I lesbin-overlay
```

`-I` points to a directory whose contents are copied into the image. You can put
there:

```
lesbin-overlay/
├── etc/        ← rootfs/etc
└── usr/        ← rootfs/usr
```

## After the rootfs

```sh
sudo chroot <rootfs> /bin/sh -c '
  glib-compile-schemas /usr/share/glib-2.0/schemas
  dconf update
  gtk-update-icon-cache -f -t /usr/share/icons/hicolor || true
  fc-cache -f || true
'
```

## Limine

- write `/etc/default/limine` with `FIRMWARE=uefi`;
- `KPATH` must point to the ISO partition (`guid(...):/lesbin`);
- the splash is copied from `/usr/share/void-deb/splash.png`;
- run `limine-update` inside the rootfs (or adapt the script).

## Live mode

`rc.local` detects `root=live:` and can enable `sshd` on a test machine through
`/etc/lesbin/live.conf` (see `examples/live.conf.example`).

## Checks before publishing

- [ ] no UUID / hostname / account from the reference machine;
- [ ] no secret (keys, tokens, passwords);
- [ ] licenses of the wallpapers / fonts checked (`NOTICE.md`);
- [ ] `limine.conf` generated and tested in a VM;
- [ ] Cinnamon session + web-apps + audio tested;
- [ ] ISO and ESP size fit.
