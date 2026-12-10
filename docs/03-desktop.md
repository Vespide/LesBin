# Desktop

## Stack

| Item | Choice |
|---|---|
| Environment | **Cinnamon 6.6** |
| Display server | X11 (Xorg) |
| Session manager | **LightDM** (GTK greeter) |
| Audio | **PipeWire / WirePlumber** |
| Files | **Nemo** (patched) |
| Theme | **Otis** |
| Icons | **Papirus-Dark** (`papirus-folders`) |
| Cursor | **Bibata-Modern-Amber** |
| System font | Sans 9 |
| Nemo desktop font | Oswald 10 |
| Terminal | GNOME Terminal, Oswald Code 12 font |

## Locked settings (dconf)

`/etc/dconf/db/local.d/`:

| File | Content |
|---|---|
| `00-lesbin-taskmanager` | `Ctrl+Shift+Esc` → btop++ |
| `01-lesbin-terminal` | `Ctrl+C` / `Ctrl+V` copy/paste |
| `10-lesbin-desktop` | panel, applets, shortcuts, themes, fonts, Nemo, gestures |

`/etc/dconf/profile/user` loads `user-db:user` then `system-db:local`: the
LesBin values are **defaults**, the user can override them.

Apply after a change:

```sh
sudo dconf update
```

## GSettings defaults

`/usr/share/glib-2.0/schemas/90_void-deb.gschema.override` sets:

- keyboard sources `us` + `fr`;
- single panel on the left, 37 px high;
- menu icon `lesbin-penguin-hex-lisere`;
- applets: menu, grouped windows, systray, notifications, devices, keyboard,
  favorites, KDE Connect, network, sound, power, calendar, corner;
- `OsdWithNumber` extension;
- wallpaper `penguin-linux-4k-83.jpg` (zoom);
- Otis theme, Papirus-Dark icons, Bibata cursor;
- Nemo: double-click, ISO dates, launching executable files…

Recompile:

```sh
sudo glib-compile-schemas /usr/share/glib-2.0/schemas
```

## Cinnamon / Nemo patches

Three things are added to package files, so they are replayed at boot:

1. **`lesbin-font-integrate`** — "Desktop font" button in Settings → Fonts, and
   a link in Nemo's "Customize" window.
2. **`lesbin-folder-color`** — restores the Papirus color after a
   `papirus-icon-theme` update.
3. **`lesbin-nemo`** — Glade overlay through `G_RESOURCE_OVERLAYS`
   (`/etc/profile.d/lesbin-nemo.sh`).

## PipeWire

`/etc/xdg/autostart/pipewire.desktop` starts `/usr/local/libexec/lesbin-pipewire`
in *EarlyInitialization*: PipeWire starts before `csd-media-keys`, otherwise the
volume keys stay dead.

## Equalizer

`/usr/local/share/lesbin/lesbin_eq.py` writes
`~/.config/wireplumber/wireplumber.conf.d/60-lesbin-eq.conf` and drives the
active outputs through `pw-cli`. Two bands: 25 Hz and 9 kHz, ±12 dB, automatic
preamp to avoid clipping.

## Conky

`/etc/skel/.conky/LesBin/` holds 7 self-contained modules:

| Module | Role |
|---|---|
| `lesbin.system` | CPU, RAM, temperature, governor |
| `lesbin.agents` | AI processes (Claude, Codex…) |
| `lesbin.audio` | volume, output |
| `lesbin.net` | traffic, IP |
| `lesbin.usb` | USB devices |
| `lesbin.vm` | containers / VMs |
| `lesbin.nowplaying` | media player |

The external dock `shor12NarrowDock44[purple-pink.X11]` **is not included**
(third-party assets, ~20 MB); `conky-startup.sh` only starts it if present.
