import sys
from app.config import configure_paths


def main():
    root = configure_paths()
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import QLocale, QLibraryInfo, QTranslator
    from app.ui.main_window import MainWindow
    app = QApplication(sys.argv)
    app.setApplicationName("Clipper Local")
    app.setOrganizationName("Clipper Local")
    app.setStyle("Fusion")
    QLocale.setDefault(QLocale(QLocale.Language.Spanish, QLocale.Country.Mexico))
    translator = QTranslator(app)
    translator.load("qt_es", QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath))
    app.installTranslator(translator)
    window = MainWindow(root)
    window.show()
    if len(sys.argv) > 1:
        from PySide6.QtCore import QTimer
        QTimer.singleShot(0, lambda: window.import_media(sys.argv[1]))
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
