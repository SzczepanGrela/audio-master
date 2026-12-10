import logging
from collections import deque
from typing import Deque, Optional

from pydub import AudioSegment
from PySide6.QtCore import QObject, Signal

from audio.audio_handler import AudioHandler
from config.defaults_manager import DefaultsManager
from processing.processing_controller import ProcessingController
from processing.settings import ProcessingSettings
from processing.task_spec import TaskSpec

logger = logging.getLogger(__name__)


class ProcessingExecutor(QObject):
    all_done = Signal()
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, controller: ProcessingController, controls: object, defaults: DefaultsManager) -> None:
        super().__init__()
        self.controller = controller
        self.controls = controls
        self.defaults = defaults
        self.audio_handler: Optional[AudioHandler] = None
        self.pending: Deque[TaskSpec] = deque()
        self._previous_audio: Optional[AudioSegment] = None

        self.controller.processing_finished.connect(self._dispatch_next)
        self.controller.processing_failed.connect(self._fail)

    def set_audio_handler(self, audio_handler: AudioHandler) -> None:
        self.audio_handler = audio_handler

    def execute_all(self) -> bool:
        audio_handler = self.audio_handler
        if audio_handler is None or self._previous_audio is not None:
            raise RuntimeError("The executor is not ready to process audio.")

        settings = self.controls.collect_settings()
        dto = ProcessingSettings(
            volume=settings.volume,
            mono=settings.mono,
            noise_gate=settings.noise_gate,
            lowpass=settings.lowpass,
            highpass=settings.highpass,
            resample_rate=settings.resample_rate,
            echo_enabled=settings.echo_enabled,
            reverb_mix=settings.reverb_mix,
            frame_rate=audio_handler.original_frame_rate,
            original_channels=audio_handler.original_channels,
            defaults=self.defaults,
        )
        self.pending = deque(spec for spec in dto.to_task_specs() if spec.should_run)
        if not self.pending:
            return False

        self._previous_audio = audio_handler.audio_segment
        audio_handler.reset_processed_samples_to_original()
        self._dispatch_next()
        return True

    def _dispatch_next(self) -> None:
        if not self.pending:
            self._previous_audio = None
            self.all_done.emit()
            return

        spec = self.pending.popleft()
        try:
            self.controller.start_async_processing(spec.factory, spec.name, **spec.params)
        except Exception as exc:
            logger.exception("Could not start %s", spec.name)
            self._fail(str(exc))

    def _restore_previous(self) -> None:
        self.pending.clear()
        if self.audio_handler is not None and self._previous_audio is not None:
            self.audio_handler.restore_processed_audio(self._previous_audio)
        self._previous_audio = None

    def _fail(self, message: str) -> None:
        self._restore_previous()
        self.failed.emit(message)

    def cancel(self) -> None:
        if self._previous_audio is None:
            return
        self.controller.cleanup()
        self._restore_previous()
        self.cancelled.emit()
