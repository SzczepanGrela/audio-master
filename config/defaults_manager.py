
import json
import logging
from pathlib import Path
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

class DefaultsManager:


    DEFAULT_FILE: Path = Path(__file__).parent / "defaults.json"
    _path: Path
    _data: Dict[str, Any]

    def __init__(self, path: Optional[Path] = None) -> None:

        self._path = Path(path) if path else self.DEFAULT_FILE
        self._data = {}
        self._load()

    def _load(self) -> None:

        try:
            with self._path.open("r", encoding="utf-8") as f:
                self._data = json.load(f)
            logger.info("Defaults loaded from %s", self._path)
        except Exception:
            logger.exception("Failed to load defaults from %s", self._path)

    def get_value(self, key: str, default: Any = None) -> Any:

        return self._data.get(key, default)


    def update_for_frame_rate(self, frame_rate: int) -> None:

        overrides = {
            "original_sample_rate": frame_rate,
            "resample_hz": frame_rate,
            "lowpass_cutoff_hz": frame_rate // 2,
        }
        self._data.update(overrides)
        logger.debug(
            "Defaults updated for frame rate %d: %s", frame_rate, overrides
        )

    @property
    def volume_factor(self) -> float:

        return float(self.get_value("volume_factor", 1.0))

    @property
    def mono_conversion_enabled(self) -> bool:

        return bool(self.get_value("mono_conversion_enabled", False))

    @property
    def noise_gate_threshold_factor(self) -> float:

        return float(self.get_value("noise_gate_threshold_factor", 0.0))

    @property
    def resample_hz(self) -> int:

        return int(self.get_value("resample_hz", 44100))

    @property
    def lowpass_cutoff_hz(self) -> int:

        return int(self.get_value("lowpass_cutoff_hz", 22050))

    @property
    def highpass_cutoff_hz(self) -> int:

        return int(self.get_value("highpass_cutoff_hz", 0))

    @property
    def echo_enabled(self) -> bool:

        return bool(self.get_value("echo_enabled", False))

    @property
    def echo_delay_ms(self) -> float:

        return float(self.get_value("echo_delay_ms", 300.0))

    @property
    def echo_decay(self) -> float:

        return float(self.get_value("echo_decay", 0.5))

    @property
    def echo_level(self) -> float:

        return float(self.get_value("echo_level", 0.5))

    @property
    def reverb_factor(self) -> float:

        return float(self.get_value("reverb_factor", 0.0))

    @property
    def reverb_room_size(self) -> float:

        return float(self.get_value("reverb_room_size", 0.5))

    @property
    def reverb_damping(self) -> float:

        return float(self.get_value("reverb_damping", 0.7))

    @property
    def original_sample_rate(self) -> Optional[int]:

        val = self.get_value("original_sample_rate", None)
        return int(val) if val is not None else None

