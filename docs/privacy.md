# Privacy

Lexa Agent is designed to keep personal data on your machine. This page lists what can leave the computer when you enable cloud features.

## What can be sent

| Feature | Provider | What is sent | When |
|---------|----------|--------------|------|
| Dictation cleanup | Your chosen AI provider | Dictated text | When the cleanup step runs (`voz-ia`) |
| Lexa orders (F12) | Your chosen AI provider | The text of what you said | Only when local rules do not understand the phrase |
| Search, talk mode, edit, agenda by voice | Your chosen AI provider (a fast model for short phrases, a stronger one for hard search/vision) | The text of your request (+ the provider's own web search, if it has one, when needed) | Only when you ask; personal data (calendar/mail/tasks/expenses/notes/contacts, emails, keys, long numbers) is never sent to web search |
| Weather (level 0) | Open-Meteo | City name (geocoding) and the resulting coordinates (forecast); no personal data | Local script; no LLM; works even if API budget is exhausted |
| Automatic location (optional) | ipapi.co | Your public IP address | Only if you set `LEXA_UBICACION_AUTO=1`; off by default |
| Headlines | news.google.com (RSS) | A plain HTTPS request (your IP, no account, no personal text) | When you ask for the headlines or for a summary of your day, and in the "Today" panel |
| Your AI provider (you choose; none is built in) | The company you pick in Settings, or Ollama, which runs locally: nothing leaves your machine | The text described in the rows above, to the one provider you picked | Only after you pick a provider in Settings and add its key (Ollama needs none). With no provider set, nothing is sent |
| Spoken voices "Iris" and "Eve" (optional) | xAI (`api.x.ai`) | The text to be spoken | Only if you enable the xAI voice with your own key |
| Natural voice (optional) | ElevenLabs (`api.elevenlabs.io`) | The text to be spoken | Only if you enable the ElevenLabs voice with your own key |
| "Look at the screen" | Your chosen AI provider (vision model) | One screenshot (JPEG) | Only on request; skipped if a password manager, Proton Mail or Chrome is in view. A small thumbnail is kept in `$XDG_RUNTIME_DIR/voz` (RAM, `chmod 600`) while the result card is open and deleted when you close it; nothing is written to your home folder |
| "Write…" in a window | Nobody: stays on your computer | Nothing | The last text Lexa typed stays in `$XDG_RUNTIME_DIR/voz` (RAM, `chmod 600`) until the next one, until you ask to press Enter in a chat app, or until you log out. It is used only to show you the message before sending, and only for 5 minutes |
| Web pilot (optional, off by default) | Your chosen AI provider, and the websites it opens | Your request, what it already did, and the text of the page open in the pilot's own browser (including pages where you signed in). Password, code and card fields are hidden first; no screenshots | Only while it does a task you asked for. Its browser profile and task log stay in `~/.local/share/lexa-piloto` |
| Web pilot in your own Chrome (optional) | Your chosen AI provider, and the websites it opens | The same as the web pilot: your request and the text of the pages in Lexa's own tab group, which can include private pages because you are signed in there. Not your other tabs, saved passwords or Chrome's files | Only for a task you asked for, after you allow the connection in Chrome or save its code. The code stays in `~/.local/share/lexa-piloto`, readable only by you |
| Desktop pilot (optional, off by default) | Your chosen AI provider | Your request, what it already did, the names of your open apps, the titles of the windows in view, and one reduced screenshot of the current monitor per step. It does not look while a password manager is in view, or Chrome unless you allow it | Only while it does a task you asked for. Screenshots are not saved. To stop when you take over, it notices that a key was pressed, never which one. Its task log stays in `~/.local/share/lexa-escritorio` |
| Call notes and summaries | Your chosen AI provider | The call **transcript text** and your notes (never raw audio) | As soon as a conversation ends, or when you open one that has no summary yet. Only if you set up an AI key. Turn it off in Settings → Recordings → "Summarize conversations automatically"; then it is sent only when you ask |
| "Ask this recording" | Your chosen AI provider | Your question and the call **transcript text** (long transcripts are cut to the parts closest to the question; never audio) | Only when you ask a question about a call |
| Cloud speech-to-text (optional) | The one you choose in Settings → Connections → Hearing: Groq (`api.groq.com`), OpenAI (`api.openai.com`) or ElevenLabs (`api.elevenlabs.io`). With "Your computer", nobody | Audio of what you say, and a few words from your own vocabulary as a hint | Only after you add that service's key: when you dictate, in talk mode, and for phrases starting with "Lexa" while the bubble is open. If OpenAI or ElevenLabs fail, your computer takes over; the audio is never sent to another service. With a voice print (`voz-huella aprender`), phrases in another voice are dropped before this step |
| Calendar | Google Calendar | Event titles/times via OAuth | When you connect Calendar |
| Update check | GitHub (`raw.githubusercontent.com`) | A plain HTTPS request for the `VERSION` file (your IP, no personal data) | A few seconds after Lexa opens and at most once every 24 hours; on by default, turn it off in Settings → General. Nothing is downloaded until you tap "Update" |
| Install and first-use downloads | GitHub Releases, PyPI, Hugging Face (local speech model and the 27 MB voice model used to tell speakers apart), hyprwhspr.com (dictation installer) | Plain HTTPS downloads (your IP, no personal data) | While installing or updating, and the first time you use local transcription (the model is downloaded once) |

Local scripts handle everyday commands with **0 tokens**. The AI provider you choose is a fallback for phrases the local match does not cover, and for cleanup/summaries you request. Lexa has no built-in provider and never picks one for you.

## What stays local

- Audio recordings of calls (both sides, `yo.wav` and `otra.wav`) and dictation (unless you enable cloud STT). Call recordings are not deleted automatically: delete them from the app or with "Borrar mis datos"
- Call detection: to ask "Record this call?", Lexa checks every few seconds which apps are using the microphone (app names only, never audio). It stays on your computer; the apps you silence are saved in Lexa's settings
- Telling the voices in a call apart (speaker separation) runs on your computer: the audio is not sent anywhere
- Playing a call back, searching its transcript, and the follow-up message (unless you tap "Rewrite with AI")
- Contacts, learned phrases, SQLite, notes in your Obsidian folder
- Finding files and documents by voice: the index of your personal folders (file names, dates and the text inside your documents) is built and searched on your computer, in `~/.local/share/lexa/archivos.db`, and is never sent to an AI provider. Delete that file to remove it
- API keys (AI provider, Groq, xAI, ElevenLabs) are stored **encrypted in your system keyring** (Secret Service: GNOME Keyring, KWallet, KeePassXC), unlocked with your login. If your system has no keyring, they stay in a file only you can read, and the app tells you. Keys saved in plain text by older versions move to the keyring the first time you open Lexa, and are removed from the file. Non-secret settings (`LEXA_IA_PROVEEDOR`, model, budget) stay in `~/.config/voz/.env` (`chmod 600`).
- **No keyring** (for example, Linux without a desktop or without gnome-keyring/KWallet): Lexa keeps working and stores the keys **not encrypted** in `~/.config/voz/.env` and `~/.config/xai.env` (`chmod 600`, readable only by your user), and tells you so in the app.
- Dictation with Groq, OpenAI or ElevenLabs: hyprwhspr, the separate dictation program, keeps its own copy of that key in `~/.local/share/hyprwhspr/credentials` (`chmod 600`, not encrypted; hyprwhspr can only read it that way). Your Google Calendar sign-in is encrypted in the system keyring; with no keyring it stays in `~/.local/share/flow-lexa/gcal/` (`chmod 600`).
- Dictation history: the final text and, when it is different, what was heard before cleanup. You can delete it from the app.
- With Whisper installed on the graphics card, Spanish dictations of up to 25 seconds are transcribed on your computer and their audio is not sent. If the card does not answer, the service you chose is used.
- Spend log: `~/.local/share/lexa-bot/uso.jsonl` (tokens/USD vs monthly budget `LEXA_BOT_BUDGET_USD`, default 60)

## Opt out / delete

- **Stop cloud use:** delete your keys (Settings → Privacy → "Borrar mis datos" with keys ticked, or remove the «Lexa: …» entries in your password manager such as Seahorse or KWallet). Without an AI provider key and with no local Ollama chosen, nothing is sent to an AI provider; without a Groq key use a local dictation backend.
- **Uninstall:** `./uninstall.sh` asks whether to delete your API keys too (default: keep them; `--borrar-claves` deletes them without asking).
- **Delete local data:** Settings → Privacy → "Borrar mis datos", or remove `~/.local/share/flow-lexa`, `~/.local/share/lexa-bot`, and `~/.local/state/voz` yourself.
- Logs do not print API keys or full request bodies.

The AI provider you choose, Groq, Google, xAI, ElevenLabs, ipapi.co and Open-Meteo apply their own terms and privacy policies to what you send them. Check them before using your own keys.

## No telemetry

The authors run no server and receive nothing: no analytics, crash reports or accounts. Only the providers you configure with your own keys (table above) receive data.

## Recording other people

Audio of calls and dictation can contain other people's voices and personal data. Tell them and get consent where the law requires it. See [legal.md](legal.md).
