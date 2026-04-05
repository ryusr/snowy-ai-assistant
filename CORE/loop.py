import re
import time

from CORE.TTS import speak
from CORE.Model import TinaModel
from CORE.STT import listen_and_transcribe


SHORT_BLACKLIST = {"uh", "um", "hmm", "mm", "mmm", "erm"}


def _normalize_user_text(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip())


def _looks_like_filler(text: str) -> bool:
    cleaned = re.sub(r"[^\w\s]", "", text.lower()).strip()
    if not cleaned:
        return True
    if cleaned in SHORT_BLACKLIST:
        return True
    if len(cleaned) <= 1:
        return True
    if len(set(cleaned)) == 1 and len(cleaned) <= 4:
        return True
    return False


def main_loop():
    print("--- Tina AI Ready (Press Ctrl+C to exit) ---")
    print("[CORE] Passive mode only: waiting for real user speech input.")
    model = TinaModel()

    while True:
        try:
            user_text = listen_and_transcribe()
            text = _normalize_user_text(user_text)

            if text:
                print(f"[STT raw repr] {text!r}")

            if len(text) < 2 or _looks_like_filler(text):
                time.sleep(0.1)
                continue

            print(f"\rUser: {text}")

            response = model.chat(text)
            assistant_text = (
                str(response.get("assistant_text", "")).strip()
                if isinstance(response, dict)
                else str(response).strip()
            )
            print(f"Tina: {assistant_text}")

            try:
                speak(assistant_text)
            except Exception as error:
                print(f"[TTS] play error: {error}")

            print("-" * 30)
            time.sleep(0.1)

        except KeyboardInterrupt:
            print("\nGoodbye!")
            break
        except Exception as error:
            print(f"\nError in main_loop: {error}")
            time.sleep(0.5)
