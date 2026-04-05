import base64
import json
import re
import shutil
import subprocess
import threading
import webbrowser
from datetime import date, datetime
from functools import partial
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent
ASSISTANT_DIR = PROJECT_ROOT / "assistant"
VOICE_STATIC_DIR = PROJECT_ROOT / "CORE" / "Voice_Static"
CALENDAR_NOTES_PATH = PROJECT_ROOT / "CORE" / "data" / "Calendar_note.json"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765
AUTO_OPEN_BROWSER = True

env_path = PROJECT_ROOT / ".env"
load_dotenv(dotenv_path=env_path)

from CORE.Model import TinaModel
from CORE.STT import STT_LANGUAGE, STT_SAMPLE_RATE, transcribe_audio_file
from CORE.TTS import tts_cartesia

MODEL = TinaModel()
MODEL_LOCK = threading.Lock()

TIME_PATTERN = re.compile(r"^\d{2}:\d{2}$")
HEX_COLOR_PATTERN = re.compile(r"^#[0-9A-Fa-f]{6}$")


def get_calendar_max_date() -> date:
    today = date.today()
    try:
        return today.replace(year=today.year + 50)
    except ValueError:
        return today.replace(year=today.year + 50, day=28)


def load_static_voice_bytes(filename: str) -> bytes:
    safe_name = Path(str(filename or "")).name
    if not safe_name:
        return b""

    target_path = VOICE_STATIC_DIR / safe_name
    if not target_path.exists() or not target_path.is_file():
        return b""

    try:
        return target_path.read_bytes()
    except OSError:
        return b""


def load_calendar_notes() -> list[dict]:
    CALENDAR_NOTES_PATH.parent.mkdir(exist_ok=True, parents=True)
    if not CALENDAR_NOTES_PATH.exists():
        CALENDAR_NOTES_PATH.write_text("[]\n", encoding="utf-8")
        return []

    try:
        raw_text = CALENDAR_NOTES_PATH.read_text(encoding="utf-8").strip()
    except OSError:
        return []

    if not raw_text:
        return []

    try:
        payload = json.loads(raw_text)
    except json.JSONDecodeError:
        return []

    if not isinstance(payload, list):
        return []

    notes = [note for note in payload if isinstance(note, dict)]
    notes.sort(
        key=lambda note: (
            str(note.get("date", "")),
            str(note.get("startTime", "")),
            str(note.get("title", "")).lower(),
            str(note.get("id", "")),
        )
    )
    return notes


