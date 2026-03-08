from pathlib import Path
from typing import (
    List,
    Optional,
)

import yt_dlp

from audio_qna_agent.app_logger import get_logger


logger = get_logger(__name__)


def extract_audio(
    youtube_url: str,
    output_dir: Path,
    filename: Optional[str] = None,
) -> Path:
    """
    Download audio from a YouTube URL using
    yt-dlp's Python API. Downloads the best
    available audio stream without format
    conversion, avoiding a dependency on ffmpeg.
    WhisperX can load most audio formats
    (opus, m4a, webm) directly.
    """
    if filename is None:
        filename = "audio"

    output_dir.mkdir(parents=True, exist_ok=True)

    existing = _find_existing_audio(
        output_dir, filename,
    )
    if existing:
        logger.info(
            f"Audio already exists: {existing}"
        )
        return existing

    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": str(
            output_dir / f"{filename}.%(ext)s"
        ),
        "quiet": True,
        "no_warnings": True,
    }

    logger.info(
        f"Extracting audio from {youtube_url}..."
    )
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(
            youtube_url, download=True,
        )
        output_path = Path(
            ydl.prepare_filename(info),
        )

    if not output_path.exists():
        raise FileNotFoundError(
            f"Expected output not found: "
            f"{output_path}"
        )

    logger.info(f"Audio saved to {output_path}")
    return output_path


def _find_existing_audio(
    output_dir: Path,
    filename: str,
) -> Optional[Path]:
    """
    Helper function used to check if audio has
    already been downloaded for this clip.
    """
    audio_extensions = [
        ".wav", ".webm", ".m4a",
        ".opus", ".mp3", ".ogg",
    ]
    for ext in audio_extensions:
        candidate = output_dir / f"{filename}{ext}"
        if candidate.exists():
            return candidate
    return None
