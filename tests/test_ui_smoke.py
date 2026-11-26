"""
tests/test_ui_smoke.py – Headless smoke tests for OperatorWindow and ProjectionWindow.
Uses the session-scoped qapp fixture from conftest.py.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from PySide6.QtCore import Qt

from app.decide.engine import Decision, Tier
from app.match.matcher import VerseCandidate
from app.ui.operator_window import OperatorWindow
from app.ui.projection_window import ProjectionWindow

DB_PATH = Path(__file__).parent.parent / "data" / "kikuyu_bible.db"


@pytest.fixture
def mock_db():
    db = MagicMock()
    if DB_PATH.exists():
        conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
        db.conn = conn
        db.alias_map.return_value = {
            r[0].lower(): r[1]
            for r in conn.execute("SELECT alias, book_id FROM aliases").fetchall()
        }
        db.book_names.return_value = {
            r[0]: r[1]
            for r in conn.execute("SELECT id, name_kik FROM books").fetchall()
        }
    else:
        db.conn = MagicMock()
        db.alias_map.return_value = {"johana": 43}
        db.book_names.return_value = {43: "Johana", 1: "Mwanzo"}
    return db


@pytest.fixture
def test_cfg():
    return {
        "app": {"mode": "assisted"},
        "ui": {
            "font_family": "Arial",
            "font_size_verse": 32,
            "projection_bg": "#000000",
            "projection_fg": "#FFFFFF",
        },
        "match": {"score_high": 90, "score_medium": 70},
    }


def test_projection_window_lifecycle(qapp, test_cfg):
    """ProjectionWindow can instantiate, display verse text, and hide."""
    proj = ProjectionWindow(cfg=test_cfg)
    proj.show_verse("Nĩgũkorwo Ngai nĩendire kĩrĩndĩ...")
    assert "Nĩgũkorwo Ngai nĩendire kĩrĩndĩ" in proj._verse_label.text()
    proj.show()
    assert proj.isVisible()
    proj.hide()
    assert not proj.isVisible()
    proj.close()


def test_operator_window_display_decision(qapp, test_cfg, mock_db):
    """OperatorWindow renders decision tier and candidate list correctly."""
    op = OperatorWindow(cfg=test_cfg, db=mock_db)
    
    candidates = [
        VerseCandidate(
            verse_id=1,
            book_id=43,
            chapter=3,
            verse=16,
            text="Nĩgũkorwo Ngai nĩendire kĩrĩndĩ mĩno...",
            score=98.5,
        ),
        VerseCandidate(
            verse_id=2,
            book_id=43,
            chapter=3,
            verse=17,
            text="Tondũ Ngai ndatũmire Mũriũ gũcĩra kĩrĩndĩ...",
            score=65.0,
        ),
    ]
    decision = Decision(
        tier=Tier.HIGH,
        top_candidates=candidates,
    )

    op.display_decision(decision, "Johana 3:16")

    assert op._transcript_label.text() == "Johana 3:16"
    assert op._tier_badge.text() == "HIGH"
    assert op._candidate_list.count() == 2

    # Test selecting and showing verse
    op._candidate_list.setCurrentRow(0)
    op._on_show()
    assert op._projection.isVisible()
    assert "Nĩgũkorwo Ngai" in op._projection._verse_label.text()

    # Test reject/hide
    op._on_reject()
    assert not op._projection.isVisible()

    op.close()


def test_projection_window_reference_header(qapp, test_cfg):
    """ProjectionWindow shows reference header when provided."""
    proj = ProjectionWindow(cfg=test_cfg)
    proj.show_verse("Nĩgũkorwo Ngai nĩendire thĩ...", reference="Johana 3:16")
    assert proj._ref_label.text() == "JOHANA 3:16"
    assert "Nĩgũkorwo Ngai" in proj._verse_label.text()
    proj.clear()
    assert proj._verse_label.text() == ""
    proj.close()


def test_operator_window_multi_screen_status(qapp, test_cfg, mock_db):
    """OperatorWindow populates audience display options and updates live status badge."""
    op = OperatorWindow(cfg=test_cfg, db=mock_db)
    assert op._screen_combo.count() >= 1
    assert "BLANK" in op._proj_status_badge.text()

    candidate = VerseCandidate(
        verse_id=1,
        book_id=43,
        chapter=3,
        verse=16,
        text="Nĩgũkorwo Ngai nĩendire thĩ...",
        score=99.0,
    )
    decision = Decision(tier=Tier.HIGH, top_candidates=[candidate])
    op.display_decision(decision, "Johana 3:16")

    op._on_show()
    assert "LIVE" in op._proj_status_badge.text()
    assert "JOHANA 3:16" in op._proj_status_badge.text()

    op._on_hide_projection()
    assert "BLANK" in op._proj_status_badge.text()
    op.close()


def test_operator_window_auto_mode(qapp, test_cfg, mock_db):
    """In Auto mode, HIGH-tier decision automatically projects the top candidate."""
    test_cfg["app"]["mode"] = "auto"
    op = OperatorWindow(cfg=test_cfg, db=mock_db)
    
    candidate = VerseCandidate(
        verse_id=1,
        book_id=43,
        chapter=3,
        verse=16,
        text="Nĩgũkorwo Ngai nĩendire kĩrĩndĩ mĩno...",
        score=99.0,
    )
    decision = Decision(
        tier=Tier.HIGH,
        top_candidates=[candidate],
    )

    op.display_decision(decision, "Johana 3:16")
    assert op._projection.isVisible()
    assert "Nĩgũkorwo Ngai" in op._projection._verse_label.text()

    op._projection.hide()
    op.close()


def test_operator_window_about_dialog(qapp, test_cfg, mock_db, monkeypatch):
    """OperatorWindow About dialog contains the required Biblica CC BY-SA 4.0 license attribution."""
    from PySide6.QtWidgets import QMessageBox

    about_calls = []

    def mock_about(parent, title, text):
        about_calls.append((title, text))

    monkeypatch.setattr(QMessageBox, "about", mock_about)

    op = OperatorWindow(cfg=test_cfg, db=mock_db)
    op._on_about()
    assert len(about_calls) == 1
    title, text = about_calls[0]
    assert "Biblica" in text
    assert "CC BY-SA 4.0" in text
    assert "2013" in text
    op.close()

