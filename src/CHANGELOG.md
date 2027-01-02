# Changelog

The main changes in each version. The project uses [SemVer](https://semver.org/).

## [Unreleased]

## [1.12.2] - 2027-01-02

### Changed
- Maintenance release: the weekly notes file has a shorter introduction. Nothing else changes in how Lexa works.

## [1.12.0] - 2027-01-01

### Added
- Answers to <kbd>F12</kbd> are shown on screen and spoken, in the language you asked in. `VOZ_RESPONDE=0` in `~/.config/voz/config.txt` keeps them silent. A question typed in Home shows its answer there.
- Many more English commands work without AI, such as "turn the volume down", "call the accountant tomorrow at 10" and "add buy bread to my tasks".
- "What are the headlines" reads today's top three, in your language.
- `lexa uninstall`, and `lexa --help` in English.

### Changed
- "What do I have today?" lists today's tasks when Google Calendar is not connected.
- Package descriptions are in English.

### Fixed
- "Turn the volume down" no longer turns it up.
- "Open the calendar" opens Lexa's Agenda instead of offering to reorganize your events.
- On Ubuntu 24.04 the greeting, the examples and the first steps are no longer cut off.
- Replies no longer mix Spanish when you speak English.
- `uninstall.sh --purge` finishes instead of stopping halfway.

## [1.11.2] - 2027-01-01

### Security
- The one-command installer checks Lexa's signature on `lexa.deb` and `lexa.rpm` before installing them.
- The signing key now carries the project's name. It is the same key, so updates keep working.

## [1.11.1] - 2026-12-31

### Changed
- Messages about AI errors and spending no longer name one provider when you use another.
- The Linux repository is now `vurix-research/lexa-linux`: downloads, updates and the apt, rpm and pacman repositories use the new address.

## [1.11.0] - 2026-12-31

### Added
- Agenda checks your calendar before adding an event: it does not repeat one that exists and asks if it overlaps.
- The Google Calendar sign-in is encrypted in the system keyring.
- "Look at the screen" never captures while Proton Mail is in view.

### Changed
- New look for the whole app in light, dark and transparent. Every page fits in a narrow window.
- Spanish dictations of up to 25 seconds can be transcribed on your graphics card.
- Dictation no longer pastes in the wrong window: if you switched, the text waits in the clipboard.
- Redesigned panels in the optional desktop bar.

### Fixed
- Long names no longer push pages out of the window, and texts wrap instead of being cut.

## [1.10.2] - 2026-12-26

### Fixed
- Lexa could close by itself when a page refreshed while Settings was open.
- If a page fails to open, Lexa says so and offers to try again.

## [1.10.1] - 2026-12-26

### Fixed
- The window could go blank after coming back to Home.

## [1.10.0] - 2026-12-25

### Changed
- One way to talk to Lexa: a microphone next to the text field, with Chat beside it.

### Fixed
- Clear messages when there is no microphone, no voice module or no AI connected.

## [1.9.2] - 2026-12-25

### Changed
- Simpler Settings › Connections page.

## [1.9.1] - 2026-12-25

### Changed
- Simpler words in Connections and in "What Lexa learns".

## [1.9.0] - 2026-12-24

### Added
- Settings › Connections: choose who listens to you, in the cloud or on your computer. The AI can also run locally with Ollama.
- A monthly spending limit that stops only the paid services.
- Voice commands for files, folders, windows, browser, music and mail.
- Optional web and desktop pilots that do tasks of several steps and ask before anything risky.
- Optional voice print, so the bubble obeys only your voice.

### Changed
- Conversations are summarized when they end. You can turn it off.
- Dictation and the bubble keep working without internet.

### Fixed
- Installing from the `.deb`, `.rpm` or pacman package works again.

## [1.8.0] - 2026-12-17

### Added
- Calls: ask before recording, playback, search, questions about a recording, and who said what.
- Transparent mode for every theme.

### Fixed
- Call transcripts no longer lose sentences.

## [1.7.4] - 2026-12-14

### Fixed
- Real app icons in the search of the desktop bar.

## [1.7.3] - 2026-12-12

### Security
- Updates and installers check the signature of what they download.

### Fixed
- Calendar actions no longer freeze the window, and reminders keep the right hour across daylight-saving changes.

## [1.7.2] - 2026-12-11

### Fixed
- Download links and package repositories moved to the `vurix-research` account.

## [1.7.1] - 2026-12-09

### Changed
- Call transcripts are sent to the AI only when you ask for a summary (automatic again since 1.9.0).

## [1.7.0] - 2026-12-08

### Changed
- Project folders renamed to English.

## [1.6.0 to 1.6.6] - 2026-12-08

### Added
- API keys encrypted in the system keyring.

### Changed
- No AI provider is built in: you choose yours.
- New icon and a new package signing key.

### Removed
- The Discord bot.

## [1.5.0 to 1.5.5] - 2026-12-07

### Added
- One-command install, and signed repositories for apt, dnf, zypper and pacman.
- Shortcuts you can change on any desktop.

### Security
- Private files are created readable only by you.

## [1.4.0 and 1.4.1] - 2026-12-07

### Added
- `lexa.deb` and `lexa.rpm`, one installer for every module, and support for KDE Plasma.

## Before 1.4.0

The desktop app had its own versions: 1.0.0 (2026-10-24), 1.1.0 (2026-10-24) with Google Calendar, and 1.2.0 (2026-11-01) with the spoken summary of your day.
