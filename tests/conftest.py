"""
tests/conftest.py – shared pytest fixtures.

Provides a session-scoped QApplication so that Qt widgets/signals
can be tested without each test creating its own QApplication.
"""
from __future__ import annotations

import pytest


@pytest.fixture(scope="session")
def qapp():
    """Return (or create) the QApplication singleton for the test session."""
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    yield app
    # We intentionally do NOT call app.quit() here because other tests
    # in the same session may still need it.
