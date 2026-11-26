# Kikuyu Sermon Scripture Detection System

> **Final Year Project — Technical Documentation v0.1**  
> Desktop application: listen → detect → project

---

## Quick start

```powershell
# 1. Activate virtual environment
.\.venv\Scripts\activate

# 2. Run test suite (56 tests)
python -m pytest

# 3. Run evaluation benchmark
python -m eval.run_eval

# 4. Launch the desktop application
python -m app.main
```

---

## Project Layout

```
.
├── app/
│   ├── audio/          # Microphone capture & audio-file loader
│   ├── vad/            # Voice Activity Detection (WebRTCVAD with residual buffer & flush)
│   ├── asr/            # Speech-recognition wrapper (faster-whisper / CTranslate2)
│   ├── text/           # Normaliser (lowercase, diacritics, punctuation, repeat deduplication)
│   ├── refs/           # Reference parser (regex + alias table + spoken numbers)
│   ├── match/          # Verse matcher (SQLite FTS5 on text_flat + RapidFuzz)
│   ├── decide/         # Confidence engine (HIGH / MEDIUM / LOW tiers)
│   ├── ui/             # PySide6 windows (Operator + Projection + About modal)
│   ├── pipeline/       # Asynchronous workers (ASRWorker, MatchWorker, AudioThread)
│   ├── store/          # SQLite DB wrapper + XML loader
│   └── main.py         # Application entry point
├── data/
│   ├── bible/          # Source XML directory
│   ├── aliases/        # aliases.csv (276 book name variants across Kikuyu, Swahili, English)
│   ├── numbers.csv     # Spoken number word mappings (single & compound numbers)
│   └── kikuyu_bible.db # Indexed SQLite database (31,071 verses, FTS5)
├── eval/
│   ├── audio/          # Test sermon audio recordings (.wav)
│   ├── labels.csv      # Ground-truth labelled test set
│   └── run_eval.py     # Evaluation runner (WER, precision, recall, top-1/top-3 accuracy, latency)
├── tests/              # 56 pytest unit & integration tests
├── scripts/            # Database initialization and verification scripts
├── kikuyu_scripture.spec # PyInstaller standalone Windows desktop distribution spec
├── config.toml         # Runtime configuration (thresholds, devices, font sizing)
├── requirements.txt    # Python dependencies
└── pyproject.toml      # Build metadata
```

---

## Evaluation Benchmark

Run the automated evaluation suite against the labelled sermon dataset:

```powershell
python -m eval.run_eval --labels eval/labels.csv --db data/kikuyu_bible.db
```

Metrics reported:
- **Word Error Rate (WER)** using `jiwer`
- **Reference Detection**: Precision, Recall, and F1
- **Quote Matching**: Top-1 and Top-3 accuracy
- **Latency**: End-to-end processing time (target: < 2000 ms)
- **Breakdown by Speech Type**: Clean read-aloud vs. spontaneous preaching

---

## Standalone Packaging

To bundle the application for the church laptop:

```powershell
pip install pyinstaller
pyinstaller kikuyu_scripture.spec
```

The compiled standalone executable and asset bundle will be generated in `dist/KikuyuScriptureDetection/`.

---

## Bible Text Licence & Attribution

The Kikuyu 2013 Bible (*Biblica Open Kikuyu Holy Word of God*) is
© 2013 Biblica, Inc., released under **Creative Commons Attribution-ShareAlike 4.0 (CC BY-SA 4.0)**.  
The attribution notice is integrated in the application's About screen (`OperatorWindow` → "About / License") and must be retained in any redistribution of the verse database.
