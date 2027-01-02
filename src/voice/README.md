# voice: the voice assistant

Press <kbd>F12</kbd> and say what you want: open an app, search, add a task, play music, move a window. Commands work in Spanish and English; the example rules are mostly in Spanish.

Everyday commands run on local rules. An optional AI model helps only when no rule matches, or for things like search, chat and looking at the screen.

## Your own commands

Edit `~/.config/voz/comandos.txt`. Each line is `phrase|another phrase=shell command`. Check it with `voice/bin/voz-test voice/config/pruebas.txt`.

| File in `~/.config/voz/` | What it does |
|---|---|
| `comandos.txt` | Voice commands |
| `diccionario.txt` | Corrections, as `misheard=correct` |
| `contactos.txt` | Mail contacts, as `name\|email` |
| `config.txt` | Voice, search and chat settings |

The examples are in [`config/`](config). To install, use the [main installer](https://github.com/vurix-research/lexa-linux/blob/main/docs/install.md).
