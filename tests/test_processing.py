import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from PySide6.QtCore import QCoreApplication

from audio.audio_handler import AudioHandler
from config.defaults_manager import DefaultsManager
from config.ffmpeg_config import configure_ffmpeg
from processing.executor import ProcessingExecutor
from processing.processing_controller import ProcessingController
from processing.processing_steps import Echo, Resampler, VolumeScaler
from processing.task_spec import TaskSpec
from test_audio_roundtrip import write_wave


class FailingProcessor:
    def process(self, samples):
        raise ValueError("Synthetic processing failure")


class SlowProcessor:
    def process(self, samples):
        time.sleep(20)
        return samples


class ProcessingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QCoreApplication.instance() or QCoreApplication([])
        configure_ffmpeg()

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        source = self.directory / "fixture.wav"
        write_wave(source, [12000, 0] + [0, 0] * 39, 2, channels=2)
        self.audio = AudioHandler(str(source))
        controller = ProcessingController(poll_interval_ms=5)
        controller.set_audio_handler(self.audio)
        self.addCleanup(controller.cleanup)
        controls = SimpleNamespace(collect_settings=lambda: SimpleNamespace(
            volume=1.0, mono=False, noise_gate=0, lowpass=None, highpass=None,
            resample_rate=None, echo_enabled=False, reverb_mix=0,
        ))
        self.executor = ProcessingExecutor(controller, controls, DefaultsManager())
        self.executor.set_audio_handler(self.audio)
        self.outcomes = []
        self.executor.all_done.connect(lambda: self.outcomes.append("done"))
        self.executor.failed.connect(self.outcomes.append)
        self.executor.cancelled.connect(lambda: self.outcomes.append("cancelled"))

    def start(self, *specs):
        with patch("processing.executor.ProcessingSettings.to_task_specs", return_value=specs):
            self.assertTrue(self.executor.execute_all())

    def wait_for_outcome(self):
        deadline = time.monotonic() + 15
        while not self.outcomes and time.monotonic() < deadline:
            self.app.processEvents()
            time.sleep(0.01)
        self.assertTrue(self.outcomes, "Processing did not complete before timeout.")

    def test_resampling_and_echo_keep_stereo_channels_independent(self):
        self.start(
            TaskSpec("Resample", True, Resampler, {"old_rate": 8000, "new_rate": 16000}),
            TaskSpec("Echo", True, Echo, {"sample_rate": 16000, "delay_ms": 2.5}),
        )
        self.wait_for_outcome()

        self.assertEqual(self.outcomes, ["done"])
        self.assertEqual(self.audio.frame_rate, 16000)
        self.assertEqual(self.audio.channels, 2)
        self.assertEqual(self.audio.get_properties()["frame_rate"], 8000)
        left, right = self.audio.processed_samples.reshape(-1, 2).T
        self.assertEqual(len(left), 80)
        self.assertNotEqual(left[40], 0)
        self.assertFalse(right.any())

    def test_worker_failure_restores_previous_output_and_stops_following_steps(self):
        previous = self.audio.original_samples // 4
        self.audio.finalize_processing([previous], "Previous result")
        self.start(
            TaskSpec("Volume", True, VolumeScaler, {"factor": 0.5}),
            TaskSpec("Failure", True, FailingProcessor, {}),
            TaskSpec("Further volume", True, VolumeScaler, {"factor": 2.0}),
        )
        self.wait_for_outcome()

        self.assertEqual(self.outcomes, ["Synthetic processing failure"])
        self.assertFalse(self.executor.controller.is_processing)
        self.assertFalse(self.executor.pending)
        np.testing.assert_array_equal(self.audio.processed_samples, previous)

    def test_cancel_restores_previous_output_and_allows_retry(self):
        previous = self.audio.original_samples // 4
        self.audio.finalize_processing([previous], "Previous result")
        self.start(TaskSpec("Slow processing", True, SlowProcessor, {}))
        self.executor.cancel()

        self.assertEqual(self.outcomes, ["cancelled"])
        self.assertFalse(self.executor.controller.is_processing)
        np.testing.assert_array_equal(self.audio.processed_samples, previous)
        self.outcomes.clear()
        self.start(TaskSpec("Volume", True, VolumeScaler, {"factor": 0.5}))
        self.wait_for_outcome()
        self.assertEqual(self.outcomes, ["done"])
        np.testing.assert_array_equal(self.audio.processed_samples, self.audio.original_samples // 2)

    def test_corrupt_and_excess_input_are_rejected(self):
        corrupt = self.directory / "broken.wav"
        corrupt.write_bytes(b"not audio")
        with self.assertRaisesRegex(ValueError, "format or duration"):
            AudioHandler(str(corrupt))

        with patch("audio.input_limits.MAX_FILE_BYTES", 1):
            with self.assertRaisesRegex(ValueError, "input limit"):
                AudioHandler(self.audio.file_path)
        with patch("audio.input_limits.MAX_PCM_SAMPLES", 10):
            with self.assertRaisesRegex(ValueError, "decoded sample limit"):
                AudioHandler(self.audio.file_path)
