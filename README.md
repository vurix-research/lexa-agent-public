<div align="center">

<img src="src/app/data/icons/hicolor/256x256/apps/flow-lexa.png" width="96" alt="Lexa Agent">

# Lexa Agent

Voice assistant for the Linux desktop: dictation, voice commands and meeting notes.

[![Release](https://img.shields.io/github/v/release/vurix-research/lexa-linux?label=release)](https://github.com/vurix-research/lexa-linux/releases/latest)
[![CI](https://github.com/vurix-research/lexa-linux/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/vurix-research/lexa-linux/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-black)](LICENSE)

[Website](https://lexa.vurix.site) · [Download](https://github.com/vurix-research/lexa-linux/releases/latest) · [Windows version](https://github.com/vurix-research/lexa-windows)

</div>

![Home screen of Lexa Agent](docs/screenshots/home.webp)

## Features

| | |
|---|---|
| **Dictation** | Hold a key, speak, release. The text appears where your cursor is, in any app. |
| **Voice commands** | Press <kbd>F12</kbd> or say "Lexa, ...": open an app, search, add a task, check your agenda or the weather. |
| **Conversations** | Record a call or a class and get the transcript, a summary and the tasks. |
| **Agenda** | Tasks and calendar in one place, offline or synced with an iCal link or Google Calendar. |

## Install

| System | How |
|---|---|
| Ubuntu, Mint, Debian, Zorin, elementary OS | Download [`lexa.deb`](https://github.com/vurix-research/lexa-linux/releases/latest/download/lexa.deb) and double-click it |
| Fedora, openSUSE | Download [`lexa.rpm`](https://github.com/vurix-research/lexa-linux/releases/latest/download/lexa.rpm) and double-click it |
| Arch, Manjaro, EndeavourOS | Run the command below |

```bash
curl -fsSL https://github.com/vurix-research/lexa-linux/releases/latest/download/instalar.sh | bash
```

Then open **Lexa Agent** from your app menu. The first launch finishes the setup and takes 5 to 20 minutes. Updates arrive with your system updates.

Hyprland gets every feature. GNOME, KDE Plasma, Cinnamon, Xfce, MATE, Budgie, Sway and COSMIC get their shortcuts set up for you. Installing from source, requirements and uninstalling: [docs/install.md](docs/install.md).

## Privacy

There is no account, no server of ours and no telemetry.

- Everyday commands run on local rules, without AI.
- AI is optional and you choose the provider, including a local model with Ollama. It is called when the local rules do not understand you, for tasks like summaries, and to polish long dictations.
- Speech-to-text runs on your computer or through a cloud service, if you add its key.
- API keys are encrypted in the system keyring.

Everything that can leave your computer is listed in [docs/privacy.md](docs/privacy.md).

## Command line

```bash
lexa                 # open the app
lexa doctor          # check the installation
lexa gasto           # AI spending this month
lexa --help          # everything else
```

## Project layout

| Folder | What it is |
|---|---|
| [`src/app/`](src/app) | Desktop app (Python, GTK 4, libadwaita) |
| [`src/voice/`](src/voice) | Voice commands, spoken replies and the floating bubble |
| [`src/dictation/`](src/dictation) | Dictation and text cleanup |
| [`src/service/`](src/service) | Shared helpers: AI spending and weather |
| [`src/packaging/`](src/packaging), [`src/lib/`](src/lib), [`src/bin/`](src/bin) | Packages, installer helpers and the `lexa` command |

Tests and releases: [docs/development.md](docs/development.md).

## License

[MIT](LICENSE) · Made by [Vurix Research](https://vurix.site) · [Legal notice](docs/legal.md) · [Third-party software](THIRD_PARTY_NOTICES.md) · [Changelog](src/CHANGELOG.md)
