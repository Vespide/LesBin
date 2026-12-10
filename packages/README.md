# packages/

## Files

| File | Content |
|---|---|
| `package-list.txt` | the 970 packages of version 0.14 (names + versions) |
| `localrepo.list` | metadata of the 4 packages in the local repository |

## Local repository

Version 0.14 uses a local XBPS repository (`/root/localrepo`) with:

- `waterfox` 6.7.9_1
- `webapp-manager` 1.4.6_1
- `conky-manager2` 2.7_1
- `lesbin-luacheck` 1.1.2_1

The **xbps-src templates** are not in this repository yet. To rebuild them:

1. clone `https://github.com/void-linux/void-packages`;
2. create `srcpkgs/<name>/template` from the metadata in `localrepo.list`;
3. build:

```sh
./xbps-src pkg waterfox webapp-manager conky-manager2 lesbin-luacheck
```

4. copy `hostdir/binpkgs/*.xbps` into `/root/localrepo`;
5. index:

```sh
xbps-rindex -a /root/localrepo/*.xbps
xbps-rindex -c /root/localrepo
```

## Declaring the repository

```sh
echo 'repository=/root/localrepo' | sudo tee /etc/xbps.d/10-localrepo.conf
sudo xbps-install -S
```

## Notes

- `waterfox` is a local package (packaged upstream binary);
- `lesbin-luacheck` provides luacheck + lfs + argparse for Lua 5.1;
- `conky-manager2` and `webapp-manager` are local builds of existing projects
  (see `NOTICE.md`).

## Updating the list

```sh
xbps-query -l | awk '{print $2}' | sort > package-list.txt
```
