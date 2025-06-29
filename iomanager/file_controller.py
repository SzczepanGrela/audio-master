
import logging
from pathlib import Path
from typing import Optional, Tuple

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QFileDialog, QMainWindow

from audio.audio_handler import AudioHandler


logger = logging.getLogger(__name__)

# Dialog filter constants
AUDIO_OPEN_FILTER: str = "Pliki audio (*.wav *.mp3);;Wszystkie pliki (*.*)"
AUDIO_SAVE_FILTERS: str = "Pliki MP3 (*.mp3);;Pliki WAV (*.wav);;Wszystkie pliki (*.*)"


class FileController(QObject):

    file_loaded: Signal = Signal(object)

    def __init__(self, parent: QMainWindow) -> None:

        super().__init__(parent)
        self._parent: QMainWindow = parent
        self.audio_handler: Optional[AudioHandler] = None

    def open_file(self) -> None:

        if getattr(self._parent.processing_controller, 'is_processing', False):
            self._show_processing_error(
                title="Przetwarzanie w toku",
                message=(
                    "Nie można otworzyć nowego pliku podczas aktywnego przetwarzania.\n"
                    "Poczekaj na zakończenie lub anuluj przetwarzanie."
                )
            )
            return

        file_path = self._select_open_file()
        if not file_path:
            return

        try:
            handler= self._initialize_audio(file_path)
            self._parent.audio_handler = handler
            self.file_loaded.emit(handler)
            logger.info("Loaded audio file: %s", file_path)

        except Exception as exc:
            logger.exception("Error loading audio file: %s", file_path)
            self._parent.show_error("Błąd wczytywania pliku", str(exc))
            raise

    def save_file(self) -> None:

        if getattr(self._parent.processing_controller, 'is_processing', False):
            self._show_processing_error(
                title="Przetwarzanie w toku",
                message=(
                    "Nie można zapisać pliku podczas aktywnego przetwarzania.\n"
                    "Poczekaj na zakończenie lub anuluj przetwarzanie."
                )
            )
            return

        handler = getattr(self._parent, 'audio_handler', None)
        if handler is None:
            self._parent.statusBar().showMessage("Brak pliku do zapisania", 3000)
            return

        file_path, selected_filter = self._select_save_file()
        if not file_path:
            return

        output_path = self._ensure_extension(file_path, selected_filter)

        try:
            handler.save_audio(output_path)
            self._parent.statusBar().showMessage(
                f"Plik zapisany: {output_path}", 3000
            )
            logger.info("Saved audio file: %s", output_path)

        except Exception as exc:
            logger.exception("Error saving audio file: %s", output_path)
            self._parent.show_error("Błąd zapisu pliku", str(exc))
            raise

    def _select_open_file(self) -> Optional[str]:

        path, _ = QFileDialog.getOpenFileName(
            self._parent,
            "Wybierz plik audio",
            str(Path.home()),
            AUDIO_OPEN_FILTER
        )
        return path or None

    def _select_save_file(self) -> Tuple[Optional[str], str]:

        return QFileDialog.getSaveFileName(
            self._parent,
            "Zapisz plik audio",
            str(Path.home()),
            AUDIO_SAVE_FILTERS
        )

    def _ensure_extension(self, file_path: str, selected_filter: str) -> str:

        path = Path(file_path)
        if not path.suffix:
            filter_upper = selected_filter.upper()
            if 'WAV' in filter_upper:
                path = path.with_suffix('.wav')
            elif 'MP3' in filter_upper:
                path = path.with_suffix('.mp3')
        return str(path)

    def _initialize_audio(self, file_path: str) -> AudioHandler:

        handler = AudioHandler(file_path)
        return handler

    def _show_processing_error(self, title: str, message: str) -> None:
        self._parent.show_error(title, message)
