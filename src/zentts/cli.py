"""ZenTTS CLI entrypoint and synthesis runners."""

import argparse
import asyncio
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

from .deps import check_ffmpeg, ensure_dependencies


def _preview(text: str, limit: int = 44) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else flat[: limit - 3] + "..."


async def run_combined(
    chunks: list[str],
    engine: str,
    voice: str,
    output_file: Path,
    speed: float,
    lang: str,
) -> None:
    """Generate MP3 clips for chunks and merge them into a single MP3."""
    from .engines import generate_audio
    from .progress import build_progress, format_size, show_done_panel
    from .ui import console
    from .utils import combine_mp3_files

    output_file.parent.mkdir(parents=True, exist_ok=True)
    total = len(chunks)
    started = time.monotonic()
    console.print(
        f"\n[dim]Engine:[/dim] [cyan]{engine}[/cyan]  "
        f"[dim]Voice:[/dim] [magenta]{voice}[/magenta]  "
        f"[dim]Chunks:[/dim] [white]{total}[/white]\n"
    )

    with build_progress() as progress:
        task = progress.add_task("Preparing...", total=total)
        if total == 1:
            progress.update(task, description=_preview(chunks[0]))
            await generate_audio(chunks[0], voice, output_file, engine, speed, lang)
            progress.advance(task)
            progress.update(task, description="Done")
        else:
            with tempfile.TemporaryDirectory(prefix="zentts_") as tmp_dir:
                tmp_path = Path(tmp_dir)
                part_files: list[Path] = []
                for idx, chunk in enumerate(chunks, start=1):
                    progress.update(task, description=_preview(chunk))
                    part_file = tmp_path / f"part_{idx:04d}.mp3"
                    await generate_audio(chunk, voice, part_file, engine, speed, lang)
                    part_files.append(part_file)
                    size = format_size(part_file.stat().st_size)
                    progress.console.print(
                        f"  [green]✓[/green] [dim]Clip {idx}/{total}[/dim] ({size})  "
                        f"[dim]{_preview(chunk, 52)}[/dim]"
                    )
                    progress.advance(task)
                progress.update(task, description="Combining clips...")
                combine_mp3_files(part_files, output_file)
                progress.update(task, description="Done")

    show_done_panel(
        "Saved combined MP3:",
        str(output_file.resolve()),
        output_file.stat().st_size,
        time.monotonic() - started,
    )


async def run_separate(
    chunks: list[str],
    engine: str,
    voice: str,
    output_dir: Path,
    speed: float,
    lang: str,
) -> None:
    """Save each chunk as its own sequence-numbered MP3 file."""
    from .engines import generate_audio
    from .progress import build_progress, format_size, show_done_panel
    from .ui import console
    from .utils import slugify

    output_dir.mkdir(parents=True, exist_ok=True)
    total = len(chunks)
    width = max(3, len(str(total)))
    total_bytes = 0
    started = time.monotonic()
    console.print(
        f"\n[dim]Engine:[/dim] [cyan]{engine}[/cyan]  "
        f"[dim]Voice:[/dim] [magenta]{voice}[/magenta]  "
        f"[dim]Files:[/dim] [white]{total}[/white]\n"
    )

    with build_progress() as progress:
        task = progress.add_task("Preparing...", total=total)
        for idx, chunk in enumerate(chunks, start=1):
            filename = f"{idx:0{width}d}_{slugify(chunk)}.mp3"
            out_file = output_dir / filename
            progress.update(task, description=filename)
            await generate_audio(chunk, voice, out_file, engine, speed, lang)
            file_bytes = out_file.stat().st_size
            total_bytes += file_bytes
            progress.console.print(
                f"  [green]✓[/green] [white]{filename}[/white] [dim]({format_size(file_bytes)})[/dim]"
            )
            progress.advance(task)
        progress.update(task, description="Done")

    show_done_panel(
        f"Saved {total} numbered MP3 file(s):",
        str(output_dir.resolve()),
        total_bytes,
        time.monotonic() - started,
    )


def parse_args() -> argparse.Namespace:
    from .utils import END_MARKER

    parser = argparse.ArgumentParser(
        description="Interactive CLI text-to-speech with local Kokoro-82M and online edge-tts."
    )
    parser.add_argument("-e", "--engine", choices=("kokoro", "edge"), default=None)
    parser.add_argument("-c", "--chunk", choices=("section", "sentence", "full"), default=None)
    parser.add_argument("--section-size", type=int, default=4)
    parser.add_argument("-v", "--voice", default=None)
    parser.add_argument("--speed", type=float, default=None)
    parser.add_argument("--lang", default="en-us")
    parser.add_argument("-o", "--output", default=None)
    parser.add_argument("-s", "--separate", action="store_true")
    parser.add_argument("--end-marker", default=END_MARKER)
    return parser.parse_args()


def main() -> None:
    ensure_dependencies()

    from .ui import (
        choose_chunk_mode,
        choose_engine,
        choose_output_mode,
        choose_speed,
        choose_voice,
        console,
        read_multiline_input,
        show_banner,
    )
    from .utils import group_chunks

    args = parse_args()
    show_banner()

    if not check_ffmpeg():
        console.print(
            "[yellow]Warning: ffmpeg was not found on PATH. "
            "Install it with:[/yellow] [bold]brew install ffmpeg[/bold]\n"
        )

    engine = args.engine or choose_engine()
    chunk_mode = args.chunk or choose_chunk_mode()
    mode = "separate" if args.separate else choose_output_mode()
    voice = args.voice or choose_voice(engine)
    speed = args.speed if args.speed is not None else (choose_speed(1.0) if engine == "kokoro" else 1.0)

    text = read_multiline_input(args.end_marker)
    if not text:
        console.print("[yellow]No text entered. Exiting.[/yellow]")
        return

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    chunks = group_chunks(text, chunk_mode, args.section_size)

    try:
        if mode == "separate":
            out_dir = Path(args.output) if args.output else Path("output") / f"tts_{timestamp}"
            asyncio.run(run_separate(chunks, engine, voice, out_dir, speed, args.lang))
        else:
            out_file = Path(args.output) if args.output else Path("output") / f"tts_{timestamp}.mp3"
            asyncio.run(run_combined(chunks, engine, voice, out_file, speed, args.lang))
    except KeyboardInterrupt:
        console.print("\n[yellow]Cancelled.[/yellow]")
        sys.exit(130)
    except Exception as exc:
        console.print(f"\n[bold red]Error:[/bold red] {exc}")
        sys.exit(1)
