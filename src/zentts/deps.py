"""Automatic first-run dependency installer and system checks for ZenTTS."""

import importlib.util
import shutil
import subprocess
import sys

REQUIRED_PACKAGES: list[tuple[str, str]] = [
    ("rich", "rich>=13.0.0"),
    ("edge_tts", "edge-tts>=6.1.12"),
    ("kokoro_onnx", "kokoro-onnx>=0.4.0"),
]


def ensure_dependencies() -> None:
    """Install any missing Python packages into the current interpreter."""
    missing_specs = [
        pip_spec
        for module_name, pip_spec in REQUIRED_PACKAGES
        if importlib.util.find_spec(module_name) is None
    ]
    if not missing_specs:
        return

    print(f"Installing missing dependencies: {', '.join(missing_specs)}")
    cmd = [sys.executable, "-m", "pip", "install", *missing_specs]
    result = subprocess.run(cmd)
    if result.returncode != 0:
        print(
            "\nFailed to install dependencies automatically. Run manually:\n"
            f"  {sys.executable} -m pip install {' '.join(missing_specs)}",
            file=sys.stderr,
        )
        sys.exit(1)
    print("Dependencies installed.\n")


def check_ffmpeg() -> bool:
    """Return True if ffmpeg is available on PATH."""
    return shutil.which("ffmpeg") is not None
