# Kikuyu Sermon Scripture Detection System

> **Final Year Project — Technical Documentation v0.1**
> Desktop application: listen → detect → project

---

## Quick start

```bash
# 1. Create environment
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # Linux / macOS

# 2. Install dependencies
pip install -r requirements.txt

# 3. Load the Bible (requires kikuyu_2013.xml in data/bible/)
python scripts/load_bible.py data/bible/kikuyu_2013.xml

# 4. Run tests
pytest

# 5. Launch the app
python -m app.main
```

---

## Project layout

```
.
├── app/
│   ├── audio/          # Microphone capture & audio-file loader
│   ├── vad/            # Voice Activity Detection (webrtcvad / Silero)
│   ├── asr/            # Speech-recognition wrapper (faster-whisper / Transformers)
│   ├── text/           # Normaliser (lowercase, diacritics, punctuation)
│   ├── refs/           # Reference parser (regex + alias table)
│   ├── match/          # Verse matcher (SQLite FTS5 + RapidFuzz)
│   ├── decide/         # Confidence engine (HIGH / MEDIUM / LOW tiers)
│   ├── ui/             # PySide6 windows (Operator + Projection)
│   ├── store/          # SQLite DB wrapper + XML loader
│   └── main.py         # Entry point
├── data/
│   ├── bible/          # Place kikuyu_2013.xml here
│   └── aliases/        # aliases.csv (book name variants)
├── tests/              # pytest test suite
├── scripts/            # Helper CLI scripts
├── config.toml         # Runtime configuration
├── requirements.txt    # Python dependencies
└── pyproject.toml      # Build metadata
```

---

## Bible text licence

The Kikuyu 2013 Bible (*Biblica Open Kikuyu Holy Word of God*) is
© 2013 Biblica, Inc., released under **CC BY-SA 4.0**.  
Include the Biblica copyright notice in the application's About screen and in
any redistribution of the verse database.

---

## ASR model selection

Standard Whisper does **not** officially cover Kikuyu.  
Before Week 2 ends, benchmark at least two models on real sermon audio and
choose the one with the lower WER:

| Candidate | Notes |
|-----------|-------|
| Whisper fine-tuned for Kikuyu | Search Hugging Face — verify language tag |
| MMS / wav2vec2 multilingual | Confirm Kikuyu is included |
| Swahili model (fallback) | Acceptable per project plan |
