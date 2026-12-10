# LesBin tools

All tools live in `rootfs/usr/local/`. They are written in POSIX sh or Python 3
and have no exotic dependency.

## User tools (`/usr/local/bin`)

### `lesbin-webapp CODENAME ICON URL`

Starts a **Waterfox web-app** with an isolated profile, created on first launch
(because `/etc/skel` cannot contain absolute paths).

```sh
lesbin-webapp Claude1003 lesbin-webapp-claude https://claude.ai/
```

Used by the `~/.local/share/applications/WebApp-*.desktop` launchers
(Claude, Discord, GitHub, Gmail, Telegram, Drive).

### `lesbin-pin-desktop [file://URI | path]...`

Pins files, folders and launchers to the desktop:

- `.desktop` launchers are **copied**;
- everything else is **symlinked**;
- nothing is ever overwritten (`name (2).ext`);
- a `.desktop` file is made executable only if it is already installed and
  executable.

Called by Nemo ("Pin to desktop").

### `lesbin-desktop-font`

Nemo desktop font picker (Tkinter + `gsettings`). Added to Cinnamon Settings by
`lesbin-font-integrate`.

### `docker` (shim)

Names containers created without `--name` after the user (`login`, `login-2`…),
including under `sudo` (through `SUDO_USER`). Everything else is passed to
`/usr/bin/docker`.

### `claude`

System launcher for Claude Code: no auto-update, plugins preloaded from
`/opt/lesbin-claude/seed`.

### `deb-install` / `deb-install-gui`

Installs a `.deb` on Void:

- default: real `apt` inside an Ubuntu container, with menu entries and commands
  exported;
- `--native`: conversion to an XBPS package through `xdeb`.

`deb-install-gui` keeps the terminal open so the result can be read.

## System tools (`/usr/local/sbin`)

### `lesbin-font-integrate`

Adds "Desktop font…" to **Settings → Fonts**, **Settings → Desktop** and the
Nemo customization window. Idempotent, replayed at boot.

### `lesbin-folder-color`

Restores the Papirus color stored in `/var/lib/papirus-folders/keep` after a
`papirus-icon-theme` update.

### `limine-update`

Generates the multi-OS Limine menu (see `02-boot.md`).

## Resources (`/usr/local/share/lesbin`)

| File | Role |
|---|---|
| `lesbin_eq.py` | 2-band equalizer for Cinnamon/WirePlumber |
| `nemo-desktop-overlay.glade` | overlay for Nemo's "Customize" window |

## Early startup (`/usr/local/libexec`)

| File | Role |
|---|---|
| `lesbin-pipewire` | starts PipeWire before `csd-media-keys` (otherwise the volume keys are dead) |

## Adding a tool

1. drop the script into `rootfs/usr/local/bin/` (or `sbin/`);
2. `chmod +x`;
3. document it here;
4. if the tool depends on a package, add it to `packages/README.md`.
