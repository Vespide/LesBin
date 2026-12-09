# Audit — LesBin 0.14

Synthèse de l'analyse de la version 0.14 (sans la machine de référence).

## Identité

| Élément | Valeur |
|---|---|
| Nom | LesBin |
| Version | 0.14 |
| Base | Void Linux (non officiel) |
| Init | runit |
| Paquets | XBPS 0.60.7 |
| Bureau | Cinnamon 6.6.7 (X11) |
| Noyau | 6.18.x |
| Boot | UEFI + Limine |

## Architecture

- surcouche de système de fichiers, pas un fork ;
- identité protégée par `noextract=/etc/os-release` ;
- 4 paquets locaux, le reste vient de Void ;
- patchs Cinnamon/Nemo rejoués au boot.

## Points forts

- branding et expérience cohérents ;
- outils réellement utiles (web-apps isolées, égaliseur, épinglage, menu
  multi-OS) ;
- base Void légère et rapide ;
- poste préconfiguré pour l'IA et les conteneurs ;
- `/etc/skel` reproductible.

## Points faibles

1. **Pas de dépôt LesBin versionné** : les paquets locaux et les patchs ne sont
   pas distribuables proprement.
2. **Patchs au boot fragiles** : dépendants des fichiers internes de Cinnamon.
3. **Rolling release sans épinglage** : reproductibilité limitée.
4. **Pas de pare-feu** et services réseau actifs.
5. **Swap faible** sur les configurations à beaucoup de RAM.
6. **Héritage hétérogène** (scripts matériels, thèmes utilisateur).
7. **Assets tiers** à vérifier avant publication.

## Recommandations

1. Créer un dépôt (Forgejo/GitHub) avec `rootfs/` + paquets + méta-paquet
   `lesbin-base`.
2. Remplacer les patchs au boot par des paquets qui embarquent les fichiers
   modifiés, ou des hooks XBPS.
3. Épingler noyau / NVIDIA / Cinnamon ou maintenir un snapshot de dépôt.
4. Ajouter `nftables` et durcir SSH.
5. Documenter chaque version (ce dépôt).
6. Tester l'ISO en VM avant diffusion.

## Fiche synthétique

> LesBin 0.14 — remix Void Linux (runit, XBPS, glibc, x86_64) avec Cinnamon,
> branding complet, ~970 paquets dont 4 builds locaux, et une couche d'outils
> maison (web-apps Waterfox, égaliseur PipeWire, patchs Cinnamon auto-réparants,
> Conky, menu Limine multi-OS). Projet cohérent et fonctionnel, encore artisanal.
