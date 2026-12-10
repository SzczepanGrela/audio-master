
import sys
import logging
from multiprocessing import freeze_support

if __name__ == "__main__":
    freeze_support()

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QMainWindow, QMessageBox

import config.ffmpeg_config  # Ensure FFmpeg/ffprobe are configured before any pydub imports

from config.logging_config import setup_logging
from config.defaults_manager import DefaultsManager
from iomanager.file_controller import FileController
from processing.processing_controller import ProcessingController
from processing.executor import ProcessingExecutor
from widgets.main_window_ui import MainWindowUI


setup_logging()
logger = logging.getLogger(__name__)


class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()

        self._configure_window()


        self._init_core_components()


        self.ui = MainWindowUI(self)

        self.ui.audio_controls.apply_defaults(self.defaults)

        self._init_executor()

        self._connect_signals()

    def _configure_window(self) -> None:

        self.setWindowTitle("AudioMaster")
        self.resize(1000, 700)

    def _init_core_components(self) -> None:

        self.audio_handler = None

        self.processing_controller = ProcessingController()
        self.file_controller = FileController(self)
        self.defaults = DefaultsManager()

    def _init_executor(self) -> None:

        self.executor = ProcessingExecutor(
            controller=self.processing_controller,
            controls=self.ui.audio_controls,
            defaults=self.defaults,
        )

    def _connect_signals(self) -> None:

        # File loaded event
        self.file_controller.file_loaded.connect(
            self.handle_file_opened,
            Qt.UniqueConnection
        )

        # Processing progress updates
        self.processing_controller.processing_progress.connect(
            self._update_progress_bar,
            Qt.UniqueConnection
        )

        # Processing finished events
        self.executor.all_done.connect(
            self._on_all_done,
            Qt.UniqueConnection
        )
        self.executor.failed.connect(self._on_processing_failed)
        self.executor.cancelled.connect(self._on_processing_cancelled)
        self.ui.cancel_button.clicked.connect(self.executor.cancel)

    def handle_file_opened(self) -> None:

        handler = self.audio_handler

        logger.info(f"File loaded: {handler.file_path}")


        # Update defaults for current frame rate
        frame_rate = handler.original_frame_rate
        self.defaults.update_for_frame_rate(frame_rate)

        # Configure audio controls widget
        audio_controls = self.ui.audio_controls
        audio_controls.defaults = self.defaults
        audio_controls.frame_rate = frame_rate
        audio_controls.apply_defaults(self.defaults)
        audio_controls.configure_validators(frame_rate)

        # Refresh metadata views
        self.ui.metadata_view.refresh_original(handler)
        self.ui.metadata_view.refresh_current(handler)

        # Setup player controls
        self.ui.player_controls.set_audio_handler(handler)

        # Inject handler into executor and controller
        self.executor.set_audio_handler(handler)
        self.processing_controller.set_audio_handler(handler)

        # Reset progress bar
        self.ui.progress_bar.setValue(0)
        self.ui.progress_bar.setMaximum(100)

        self.statusBar().showMessage("File loaded successfully.", 3000)

    def apply_processing(self) -> None:

        if not self.audio_handler:
            logger.warning("No audio file loaded.")
            self.statusBar().showMessage("Please open an audio file first.", 3000)
            return

        logger.info("Applying all processing steps.")
        self.set_ui_enabled(False)
        self.ui.set_progress_bar_visible(True)

        self.ui.player_controls.reset_player()
        self._update_progress_bar(0, 1)

        try:
            started = self.executor.execute_all()
        except (RuntimeError, ValueError) as exc:
            self._on_processing_failed(str(exc))
            return
        if not started:
            self._restore_processing_ui()
            self.statusBar().showMessage("No changes to apply.", 3000)

    def _update_progress_bar(self, processed: int, total: int) -> None:
        if total:
            percent = int(processed / total * 100)
            self.ui.progress_bar.setValue(percent)

    def _on_all_done(self) -> None:

        logger.info("All processing completed.")
        self.ui.progress_bar.setValue(100)
        self._restore_processing_ui()

    def _on_processing_failed(self, message: str) -> None:
        self._restore_processing_ui()
        self.show_error("Błąd przetwarzania", message)

    def _on_processing_cancelled(self) -> None:
        self._restore_processing_ui()
        self.statusBar().showMessage("Przetwarzanie anulowano.", 3000)

    def _restore_processing_ui(self) -> None:
        self.ui.metadata_view.refresh_current(self.audio_handler)
        self.ui.player_controls.set_audio_handler(self.audio_handler)
        self.ui.set_progress_bar_visible(False)
        self.set_ui_enabled(True)

    def reset_controls_to_defaults(self) -> None:

        if not self.audio_handler:
            return
        self.ui.audio_controls.apply_defaults(self.defaults)
        self.statusBar().showMessage("Controls reset to defaults.", 2000)

    def replace_original_with_processed(self) -> None:

        if not self.audio_handler:
            return

        self.audio_handler.set_processed_as_original()
        frame_rate = self.audio_handler.original_frame_rate
        self.defaults.update_for_frame_rate(frame_rate)

        self.ui.audio_controls.apply_defaults(self.defaults)
        self.ui.audio_controls.configure_validators(frame_rate)
        self.ui.metadata_view.refresh_original(self.audio_handler)
        self.ui.metadata_view.refresh_current(self.audio_handler)
        self.ui.player_controls.set_playback_source_original()
        self.ui.player_controls.set_audio_handler(self.audio_handler)
        self.ui.player_controls.reset_player()
        self.statusBar().showMessage("Processed set as original.", 3000)

    def set_ui_enabled(self, enabled: bool) -> None:

        self.ui.open_button.setEnabled(enabled)
        self.ui.save_button.setEnabled(enabled)
        self.ui.apply_all_button.setEnabled(enabled)
        self.ui.cancel_button.setEnabled(not enabled)
        self.ui.reset_button.setEnabled(enabled)
        self.ui.set_processed_button.setEnabled(enabled)
        if not enabled:
            self.ui.player_controls.play_button.setEnabled(False)
            self.ui.player_controls.source_button.setEnabled(False)
            self.ui.player_controls.seek_slider.setEnabled(False)
        self.ui.audio_controls.set_enabled(enabled)

    def show_error(self, title: str, message: str, timeout: int = 5000) -> None:

        logger.error(f"{title}: {message}")
        self.statusBar().showMessage(message, timeout)
        QMessageBox.critical(self, title, message)

    def closeEvent(self, event) -> None:

        if self.processing_controller.is_processing:
            reply = QMessageBox.question(
                self,
                "Processing in Progress",
                (
                    "Audio processing is still running.\n"
                    "Closing now will interrupt the task.\n"
                    "Continue?"
                ),
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if reply == QMessageBox.Yes:
                self.executor.cancel()
                event.accept()
            else:
                event.ignore()
        else:
            event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)

    try:
        config.ffmpeg_config.configure_ffmpeg()
    except (FileNotFoundError, ImportError) as exc:
        logger.error("Cannot start AudioMaster: %s", exc)
        QMessageBox.critical(None, "AudioMaster - Missing dependency", str(exc))
        sys.exit(1)

    window = MainWindow()
    window.show()
    sys.exit(app.exec())
