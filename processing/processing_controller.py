
from typing import Optional, List, Type
import logging

from multiprocessing.pool import AsyncResult, Pool
from PySide6.QtCore import QObject, Signal, QTimer

from audio.audio_handler import AudioHandler, ChunkedJob


logger = logging.getLogger(__name__)


class ProcessingController(QObject):


    # Signal emitted after each chunk completes: (processed_count, total_chunks)
    processing_progress = Signal(int, int)
    # Signal emitted once when all processing is finished
    processing_finished = Signal()

    DEFAULT_POLL_INTERVAL_MS: int = 100  # ms

    def __init__(
        self,
        pool_size: int = 4,
        poll_interval_ms: Optional[int] = None
    ) -> None:

        super().__init__()
        self._pool: Optional[Pool] = None
        self._async_res: Optional[AsyncResult] = None
        self._progress_queue = None
        self._total_chunks: int = 0
        self._processed_count: int = 0
        self.is_processing: bool = False
        self.audio_handler: Optional[AudioHandler] = None
        self._current_task_name: Optional[str] = None

        self._pool_size = pool_size
        self._poll_interval_ms = (
            poll_interval_ms if poll_interval_ms is not None
            else self.DEFAULT_POLL_INTERVAL_MS
        )

        # Set up timer to poll progress queue
        self._timer = QTimer(self)
        self._timer.setInterval(self._poll_interval_ms)
        self._timer.timeout.connect(self._poll_progress_queue)

    def set_audio_handler(self, handler: AudioHandler) -> None:

        self.audio_handler = handler

    def start_async_processing(
        self,
        processor_fn: Type,
        task_name: str,
        **kwargs
    ) -> None:

        if not self.audio_handler:
            logger.error("No AudioHandler set; cannot start processing.")
            return

        if self.is_processing:
            logger.warning("Processing already in progress; ignoring call.")
            return

        # Request a chunked job from handler
        job: ChunkedJob = self.audio_handler.apply_processing_async(
            processor_fn,
            **kwargs
        )

        self._pool = job.pool
        self._progress_queue = job.queue
        self._async_res = job.future
        self._total_chunks = job.total
        self._processed_count = 0
        self._current_task_name = task_name
        self.is_processing = True

        logger.info(
            "Started '%s' on %d chunks with %d workers",
            task_name, self._total_chunks, self._pool_size
        )

        # Start polling loop
        self._timer.start()

    def _poll_progress_queue(self) -> None:

        if not (self.is_processing and self._progress_queue):
            return

        try:
            # Drain queue
            while not self._progress_queue.empty():
                self._progress_queue.get_nowait()
                self._processed_count += 1
                self.processing_progress.emit(
                    self._processed_count, self._total_chunks
                )

            # Check if all work is done
            if self._async_res and self._async_res.ready():
                self._on_all_chunks_done()

        except Exception:
            logger.exception("Error polling progress queue.")

    def _on_all_chunks_done(self) -> None:

        self._timer.stop()

        results: List = []
        try:
            results = self._async_res.get()
        except Exception:
            logger.exception("Error retrieving async results.")

        # Finalize via handler
        try:
            if self.audio_handler:
                self.audio_handler.finalize_processing(
                    results,
                    processor_name=self._current_task_name or ''
                )
        except Exception:
            logger.exception("Error during audio finalization.")

        # Clean up pool
        try:
            if self._pool:
                self._pool.close()
                self._pool.join()
        except Exception:
            logger.exception("Error shutting down pool.")

        self.is_processing = False
        self.processing_finished.emit()
        logger.info("Processing finished signal emitted.")

    def cleanup(self) -> None:

        self._timer.stop()

        try:
            if self._pool:
                self._pool.terminate()
                self._pool.join()
                logger.info("ProcessingController pool terminated.")
        except Exception as exc:
            logger.error("Error during cleanup: %s", exc)
        finally:
            self.is_processing = False
