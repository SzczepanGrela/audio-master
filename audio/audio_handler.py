
import logging
import os
from queue import Queue
from typing import Any, Dict, List, Optional, Tuple, Union

from multiprocessing import Manager, cpu_count
from multiprocessing.pool import AsyncResult, Pool

import numpy as np
from pydub import AudioSegment

from processing.utils import timing_decorator
from processing.worker_functions import process_chunk_worker
from audio.chunked_job import ChunkedJob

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
        segment = AudioSegment.from_file(
            file_path, parameters=["-accurate_seek", "-loglevel", "quiet"]
        )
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
        num_samples = len(self.original_samples) // self.channels

        return {
            "file_name": os.path.basename(self.file_path),
            "duration_seconds": self.duration_seconds,
            "frame_rate": self.frame_rate,
            "channels": self.channels,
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
        format = (
            output_path.rsplit(".", 1)[-1].lower()
            if "." in output_path
            else "wav"
        )

        # Suppress ffmpeg banner and only show errors
        ffmpeg_params = ["-hide_banner", "-loglevel", "error"]

        try:
            if format == "wav":
                logger.debug("Exporting WAV with PCM codec")
                segment.export(
                    output_path,
                    format="wav",
                    codec="pcm_s16le",
                    parameters=ffmpeg_params
                )
            elif format == "mp3":


                # we calcualte fitting bitrate, by using interpolation
                min_sr = 8000
                max_sr = 44100
                min_br = 32
                max_br = 192


                ratio = (self.frame_rate - min_sr) / (max_sr - min_sr)
                bitrate_kbps = min_br + (max_br - min_br) * ratio
                bitrate_kbps = max(8,int(round(bitrate_kbps)))  # 8kbps is the minimum

                logger.debug(f"Exporting MP3 at {bitrate_kbps}kbps")
                segment.export(
                    output_path,
                    format="mp3",
                    bitrate=f"{bitrate_kbps}k",
                    parameters=ffmpeg_params
                )
            else:
                logger.debug(f"Exporting in default format: {format}")
                segment.export(
                    output_path,
                    format=format,
                    parameters=ffmpeg_params
                )

            logger.info(f"Audio saved to {output_path}")

        except Exception as e:
            logger.error(f"Failed to export audio ({type(e).__name__}): {e}")
            raise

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

    @timing_decorator
    def apply_processing_async(
        self,
        processor_fn: Union[type, Any],
        **processing_params: Any
    ) -> ChunkedJob:
        processor_label = (
            processor_fn.__name__
            if isinstance(processor_fn, type)
            else processor_fn.__class__.__name__
        )
        logger.info(f"Starting async processing: {processor_label}")
        self.processor_params = processing_params.copy()
        # Determine number of frames per chunk
        num_procs = cpu_count()
        total_frames = len(self.processed_samples) // self.channels
        frames_per_chunk = (total_frames + num_procs - 1) // num_procs
        step = frames_per_chunk * self.channels

        # Split samples into chunks
        chunks = [
            self.processed_samples[i : i + step]
            for i in range(0, len(self.processed_samples), step)
        ]
        self._last_chunk_count = len(chunks)

        manager = Manager()
        progress_queue: Queue = manager.Queue()

        def make_processor() -> Any:
            return processor_fn() if isinstance(processor_fn, type) else processor_fn

        tasks: List[Tuple] = [
            (
                chunks[i],
                make_processor(),
                processing_params,
                i,
                progress_queue,
            )
            for i in range(self._last_chunk_count)
        ]
        pool: Pool = Pool(processes=num_procs)
        future: AsyncResult = pool.map_async(process_chunk_worker, tasks)
        return ChunkedJob(
            pool=pool,
            future=future,
            queue=progress_queue,
            total=self._last_chunk_count,
        )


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




