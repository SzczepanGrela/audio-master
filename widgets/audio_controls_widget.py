

import logging
from typing import Optional, Tuple

from PySide6.QtCore import Qt
from PySide6.QtGui import QIntValidator
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QLineEdit,
    QGroupBox,
)

from processing.settings import ProcessingSettings
from config.defaults_manager import DefaultsManager


logger = logging.getLogger(__name__)
logger.addHandler(logging.NullHandler())


class AudioControlsWidget(QWidget):


    def __init__(self, parent: Optional[QWidget] = None) -> None:

        super().__init__(parent)

        self.defaults: Optional[DefaultsManager] = None
        self.frame_rate: Optional[int] = None

        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        # Volume control row
        vol_layout, self.volume_slider, self.volume_percent = (
            self._make_slider_row(
                label_text="Głośność:",
                min_value=0,
                max_value=300,
                tooltip="Regulacja głośności od 0% do 300%."
            )
        )
        layout.addLayout(vol_layout)

        # Mono conversion toggle
        mono_layout, self.mono_button = self._make_button_row(
            text="Konwertuj na Mono",
            tooltip="Przełącz na mono (jeden kanał)."
        )
        layout.addLayout(mono_layout)

        # Noise gate threshold row
        ng_layout, self.noise_gate_slider, self.noise_gate_percent = (
            self._make_slider_row(
                label_text="Próg bramki szumów:",
                min_value=0,
                max_value=20,
                tooltip="Ustaw próg bramki szumów od 0% do 20%."
            )
        )
        layout.addLayout(ng_layout)

        # Filter settings group
        layout.addWidget(self._make_filter_group())

        # Resampling input row
        rs_layout, self.resample_input = self._make_lineedit_row(
            label_text="Próbkowanie (Hz):",
            placeholder="44100",
            tooltip="Zmień częstotliwość próbkowania (Hz)."
        )
        layout.addLayout(rs_layout)

        # Effects group (echo and reverb)
        layout.addWidget(self._make_effects_group())

        # Connect button toggles to update labels
        self.mono_button.toggled.connect(self._on_mono_toggled)
        self.echo_button.toggled.connect(self._on_echo_toggled)

    def apply_defaults(self, defaults: DefaultsManager) -> None:


        self.defaults = defaults

        # Volume: default value between 0.0 and 3.0 mapped to 0–300%
        vol_pct = int(defaults.get_value("volume_factor", 1.0) * 100)
        self.volume_slider.setValue(vol_pct)
        self.volume_percent.setText(f"{vol_pct}%")

        # Mono conversion
        self.mono_button.setChecked(
            defaults.get_value("mono_conversion_enabled", False)
        )

        # Noise gate threshold
        ng_pct = int(defaults.get_value("noise_gate_threshold_factor", 0.0) * 100)
        self.noise_gate_slider.setValue(ng_pct)
        self.noise_gate_percent.setText(f"{ng_pct}%")

        # Low-pass and high-pass filters
        lowpass = defaults.get_value("lowpass_cutoff_hz", None)
        highpass = defaults.get_value("highpass_cutoff_hz", None)
        if lowpass is not None:
            self.lp_input.setText(str(lowpass))
        if highpass is not None:
            self.hp_input.setText(str(highpass))

        # Resampling
        resample = defaults.get_value("resample_hz", None)
        if resample is not None:
            self.resample_input.setText(str(resample))

        # Echo and reverb
        echo_enabled = defaults.get_value("echo_enabled", False)
        reverb_pct = int(defaults.get_value("reverb_factor", 0.0) * 100)

        self.echo_button.setChecked(echo_enabled)
        self.reverb_slider.setValue(reverb_pct)
        self.reverb_value.setText(f"{reverb_pct}%")


    def collect_settings(self) -> ProcessingSettings:

        if not self.defaults or not self.frame_rate:
            raise RuntimeError(
                "Widget must be initialized with defaults and frame_rate"
            )

        # Helper to parse optional integer from QLineEdit
        def _parse_int(widget: QLineEdit) -> Optional[int]:
            try:
                return int(widget.text())
            except (ValueError, TypeError):
                return None

        # Determine original channel count if available
        handler = getattr(self, "audio_handler", None)
        original_channels = getattr(handler, "loaded_channels", 1)

        return ProcessingSettings(
            volume=self.volume_slider.value() / 100.0,
            mono=self.mono_button.isChecked(),
            noise_gate=self.noise_gate_slider.value() / 100.0,
            lowpass=_parse_int(self.lp_input),
            highpass=_parse_int(self.hp_input),
            resample_rate=_parse_int(self.resample_input),
            echo_enabled=self.echo_button.isChecked(),
            reverb_mix=self.reverb_slider.value() / 100.0,
            frame_rate=self.frame_rate,
            original_channels=original_channels,
            defaults=self.defaults,
        )

    def set_enabled(self, enabled: bool) -> None:

        super().setEnabled(enabled)

    def configure_validators(self, frame_rate: int) -> None:

        nyquist = frame_rate // 2
        self.lp_input.setValidator(QIntValidator(500, nyquist, self))
        self.hp_input.setValidator(QIntValidator(0, nyquist, self))
        self.resample_input.setValidator(QIntValidator(1000, frame_rate, self))

        # Clamp any existing text to new validator ranges
        for widget in (self.lp_input, self.hp_input, self.resample_input):
            self._clamp_input(widget)

    # ----- UI Factory Methods -----
    def _make_slider_row(
        self,
        label_text: str,
        min_value: int,
        max_value: int,
        tooltip: str,
    ) -> Tuple[QHBoxLayout, QSlider, QLabel]:

        row = QHBoxLayout()
        row.addWidget(QLabel(label_text))

        slider = QSlider(Qt.Horizontal)
        slider.setRange(min_value, max_value)
        slider.setToolTip(tooltip)
        row.addWidget(slider)

        value_label = QLabel(f"{slider.value()}%")
        slider.valueChanged.connect(
            lambda v: value_label.setText(f"{v}%")
        )
        row.addWidget(value_label)

        return row, slider, value_label

    def _make_button_row(
        self,
        text: str,
        tooltip: str,
    ) -> Tuple[QHBoxLayout, QPushButton]:

        row = QHBoxLayout()
        button = QPushButton(text)
        button.setCheckable(True)
        button.setToolTip(tooltip)

        row.addWidget(button)
        row.addStretch()
        return row, button

    def _make_lineedit_row(
        self,
        label_text: str,
        placeholder: str,
        tooltip: str,
    ) -> Tuple[QHBoxLayout, QLineEdit]:

        row = QHBoxLayout()
        row.addWidget(QLabel(label_text))

        edit = QLineEdit()
        edit.setPlaceholderText(placeholder)
        edit.setToolTip(tooltip)
        row.addWidget(edit)

        return row, edit

    def _make_filter_group(self) -> QGroupBox:

        group = QGroupBox("Filtry")
        vbox = QVBoxLayout(group)

        lp_row, lp_input = self._make_lineedit_row(
            label_text="Dolnoprzepustowy (Hz):",
            placeholder="1000",
            tooltip="Ustaw częstotliwość odcięcia dolnego pasa (Hz)."
        )
        hp_row, hp_input = self._make_lineedit_row(
            label_text="Górnoprzepustowy (Hz):",
            placeholder="100",
            tooltip="Ustaw częstotliwość odcięcia górnego pasa (Hz)."
        )


        # Clamp inputs on editing finished
        lp_input.editingFinished.connect(lambda: self._clamp_input(lp_input))
        hp_input.editingFinished.connect(lambda: self._clamp_input(hp_input))

        self.lp_input = lp_input
        self.hp_input = hp_input

        vbox.addLayout(lp_row)
        vbox.addLayout(hp_row)
        return group

    def _make_effects_group(self) -> QGroupBox:

        group = QGroupBox("Efekty audio")
        vbox = QVBoxLayout(group)

        # Echo effect toggle
        echo_layout, echo_btn = self._make_button_row(
            text="Echo",
            tooltip="Dodaj efekt echa."
        )
        vbox.addLayout(echo_layout)
        self.echo_button = echo_btn

        # Reverb mix slider
        rv_layout, rv_slider, rv_label = self._make_slider_row(
            label_text="Pogłos:",
            min_value=0,
            max_value=100,
            tooltip="Ustaw miks pogłosu (0–100%)."
        )
        vbox.addLayout(rv_layout)
        self.reverb_slider = rv_slider
        self.reverb_value = rv_label

        return group

    def _clamp_input(self, widget: QLineEdit) -> None:
        """
        Clamp QLineEdit text value within its validator's bounds.
        """
        text = widget.text().strip()
        if not text:
            return

        try:
            num = int(text)
        except ValueError:
            widget.clear()
            return

        validator = widget.validator()
        if isinstance(validator, QIntValidator):
            bottom, top = validator.bottom(), validator.top()
            num = max(bottom, min(num, top))
        widget.setText(str(num))

    def _on_mono_toggled(self, checked: bool) -> None:
        """Update mono button text based on toggle state."""
        self.mono_button.setText(
            "✓ Mono" if checked else "Konwertuj na Mono"
        )

    def _on_echo_toggled(self, checked: bool) -> None:
        """Update echo button text based on toggle state."""
        self.echo_button.setText(
            "✓ Echo" if checked else "Echo"
        )
