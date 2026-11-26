"""
app.main — application entry point.
Loads config, initialises the database, wires the pipeline, launches Qt.
"""
from __future__ import annotations

import argparse
import sys
import tomllib
from pathlib import Path

from PySide6.QtCore import QThread
from PySide6.QtWidgets import QApplication

from app.pipeline.worker import ASRWorker, MatchWorker, AudioThread
from app.store.db import Database
from app.ui.operator_window import OperatorWindow


CONFIG_PATH = Path(__file__).parent.parent / "config.toml"


def load_config(config_path: Path | str = CONFIG_PATH) -> dict:
    with open(config_path, "rb") as fh:
        return tomllib.load(fh)


def main() -> None:
    parser = argparse.ArgumentParser(description="Kikuyu Sermon Scripture Detection System")
    parser.add_argument("--audio", help="Optional path to recorded audio file (.wav) for simulation")
    parser.add_argument("--config", default=CONFIG_PATH, help="Path to config.toml")
    args, qt_args = parser.parse_known_args()

    cfg = load_config(args.config)
    db  = Database(cfg["store"]["db_path"])

    qt_app = QApplication([sys.argv[0]] + qt_args)

    # --- Build pipeline workers ---
    asr_worker   = ASRWorker(cfg=cfg["asr"])
    match_worker = MatchWorker(db=db, cfg=cfg)

    asr_thread   = QThread()
    match_thread = QThread()

    asr_worker.moveToThread(asr_thread)
    match_worker.moveToThread(match_thread)

    # Wire ASR → Match (cross-thread via queued signal)
    asr_worker.transcript_ready.connect(match_worker.push_transcript)

    # Start QThreads (the run() slot is triggered by thread start)
    asr_thread.started.connect(asr_worker.run)
    match_thread.started.connect(match_worker.run)
    asr_thread.start()
    match_thread.start()

    # --- Build UI ---
    window = OperatorWindow(
        cfg=cfg,
        db=db,
        asr_worker=asr_worker,
        match_worker=match_worker,
    )
    asr_worker.transcript_ready.connect(window.on_transcript)
    match_worker.decision_ready.connect(window.display_decision)
    asr_worker.error_occurred.connect(window.on_pipeline_error)
    match_worker.error_occurred.connect(window.on_pipeline_error)
    asr_worker.status_update.connect(window.on_status_update)
    window.show()

    # --- Start audio thread (microphone or file) ---
    audio_thread = AudioThread(asr_worker=asr_worker, cfg=cfg, audio_file=args.audio)
    audio_thread.start()
    window._audio_thread = audio_thread   # keep reference

    def cleanup() -> None:
        audio_thread.stop()
        asr_worker.request_stop()
        match_worker.request_stop()
        asr_thread.quit()
        match_thread.quit()
        asr_thread.wait(2000)
        match_thread.wait(2000)
        db.close()

    qt_app.aboutToQuit.connect(cleanup)
    sys.exit(qt_app.exec())


if __name__ == "__main__":
    main()
