
import logging
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any, Dict, List, Optional, Union

from multiprocessing import get_context

import numpy as np
from pydub import AudioSegment

from processing.utils import timing_decorator
from processing.processing_steps import StereoToMonoConverter, VolumeScaler
from audio.chunked_job import ChunkedJob
from audio.input_limits import MAX_PCM_SAMPLES, MAX_SAMPLE_RATE, decode_limit

logger = logging.getLogger(__name__)


class AudioHandler:


    audio_segment: AudioSegment
    original_samples: np.ndarray
    processed_samples: np.ndarray
    processor_params: Dict[str, Any]
    _last_chunk_count: int

    frame_rate: int
    original_frame_rate: int
    channels: int
    original_channels: int
    sample_width: int
    duration_seconds: float

    def __init__(self, file_path: str) -> None:

        self.file_path: str = file_path
        self.processor_params = {}
        self._last_chunk_count = 0

        self._load_audio(file_path)

    @timing_decorator
    def _load_audio(self, file_path: str) -> None:

        logger.info(f"Loading audio file: {file_path}")
        limit = decode_limit(file_path)
        if Path(file_path).suffix.lower() == ".wav":
            with open(file_path, "rb") as source:
                segment = AudioSegment.from_file(source, format="wav", duration=limit)
        else:
            segment = AudioSegment.from_file(file_path, duration=limit)

        sample_count = int(segment.frame_count()) * segment.channels
        if not 0 < sample_count <= MAX_PCM_SAMPLES:
            raise ValueError("The decoded audio is empty or exceeds the sample limit.")

        # Match the PCM width used by the processing buffers, preview and WAV export.
        segment = segment.set_sample_width(np.dtype(np.int16).itemsize)
        self.audio_segment = segment

        samples = np.array(segment.get_array_of_samples(), dtype=np.int16)
        self.original_samples = samples.copy()
        self.processed_samples = samples.copy()

        # Store metadata
        self.frame_rate = segment.frame_rate
        self.original_frame_rate = segment.frame_rate
        self.channels = segment.channels
        self.original_channels = segment.channels
        self.sample_width = segment.sample_width
        self.duration_seconds = len(segment) / 1000.0

        logger.debug(
            f"Audio loaded: duration={self.duration_seconds:.2f}s, "
            f"rate={self.frame_rate}Hz, channels={self.channels}"
        )

    def get_properties(self) -> Dict[str, Union[str, int, float]]:

        size_bytes = os.path.getsize(self.file_path)
        num_samples = len(self.original_samples) // self.original_channels

        return {
            "file_name": os.path.basename(self.file_path),
            "duration_seconds": num_samples / self.original_frame_rate,
            "frame_rate": self.original_frame_rate,
            "channels": self.original_channels,
            "sample_width": self.sample_width,
            "file_size_mb": round(size_bytes / (1024 * 1024), 2),
            "num_samples": num_samples,
        }

    @timing_decorator
    def save_audio(
            self,
            output_path: str,
            samples: Optional[np.ndarray] = None
    ) -> None:

        data = samples if samples is not None else self.processed_samples
        segment = self.audio_segment._spawn(
            data.tobytes(),
            overrides={
                "frame_rate": self.frame_rate,
                "channels": self.channels,
                "sample_width": self.sample_width,
            },
        )

        # Determine format by file extension
        export_format = (
            output_path.rsplit(".", 1)[-1].lower()
            if "." in output_path
            else "wav"
        )

        # Suppress ffmpeg banner and only show errors
        ffmpeg_params = ["-hide_banner", "-loglevel", "error"]

        destination = Path(output_path)
        temporary_path: Optional[Path] = None
        try:
            options = {}
            if export_format == "wav":
                options["codec"] = "pcm_s16le"
            elif export_format == "mp3":
                # Interpolate between 32 kbps at 8 kHz and 192 kbps at 44.1 kHz.
                ratio = (self.frame_rate - 8000) / (44100 - 8000)
                bitrate_kbps = max(8, round(32 + (192 - 32) * ratio))
                options["bitrate"] = f"{bitrate_kbps}k"

            with NamedTemporaryFile(dir=destination.parent, delete=False) as output:
                temporary_path = Path(output.name)
                segment.export(
                    output,
                    format=export_format,
                    parameters=ffmpeg_params,
                    **options,
                )

            temporary_path.replace(destination)
            logger.info(f"Audio saved to {output_path}")

        except Exception as e:
            logger.error(f"Failed to export audio ({type(e).__name__}): {e}")
            raise
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)

    @timing_decorator
    def finalize_processing(
        self, processed_chunks: List[np.ndarray], processor_name: str
    ) -> AudioSegment:

        logger.info(f"Finalizing processing: {processor_name}")
        self.processed_samples = np.concatenate(processed_chunks)

        # Adjust for any new rate/channels
        new_rate = self.processor_params.get("new_rate", self.frame_rate)
        new_channels = self.processor_params.get("new_channels", self.channels)

        segment = self.audio_segment._spawn(
            self.processed_samples.tobytes(),
            overrides={
                "frame_rate": new_rate,
                "channels": new_channels,
                "sample_width": self.sample_width,
            },
        )
        self.audio_segment = segment
        self.frame_rate = new_rate
        self.channels = new_channels

        frame_count = len(self.processed_samples) // self.channels
        self.duration_seconds = frame_count / float(self.frame_rate)

        logger.info(
            f"Processing complete: duration={self.duration_seconds:.2f}s, "
            f"rate={self.frame_rate}Hz, channels={self.channels}"
        )
        return segment

    def restore_processed_audio(self, segment: AudioSegment) -> None:
        self.audio_segment = segment
        self.processed_samples = np.array(segment.get_array_of_samples(), dtype=np.int16)
        self.frame_rate = segment.frame_rate
        self.channels = segment.channels
        self.duration_seconds = segment.frame_count() / segment.frame_rate

    @timing_decorator
    def apply_processing_async(
        self,
        processor_cls: type,
        *,
        max_workers: int = 4,
        **processing_params: Any
    ) -> ChunkedJob:
        logger.info("Starting async processing: %s", processor_cls.__name__)
        self.processor_params = processing_params.copy()
        frames = self.processed_samples.reshape(-1, self.channels)
        if len(frames) == 0:
            raise ValueError("There are no samples to process.")
        workers = max(1, min(max_workers, 4))

        rate = processing_params.get("new_rate", self.frame_rate)
        if not 1 <= rate <= MAX_SAMPLE_RATE:
            raise ValueError("The requested sample rate exceeds the supported range.")
        output_frames = max(1, len(frames) * rate // self.frame_rate)
        if output_frames * self.channels > MAX_PCM_SAMPLES:
            raise ValueError("The requested output exceeds the decoded sample limit.")

        # Stateful effects need each channel's complete sample history.
        separate_channels = processor_cls not in (VolumeScaler, StereoToMonoConverter)
        if separate_channels:
            chunks = list(frames.T)
        else:
            chunks = [part.reshape(-1) for part in np.array_split(frames, min(workers, len(frames)))]

        params = dict(processing_params)
        params.pop("new_channels", None)
        if processor_cls is StereoToMonoConverter:
            params["channels"] = self.channels
        self._last_chunk_count = len(chunks)

        pool = get_context("spawn").Pool(processes=min(workers, len(chunks)))
        try:
            processor = processor_cls()
            futures = [pool.apply_async(processor.process, (chunk,), params) for chunk in chunks]
        except BaseException:
            pool.terminate()
            pool.join()
            raise
        return ChunkedJob(pool, futures, separate_channels)


    def reset_processed_samples_to_original(self) -> None:

        self.processed_samples = self.original_samples.copy()
        self.audio_segment = self.audio_segment._spawn(
            self.original_samples.tobytes(),
            overrides={
                "frame_rate": self.original_frame_rate,
                "channels": self.original_channels,
                "sample_width": self.sample_width,
            },
        )
        self.frame_rate = self.original_frame_rate
        self.channels = self.original_channels
        self.duration_seconds = len(self.audio_segment) / 1000.0

    def set_processed_as_original(self) -> None:

        if self.processed_samples.size == 0:
            raise ValueError("Cannot set original: no processed samples available.")

        self.original_samples = self.processed_samples.copy()
        self.original_frame_rate = self.frame_rate
        self.original_channels = self.channels
        self.duration_seconds = (len(self.original_samples) // self.channels) / self.frame_rate

    @property
    def chunk_count(self) -> int:

        return self._last_chunk_count




