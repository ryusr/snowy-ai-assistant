import io
import os
import wave

import numpy as np
import requests
import sounddevice as sd

from .utils import Spinner

CARTESIA_API_KEY = os.getenv("CARTESIA_API_KEY")
CARTESIA_VOICE_ID = os.getenv("CARTESIA_VOICE_ID")
CARTESIA_VERSION = os.getenv("CARTESIA_VERSION", "2025-04-16")
CARTESIA_TTS_URL = os.getenv("CARTESIA_TTS_URL", "https://api.cartesia.ai/tts/bytes")
CARTESIA_MODEL_ID = os.getenv("CARTESIA_MODEL_ID", "sonic-3")
CARTESIA_LANGUAGE = os.getenv("CARTESIA_LANGUAGE", "th")
CARTESIA_SAMPLE_RATE = int(os.getenv("CARTESIA_SAMPLE_RATE", "44100"))
CARTESIA_SPEED_LABEL = os.getenv("CARTESIA_SPEED_LABEL", "normal")
CARTESIA_SPEED = float(os.getenv("CARTESIA_SPEED", "1"))
CARTESIA_VOLUME = float(os.getenv("CARTESIA_VOLUME", "1"))
CARTESIA_EMOTION = os.getenv("CARTESIA_EMOTION", "content")
CARTESIA_TIMEOUT = int(os.getenv("CARTESIA_TIMEOUT", "25"))


def tts_cartesia(text: str) -> bytes:
    cleaned_text = " ".join((text or "").split())
    if not cleaned_text:
        return b""

    if not CARTESIA_API_KEY:
        raise RuntimeError("CARTESIA_API_KEY is not set in environment variables")
    if not CARTESIA_VOICE_ID:
        raise RuntimeError("CARTESIA_VOICE_ID is not set in environment variables")

    headers = {
        "Authorization": f"Bearer {CARTESIA_API_KEY}",
        "Cartesia-Version": CARTESIA_VERSION,
        "Content-Type": "application/json",
    }

    body = {
        "model_id": CARTESIA_MODEL_ID,
        "transcript": cleaned_text,
        "voice": {
            "mode": "id",
            "id": CARTESIA_VOICE_ID,
        },
        "output_format": {
            "container": "wav",
            "encoding": "pcm_s16le",
            "sample_rate": CARTESIA_SAMPLE_RATE,
        },
        "language": CARTESIA_LANGUAGE,
        "speed": CARTESIA_SPEED_LABEL,
        "generation_config": {
            "speed": CARTESIA_SPEED,
            "volume": CARTESIA_VOLUME,
            "emotion": CARTESIA_EMOTION,
        },
    }

    with Spinner("Creating voice"):
        response = requests.post(
            CARTESIA_TTS_URL,
            headers=headers,
            json=body,
            timeout=CARTESIA_TIMEOUT,
        )
        response.raise_for_status()
        return response.content


def play_wav_bytes(wav_bytes: bytes) -> None:
    if not wav_bytes:
        return

    if not wav_bytes.startswith(b"RIFF"):
        raise RuntimeError("Cartesia response is not a WAV file.")

    with io.BytesIO(wav_bytes) as buffer:
        with wave.open(buffer, "rb") as wav_file:
            sample_rate = wav_file.getframerate()
            channels = wav_file.getnchannels()
            content = wav_file.readframes(wav_file.getnframes())

    samples = np.frombuffer(content, dtype=np.int16)
    if channels > 1:
        samples = samples.reshape(-1, channels)

    sd.play(samples, sample_rate)
    sd.wait()


def speak(text: str) -> None:
    audio_bytes = tts_cartesia(text)
    play_wav_bytes(audio_bytes)
