import io
import os
import time
import wave
from collections import deque
from typing import Dict, Tuple

import numpy as np
import requests

try:
    import sounddevice as sd
except ImportError:
    sd = None

from .utils import Spinner

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_BASE_URL = "https://api.groq.com/openai/v1"

STT_MODEL = os.getenv("STT_MODEL", "whisper-large-v3")
STT_LANGUAGE = os.getenv("STT_LANGUAGE", "th")
STT_SAMPLE_RATE = int(os.getenv("STT_SAMPLE_RATE", "16000"))
STT_BLOCK_MS = int(os.getenv("STT_BLOCK_MS", "30"))
STT_CALIBRATION_SEC = float(os.getenv("STT_CALIBRATION_SEC", "0.8"))
STT_PREROLL_SEC = float(os.getenv("STT_PREROLL_SEC", "0.35"))
STT_MIN_SPEECH_SEC = float(os.getenv("STT_MIN_SPEECH_SEC", "0.45"))
STT_MAX_SPEECH_SEC = float(os.getenv("STT_MAX_SPEECH_SEC", "12.0"))
STT_END_SILENCE_SEC = float(os.getenv("STT_END_SILENCE_SEC", "0.9"))
STT_INPUT_TIMEOUT_SEC = float(os.getenv("STT_INPUT_TIMEOUT_SEC", "15.0"))
STT_NOISE_MULTIPLIER = float(os.getenv("STT_NOISE_MULTIPLIER", "3.4"))
STT_MIN_RMS = float(os.getenv("STT_MIN_RMS", "0.009"))
STT_END_RATIO = float(os.getenv("STT_END_RATIO", "0.68"))
STT_START_BLOCKS = int(os.getenv("STT_START_BLOCKS", "2"))
STT_MIN_AUDIO_RMS = float(os.getenv("STT_MIN_AUDIO_RMS", "0.0075"))
STT_MIN_PEAK = float(os.getenv("STT_MIN_PEAK", "0.022"))
STT_MIN_PEAK_TO_NOISE = float(os.getenv("STT_MIN_PEAK_TO_NOISE", "2.4"))
STT_MIN_VOICED_BLOCK_RATIO = float(os.getenv("STT_MIN_VOICED_BLOCK_RATIO", "0.14"))
STT_DEBUG = os.getenv("STT_DEBUG", "").strip().lower() in {"1", "true", "yes", "on"}


def _rms(chunk: np.ndarray) -> float:
    if chunk.size == 0:
        return 0.0
    return float(np.sqrt(np.mean(np.square(chunk), dtype=np.float64)))


def _trim_silence(audio: np.ndarray, sample_rate: int, threshold: float) -> np.ndarray:
    if audio.size == 0:
        return audio

    indices = np.where(np.abs(audio) >= threshold)[0]
    if indices.size == 0:
        return audio

    pad = int(sample_rate * 0.12)
    start = max(0, int(indices[0]) - pad)
    end = min(audio.size, int(indices[-1]) + pad)
    return audio[start:end]


def _summarize_capture(
    audio: np.ndarray,
    sample_rate: int,
    noise_floor: float,
    voiced_levels: list[float],
    voice_threshold: float,
) -> Dict[str, float]:
    duration_sec = float(audio.size / sample_rate) if audio.size else 0.0
    avg_rms = _rms(audio)
    peak = float(np.max(np.abs(audio))) if audio.size else 0.0
    voiced_blocks = sum(1 for level in voiced_levels if level >= voice_threshold)
    voiced_ratio = (voiced_blocks / len(voiced_levels)) if voiced_levels else 0.0
    peak_to_noise = peak / max(noise_floor, 1e-4)
    return {
        "duration_sec": duration_sec,
        "avg_rms": avg_rms,
        "peak": peak,
        "voiced_ratio": voiced_ratio,
        "peak_to_noise": peak_to_noise,
        "noise_floor": noise_floor,
        "voice_threshold": voice_threshold,
    }


def _is_valid_capture(stats: Dict[str, float]) -> bool:
    if stats["duration_sec"] < STT_MIN_SPEECH_SEC:
        return False
    if stats["peak"] < STT_MIN_PEAK and stats["avg_rms"] < STT_MIN_AUDIO_RMS:
        return False
    strong_signal = (
        stats["peak"] >= STT_MIN_PEAK * 1.35
        or stats["avg_rms"] >= STT_MIN_AUDIO_RMS * 1.35
    )
    if stats["peak_to_noise"] < STT_MIN_PEAK_TO_NOISE and not strong_signal:
        return False
    if (
        stats["voiced_ratio"] < STT_MIN_VOICED_BLOCK_RATIO
        and stats["peak_to_noise"] < (STT_MIN_PEAK_TO_NOISE + 0.35)
    ):
        return False
    return True


def _debug_stats(prefix: str, stats: Dict[str, float]) -> None:
    if not STT_DEBUG:
        return
    print(
        "[STT] "
        f"{prefix}: duration={stats['duration_sec']:.2f}s, "
        f"avg_rms={stats['avg_rms']:.4f}, peak={stats['peak']:.4f}, "
        f"voiced_ratio={stats['voiced_ratio']:.2f}, "
        f"peak_to_noise={stats['peak_to_noise']:.2f}, "
        f"noise_floor={stats['noise_floor']:.4f}, "
        f"voice_threshold={stats['voice_threshold']:.4f}"
    )


