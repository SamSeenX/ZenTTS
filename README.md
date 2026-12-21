# SSTTS

Simple interactive CLI text-to-speech tool powered by local **Kokoro-82M** (default, offline, low RAM on Apple Silicon) and online **edge-tts**.

## Features

- Styled terminal UI with colored tables and progress bar (`rich`)
- Automatic first-run Python dependency installation
- Curated numbered voice selector (gender, accent, and narration style)
- Multiline text input (finish by typing `END` on a new line or pressing `Ctrl+D`)
- Chunking modes: ~4-sentence sections (default), per sentence, or full text
- Output modes: single combined MP3 or sequence-numbered MP3 files

## Requirements

- Python 3.10+
- `ffmpeg` (`brew install ffmpeg` on macOS)

## Quick Start

```bash
chmod +x tts.py
ln -sf tts.py tts
./tts
```

Missing Python packages (`rich`, `edge-tts`, `kokoro-onnx`) install automatically on first run. Kokoro model weights (`kokoro-v1.0.onnx` and `voices-v1.0.bin`) download once into `models/kokoro/`, which is ignored by Git.

## Optional CLI Flags

```bash
./tts --engine kokoro --chunk section --separate
./tts --engine edge --voice en-US-AndrewMultilingualNeural --chunk full
```
