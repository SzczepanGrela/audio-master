
import logging
import time
from typing import Optional, Tuple

import numpy as np
import sounddevice as sd
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QWidget,
    QHBoxLayout,
    QPushButton,
    QLabel,
    QSlider,
    QMessageBox,
)

logger = logging.getLogger(__name__)

DECIS_PER_SECOND = 10  # Number of deciseconds in one second


class SeekSlider(QSlider):


    def __init__(
            self,
            orientation: Qt.Orientation,
            parent: Optional[QWidget] = None,
            callback: Optional[callable] = None,
    ) -> None:
        super().__init__(orientation, parent)
        self._callback = callback

    def mousePressEvent(self, event) -> None:
        super().mousePressEvent(event)
        if self._callback:
            logger.debug("SeekSlider: callback with value %d", self.value())
            self._callback(self.value())


class PlayerControls(QWidget):


    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.audio_handler = None
        self.is_playing = False
        self.paused_position_ds = 0
        self.play_duration_seconds = 0.0
        self.play_original = False
        self.play_start_time = 0.0

        self.play_timer = QTimer(self)
        self.play_timer.setInterval(100)
        self.play_timer.timeout.connect(self.update_playback_time)

        self._build_ui()
        self._connect_signals()

    def _build_ui(self) -> None:

        layout = QHBoxLayout(self)

        self.play_button = QPushButton("▶️", self)
        self.play_button.setEnabled(False)
        self.play_button.setToolTip("Start/Pauza")
        self.play_button.setFixedWidth(60)
        layout.addWidget(self.play_button)

        self.source_button = QPushButton("Przetworzone", self)
        self.source_button.setEnabled(False)
        self.source_button.setToolTip("Przełącz Oryginał/Przetworzone")
        self.source_button.setFixedWidth(90)
        layout.addWidget(self.source_button)

        self.time_label = QLabel("00:00 / 00:00", self)
        layout.addWidget(self.time_label)

        self.seek_slider = SeekSlider(Qt.Horizontal, self, callback=self.seek_audio)
        self.seek_slider.setEnabled(False)
        self.seek_slider.setMinimum(0)
        layout.addWidget(self.seek_slider)

        layout.setContentsMargins(0, 10, 0, 0)
        layout.setAlignment(Qt.AlignCenter)

    def _connect_signals(self) -> None:

        self.play_button.clicked.connect(self.toggle_play, Qt.UniqueConnection)
        self.source_button.clicked.connect(self.toggle_source, Qt.UniqueConnection)

    def set_audio_handler(self, audio_handler: object) -> None:

        sd.stop()
        if self.play_timer.isActive():
            self.play_timer.stop()

        self.audio_handler = audio_handler
        self.is_playing = False
        self.paused_position_ds = 0
        self.play_original = False
        self.play_start_time = 0.0

        self.play_button.setEnabled(True)
        self.source_button.setEnabled(True)
        self.source_button.setText("Processed")
        self.seek_slider.setEnabled(True)

        samples, sr = self._get_playback_buffer(use_original=False)
        self.play_duration_seconds = samples.shape[0] / sr

        max_ds = self._seconds_to_slider(self.play_duration_seconds)
        self.seek_slider.setMaximum(max_ds)
        self.seek_slider.setValue(0)
        self.time_label.setText(f"00:00 / {self._format_time(self.play_duration_seconds)}")
        self.play_button.setText("▶️")

    def _get_playback_buffer(
            self, use_original: Optional[bool] = None
    ) -> Tuple[np.ndarray, int]:

        if not self.audio_handler:
            logger.error("No audio handler attached")
            raise ValueError("No audio loaded.")

        if use_original is None:
            use_original = self.play_original

        if use_original or self.audio_handler.processed_samples is None:
            raw = self.audio_handler.original_samples
            sr = self.audio_handler.original_frame_rate
        else:
            raw = self.audio_handler.processed_samples
            sr = self.audio_handler.frame_rate

        if raw is None or raw.size == 0:
            logger.error("Audio buffer is empty")
            raise ValueError("Audio buffer is empty.")

        arr = raw
        if arr.ndim == 1 and hasattr(self.audio_handler, "original_channels"):
            channels = (
                self.audio_handler.original_channels
                if use_original
                else self.audio_handler.channels
            )
            frames = arr.shape[0] // channels
            try:
                arr = arr.reshape((frames, channels))
            except ValueError:
                logger.warning("Could not reshape buffer; playing as mono")
                arr = arr[:, None]

        return arr, sr

    def toggle_play(self) -> None:

        if not self.audio_handler:
            return

        samples, sr = self._get_playback_buffer()
        if samples.size == 0:
            return

        if self.is_playing:
            sd.stop()
            self.play_timer.stop()
            self.is_playing = False
            self.paused_position_ds = self.seek_slider.value()
            self.play_button.setText("▶️")
            logger.info("Paused at %.2f sec", self.paused_position_ds / DECIS_PER_SECOND)
        else:
            start_sec = self._slider_to_seconds(self.paused_position_ds)
            start_frame = int(start_sec * sr)
            segment = samples[start_frame:]
            try:
                sd.play(segment, samplerate=sr)
                self.play_start_time = time.time() - start_sec
                self.is_playing = True
                self.play_timer.start()
                self.play_button.setText("⏸️")
                logger.info("Started at %.2f sec", start_sec)
            except Exception:
                QMessageBox.warning(self, "Playback Error", "Unable to play audio.")
                raise

    def toggle_source(self) -> None:

        if not self.audio_handler:
            return

        was_playing = self.is_playing
        current_sec = self._slider_to_seconds(self.seek_slider.value())

        if was_playing:
            sd.stop()
            self.play_timer.stop()
            self.is_playing = False

        self.play_original = not self.play_original
        label = "Oryginał" if self.play_original else "Przetworzone"
        self.source_button.setText(label)
        logger.debug("Source toggled to %s", label)

        samples, sr = self._get_playback_buffer(use_original=self.play_original)
        self.play_duration_seconds = samples.shape[0] / sr

        max_ds = self._seconds_to_slider(self.play_duration_seconds)
        self.seek_slider.setMaximum(max_ds)

        ds = min(self._seconds_to_slider(current_sec), max_ds)
        self.seek_slider.setValue(ds)
        self.time_label.setText(
            f"{self._format_time(current_sec)} / {self._format_time(self.play_duration_seconds)}"
        )

        if was_playing and samples.size:
            start_frame = int(current_sec * sr)
            segment = samples[start_frame:]
            try:
                sd.play(segment, samplerate=sr)
                self.play_start_time = time.time() - current_sec
                self.is_playing = True
                self.play_timer.start()
                self.play_button.setText("⏸️")
                logger.info("Resumed at %.2f sec", current_sec)
            except Exception:
                QMessageBox.warning(self, "Playback Error", "Unable to resume playback.")
                raise

    def update_playback_time(self) -> None:

        if not self.is_playing or not self.audio_handler:
            return

        elapsed = time.time() - self.play_start_time
        if elapsed >= self.play_duration_seconds:
            sd.stop()
            self.play_timer.stop()
            self.is_playing = False
            self.play_button.setText("▶️")
            total = self._format_time(self.play_duration_seconds)
            self.seek_slider.setValue(self.seek_slider.maximum())
            self.time_label.setText(f"{total} / {total}")
            logger.info("Playback finished")
            return

        ds = self._seconds_to_slider(elapsed)
        self.seek_slider.setValue(ds)
        self.time_label.setText(
            f"{self._format_time(elapsed)} / {self._format_time(self.play_duration_seconds)}"
        )

    def seek_audio(self, slider_value: int) -> None:

        if not self.audio_handler:
            return

        if self.is_playing:
            sd.stop()
            self.play_timer.stop()
            self.is_playing = False
            self.play_button.setText("▶️")

        target_sec = self._slider_to_seconds(slider_value)
        samples, sr = self._get_playback_buffer(use_original=self.play_original)
        frame_idx = min(int(target_sec * sr), samples.shape[0] - 1)
        segment = samples[frame_idx:]
        try:
            sd.play(segment, samplerate=sr)
            self.play_start_time = time.time() - target_sec
            self.is_playing = True
            self.play_timer.start()
            self.play_button.setText("⏸️")
            logger.info("Seeked to %.2f sec", target_sec)
        except Exception:
            QMessageBox.warning(self, "Seek Error", "Unable to seek playback.")
            raise

    @staticmethod
    def _format_time(seconds: float) -> str:

        minutes = int(seconds) // 60
        secs = int(seconds) % 60
        return f"{minutes:02d}:{secs:02d}"

    @staticmethod
    def _seconds_to_slider(sec: float) -> int:

        return int(sec * DECIS_PER_SECOND)

    @staticmethod
    def _slider_to_seconds(val: int) -> float:

        return val / DECIS_PER_SECOND

    def reset_player(self) -> None:

        sd.stop()
        if self.play_timer.isActive():
            self.play_timer.stop()

        self.is_playing = False
        self.paused_position_ds = 0
        self.play_button.setText("▶️")
        self.seek_slider.setValue(0)
        total = self._format_time(self.play_duration_seconds)
        self.time_label.setText(f"00:00 / {total}")

    def set_playback_source_original(self) -> None:

        self.play_original = True
        self.source_button.setText("Oryginał")
        logger.info("Źródło odtwarzacza ustawione na oryginał.")

    def set_playback_source_processed(self) -> None:

        self.play_original = False
        self.source_button.setText("Przetworzone")
        logger.info("Playback source set to Processed.")