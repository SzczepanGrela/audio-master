
import logging
import os
from pathlib import Path
from multiprocessing import current_process

logger = logging.getLogger(__name__)
_configured = False

def configure_ffmpeg() -> None:

    global _configured

    if _configured:
        logger.debug("FFmpeg already configured; skipping.")
        return

    # Determine project root and locate ffmpeg binaries
    project_root = Path(__file__).resolve().parent.parent
    ffmpeg_dir = project_root / "ffmpeg"
    ffmpeg_path = ffmpeg_dir / "ffmpeg.exe"
    ffprobe_path = ffmpeg_dir / "ffprobe.exe"

    # Verify binaries exist
    if not ffmpeg_path.exists() or not ffprobe_path.exists():
        logger.error(
            "FFmpeg executables not found in '%s'", ffmpeg_dir
        )
        raise FileNotFoundError(
            f"FFmpeg binaries missing in '{ffmpeg_dir}'"
        )

    # Prepend to PATH so pydub.utils finds our ffmpeg first
    os.environ["PATH"] = (
        f"{ffmpeg_dir}{os.pathsep}{os.environ.get('PATH', '')}"
    )

    # Only set env vars in the main process to avoid child duplication
    if current_process().name == "MainProcess":
        os.environ["FFMPEG_BINARY"] = str(ffmpeg_path)
        os.environ["FFPROBE_BINARY"] = str(ffprobe_path)
        logger.info("FFMPEG_BINARY set to %s", ffmpeg_path)
        logger.info("FFPROBE_BINARY set to %s", ffprobe_path)

    # Delay import of pydub until after env vars are set
    try:
        from pydub import AudioSegment
    except ImportError as exc:
        logger.exception("pydub is not installed")
        raise ImportError(
            "pydub is required for audio processing"
        ) from exc

    # Configure pydub to use our binaries
    AudioSegment.converter = str(ffmpeg_path)
    AudioSegment.ffprobe = str(ffprobe_path)
    logger.info("AudioSegment.converter set to %s", ffmpeg_path)
    logger.info("AudioSegment.ffprobe set to %s", ffprobe_path)

    _configured = True
