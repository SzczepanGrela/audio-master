import logging
import os
import shutil
from multiprocessing import current_process
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)
_configured = False


def _resolve_executable(
    environment_variable: str,
    executable_name: str,
) -> Optional[Path]:
    configured_path = os.environ.get(environment_variable)
    if configured_path:
        path = Path(configured_path).expanduser()
        if path.is_file():
            return path.resolve()
        raise FileNotFoundError(
            f"{environment_variable} points to a missing file: '{path}'"
        )

    project_root = Path(__file__).resolve().parent.parent
    local_name = f"{executable_name}.exe" if os.name == "nt" else executable_name
    local_path = project_root / "ffmpeg" / local_name
    if local_path.is_file():
        return local_path

    system_path = shutil.which(executable_name)
    return Path(system_path).resolve() if system_path else None


def configure_ffmpeg() -> None:
    global _configured

    if _configured:
        logger.debug("FFmpeg already configured; skipping.")
        return

    ffmpeg_path = _resolve_executable("FFMPEG_BINARY", "ffmpeg")
    ffprobe_path = _resolve_executable("FFPROBE_BINARY", "ffprobe")

    if ffmpeg_path is None or ffprobe_path is None:
        missing = []
        if ffmpeg_path is None:
            missing.append("ffmpeg")
        if ffprobe_path is None:
            missing.append("ffprobe")
        raise FileNotFoundError(
            f"Required executable(s) not found: {', '.join(missing)}. "
            "Install FFmpeg and make sure both commands are available in PATH, "
            "or place the binaries in the project's 'ffmpeg' directory."
        )

    binary_directory = str(ffmpeg_path.parent)
    current_path = os.environ.get("PATH", "")
    if binary_directory not in current_path.split(os.pathsep):
        os.environ["PATH"] = f"{binary_directory}{os.pathsep}{current_path}"

    if current_process().name == "MainProcess":
        os.environ["FFMPEG_BINARY"] = str(ffmpeg_path)
        os.environ["FFPROBE_BINARY"] = str(ffprobe_path)

    try:
        from pydub import AudioSegment
    except ImportError as exc:
        raise ImportError("pydub is required for audio processing") from exc

    AudioSegment.converter = str(ffmpeg_path)
    AudioSegment.ffprobe = str(ffprobe_path)
    logger.info("Using FFmpeg: %s", ffmpeg_path)
    logger.info("Using ffprobe: %s", ffprobe_path)

    _configured = True
