# Construire l'ISO

> Cette procédure décrit l'approche recommandée. La version 0.14 a été produite
> à partir de Void Linux + Limine + une image live ; les scripts de build
> d'origine ne sont pas dans ce dépôt et sont à reconstituer.

## Principe

1. partir d'un rootfs Void (`void-mklive` ou `xbps-install -r`) ;
2. y appliquer `rootfs/` de ce dépôt ;
3. installer Limine sur l'image ;
4. activer le mode live (`root=live:`), le splash et `rc.local` ;
5. produire une image ISO hybride.

## Avec void-mklive

```sh
git clone https://github.com/void-linux/void-mklive
cd void-mklive
sudo ./mklive.sh -a x86_64 -o lesbin.iso \
  -p "cinnamon cinnamon-settings-daemon nemo lightdm lightdm-gtk-greeter \
      pipewire wireplumber conky papirus-icon-theme papirus-folders \
      waterfox webapp-manager dconf gnome-terminal btop" \
  -I lesbin-overlay
```

`-I` pointe vers un répertoire dont le contenu est copié dans l'image. On peut
y placer :

```
lesbin-overlay/
├── etc/        ← rootfs/etc
└── usr/        ← rootfs/usr
```

## Aprés le rootfs

```sh
sudo chroot <rootfs> /bin/sh -c '
  glib-compile-schemas /usr/share/glib-2.0/schemas
  dconf update
  gtk-update-icon-cache -f -t /usr/share/icons/hicolor || true
  fc-cache -f || true
'
```

## Limine

- écrire `/etc/default/limine` avec `FIRMWARE=uefi` ;
- `KPATH` doit pointer vers la partition de l'ISO (`guid(...):/lesbin`) ;
- le splash est copié depuis `/usr/share/void-deb/splash.png` ;
- lancer `limine-update` dans le rootfs (ou adapter le script).

## Mode live

`rc.local` détecte `root=live:` et peut activer `sshd` sur une machine de test
via `/etc/lesbin/live.conf` (voir `examples/live.conf.example`).

## Vérifications avant publication

- [ ] aucun UUID / hostname / compte de la machine de référence ;
- [ ] aucun secret (clés, jetons, mots de passe) ;
- [ ] licences des fonds d'écran / polices vérifiées (`NOTICE.md`) ;
- [ ] `limine.conf` généré et testé en VM ;
- [ ] session Cinnamon + web-apps + audio testés ;
- [ ] taille de l'ISO et de l'ESP compatibles.
