import json
import os
import subprocess
from pathlib import Path

MAX_FILE_BYTES = 128 * 1024 * 1024
MAX_PCM_SAMPLES = 20_000_000
MAX_CHANNELS = 8
MAX_SAMPLE_RATE = 192_000


def decode_limit(file_path: str) -> float:
    path = Path(file_path).resolve()
    if path.stat().st_size > MAX_FILE_BYTES:
        raise ValueError("The audio file exceeds the 128 MiB input limit.")

    try:
        probe = subprocess.run(
            [
                os.environ.get("FFPROBE_BINARY", "ffprobe"),
                "-v", "error", "-protocol_whitelist", "file,pipe",
                "-select_streams", "a:0",
                "-show_entries", "stream=channels,sample_rate:format=format_name,duration",
                "-of", "json", str(path),
            ],
            capture_output=True, check=True, timeout=15,
        )
        metadata = json.loads(probe.stdout)
        stream = metadata["streams"][0]
        channels = int(stream["channels"])
        rate = int(stream["sample_rate"])
        container = metadata["format"]
        duration = float(container["duration"])
    except (subprocess.SubprocessError, KeyError, IndexError, ValueError) as exc:
        raise ValueError("Could not read the audio format or duration.") from exc

    if container["format_name"] not in {"wav", "mp3"}:
        raise ValueError("Select a WAV or MP3 audio file.")
    if not 1 <= channels <= MAX_CHANNELS or not 1 <= rate <= MAX_SAMPLE_RATE:
        raise ValueError("The audio channel count or sample rate exceeds the supported range.")

    limit = MAX_PCM_SAMPLES / (rate * channels)
    if not 0 < duration <= limit:
        raise ValueError("The audio is empty or exceeds the decoded sample limit.")
    # Decode past the threshold only far enough to detect underestimated metadata.
    return limit + 0.01
