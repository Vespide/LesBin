# LesBin (dérivé non officiel de Void Linux)

Void Linux x86_64 glibc + Cinnamon, capable d'installer des `.deb` Debian/Ubuntu.
Steam, bibliothèques 32 bits, Vulkan et pilote NVIDIA 580 (DKMS) inclus ; nouveau est désactivé.
Dérivé non officiel, sans lien avec le projet Void Linux ni Canonical.

## Utiliser
- Compte live : `anon` / `voidlinux` (root : `voidlinux`). SSH est actif en live : pas de réseau public.
- Installer sur disque : icône **Install LesBin** (Calamares). Secours en texte : `sudo void-installer`, source **Local**.
  À côté d'un autre système : « Remplacer une partition » (espace libre ou partition sacrifiée) ou « Manuel », jamais « Effacer le disque ».
- `deb-install fichier.deb` (ou double-clic) : conteneur Ubuntu 24.04, apt, postinst. Internet nécessaire ;
  en live le conteneur est en RAM : avec Steam en plus, l'espace live se remplit. Installer sur disque pour jouer.
- Non testés : NVIDIA sur matériel réel, jeux, Proton, son, Wi-Fi.
- Système installé : démarrage par **Limine** (menu : Void, Windows, autres Linux). Régénérer : `sudo limine-update`.
  Partitionnement manuel : `/boot` FAT32 de 2 Gio obligatoire ; disque GPT en UEFI, MBR en BIOS.
  En BIOS, Limine va sur le disque de `/boot` (le choix de l'écran est ignoré).
  Le live et `void-installer` (secours) utilisent toujours GRUB/isolinux.
- Fonds d'écran : `/usr/share/backgrounds/void-deb`. Réglages du menu : `/etc/skel/.config/cinnamon`.
- Langue par défaut : anglais (modifiable dans l'installeur). Thème Otis (GPL-3), icônes Yaru-magenta.
- Barre : Settings, Terminal, Files, Waterfox. Imprimantes : menu > Print Settings (CUPS).
- Clavier QWERTY (`us`) par défaut, **Super+Espace** passe en `fr`. Barre des tâches à gauche.
- Système installé : root verrouillé (utiliser `sudo`), SSH coupé, ni `anon` ni autologin.
- `deb-install --native fichier.deb` : conversion xdeb, sans postinst, pour les paquets simples.
- Limites : pilotes, noyaux et services systemd ne fonctionnent pas. N'ouvrir que des .deb de confiance.

## Reconstruire (root, Void x86_64)
Environ 30 Go libres nécessaires.

`build-calamares.sh` compile Calamares 3.4.3 (GPL-3) ; archive attendue dans `calamares-src/`, SHA256 vérifié.

    ./build-in-void.sh /chemin/void-mklive /chemin/sortie
void-mklive 92e580a90a5e806649f95b772650f03a598c9f35, xdeb v1.5 (MIT), distrobox 1.8.2.6 (GPL-3).
`./test.sh` : auto-test de deb-install.
