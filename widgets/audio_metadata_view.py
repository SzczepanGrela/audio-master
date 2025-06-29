
import os
import logging
from typing import Optional

from PySide6.QtWidgets import QWidget, QHBoxLayout

from audio.audio_handler import AudioHandler
from widgets.property_column_factory import make_property_group


logger = logging.getLogger(__name__)
logger.addHandler(logging.NullHandler())


class AudioMetadataView(QWidget):


    def __init__(self, parent: Optional[QWidget] = None) -> None:

        super().__init__(parent)

        layout = QHBoxLayout(self)
        self.setLayout(layout)

        properties = [
            "Nazwa pliku:",
            "Czas trwania:",
            "Częstotliwość próbkowania:",
            "Kanały:",
            "Liczba próbek:",
            "Rozmiar pliku:"
        ]

        orig_group, self.original_labels = make_property_group(
            "Właściwości oryginalne",
            properties
        )
        cur_group, self.current_labels = make_property_group(
            "Właściwości aktualne",
            properties
        )

        layout.addWidget(orig_group)
        layout.addWidget(cur_group)

    def _set_original(self, handler: AudioHandler) -> None:

        try:
            props = handler.get_properties()
        except RuntimeError as e:
            logger.warning("set_original: %s", e)

            for label in self.original_labels.values():
                label.setText("–")
            return

        # File name
        self.original_labels["Nazwa pliku:"].setText(
            props.get("file_name", "–")
        )

        # Duration
        duration_seconds = props.get("duration_seconds")
        if duration_seconds is not None:
            self.original_labels["Czas trwania:"].setText(
                f"{duration_seconds:.2f} s"
            )
        else:
            self.original_labels["Czas trwania:"].setText("–")

        # Sample rate
        frame_rate = props.get("frame_rate")
        if frame_rate is not None:
            self.original_labels["Częstotliwość próbkowania:"].setText(
                f"{frame_rate} Hz"
            )
        else:
            self.original_labels["Częstotliwość próbkowania:"].setText("–")

        # Channels
        channels = props.get("channels")
        self.original_labels["Kanały:"].setText(
            str(channels) if channels is not None else "–"
        )

        # Number of samples
        num_samples = props.get("num_samples")
        self.original_labels["Liczba próbek:"].setText(
            str(num_samples) if num_samples is not None else "–"
        )

        # File size in MB
        file_size_mb = props.get("file_size_mb")
        if file_size_mb is not None:
            self.original_labels["Rozmiar pliku:"].setText(
                f"{file_size_mb:.2f} MB"
            )
        else:
            self.original_labels["Rozmiar pliku:"].setText("–")

    def _set_current(self, handler: AudioHandler) -> None:

        samples = getattr(handler, "processed_samples", None)
        sample_rate = getattr(handler, "frame_rate", None)
        channels = getattr(handler, "channels", None)
        sample_width = getattr(handler, "sample_width", None)

        # File name
        file_name = (
            os.path.basename(handler.file_path)
            if handler.file_path else "–"
        )
        self.current_labels["Nazwa pliku:"].setText(file_name)

        # Duration calculation
        if samples is not None and sample_rate and channels:
            try:
                duration = len(samples) / (sample_rate * channels)
                self.current_labels["Czas trwania:"].setText(
                    f"{duration:.2f} s"
                )
            except Exception as e:
                logger.warning(
                    "set_current: error calculating duration: %s", e
                )
                self.current_labels["Czas trwania:"].setText("–")
        else:
            self.current_labels["Czas trwania:"].setText("–")

        # Sample rate display
        if sample_rate is not None:
            self.current_labels["Częstotliwość próbkowania:"].setText(
                f"{sample_rate} Hz"
            )
        else:
            self.current_labels["Częstotliwość próbkowania:"].setText("–")

        # Channels display
        self.current_labels["Kanały:"].setText(
            str(channels) if channels is not None else "–"
        )

        # Number of frames per channel
        if samples is not None and channels:
            try:
                frames = len(samples) // channels
                self.current_labels["Liczba próbek:"].setText(
                    str(frames)
                )
            except Exception as e:
                logger.warning(
                    "set_current: error calculating sample count: %s", e
                )
                self.current_labels["Liczba próbek:"].setText("–")
        else:
            self.current_labels["Liczba próbek:"].setText("–")

        # Memory size estimation
        if samples is not None and sample_width is not None:
            try:
                size_mb = len(samples) * sample_width / (1024 * 1024)
                self.current_labels["Rozmiar pliku:"].setText(
                    f"{size_mb:.2f} MB"
                )
            except Exception as e:
                logger.warning(
                    "set_current: error calculating file size: %s", e
                )
                self.current_labels["Rozmiar pliku:"].setText("–")
        else:
            self.current_labels["Rozmiar pliku:"].setText("–")

    def refresh_original(self, handler: AudioHandler) -> None:

        self._set_original(handler)

    def refresh_current(self, handler: AudioHandler) -> None:

        self._set_current(handler)
