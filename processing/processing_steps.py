

import numpy as np
from processing.processing_meta import ProcessorMeta


def _clip_and_cast(float_samples: np.ndarray, dtype: np.dtype) -> np.ndarray:

    if dtype == np.int16:
        float_samples = np.clip(float_samples, -32768, 32767)
    elif dtype == np.int32:
        float_samples = np.clip(float_samples, -2147483648, 2147483647)
    return float_samples.astype(dtype)


class VolumeScaler(metaclass=ProcessorMeta):

    name = "Volume Scaler"
    description = "Adjust volume by multiplying samples by a factor."

    def process(
        self,
        samples: np.ndarray,
        factor: float = 1.0
    ) -> np.ndarray:

        float_samples = samples.astype(np.float32) * factor

        if samples.dtype in (np.int16, np.int32):
            float_samples = _clip_and_cast(float_samples, samples.dtype)

        return float_samples.astype(samples.dtype)


class StereoToMonoConverter(metaclass=ProcessorMeta):

    name = "Stereo to Mono"
    description = "Convert N-channel interleaved samples into a single mono channel."

    def process(
        self,
        samples: np.ndarray,
        channels: int = 2
    ) -> np.ndarray:

        if channels <= 1 or samples.size < channels:
            return samples

        frame_count = samples.size // channels
        trimmed = samples[:frame_count * channels]

        frames = trimmed.reshape(frame_count, channels)
        mono = frames.mean(axis=1).astype(samples.dtype)

        return mono


class LowPassFilter(metaclass=ProcessorMeta):

    name = "Low-pass Filter"
    description = "Apply a first-order low-pass IIR filter."

    def process(
        self,
        samples: np.ndarray,
        sample_rate: int = 44100,
        cutoff_freq: float = 1000.0
    ) -> np.ndarray:

        alpha = np.clip(cutoff_freq / sample_rate, 0.0, 1.0)

        out = np.zeros_like(samples, dtype=np.float32)
        if samples.size > 0:
            out[0] = samples[0] * alpha
            for i in range(1, samples.size):
                out[i] = samples[i] * alpha + out[i - 1] * (1 - alpha)

        return (
            _clip_and_cast(out, samples.dtype)
            if samples.dtype in (np.int16, np.int32)
            else out.astype(samples.dtype)
        )


class HighPassFilter(metaclass=ProcessorMeta):

    name = "High-pass Filter"
    description = "Apply a first-order high-pass IIR filter."

    def process(
        self,
        samples: np.ndarray,
        sample_rate: int = 44100,
        cutoff_freq: float = 1000.0
    ) -> np.ndarray:

        alpha = np.clip(cutoff_freq / sample_rate, 0.0, 1.0)

        out = np.zeros_like(samples, dtype=np.float32)
        if samples.size > 0:
            out[0] = samples[0]  # Pierwsza próbka bez filtra
            for i in range(1, samples.size):
                out[i] = alpha * (out[i - 1] + samples[i] - samples[i - 1])

        return (
            _clip_and_cast(out, samples.dtype)
            if samples.dtype in (np.int16, np.int32)
            else out.astype(samples.dtype)
        )

