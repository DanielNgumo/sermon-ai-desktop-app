"""
app.main — application entry point.
Loads config, initialises the database, launches the Qt application.
"""
from __future__ import annotations

import sys
import tomllib
from pathlib import Path

from PySide6.QtWidgets import QApplication

from app.store.db import Database
from app.ui.operator_window import OperatorWindow


CONFIG_PATH = Path(__file__).parent.parent / "config.toml"


def load_config() -> dict:
    with open(CONFIG_PATH, "rb") as fh:
        return tomllib.load(fh)


def main() -> None:
    cfg = load_config()
    db = Database(cfg["store"]["db_path"])

    qt_app = QApplication(sys.argv)
    window = OperatorWindow(cfg=cfg, db=db)
    window.show()
    sys.exit(qt_app.exec())


if __name__ == "__main__":
    main()
