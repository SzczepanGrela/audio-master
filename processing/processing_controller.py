import logging
from typing import Optional

from PySide6.QtCore import QObject, QTimer, Signal

from audio.audio_handler import AudioHandler
from audio.chunked_job import ChunkedJob

logger = logging.getLogger(__name__)


class ProcessingController(QObject):
    processing_progress = Signal(int, int)
    processing_finished = Signal()
    processing_failed = Signal(str)

    DEFAULT_POLL_INTERVAL_MS = 100

    def __init__(self, pool_size: int = 4, poll_interval_ms: Optional[int] = None) -> None:
        super().__init__()
        self._job: Optional[ChunkedJob] = None
        self._pool_size = pool_size
        self._current_task_name = ""
        self.audio_handler: Optional[AudioHandler] = None

        self._timer = QTimer(self)
        self._timer.setInterval(poll_interval_ms or self.DEFAULT_POLL_INTERVAL_MS)
        self._timer.timeout.connect(self._poll_job)

    @property
    def is_processing(self) -> bool:
        return self._job is not None

    def set_audio_handler(self, handler: AudioHandler) -> None:
        self.audio_handler = handler

    def start_async_processing(self, processor_cls: type, task_name: str, **kwargs) -> None:
        if self.audio_handler is None or self.is_processing:
            raise RuntimeError("The processing controller is not ready for a new job.")

        self._job = self.audio_handler.apply_processing_async(
            processor_cls, max_workers=self._pool_size, **kwargs
        )
        self._current_task_name = task_name
        self._timer.start()
        self.processing_progress.emit(0, len(self._job.futures))

    def _poll_job(self) -> None:
        job = self._job
        if job is None:
            return

        ready = [future for future in job.futures if future.ready()]
        try:
            for future in ready:
                if not future.successful():
                    future.get()
            self.processing_progress.emit(len(ready), len(job.futures))
            if self._job is not job or len(ready) != len(job.futures):
                return
            self.audio_handler.finalize_processing(job.samples(), self._current_task_name)
        except Exception as exc:
            logger.exception("Audio processing failed")
            self.cleanup()
            self.processing_failed.emit(str(exc))
            return

        self._timer.stop()
        self._job = None
        job.pool.close()
        job.pool.join()
        self.processing_finished.emit()

    def cleanup(self) -> None:
        self._timer.stop()
        job, self._job = self._job, None
        if job is not None:
            job.pool.terminate()
            job.pool.join()