class Resampler(metaclass=ProcessorMeta):

    name = "Resampler"
    description = "Change sample rate by linear interpolation."

    def process(
        self,
        samples: np.ndarray,
        old_rate: int = 44100,
        new_rate: int = 44100
    ) -> np.ndarray:

        if old_rate == new_rate or samples.size == 0:
            return samples

        ratio = new_rate / old_rate
        new_length = max(1, samples.size * new_rate // old_rate)
        out = np.zeros(new_length, dtype=np.float32)

        for i in range(new_length):
            pos = i / ratio
            low = int(pos)
            high = min(low + 1, samples.size - 1)
            weight = pos - low

            # Interpolate in float32 to avoid integer overflow
            low_val = samples[low].astype(np.float32)
            high_val = samples[high].astype(np.float32)
            diff = high_val - low_val
            out[i] = low_val + weight * diff

        # Clip and cast back to original dtype
        return (
            _clip_and_cast(out, samples.dtype)
            if samples.dtype in (np.int16, np.int32)
            else out.astype(samples.dtype)
        )


class Echo(metaclass=ProcessorMeta):

    name = "Echo Effect"
    description = "Produce echo using a circular delay buffer."

    def process(
        self,
        samples: np.ndarray,
        sample_rate: int = 44100,
        delay_ms: float = 300.0,
        decay: float = 0.5,
        echo_level: float = 0.5
    ) -> np.ndarray:

        delay_samples = max(1, int((delay_ms / 1000.0) * sample_rate))
        inp = samples.astype(np.float32)
        buf = np.zeros(delay_samples, dtype=np.float32)
        out = np.zeros_like(inp)
        idx = 0

        for i, x in enumerate(inp):
            d = buf[idx]
            buf[idx] = x + d * decay
            out[i] = x * (1 - echo_level) + d * echo_level
            idx = (idx + 1) % delay_samples

        return (
            _clip_and_cast(out, samples.dtype)
            if samples.dtype in (np.int16, np.int32)
            else out.astype(samples.dtype)
        )


class Reverb(metaclass=ProcessorMeta):

    name = "Simple Reverb"
    description = "Apply basic reverb with comb and all-pass filters."

    def process(
        self,
        samples: np.ndarray,
        sample_rate: int = 44100,
        room_size: float = 0.5,
        damping: float = 0.7,
        reverb_level: float = 0.3
    ) -> np.ndarray:

        inp = samples.astype(np.float32)

        comb_ms = [29.7, 37.1, 41.1, 43.7, 47.3, 53.2]
        comb_gains = [0.7, 0.65, 0.6, 0.55, 0.5, 0.45]
        comb_delays = [max(1, int((m * room_size / 1000.0) * sample_rate)) for m in comb_ms]
        comb_bufs = [np.zeros(d, dtype=np.float32) for d in comb_delays]
        comb_idx = [0] * len(comb_bufs)

        all_ms = [5.0, 8.9, 12.3]
        all_gains = [0.7, 0.7, 0.7]
        all_delays = [max(1, int((m / 1000.0) * sample_rate)) for m in all_ms]
        all_bufs = [np.zeros(d, dtype=np.float32) for d in all_delays]
        all_idx = [0] * len(all_bufs)

        out = np.zeros_like(inp)
        for i, x in enumerate(inp):
            comb_sum = 0.0
            for j, buf in enumerate(comb_bufs):
                d = buf[comb_idx[j]]
                buf[comb_idx[j]] = x + d * comb_gains[j] * damping
                comb_sum += d
                comb_idx[j] = (comb_idx[j] + 1) % buf.size

            ap = comb_sum
            for j, buf in enumerate(all_bufs):
                d = buf[all_idx[j]]
                y = -all_gains[j] * ap + d
                buf[all_idx[j]] = ap + all_gains[j] * d
                ap = y
                all_idx[j] = (all_idx[j] + 1) % buf.size

            out[i] = ap

        mixed = out * reverb_level + inp * (1 - reverb_level)

        return (
            _clip_and_cast(mixed, samples.dtype)
            if samples.dtype in (np.int16, np.int32)
            else mixed.astype(samples.dtype)
        )


class NoiseGate(metaclass=ProcessorMeta):

    name = "Noise Gate"
    description = "Suppress signal below threshold over time."

    def process(
        self,
        samples: np.ndarray,
        sample_rate: int = 44100,
        threshold: float = 0.0,
        attack_ms: float = 10.0,
        release_ms: float = 50.0
    ) -> np.ndarray:

        max_val = np.iinfo(samples.dtype).max
        norm = samples.astype(np.float32) / max_val

        atk = int((attack_ms / 1000.0) * sample_rate)
        rel = int((release_ms / 1000.0) * sample_rate)
        atk_step = 1.0 / atk if atk > 0 else 1.0
        rel_step = 1.0 / rel if rel > 0 else 1.0

        gain = 1.0
        out = np.zeros_like(norm)
        thr = abs(threshold)

        for i, x in enumerate(norm):
            if abs(x) > thr:
                gain = min(1.0, gain + atk_step)
            else:
                gain = max(0.0, gain - rel_step)
            out[i] = x * gain

        gated = (out * max_val).astype(samples.dtype)
        return gated

