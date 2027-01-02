# app: the desktop app

The window you open from your app menu. A Python package, `flow_lexa`, built with GTK 4 and libadwaita.

![Conversation page](https://raw.githubusercontent.com/vurix-research/lexa-linux/main/docs/screenshots/conversation.webp)

| Page | What's there |
|---|---|
| Home | Your day and your numbers |
| Lexa | Voice assistant status, commands and chat |
| Agenda | Tasks and calendar ([connect Google Calendar](docs/google-calendar.md)) |
| Conversations | Record, transcribe and summarize |
| Dictation | History, dictionary, text shortcuts and styles |
| Settings | Connections (AI, Groq and other services), shortcuts, privacy |

## Command line

```bash
flow-lexa                       # open the window
flow-lexa hoy                   # today's agenda and tasks
flow-lexa tarea "call dentist"  # add a task
flow-lexa grabar                # start recording; flow-lexa detener stops it
flow-lexa --ayuda-cli           # everything else, for scripts
```

Recording other people may need their consent; see the [legal notice](https://github.com/vurix-research/lexa-linux/blob/main/docs/legal.md).

## Install and remove

Use the [main installer](https://github.com/vurix-research/lexa-linux/blob/main/docs/install.md). To remove only the app, run `./uninstall.sh`: it keeps your recordings. `./uninstall.sh --purge` also deletes them after you type `delete calls`.
