import sys
import tempfile
import wave
from pathlib import Path
from unittest.mock import patch

from PySide6.QtWidgets import QApplication


def main(app_directory: str) -> None:
    sys.path.insert(0, str(Path(app_directory).resolve()))
    from config.ffmpeg_config import configure_ffmpeg
    from main_gui import MainWindow

    configure_ffmpeg()
    app = QApplication([])
    window = MainWindow()
    with tempfile.TemporaryDirectory() as directory:
        source = Path(directory) / "fixture.wav"
        target = Path(directory) / "export.wav"
        with wave.open(str(source), "wb") as stream:
            stream.setparams((1, 1, 8000, 800, "NONE", "not compressed"))
            stream.writeframes(bytes([224]) * 800)

        with patch.object(window.file_controller, "_select_open_file", return_value=str(source)):
            window.ui.open_button.click()
        if window.audio_handler is None or window.processing_controller.audio_handler is None:
            raise RuntimeError("The desktop open action did not load the audio.")

        with patch.object(
            window.file_controller, "_select_save_file", return_value=(str(target), "WAV")
        ):
            window.ui.save_button.click()
        with wave.open(str(target), "rb") as stream:
            if stream.getnframes() != 800 or stream.getsampwidth() != 2:
                raise RuntimeError("The desktop save action altered the frame count or PCM width.")
    window.close()
    app.processEvents()


if __name__ == "__main__":
    main(sys.argv[1])
