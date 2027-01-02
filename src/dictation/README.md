# dictation: voice typing

Hold a key, speak, release. Clean text appears where your cursor is, in any app. [hyprwhspr](https://github.com/goodroot/hyprwhspr) records and transcribes; this folder cleans the text and adds history, snippets and voice editing.

| Shortcut | What it does |
|---|---|
| Copilot key, or Super+Alt+D | Dictate. Esc cancels |
| Super+Shift+H | Last dictations |
| Super+Shift+C | Change the selected text by voice |

```bash
voz-historial      # recent dictations
voz-recuperar      # recover a lost dictation
voz-estadisticas   # your numbers
```

Settings, dictionary, snippets and styles are files in `~/.config/voz/`, with commented examples in [`config/`](config). To install, use the [main installer](https://github.com/vurix-research/lexa-linux/blob/main/docs/install.md).
