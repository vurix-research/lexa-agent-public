# Installing from source

Most people should use the packages in the [README](../README.md#install).

```bash
git clone https://github.com/vurix-research/lexa-linux && cd lexa-linux/src
./install.sh --dry-run   # see what it would do; writes nothing
./install.sh             # install everything
lexa doctor              # check the result
```

Log out and back in once, so your desktop loads the `lexa` command and the shortcuts.

| Flag | Effect |
|---|---|
| `--lite` | Only the app and dictation |
| `--skip-system` | Do not install system packages |
| `--sin-atajos` | Do not set up shortcuts |
| `--sin-eco` | Add an echo-cancelled microphone |
| `--con-barra` | Also install the desktop bar |
| `--help` | Every option |

## Requirements

The installer adds what is missing with pacman, apt, dnf or zypper.

- Linux with Wayland or X11, PipeWire, Python 3.11+, GTK 4 and libadwaita.
- [hyprwhspr](https://github.com/goodroot/hyprwhspr) for dictation and <kbd>F12</kbd>.
- Optional: a key from an AI provider or a speech service, added in Settings → Connections.

## Hyprland shortcuts: what gets touched

The installer asks before setting the shortcuts. `flow-lexa atajos instalar` writes `~/.config/hypr/flow-lexa-binds.lua` (or `.conf`), adds one line at the end of your Hyprland config and leaves a `.bak` copy next to it. `flow-lexa atajos quitar` undoes it.

On desktops without automatic setup, such as niri, `flow-lexa atajos instalar` prints the list to add by hand.

## Uninstall

```bash
lexa uninstall           # --dry-run shows what it would remove
lexa uninstall --purge   # also removes the voices and other extras, and offers to delete your calls and tasks
```

It keeps `~/.config/voz` (your settings) and asks before deleting your API keys. If you installed a package, remove it too: `sudo apt purge lexa`, `sudo dnf remove lexa`, `sudo zypper remove lexa` or `sudo pacman -R lexa`.
