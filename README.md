# snowy-ai-assistant

Snowy AI Assistant is a local-first voice-enabled assistant that combines a static browser UI, a Python bridge server, Groq-based chat and speech-to-text, Cartesia text-to-speech, web search routing, and lightweight calendar memory. The project is designed to feel like one cohesive assistant instead of a collection of disconnected demos.

## Video Showcase
https://youtu.be/40Z8ZtTFhw0?si=Bj_AAP5Byu_jveNJ

## Problem Before Development

- A general LLM alone cannot answer fresh or location-sensitive questions reliably without live search.
- Voice interaction is usually split across separate tools, which makes the assistant feel fragmented.
- Personal scheduling questions need local context, not only generic model knowledge.
- Many prototypes depend on heavyweight frontend stacks even when the product only needs a fast interactive interface.

## What This Project Delivers

- A static frontend in `assistant/index.html` with draggable search, history, and calendar panels.
- A single local Python bridge in `script.py` that serves the UI and exposes chat, STT, health, and calendar APIs.
- A chat core in `CORE/Model.py` that combines LLM responses with local conversation memory and calendar-aware logic.
- A search layer in `CORE/search_engine.py` that prefers SearXNG when available and falls back to MediaWiki/Wikipedia for knowledge-style queries.
- Speech input and output through `CORE/STT.py` and `CORE/TTS.py`.

## Architecture

```mermaid
flowchart LR
  U["User"] --> UI["Static UI<br/>assistant/index.html"]
  UI --> CHAT["/api/chat<br/>script.py"]
  UI --> STT["/api/stt<br/>script.py + ffmpeg"]
  UI --> CAL["/api/calendar-notes<br/>script.py"]
  CHAT --> MODEL["TinaModel<br/>CORE/Model.py"]
  MODEL --> MEM["Conversation logs<br/>CORE/data/*.jsonl"]
  MODEL --> SEARCH["Search router<br/>CORE/search_engine.py"]
  SEARCH --> SX["SearXNG (optional)"]
  SEARCH --> MW["MediaWiki / Wikipedia fallback"]
  MODEL --> GROQ["Groq chat API"]
  STT --> GROQSTT["Groq Whisper API"]
  CHAT --> TTS["Cartesia TTS"]
  CAL --> DATA["Calendar_note.json<br/>runtime file"]
```

## Key Concepts

- Hybrid assistant flow: the UI stays simple and fast, while Python handles the provider integrations and validation logic.
- Search only when needed: the search router detects timely, knowledge, web, and equation-style queries instead of searching for every prompt.
- Memory with limits: prior turns are stored as JSONL and selectively reused as lightweight context.
- Calendar as structured memory: notes are validated before being stored and can be used later for scheduling questions.
- Voice pipeline: browser audio is converted to WAV with `ffmpeg`, transcribed through Groq, and answered with optional Cartesia speech.

## Project Structure

```text
.
|-- assistant/
|   |-- index.html
|   |-- metadata.json
|   `-- assets/
|       |-- app.js
|       `-- styles.css
|-- CORE/
|   |-- __init__.py
|   |-- Model.py
|   |-- search_engine.py
|   |-- STT.py
|   |-- TTS.py
|   |-- loop.py
|   |-- utils.py
|   |-- Voice_Static/
|   `-- data/
|-- script.py
|-- sample.env
`-- requirements.txt
```

## Setup

1. Clone the repository.
2. Copy `sample.env` to `.env`.
3. Fill in the required API credentials.
4. Install Python dependencies:

```powershell
python -m pip install -r requirements.txt
```

5. Install `ffmpeg` and make sure it is available on your system `PATH`.
6. Optionally run a SearXNG instance and set `SEARXNG_BASE_URL` if you want broader live web search.
7. Start the local bridge:

```powershell
python script.py
```

8. Open `http://127.0.0.1:8765/` in your browser if it does not launch automatically.

## Environment Variables

Required:

- `GROQ_API_KEY`: used for chat completions and speech-to-text.
- `CARTESIA_API_KEY`: used for text-to-speech generation.
- `CARTESIA_VOICE_ID`: selects the Cartesia voice.

Recommended:

- `SEARXNG_BASE_URL`: enables broader live web search.
- `WIKIMEDIA_USER_AGENT`: a polite user-agent for MediaWiki requests.

Optional:

- `CHAT_MODEL`
- `SEARCH_LLM_MODEL`
- `SEARCH_RESULT_LIMIT`
- `SEARCH_QUERY_TIMEOUT`
- `SEARCH_PROVIDER_TIMEOUT`
- `SEARCH_SUMMARY_TIMEOUT`
- `STT_*` tuning values
- `CARTESIA_*` tuning values

See `sample.env` for a documented template.

## API Surface

- `GET /api/health`: quick health check for the local bridge.
- `POST /api/chat`: returns the assistant reply, optional search metadata, and optional audio output.
- `POST /api/stt`: accepts browser-recorded audio and returns a transcription.
- `GET /api/calendar-notes`: lists all notes or filters by date.
- `POST /api/calendar-notes`: validates and stores a new calendar note.

## How To Use

1. Start the bridge with `python script.py`.
2. Chat in the browser UI.
3. Toggle search when you want fresher answers and source links.
4. Use voice mode if your browser microphone permissions are enabled.
5. Add calendar notes so the assistant can answer future scheduling questions with local context.

## Results

The current implementation produces a working local assistant with these practical outcomes:

- One process now serves the frontend and the backend bridge together.
- Search-backed replies can return source lists, provider metadata, and supporting images.
- Voice input and voice output are integrated into the same interaction loop.
- Calendar notes are validated, persisted locally, and exposed through the UI.
- The frontend remains lightweight because it uses plain HTML, CSS, and JavaScript instead of a larger framework.

## Public Repository Notes

This public repository is intended to exclude private or noisy runtime files:

- `.env` is ignored; use `sample.env` instead.
- `Presentation/` is intentionally excluded from version control.
- Local chat history and runtime calendar data are ignored.
- Python cache files and temporary runtime files are ignored.

## Future Improvements

- Add automated tests for API handlers, search routing, and calendar validation.
- Separate persistent user data from source code more formally.
- Package the Python bridge and frontend as a cleaner installable application.
- Add deployment profiles for local-only mode versus internet-enabled mode.
