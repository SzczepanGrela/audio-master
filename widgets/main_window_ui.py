
import logging
from typing import Dict

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGroupBox,
    QPushButton,
    QProgressBar,
)

from widgets.audio_controls_widget import AudioControlsWidget
from widgets.audio_metadata_view import AudioMetadataView
from widgets.player_controls import PlayerControls

logger = logging.getLogger(__name__)


class MainWindowUI:


    def __init__(self, parent) -> None:
        self.parent = parent
        self.defaults = parent.defaults

        self._configure_window()
        self._build_ui()
        self._expose_widgets_to_parent()

    def _configure_window(self) -> None:

        self.parent.setWindowTitle("AudioMaster")
        self.parent.resize(800, 600)

    def _build_ui(self) -> None:

        central = QWidget(self.parent)
        self.parent.setCentralWidget(central)
        self.main_layout = QVBoxLayout(central)

        self._build_file_ops()
        self._build_metadata_view()
        self._build_processing_controls()
        self._build_apply_button()
        self._build_player_controls()
        self._build_progress_bar()

    def _build_file_ops(self) -> None:

        row = QHBoxLayout()

        self.open_button = QPushButton("Otwórz plik", self.parent)
        self.open_button.clicked.connect(self.parent.file_controller.open_file)

        self.save_button = QPushButton("Zapisz jako…", self.parent)
        self.save_button.clicked.connect(self.parent.file_controller.save_file)

        row.addWidget(self.open_button)
        row.addWidget(self.save_button)
        row.addStretch()
        self.main_layout.addLayout(row)

    def _build_metadata_view(self) -> None:

        self.metadata_view = AudioMetadataView(self.parent)
        self.main_layout.addWidget(self.metadata_view)

    def _build_processing_controls(self) -> None:

        group = QGroupBox("Przetwarzanie dźwięku", self.parent)
        layout = QVBoxLayout(group)

        self.audio_controls = AudioControlsWidget(self.parent)
        layout.addWidget(self.audio_controls)

        btn_row = QHBoxLayout()
        self.reset_button = QPushButton("Przywróć ustawienia domyślne", self.parent)
        self.reset_button.clicked.connect(self.parent.reset_controls_to_defaults)

        self.set_processed_button = QPushButton(
            "Zastąp oryginał", self.parent
        )
        self.set_processed_button.clicked.connect(
            self.parent.replace_original_with_processed
        )

        btn_row.addWidget(self.reset_button)
        btn_row.addWidget(self.set_processed_button)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        self.main_layout.addWidget(group)

    def _build_progress_bar(self) -> None:

        self.progress_bar = QProgressBar(self.parent)
        self.progress_bar.setVisible(False)
        self.progress_bar.setFormat("Processing: %p%")
        self.main_layout.addWidget(self.progress_bar)

    def _build_apply_button(self) -> None:

        self.apply_all_button = QPushButton("Zatwierdź zmiany", self.parent)
        self.apply_all_button.setMinimumHeight(40)
        self.apply_all_button.setStyleSheet(
            """
            background-color: #4CAF50;
            color: white;
            font-weight: bold;
            padding: 10px;
            """
        )
        self.apply_all_button.clicked.connect(self.parent.apply_processing)
        self.cancel_button = QPushButton("Anuluj przetwarzanie", self.parent)
        self.cancel_button.setEnabled(False)
        row = QHBoxLayout()
        row.addWidget(self.apply_all_button, 1)
        row.addWidget(self.cancel_button)
        self.main_layout.addLayout(row)

    def _build_player_controls(self) -> None:

        self.player_controls = PlayerControls(self.parent)
        self.main_layout.addWidget(self.player_controls)

    def _expose_widgets_to_parent(self) -> None:

        mapping: Dict[str, object] = {
            "metadata_view": self.metadata_view,
            "audio_controls": self.audio_controls,
            "open_button": self.open_button,
            "save_button": self.save_button,
            "progress_bar": self.progress_bar,
            "apply_all_button": self.apply_all_button,
            "player_controls": self.player_controls,
        }

        for name, widget in mapping.items():
            setattr(self.parent, name, widget)

        logger.info("MainWindowUI widgets mapped to parent MainWindow.")

    def refresh_current_metadata(self) -> None:

        self.metadata_view.refresh_current(self.audio_handler)

    def refresh_original_metadata(self) -> None:

        self.defaults.update_for_frame_rate(self.parent)
        self.audio_controls.apply_defaults(self.defaults)
        self.metadata_view.refresh_original(self.audio_handler)


    def set_progress_bar_visible(self, visible: bool = True) -> None:

        self.progress_bar.setVisible(visible)
