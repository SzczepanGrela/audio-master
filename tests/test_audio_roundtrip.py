import math
import tempfile
import unittest
import wave
from pathlib import Path
from struct import iter_unpack
from unittest.mock import patch

import numpy as np

from audio.audio_handler import AudioHandler
from config.ffmpeg_config import configure_ffmpeg
from processing.processing_steps import VolumeScaler


def write_wave(path, samples, sample_width, frame_rate=8000, channels=1):
    pcm = bytearray()
    for sample in samples:
        if sample_width == 1:
            pcm.append((sample >> 8) + 128)
        else:
            value = sample << (8 * sample_width - 16)
            pcm.extend(value.to_bytes(sample_width, "little", signed=True))

    with wave.open(str(path), "wb") as stream:
        stream.setnchannels(channels)
        stream.setsampwidth(sample_width)
        stream.setframerate(frame_rate)
        stream.writeframes(pcm)


class AudioRoundTripTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        configure_ffmpeg()

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)

    def test_wave_export_keeps_frame_count_and_sample_levels(self):
        samples = [0, 24576, -24576, 8192, -8192, 0] * 64

        for sample_width in (1, 2, 3, 4):
            with self.subTest(bits=sample_width * 8):
                source = self.directory / f"source-{sample_width}.wav"
                output = self.directory / f"output-{sample_width}.wav"
                write_wave(source, samples, sample_width, channels=2)

                audio = AudioHandler(str(source))
                audio.save_audio(str(output))

                with wave.open(str(output), "rb") as stream:
                    self.assertEqual(stream.getsampwidth(), 2)
                    self.assertEqual(stream.getnchannels(), 2)
                    self.assertEqual(stream.getframerate(), 8000)
                    self.assertEqual(stream.getnframes(), len(samples) // 2)
                    exported = stream.readframes(stream.getnframes())
                self.assertEqual(
                    [sample for (sample,) in iter_unpack("<h", exported)],
                    samples,
                )

    def test_volume_processing_survives_wave_export_and_import(self):
        samples = [0, 8192, -8192, 16384, -16384, 0] * 64
        source = self.directory / "source.wav"
        output = self.directory / "scaled.wav"
        write_wave(source, samples, sample_width=3)

        audio = AudioHandler(str(source))
        scaled = VolumeScaler().process(audio.processed_samples, factor=0.5)
        audio.finalize_processing([scaled], "Volume Scaler")
        audio.save_audio(str(output))

        exported = AudioHandler(str(output))
        np.testing.assert_array_equal(exported.original_samples, np.array(samples) // 2)

    def test_mp3_export_can_be_reimported(self):
        frame_rate = 44100
        frames = frame_rate // 2
        samples = [
            int(12000 * math.sin(math.tau * 440 * frame / frame_rate))
            for frame in range(frames)
        ]
        source = self.directory / "tone.wav"
        output = self.directory / "tone.mp3"
        write_wave(source, samples, sample_width=2, frame_rate=frame_rate)

        AudioHandler(str(source)).save_audio(str(output))
        exported = AudioHandler(str(output))

        self.assertEqual(exported.frame_rate, frame_rate)
        self.assertEqual(exported.channels, 1)
        self.assertAlmostEqual(exported.duration_seconds, 0.5, delta=0.05)
        self.assertGreater(int(np.max(np.abs(exported.original_samples))), 6000)

    def test_failed_export_keeps_existing_file(self):
        source = self.directory / "source.wav"
        target = self.directory / "existing.wav"
        write_wave(source, [0, 8192, -8192] * 64, sample_width=2)
        target.write_bytes(b"existing file")
        audio = AudioHandler(str(source))

        with patch("pydub.AudioSegment.export", side_effect=ValueError("Encoder failed")):
            with self.assertRaisesRegex(ValueError, "Encoder failed"):
                audio.save_audio(str(target))

        self.assertEqual(target.read_bytes(), b"existing file")
        self.assertEqual(set(self.directory.iterdir()), {source, target})
