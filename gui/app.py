import sys

from PySide6.QtWidgets import QApplication, QLabel, QMainWindow


def main():
    app = QApplication(sys.argv)
    window = QMainWindow()
    window.setWindowTitle("Neural code checker")
    window.resize(800, 500)
    window.setCentralWidget(QLabel("hihihiha"))
    window.show()
    app.exec()


