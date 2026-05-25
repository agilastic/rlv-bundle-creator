from __future__ import annotations

from pathlib import Path
import sys
import traceback

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QCheckBox,
    QVBoxLayout,
    QWidget,
)

from rlv_bundle_creator.rlv import create_bundle, probe_video


class BundleWorker(QThread):
    """Worker thread for bundle creation."""

    progress = Signal(int, str)  # percent, message
    finished = Signal(object, object)  # bundle_dir, zip_path
    error = Signal(str)  # error message

    def __init__(
        self,
        video_path: str,
        gpx_path: str,
        output_dir: str,
        title: str,
        country: str,
        make_zip: bool,
    ) -> None:
        super().__init__()
        self.video_path = video_path
        self.gpx_path = gpx_path
        self.output_dir = output_dir
        self.title = title
        self.country = country
        self.make_zip = make_zip

    def run(self) -> None:
        try:
            bundle_dir, zip_path = create_bundle(
                video_path=self.video_path,
                gpx_path=self.gpx_path,
                output_dir=self.output_dir,
                title=self.title,
                country=self.country,
                make_zip=self.make_zip,
                on_progress=lambda p, m: self.progress.emit(p, m),
            )
            self.finished.emit(bundle_dir, zip_path)
        except Exception as exc:
            traceback.print_exc()
            self.error.emit(str(exc))


class RlvBundleCreator(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("RLV Bundle Creator")
        self.setMinimumWidth(640)

        self.video_input = QLineEdit()
        self.gpx_input = QLineEdit()
        self.output_input = QLineEdit(str(Path.home() / "Desktop"))
        self.title_input = QLineEdit("My Real Life Video Ride")
        self.country_input = QLineEdit("DE")
        self.zip_checkbox = QCheckBox("Create ZIP bundle")
        self.zip_checkbox.setChecked(True)
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.status = QLabel("Select a video and GPX file.")
        self.status.setWordWrap(True)
        self.worker: BundleWorker | None = None

        form = QFormLayout()
        form.addRow("Video MP4/MOV", self._file_row(self.video_input, self.pick_video))
        form.addRow("GPX track", self._file_row(self.gpx_input, self.pick_gpx))
        form.addRow("Output folder", self._folder_row(self.output_input, self.pick_output))
        form.addRow("Title", self.title_input)
        form.addRow("Country code", self.country_input)
        form.addRow("", self.zip_checkbox)

        self.create_button = QPushButton("Create RLV Bundle")
        self.create_button.clicked.connect(self.create)

        layout = QVBoxLayout()
        layout.addLayout(form)
        layout.addWidget(self.create_button)
        layout.addWidget(self.progress_bar)
        layout.addWidget(self.status)
        self.setLayout(layout)

    def _file_row(self, line: QLineEdit, callback) -> QWidget:
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        button = QPushButton("Browse")
        button.clicked.connect(callback)
        layout.addWidget(line)
        layout.addWidget(button)
        return row

    def _folder_row(self, line: QLineEdit, callback) -> QWidget:
        return self._file_row(line, callback)

    def pick_video(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select video",
            str(Path.home()),
            "Video files (*.mp4 *.mov *.m4v)",
        )
        if path:
            self.video_input.setText(path)
            try:
                info = probe_video(path)
                self.status.setText(
                    f"Video: {info.width}x{info.height}, codec={info.codec}, "
                    f"fps={info.fps:.3f}" if info.fps else f"Video codec={info.codec}"
                )
            except Exception as exc:
                self.status.setText(str(exc))

    def pick_gpx(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select GPX",
            str(Path.home()),
            "GPX files (*.gpx)",
        )
        if path:
            self.gpx_input.setText(path)

    def pick_output(self) -> None:
        path = QFileDialog.getExistingDirectory(
            self,
            "Select output folder",
            self.output_input.text() or str(Path.home()),
        )
        if path:
            self.output_input.setText(path)

    def create(self) -> None:
        video = self.video_input.text().strip()
        gpx = self.gpx_input.text().strip()
        output = self.output_input.text().strip()
        title = self.title_input.text().strip()
        country = self.country_input.text().strip().upper() or "DE"

        if not video or not gpx or not output or not title:
            QMessageBox.warning(self, "Missing fields", "Please fill all required fields.")
            return

        self.create_button.setEnabled(False)
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(True)
        self.status.setText("Starting...")

        self.worker = BundleWorker(
            video_path=video,
            gpx_path=gpx,
            output_dir=output,
            title=title,
            country=country,
            make_zip=self.zip_checkbox.isChecked(),
        )
        self.worker.progress.connect(self._on_progress)
        self.worker.finished.connect(self._on_finished)
        self.worker.error.connect(self._on_error)
        self.worker.start()

    def _on_progress(self, percent: int, message: str) -> None:
        self.progress_bar.setValue(percent)
        self.status.setText(message)

    def _on_finished(self, bundle_dir: Path, zip_path: Path | None) -> None:
        self.progress_bar.setVisible(False)
        self.create_button.setEnabled(True)

        msg = f"Bundle created:\n{bundle_dir}"
        if zip_path:
            msg += f"\n\nZIP:\n{zip_path}"
        self.status.setText(msg)
        QMessageBox.information(self, "Done", msg)

    def _on_error(self, error_msg: str) -> None:
        self.progress_bar.setVisible(False)
        self.create_button.setEnabled(True)
        self.status.setText(f"Error: {error_msg}")
        QMessageBox.critical(self, "Error", error_msg)


def main() -> None:
    app = QApplication(sys.argv)
    app.setApplicationName("RLV Bundle Creator")
    window = RlvBundleCreator()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
