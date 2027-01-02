# Security policy

## Reporting a vulnerability

Please do not open a public issue. Write to **contact@vurix.site** so the report stays private until a fix is ready.

Include what you found, how to reproduce it and which version or commit you tested.

## Scope and privacy notes

- Microphone audio is processed locally unless you enable a cloud speech provider.
- Text is sent to the AI provider you configured (none by default). See [privacy.md](../docs/privacy.md) for each case.
- API keys are stored encrypted in the system keyring (Secret Service, via libsecret); only without a keyring do they fall back to `~/.config/voz/.env` (mode 600, not encrypted, and the app says so). Never commit them.
- Screenshots ("look at the screen") are taken only on request, are not written to disk and are skipped when a password manager is focused.

## Third-party downloads during install

| What | From | Integrity |
|---|---|---|
| Lexa .deb / .rpm / pacman | GitHub Releases + `vurix-research.github.io/lexa-linux` repos | GPG-signed repos (key `62B776C648B78D4FD892C2A25B6505C18F40D566`) |
| hyprwhspr (dictation engine) | its official installer `hyprwhspr.com/install.sh` (Arch: AUR package) | HTTPS; the installer verifies the `SHA256SUMS` of its GitHub release |
| yay (Arch only, when no yay/paru in repos) | AUR `yay-bin` | pinned commit |
| ydotool 1.0.4, gtk4-layer-shell 1.3.0 (only where the distro lacks them) | GitHub release tarballs | pinned SHA-256 |
| Piper voices | Hugging Face | pinned SHA-256 |
| piper-tts | PyPI | pinned version (`1.8.0`) |
| Whisper small (optional second pass) | Hugging Face `onnx-community/whisper-small` | HTTPS |
