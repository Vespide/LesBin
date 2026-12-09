# packages/

## Fichiers

| Fichier | Contenu |
|---|---|
| `package-list.txt` | les 970 paquets de la version 0.14 (noms + versions) |
| `localrepo.list` | métadonnées des 4 paquets du dépôt local |

## Dépôt local

La version 0.14 utilise un dépôt XBPS local (`/root/localrepo`) avec :

- `waterfox` 6.7.9_1
- `webapp-manager` 1.4.6_1
- `conky-manager2` 2.7_1
- `lesbin-luacheck` 1.1.2_1

Les **templates xbps-src** ne sont pas encore dans ce dépôt. Pour les
reconstituer :

1. cloner `https://github.com/void-linux/void-packages` ;
2. créer `srcpkgs/<nom>/template` à partir des métadonnées de
   `localrepo.list` ;
3. construire :

```sh
./xbps-src pkg waterfox webapp-manager conky-manager2 lesbin-luacheck
```

4. copier `hostdir/binpkgs/*.xbps` dans `/root/localrepo` ;
5. indexer :

```sh
xbps-rindex -a /root/localrepo/*.xbps
xbps-rindex -c /root/localrepo
```

## Déclarer le dépôt

```sh
echo 'repository=/root/localrepo' | sudo tee /etc/xbps.d/10-localrepo.conf
sudo xbps-install -S
```

## Remarques

- `waterfox` est un paquet local (binaire upstream empaqueté) ;
- `lesbin-luacheck` fournit luacheck + lfs + argparse pour Lua 5.1 ;
- `conky-manager2` et `webapp-manager` sont des builds locaux de projets
  existants (voir `NOTICE.md`).

## Mettre à jour la liste

```sh
xbps-query -l | awk '{print $2}' | sort > package-list.txt
```
