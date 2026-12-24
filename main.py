import faulthandler
import logging
import os

from PyQt5.QtCore import QObject, QThread, pyqtSignal
from PyQt5.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QSpacerItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

faulthandler.enable()

logger = logging.getLogger(__name__)

TEAMS = [
    "Arizona", "Atlanta", "Baltimore", "Buffalo", "Carolina", "Chicago",
    "Cincinnati", "Cleveland", "Dallas", "Denver", "Detroit", "Green Bay",
    "Houston", "Indianapolis", "Jacksonville", "Kansas City", "Las Vegas",
    "Los Angeles (Chargers)", "Los Angeles (Rams)", "Miami", "Minnesota",
    "New England", "New Orleans", "New York (Giants)", "New York (Jets)",
    "Philadelphia", "Pittsburgh", "San Francisco", "Seattle", "Tampa Bay",
    "Tennessee", "Washington"
]


class ProcessingWorker(QObject):
    """Processes a game on a background thread so the window stays responsive.

    The services write progress through append(); it is sent to the window as a signal,
    because only the GUI thread may touch the output box."""

    message = pyqtSignal(str)
    finished = pyqtSignal()

    def __init__(self, path, team):
        super().__init__()
        self.path = path
        self.team = team
        self._stop_requested = False

    def append(self, text):
        self.message.emit(str(text))

    def request_stop(self):
        self._stop_requested = True

    def stop_requested(self):
        return self._stop_requested

    def run(self):
        try:
            from front_office_football_service import FrontOfficeFootballService
            FrontOfficeFootballService(self.path).iterate_through_gamelog(
                self.team, self, should_stop=self.stop_requested)
            logger.info("Game files processed.")
        except Exception as e:
            logger.exception("Processing failed")
            self.message.emit(f"Processing failed: {type(e).__name__}: {e}")
        finally:
            self.finished.emit()


class FOF8FolderSelector(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.label = QLabel("Please select the Front Office Football 8 installation folder:")
        self.folder_path_edit = QLineEdit()
        self.browse_button = QPushButton("Browse...")

        layout = QVBoxLayout()
        layout.addWidget(self.label)
        layout.addWidget(self.folder_path_edit)
        layout.addWidget(self.browse_button)
        self.setLayout(layout)

        self.browse_button.clicked.connect(self.browse_folder)

        # Suggest the default path
        default_path = os.path.join(os.path.expanduser("~"), "AppData", "Local", "Solecismic Software", "Front Office Football Eight")
        self.folder_path_edit.setText(default_path)

    def browse_folder(self):
        folder_path = QFileDialog.getExistingDirectory(
            self.parentWidget(),  # Use the parent widget for the dialog
            "Select Folder",
            self.folder_path_edit.text(),
            QFileDialog.ShowDirsOnly
        )

        if folder_path:
            self.folder_path_edit.setText(folder_path)
            logger.info("Selected FOF8 folder: %s", folder_path)

    def get_selected_path(self):
        """Returns the currently selected folder path."""
        return self.folder_path_edit.text()


class Home(QWidget):

    def __init__(self):
        super().__init__()
        self._thread = None
        self._worker = None
        self.init_ui()
        self.apply_window_settings()
        self.connect_buttons()

    def init_ui(self):
        self.output_box = QTextEdit()
        self.process_game = QPushButton("Process Game Files")
        self.clear_log = QPushButton("Clear Game Log")
        self.select_team = QComboBox()
        self.select_team.addItems(TEAMS)
        self.label = QLabel("Please select the team to be processed:")

        self.master = QHBoxLayout()
        col1 = QVBoxLayout()
        col2 = QVBoxLayout()

        self.folder_selector = FOF8FolderSelector()

        # Flexible vertical spacers take up the space between the groups of controls.
        col1.addWidget(self.label)
        col1.addWidget(self.select_team)
        col1.addItem(QSpacerItem(20, 40, QSizePolicy.Minimum, QSizePolicy.Expanding))
        col1.addWidget(self.folder_selector)
        col1.addItem(QSpacerItem(20, 40, QSizePolicy.Minimum, QSizePolicy.Expanding))
        col1.addWidget(self.process_game)
        col1.addWidget(self.clear_log)
        col1.addItem(QSpacerItem(20, 40, QSizePolicy.Minimum, QSizePolicy.Expanding))

        col2.addWidget(self.output_box)

        self.master.addLayout(col1, 50)
        self.master.addLayout(col2, 50)
        self.setLayout(self.master)

    def apply_window_settings(self):
        self.setWindowTitle("FOF8 Helper")
        self.setGeometry(250, 250, 1000, 400)

    def connect_buttons(self):
        self.process_game.clicked.connect(self.process_game_click)
        self.clear_log.clicked.connect(self.clear_log_click)

    def process_game_click(self):
        path = self.folder_selector.get_selected_path()
        logger.info("Path from selector: %s", path)
        if not os.path.exists(path):
            logger.warning("Invalid path selected: %s", path)
            self.output_box.setText("Invalid path selected. Please select a valid FOF8 installation folder.")
            return
        logger.info("Processing game files...")

        # Both buttons stay disabled until the run finishes, so a click cannot start a
        # second run or clear the log mid-run.
        self.process_game.setEnabled(False)
        self.clear_log.setEnabled(False)

        self._thread = QThread()
        self._worker = ProcessingWorker(path, self.select_team.currentText())
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.message.connect(self.output_box.append)
        self._worker.finished.connect(self._thread.quit)
        self._worker.finished.connect(self._processing_finished)
        self._thread.start()

    def _processing_finished(self):
        self.process_game.setEnabled(True)
        self.clear_log.setEnabled(True)
        if self._thread is not None:
            self._thread.wait()
        self._thread = None
        self._worker = None

    def clear_log_click(self):
        """Clears the output box."""
        logger.info("Clearing log...")
        self.output_box.clear()

    def closeEvent(self, event):
        # Closing mid-run: stop after the current play and wait for the thread to end,
        # so the reports are not left half written.
        if self._worker is not None:
            self._worker.request_stop()
            self._thread.quit()
            self._thread.wait()
        event.accept()


# Main Run
if __name__ == "__main__":
    # Show progress messages in the console window, as the prints used to.
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    app = QApplication([])
    main = Home()
    main.show()
    app.exec_()