def save_calendar_notes(notes: list[dict]) -> None:
    CALENDAR_NOTES_PATH.parent.mkdir(exist_ok=True, parents=True)
    CALENDAR_NOTES_PATH.write_text(
        json.dumps(notes, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def validate_calendar_note(payload: dict) -> dict:
    if not isinstance(payload, dict):
        raise ValueError("calendar note payload must be an object")

    date_value = str(payload.get("date", "")).strip()
    title = str(payload.get("title", "")).strip()
    details = str(payload.get("details", "")).strip()
    category = str(payload.get("category", "")).strip() or "general"
    color = str(payload.get("color", "")).strip() or "#60a5fa"
    start_time = str(payload.get("startTime", "")).strip()
    end_time = str(payload.get("endTime", "")).strip()

    if not date_value:
        raise ValueError("date is required")
    try:
        parsed_date = datetime.strptime(date_value, "%Y-%m-%d").date()
    except ValueError as error:
        raise ValueError("date must use YYYY-MM-DD") from error

    min_date = date.today()
    max_date = get_calendar_max_date()
    if parsed_date < min_date:
        raise ValueError("date must not be earlier than today")
    if parsed_date > max_date:
        raise ValueError("date must stay within the next 50 years")

    if not title:
        raise ValueError("title is required")
    if len(title) > 160:
        raise ValueError("title is too long")

    if details and len(details) > 4000:
        raise ValueError("details is too long")

    if len(category) > 64:
        raise ValueError("category is too long")

    if not TIME_PATTERN.match(start_time):
        raise ValueError("startTime must use HH:MM")
    if not TIME_PATTERN.match(end_time):
        raise ValueError("endTime must use HH:MM")
    if end_time < start_time:
        raise ValueError("endTime must be later than or equal to startTime")

    if not HEX_COLOR_PATTERN.match(color):
        raise ValueError("color must be a hex value like #60a5fa")

    now_iso = datetime.now().isoformat(timespec="seconds")
    note_id = str(payload.get("id", "")).strip() or f"note_{int(datetime.now().timestamp() * 1000)}"

    return {
        "id": note_id,
        "date": date_value,
        "title": title,
        "details": details,
        "category": category,
        "color": color,
        "startTime": start_time,
        "endTime": end_time,
        "createdAt": str(payload.get("createdAt", "")).strip() or now_iso,
        "updatedAt": now_iso,
    }


def build_chat_response(message: str, payload: dict) -> dict:
    options = payload.get("options", {}) if isinstance(payload.get("options", {}), dict) else {}
    force_search = bool(options.get("useSearch"))

    with MODEL_LOCK:
        model_response = MODEL.chat(message, force_search=force_search)

    if isinstance(model_response, dict):
        assistant_text = str(model_response.get("assistant_text", "")).strip()
        sources = list(model_response.get("sources", []))
        search_meta = dict(model_response.get("search", {}))
    else:
        assistant_text = str(model_response or "").strip()
        sources = []
        search_meta = {"used": False, "query": "", "results": []}

    include_audio = bool(payload.get("includeAudio", True))
    audio_base64 = ""
    audio_mime = ""
    audio_error = ""
    if include_audio and assistant_text:
        audio_bytes = b""
        search_voice_static_file = str(search_meta.get("voice_static_file", "")).strip()
        if search_meta.get("used"):
            if search_voice_static_file:
                audio_bytes = load_static_voice_bytes(search_voice_static_file)
                if not audio_bytes:
                    audio_error = f"Static search voice was not found: {search_voice_static_file}"
                    print(f"[Snowy.ai] {audio_error}")
            else:
                audio_error = "Static search voice was not provided for the search response"
                print(f"[Snowy.ai] {audio_error}")
        else:
            try:
                audio_bytes = tts_cartesia(assistant_text)
            except Exception as error:
                audio_bytes = b""
                audio_error = str(error) or "Cartesia TTS failed"
                print(f"[Snowy.ai] Cartesia TTS failed: {audio_error}")
        if audio_bytes:
            audio_base64 = base64.b64encode(audio_bytes).decode("ascii")
            audio_mime = "audio/wav"

    return {
        "assistant_text": assistant_text,
        "sources": sources,
        "search": search_meta,
        "options": options,
        "audio_base64": audio_base64,
        "audio_mime": audio_mime,
        "audio_error": audio_error,
    }


def convert_audio_to_wav(audio_bytes: bytes) -> bytes:
    if not audio_bytes:
        return b""

    if audio_bytes.startswith(b"RIFF"):
        return audio_bytes

    ffmpeg_path = shutil.which("ffmpeg")
    if not ffmpeg_path:
        raise RuntimeError("ffmpeg was not found. Install ffmpeg to enable web microphone STT.")

    command = [
        ffmpeg_path,
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        "pipe:0",
        "-ac",
        "1",
        "-ar",
        str(STT_SAMPLE_RATE),
        "-f",
        "wav",
        "pipe:1",
    ]

    result = subprocess.run(
        command,
        input=audio_bytes,
        capture_output=True,
        check=True,
    )
    return result.stdout


def build_stt_response(audio_bytes: bytes) -> dict:
    wav_bytes = convert_audio_to_wav(audio_bytes)
    transcript = transcribe_audio_file(wav_bytes, language=STT_LANGUAGE)
    return {"text": transcript}


class SnowyHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, directory=None, **kwargs):
        super().__init__(*args, directory=str(ASSISTANT_DIR), **kwargs)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(HTTPStatus.NO_CONTENT)
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)

        if parsed.path == "/api/health":
            self._send_json(HTTPStatus.OK, {"ok": True, "name": "Snowy.ai CORE bridge"})
            return

        if parsed.path == "/api/calendar-notes":
            self._handle_calendar_notes_get(parsed)
            return

        if parsed.path in {"", "/"}:
            self.path = "/index.html"

        super().do_GET()

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/stt":
            self._handle_stt_request()
            return

        if parsed.path == "/api/calendar-notes":
            self._handle_calendar_notes_post()
            return

        if parsed.path != "/api/chat":
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
            return

        payload = self._read_json_body()
        message = str(payload.get("message", "")).strip()
        if not message:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "message is required"})
            return

        try:
            response_payload = build_chat_response(message, payload)
        except Exception as error:
            self._send_json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"error": str(error) or "CORE chat failed"},
            )
            return

        self._send_json(HTTPStatus.OK, response_payload)

    def _handle_stt_request(self):
        audio_bytes = self._read_raw_body()
        if not audio_bytes:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "audio body is required"})
            return

        try:
            response_payload = build_stt_response(audio_bytes)
        except Exception as error:
            self._send_json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"error": str(error) or "CORE STT failed"},
            )
            return

        self._send_json(HTTPStatus.OK, response_payload)

    def _handle_calendar_notes_get(self, parsed) -> None:
        query_params = parse_qs(parsed.query or "")
        date_filter = str((query_params.get("date") or [""])[0]).strip()
        notes = load_calendar_notes()
        if date_filter:
            notes = [note for note in notes if str(note.get("date", "")) == date_filter]

        self._send_json(
            HTTPStatus.OK,
            {
                "notes": notes,
                "count": len(notes),
            },
        )

    def _handle_calendar_notes_post(self) -> None:
        payload = self._read_json_body()
        try:
            note = validate_calendar_note(payload)
            notes = load_calendar_notes()
            notes.append(note)
            save_calendar_notes(notes)
        except ValueError as error:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(error)})
            return
        except OSError as error:
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(error)})
            return

        self._send_json(
            HTTPStatus.CREATED,
            {
                "ok": True,
                "note": note,
                "count": len(notes),
            },
        )

    def log_message(self, format, *args):
        print(f"[HTTP] {self.address_string()} - {format % args}")

    def _read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        raw_body = self.rfile.read(length) if length > 0 else b"{}"
        if not raw_body:
            return {}

        try:
            return json.loads(raw_body.decode("utf-8"))
        except json.JSONDecodeError:
            return {}

    def _read_raw_body(self) -> bytes:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return b""
        return self.rfile.read(length)

    def _send_json(self, status: HTTPStatus, payload: dict) -> None:
        encoded = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        try:
            self.wfile.write(encoded)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError) as error:
            print(f"[HTTP] Client disconnected before response completed: {error}")
        except OSError as error:
            if getattr(error, "winerror", None) in {10053, 10054}:
                print(f"[HTTP] Client disconnected before response completed: {error}")
                return
            raise


def create_server(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT) -> ThreadingHTTPServer:
    handler = partial(SnowyHandler, directory=str(ASSISTANT_DIR))
    return ThreadingHTTPServer((host, port), handler)


def main():
    if not ASSISTANT_DIR.exists():
        raise FileNotFoundError(f"assistant directory was not found: {ASSISTANT_DIR}")

    server = create_server()
    app_url = f"http://{DEFAULT_HOST}:{DEFAULT_PORT}/"

    print(f"[Snowy.ai] Serving assistant UI from {ASSISTANT_DIR}")
    print(f"[Snowy.ai] CORE chat endpoint ready at {app_url}api/chat")
    print(f"[Snowy.ai] CORE STT endpoint ready at {app_url}api/stt")
    print(f"[Snowy.ai] Open {app_url} if the browser does not launch automatically.")

    if AUTO_OPEN_BROWSER:
        try:
            webbrowser.open(app_url, new=2)
        except Exception as error:
            print(f"[Snowy.ai] Could not open browser automatically: {error}")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[Snowy.ai] Shutting down...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
 
