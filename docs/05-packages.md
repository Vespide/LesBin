# Packages

## Sources

LesBin has **no remote repository** of its own. Packages come from:

| Source | Use |
|---|---|
| `repo-default.voidlinux.org/current` | base |
| `.../current/multilib` | 32-bit (Steam, Wine…) |
| `.../current/nonfree` | proprietary drivers |
| `.../current/multilib/nonfree` | 32-bit nonfree |
| **local repository** | packages built for LesBin |

Identity protection configuration: `rootfs/etc/xbps.d/lesbin.conf`.

## Local repository

On the reference machine: `/root/localrepo`. Four packages:

| Package | Version | License |
|---|---|---|
| `waterfox` | 6.7.9_1 | MPL-2.0 |
| `webapp-manager` | 1.4.6_1 | GPL-3.0 |
| `conky-manager2` | 2.7_1 | GPL-3.0 |
| `lesbin-luacheck` | 1.1.2_1 | MIT |

See `packages/localrepo.list` for the metadata and
`packages/package-list.txt` for the full package set of version 0.14.

## Setting up the local repository

```sh
# 1. Build the packages with void-packages / xbps-src
cd void-packages
./xbps-src pkg waterfox webapp-manager conky-manager2 lesbin-luacheck

# 2. Copy the .xbps files into the repository
mkdir -p /root/localrepo
cp hostdir/binpkgs/*.xbps /root/localrepo/

# 3. Index
xbps-rindex -a /root/localrepo/*.xbps
xbps-rindex -c /root/localrepo

# 4. Declare the repository
mkdir -p /etc/xbps.d
echo 'repository=/root/localrepo' | sudo tee /etc/xbps.d/10-localrepo.conf
sudo xbps-install -S
```

## Updating

```sh
sudo xbps-install -Su          # system
sudo xbps-remove -O            # purge old versions
```

After an update:

```sh
sudo glib-compile-schemas /usr/share/glib-2.0/schemas
sudo dconf update
sudo limine-update             # if the kernel changed
```

The Cinnamon/Nemo patches are replayed automatically at boot.

## Notable software in version 0.14

- **Desktop**: Cinnamon 6.6, Nemo, LightDM, PipeWire/WirePlumber
- **Web**: Waterfox 6.7, WebApp Manager
- **Containers**: Docker 29, Podman 6, distrobox, containerd
- **Dev**: Python 3.14, Node 24, GCC 14, MesaLab 26.2
- **System**: kernel 6.18, runit, XBPS 0.60
- **AI**: Claude Code, Graphify, REA (outside the repository, see `NOTICE.md`)

## Hardware packages

Drivers (NVIDIA, firmware) and packages tied to the reference machine's hardware
are not part of the LesBin layer: they are installed per target machine.
