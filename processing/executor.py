

import logging
from collections import deque
from typing import Deque, Optional

from PySide6.QtCore import QObject, Signal

from config.defaults_manager import DefaultsManager
from processing.processing_controller import ProcessingController
from processing.processor_adapter import ProcessorAdapter
from processing.settings import ProcessingSettings
from processing.task_spec import TaskSpec
from audio.audio_handler import AudioHandler
from widgets import audio_controls_widget

logger = logging.getLogger(__name__)


class ProcessingExecutor(QObject):

    all_done = Signal()

    def __init__(
        self,
        controller: ProcessingController,
        controls: object,
        defaults: DefaultsManager,
    ) -> None:

        super().__init__()
        self.controller = controller
        self.controls : audio_controls_widget = controls
        self.defaults = defaults

        self.audio_handler: Optional[AudioHandler] = None
        self.pending: Deque[TaskSpec] = deque()

        # Connect the controller's finished signal to dispatch the next task
        self.controller.processing_finished.connect(self._dispatch_next)

    def set_audio_handler(self, audio_handler: AudioHandler) -> None:


        self.audio_handler = audio_handler

    def execute_all(self) -> None:

        if not  self.audio_handler:
            raise RuntimeError("AudioHandler not set; cannot execute processing")

        # Gather parameters from UI and handler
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
            frame_rate=self.audio_handler.original_frame_rate,
            original_channels=self.audio_handler.original_channels,
            defaults=self.defaults,
        )

        # Generate TaskSpecs and filter only those that should run
        all_specs = dto.to_task_specs()
        runnable = [spec for spec in all_specs if spec.should_run]
        if not runnable:
            raise RuntimeError("No operations to run")

        logger.info("Starting processing of %d operations", len(runnable))
        self.pending = deque(runnable)

        # Start the first task
        self._dispatch_next()

    def _dispatch_next(self) -> None:

        if self.controller.is_processing:
            return


        if not self.pending:
            logger.info("All queued tasks completed, committing buffer")
            self.all_done.emit()
            return

        # Pop the next spec and start async processing
        spec = self.pending.popleft()
        logger.info("Dispatching task '%s'", spec.name)

        adapter = ProcessorAdapter(spec.factory, self.audio_handler)
        self.controller.start_async_processing(
            processor_fn=adapter,
            task_name=spec.name,
            **spec.params,
        )
