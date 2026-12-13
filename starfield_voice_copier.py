import re
import shutil
import sys
from pathlib import Path
from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFileDialog, QHBoxLayout, QLabel,
    QLineEdit, QMainWindow, QMessageBox, QProgressBar, QPushButton,
    QTextEdit, QVBoxLayout, QWidget,
)

LANGUAGES = {
    "English": "en", "German": "de", "French": "fr", "Italian": "it",
    "Spanish": "es", "Polish": "pl", "Portuguese": "pt",
    "Japanese": "ja", "Korean": "ko", "Chinese": "zh",
}


def is_voice_file(path: Path, code: str) -> bool:
    low = path.name.lower()
    if not low.endswith(".ba2") or "voices" not in low:
        return False
    if re.search(rf"_{re.escape(code)}(?:[0-9_.]|$)", low):
        return True
    if code == "en" and re.match(r"^starfield\s*-\s*voices(?:[0-9]|patch).*\.ba2$", low):
        return True
    return False


class FileCopyTask(QThread):
    step = Signal(int, str)
    done = Signal(bool, str)

    def __init__(self, source_dir: Path, target_dir: Path, code: str):
        super().__init__()
        self.source_dir = source_dir
        self.target_dir = target_dir
        self.code = code

    def run(self):
        try:
            self.target_dir.mkdir(parents=True, exist_ok=True)
            matched = sorted(
                [p for p in self.source_dir.iterdir() if p.is_file() and is_voice_file(p, self.code)],
                key=lambda x: x.name.lower(),
            )
            if not matched:
                self.done.emit(False, "No voice files found for this language.")
                return
            for idx, item in enumerate(matched, start=1):
                shutil.copy2(item, self.target_dir / item.name)
                self.step.emit(int(idx * 100 / len(matched)), f"Copied {item.name} ({idx}/{len(matched)})")
            self.done.emit(True, f"Copied {len(matched)} voice files for [{self.code.upper()}].")
        except Exception as err:
            self.done.emit(False, f"Copy failed: {err}")


class CopierApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Starfield Voice Copier")
        self.setMinimumSize(640, 500)
        root = QWidget()
        self.setCentralWidget(root)
        box = QVBoxLayout(root)

        row_lang = QHBoxLayout()
        row_lang.addWidget(QLabel("Language:"))
        self.combo = QComboBox()
        self.combo.addItems(list(LANGUAGES.keys()))
        row_lang.addWidget(self.combo)
        box.addLayout(row_lang)

        self.in_src = QLineEdit()
        self.in_dst = QLineEdit()
        for label, field in [("Source Data:", self.in_src), ("Target Data:", self.in_dst)]:
            row = QHBoxLayout()
            row.addWidget(QLabel(label))
            row.addWidget(field)
            btn = QPushButton("Select...")
            btn.clicked.connect(lambda _, f=field: self.pick_dir(f))
            row.addWidget(btn)
            box.addLayout(row)

        self.bar = QProgressBar()
        self.lbl = QLabel("Idle.")
        self.btn_run = QPushButton("Copy Voices")
        self.btn_run.clicked.connect(self.launch_copy)
        self.out_log = QTextEdit(readOnly=True)

        for w in (self.bar, self.lbl, self.btn_run, self.out_log):
            box.addWidget(w)
        self.task = None

    def pick_dir(self, target_field: QLineEdit):
        chosen = QFileDialog.getExistingDirectory(self, "Choose Folder")
        if chosen:
            target_field.setText(chosen)

    def launch_copy(self):
        s_dir = Path(self.in_src.text().strip())
        d_dir = Path(self.in_dst.text().strip())
        code = LANGUAGES[self.combo.currentText()]
        if not s_dir.is_dir() or not d_dir.is_dir():
            QMessageBox.warning(self, "Invalid Path", "Check both source and target folders.")
            return
        self.btn_run.setEnabled(False)
        self.bar.setValue(0)
        self.out_log.clear()
        self.task = FileCopyTask(s_dir, d_dir, code)
        self.task.step.connect(self.on_step)
        self.task.done.connect(self.on_finish)
        self.task.start()

    def on_step(self, pct: int, msg: str):
        self.bar.setValue(pct)
        self.lbl.setText(msg)
        self.out_log.append(msg)

    def on_finish(self, ok: bool, msg: str):
        self.btn_run.setEnabled(True)
        self.lbl.setText(msg)
        self.out_log.append(msg)
        (QMessageBox.information if ok else QMessageBox.warning)(self, "Result", msg)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    ui = CopierApp()
    ui.show()
    sys.exit(app.exec())
