"""TTS engine backends for ZenTTS: local kokoro-onnx and online edge-tts."""

import asyncio
import os
import shutil
import subprocess
import urllib.request
import wave
from pathlib import Path
from typing import Any

DEFAULT_EDGE_VOICE = "en-US-AvaMultilingualNeural"
DEFAULT_KOKORO_VOICE = "af_heart"

KOKORO_MODEL_URL = (
    "https://github.com/thewh1teagle/kokoro-onnx/releases/download/"
    "model-files-v1.0/kokoro-v1.0.onnx"
)
KOKORO_VOICES_URL = (
    "https://github.com/thewh1teagle/kokoro-onnx/releases/download/"
    "model-files-v1.0/voices-v1.0.bin"
)

_kokoro_instance: Any = None


def _get_kokoro_dir() -> Path:
    """Resolve the Kokoro model directory, preferring local models/ if present."""
    local_dir = Path.cwd() / "models" / "kokoro"
    if (local_dir / "kokoro-v1.0.onnx").exists() and (local_dir / "voices-v1.0.bin").exists():
        return local_dir
    cache_home = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    return cache_home / "zentts" / "kokoro"


def _download_file(url: str, dest: Path) -> None:
    """Download a model asset to a temp file and move it into place."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_dest = dest.with_suffix(dest.suffix + ".part")
    print(f"Downloading {dest.name} (one-time setup)...")
    try:
        urllib.request.urlretrieve(url, tmp_dest)
        tmp_dest.replace(dest)
    except Exception:
        if tmp_dest.exists():
            tmp_dest.unlink()
        raise


def _load_kokoro() -> Any:
    """Lazily initialize and cache the local Kokoro ONNX model."""
    global _kokoro_instance
    if _kokoro_instance is not None:
        return _kokoro_instance

    try:
        from kokoro_onnx import Kokoro
    except ImportError as exc:
        raise RuntimeError(
            "Missing dependency: kokoro-onnx\n"
            "Install it with: python3 -m pip install kokoro-onnx"
        ) from exc

    model_dir = _get_kokoro_dir()
    model_path = model_dir / "kokoro-v1.0.onnx"
    voices_path = model_dir / "voices-v1.0.bin"

    if not model_path.exists():
        _download_file(KOKORO_MODEL_URL, model_path)
    if not voices_path.exists():
        _download_file(KOKORO_VOICES_URL, voices_path)

    print("Loading local Kokoro-82M model...")
    _kokoro_instance = Kokoro(str(model_path), str(voices_path))
    return _kokoro_instance


def _samples_to_mp3(samples: Any, sample_rate: int, output_path: Path) -> None:
    """Write float32 numpy samples to a temporary WAV and convert to MP3 with ffmpeg."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError(
            "ffmpeg is required to save MP3 files. Install it with: brew install ffmpeg"
        )

    import numpy as np

    clipped = np.clip(samples, -1.0, 1.0)
    pcm16 = (clipped * 32767.0).astype(np.int16)
    wav_path = output_path.with_suffix(".wav")
    try:
        with wave.open(str(wav_path), "wb") as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(int(sample_rate))
            wav_file.writeframes(pcm16.tobytes())

        cmd = [
            ffmpeg,
            "-y",
            "-loglevel",
            "error",
            "-i",
            str(wav_path),
            "-codec:a",
            "libmp3lame",
            "-q:a",
            "2",
            str(output_path),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(f"ffmpeg failed: {result.stderr.strip()}")
    finally:
        if wav_path.exists():
            wav_path.unlink()


async def _generate_edge(
    text: str, voice: str, output_path: Path, retries: int = 2
) -> None:
    """Generate an MP3 clip with edge-tts and basic retry handling."""
    try:
        import edge_tts
    except ImportError as exc:
        raise RuntimeError(
            "Missing dependency: edge-tts\n"
            "Install it with: python3 -m pip install edge-tts"
        ) from exc

    last_error: Exception | None = None
    for attempt in range(retries + 1):
        try:
            communicate = edge_tts.Communicate(text=text, voice=voice)
            await communicate.save(str(output_path))
            return
        except Exception as exc:
            last_error = exc
            if attempt < retries:
                await asyncio.sleep(1.0)
    raise RuntimeError(f"Failed to synthesize text: {text[:60]!r}") from last_error


def _generate_kokoro_sync(
    text: str, voice: str, output_path: Path, speed: float, lang: str
) -> None:
    """Generate an MP3 clip locally using Kokoro-82M via ONNX Runtime."""
    kokoro = _load_kokoro()
    samples, sample_rate = kokoro.create(text, voice=voice, speed=speed, lang=lang)
    _samples_to_mp3(samples, sample_rate, output_path)


async def generate_audio(
    text: str,
    voice: str,
    output_path: Path,
    engine: str = "kokoro",
    speed: float = 1.0,
    lang: str = "en-us",
) -> None:
    """Dispatch synthesis to the selected TTS engine."""
    if engine == "kokoro":
        await asyncio.to_thread(
            _generate_kokoro_sync, text, voice, output_path, speed, lang
        )
        return
    await _generate_edge(text, voice, output_path)
