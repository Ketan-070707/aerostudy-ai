"""Run the phase 3 workshop without opening the student database."""

import argparse

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from aerostudy.core.i18n import Translator
from aerostudy.ui.science_gallery import ScienceGallery
from aerostudy.ui.theme import ThemeManager


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--theme", choices=("light", "dark", "system"), default="system")
    parser.add_argument("--language", choices=("fr", "en"), default="fr")
    args = parser.parse_args()
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    app = QApplication([])
    gallery = ScienceGallery(ThemeManager(app, args.theme), Translator(args.language))
    gallery.resize(1280, 800)
    gallery.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