def record_audio(sample_rate: int = STT_SAMPLE_RATE) -> Tuple[bytes, Dict[str, float]]:
    if sd is None:
        raise RuntimeError(
            "sounddevice is not installed. Run `python -m pip install sounddevice` first."
        )

    blocksize = max(1, int(sample_rate * STT_BLOCK_MS / 1000))
    calibration_blocks = max(1, int(STT_CALIBRATION_SEC * sample_rate / blocksize))
    preroll_blocks = max(1, int(STT_PREROLL_SEC * sample_rate / blocksize))
    preroll = deque(maxlen=preroll_blocks)
    preroll_levels = deque(maxlen=preroll_blocks)
    device = os.getenv("STT_INPUT_DEVICE") or None

    frames = []
    levels = []
    speech_started = False
    last_voice_time = 0.0
    deadline = time.monotonic() + STT_INPUT_TIMEOUT_SEC
    captured_samples = 0
    consecutive_voice_blocks = 0
    frame_levels: list[float] = []
    noise_floor = 0.0
    voice_threshold = STT_MIN_RMS

    with Spinner("Listening from microphone"):
        with sd.InputStream(
            samplerate=sample_rate,
            channels=1,
            dtype="float32",
            blocksize=blocksize,
            device=device,
        ) as stream:
            for _ in range(calibration_blocks):
                chunk, _overflowed = stream.read(blocksize)
                mono = np.squeeze(chunk).astype(np.float32)
                mono = np.nan_to_num(mono)
                level = _rms(mono)
                levels.append(level)
                preroll.append(mono.copy())
                preroll_levels.append(level)

            noise_floor = float(np.median(levels)) if levels else 0.0
            start_threshold = max(STT_MIN_RMS, noise_floor * STT_NOISE_MULTIPLIER)
            end_threshold = max(noise_floor * 1.6, start_threshold * STT_END_RATIO, 0.0035)
            voice_threshold = end_threshold

            while time.monotonic() < deadline:
                chunk, _overflowed = stream.read(blocksize)
                mono = np.squeeze(chunk).astype(np.float32)
                mono = np.nan_to_num(mono)
                level = _rms(mono)
                preroll.append(mono.copy())
                preroll_levels.append(level)

                if not speech_started:
                    if level >= start_threshold:
                        consecutive_voice_blocks += 1
                    else:
                        consecutive_voice_blocks = 0

                    if consecutive_voice_blocks >= STT_START_BLOCKS:
                        speech_started = True
                        last_voice_time = time.monotonic()
                        frames.extend(list(preroll))
                        captured_samples += sum(len(frame) for frame in preroll)
                        frame_levels.extend(list(preroll_levels))
                    continue

                frames.append(mono.copy())
                captured_samples += len(mono)
                frame_levels.append(level)

                if level >= end_threshold:
                    last_voice_time = time.monotonic()

                duration = captured_samples / sample_rate
                if duration >= STT_MAX_SPEECH_SEC:
                    break

                if (
                    duration >= STT_MIN_SPEECH_SEC
                    and (time.monotonic() - last_voice_time) >= STT_END_SILENCE_SEC
                ):
                    break

    if not frames:
        return b"", {
            "duration_sec": 0.0,
            "avg_rms": 0.0,
            "peak": 0.0,
            "voiced_ratio": 0.0,
            "peak_to_noise": 0.0,
            "noise_floor": noise_floor,
            "voice_threshold": voice_threshold,
        }

    audio = np.concatenate(frames)
    audio = _trim_silence(audio, sample_rate, threshold=max(STT_MIN_RMS * 0.5, 0.0025))
    stats = _summarize_capture(audio, sample_rate, noise_floor, frame_levels, voice_threshold)
    _debug_stats("capture", stats)

    if not _is_valid_capture(stats):
        _debug_stats("rejected", stats)
        return b"", stats

    peak = float(np.max(np.abs(audio))) if audio.size else 0.0
    if peak > 0:
        gain = min(0.92 / peak, 3.5)
        audio = np.clip(audio * gain, -1.0, 1.0)

    audio_int16 = (audio * 32767).astype(np.int16)

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(audio_int16.tobytes())
    buf.seek(0)
    return buf.getvalue(), stats


def transcribe_audio_file(wav_bytes: bytes, language: str = STT_LANGUAGE) -> str:
    if not wav_bytes:
        return ""

    if GROQ_API_KEY is None:
        raise RuntimeError("GROQ_API_KEY is not set")

    url = f"{GROQ_BASE_URL}/audio/transcriptions"
    headers = {"Authorization": f"Bearer {GROQ_API_KEY}"}
    files = {"file": ("input.wav", io.BytesIO(wav_bytes), "audio/wav")}
    data = {
        "model": STT_MODEL,
        "language": language,
        "response_format": "json",
        "temperature": "0",
        "prompt": (
            "Transcribe only clear spoken Thai speech. "
            "If the audio is silence, ambient noise, breath, keyboard noise, "
            "or indistinct sound, return an empty string."
        ),
    }

    try:
        with Spinner("Transcribing"):
            resp = requests.post(url, headers=headers, files=files, data=data, timeout=60)
            resp.raise_for_status()
            result = resp.json()
    except Exception as error:
        print(f"[STT] Transcription error: {error}")
        return ""

    return " ".join((result.get("text", "") or "").split())


def listen_and_transcribe() -> str:
    wav_bytes, _stats = record_audio()
    if not wav_bytes:
        return ""
    return transcribe_audio_file(wav_bytes, language=STT_LANGUAGE)
