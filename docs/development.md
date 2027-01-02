# Development

## Tests

Run `lexa doctor` first. Then, from the `src/` folder:

```bash
export LEXA_AGENT_ROOT="$PWD"

# Voice: no microphone, no network
voice/bin/voz-test voice/config/pruebas.txt
voice/bin/voz-test-acciones
voice/bin/voz-test-seguridad

# Dictation: no microphone, no network
dictation/bin/voz-test-dictado
dictation/bin/voz-test-ia

# App: needs a display
python3 app/tests/run.py
```

Without a display, use a virtual one (`xorg-server-xvfb`, `python-cairo` and `ttf-dejavu` on Arch):

```bash
xvfb-run -a env GSK_RENDERER=cairo GDK_BACKEND=x11 python3 app/tests/run.py
```

Some tests need a systemd user session or audio and fail in a sandbox. If one test affects another, run its file alone: `uv run --with pytest pytest app/tests/test_X.py`.

## Layout

```
src/app/          desktop app: the Python package flow_lexa (GTK 4 + libadwaita)
src/voice/        voice assistant: voz-* scripts and example commands
src/dictation/    dictation: hyprwhspr hooks, text cleanup and the on-screen pill
src/service/      shared helpers: AI spending log and weather
src/packaging/    .deb, .rpm and pacman builders, and the signed repositories
src/lib/          shell helpers shared by the installers
src/bin/lexa      the single entry point, linked in ~/.local/bin
docs/             guides and screenshots
```

Folder names are in English. Many commands keep a Spanish name (`voz-*` means voice) because they are already installed on people's computers.

## Releases

1. Bump `VERSION` and add an entry at the top of `src/CHANGELOG.md`.
2. Push to `main`. The **CI** workflow tests Lexa on Arch, Debian, Ubuntu, Fedora and openSUSE.
3. When CI passes, **Publish packages** builds and signs the packages, updates the repositories and creates the release.
