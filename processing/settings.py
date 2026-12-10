
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Union

from config.defaults_manager import DefaultsManager
from processing.processing_steps import (
    Echo,
    HighPassFilter,
    LowPassFilter,
    NoiseGate,
    Reverb,
    Resampler,
    StereoToMonoConverter,
    VolumeScaler,
)
from processing.task_spec import TaskSpec


@dataclass(frozen=True)
class _TaskConfig:

    name: Union[str, Callable[['ProcessingSettings'], str]]
    should_run: Callable[['ProcessingSettings'], bool]
    factory: type
    params: Callable[['ProcessingSettings'], Dict[str, Any]]


# Declarative list of processing tasks and their run conditions
TASK_CONFIGS: List[_TaskConfig] = [
    _TaskConfig(
        name="Convert to Mono",
        should_run=lambda s: s.mono and s.original_channels > 1,
        factory=StereoToMonoConverter,
        params=lambda s: {"new_channels": 1},
    ),
    _TaskConfig(
        name=lambda s: f"Noise Gate (thr {s.noise_gate:.2f})",
        should_run=lambda s: s.noise_gate > 0,
        factory=NoiseGate,
        params=lambda s: {"threshold": s.noise_gate, "sample_rate": s.frame_rate},
    ),
    _TaskConfig(
        name=lambda s: f"Adjust Volume (×{s.volume:.2f})",
        should_run=lambda s: s.volume != s.defaults.get_value("volume_factor", 1.0),
        factory=VolumeScaler,
        params=lambda s: {"factor": s.volume},
    ),
    _TaskConfig(
        name=lambda s: f"High-Pass Filter ({s.highpass} Hz)",
        should_run=lambda s: s.highpass is not None and s.highpass > 0,
        factory=HighPassFilter,
        params=lambda s: {
            "sample_rate": s.frame_rate,
            "cutoff_freq": s.highpass,},
    ),
    _TaskConfig(
        name=lambda s: f"Low-Pass Filter ({s.lowpass} Hz)",
        should_run=lambda s: s.lowpass is not None and 0 < s.lowpass < s.frame_rate / 2,
        factory=LowPassFilter,
        params=lambda s: {
            "sample_rate": s.frame_rate,
            "cutoff_freq": s.lowpass},
    ),
    _TaskConfig(
        name=lambda s: f"Resample ({s.frame_rate}→{s.resample_rate} Hz)",
        should_run=lambda s: s.resample_rate is not None and s.resample_rate != s.frame_rate,
        factory=Resampler,
        params=lambda s: {
            "old_rate": s.frame_rate,
            "new_rate": s.resample_rate
        },
    ),
    _TaskConfig(
        name="Echo",
        should_run=lambda s: s.echo_enabled,
        factory=Echo,
        params=lambda s: {
            "sample_rate": s.resample_rate or s.frame_rate,
            "delay_ms": s.defaults.get_value("echo_delay_ms", 300.0),
            "decay": s.defaults.get_value("echo_decay", 0.5),
            "echo_level": s.defaults.get_value("echo_level", 0.5),
        },
    ),
    _TaskConfig(
        name="Reverb",
        should_run=lambda s: s.reverb_mix > 0,
        factory=Reverb,
        params=lambda s: {
            "sample_rate": s.resample_rate or s.frame_rate,
            "room_size": s.defaults.get_value("reverb_room_size", 0.5),
            "damping": s.defaults.get_value("reverb_damping", 0.7),
            "reverb_level": s.reverb_mix,
        },
    ),
]


@dataclass(frozen=True)
class ProcessingSettings:

    volume: float
    mono: bool
    noise_gate: float
    lowpass: Optional[int]
    highpass: Optional[int]
    resample_rate: Optional[int]
    echo_enabled: bool
    reverb_mix: float
    frame_rate: int
    original_channels: int
    defaults: DefaultsManager

    def to_task_specs(self) -> List[TaskSpec]:

        specs: List[TaskSpec] = []

        for config in TASK_CONFIGS:

            name = config.name(self) if callable(config.name) else config.name
            should_run = config.should_run(self)
            params = config.params(self)

            specs.append(
                TaskSpec(
                    name=name,
                    should_run=should_run,
                    factory=config.factory,
                    params=params,
                )
            )

        return specs
