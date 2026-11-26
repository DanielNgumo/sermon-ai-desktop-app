"""
scripts/load_bible.py — Load the Kikuyu Bible XML into SQLite and seed aliases.

Usage:
    python scripts/load_bible.py [path/to/bible.xml]

Defaults to data/bible/kikuyu_2013.xml (relative to project root).
"""
from __future__ import annotations

import csv
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from app.store.db import Database

# 66-book canonical names (Kikuyu) keyed by book_id — used to seed books table
BOOK_NAMES_KIK = {
    1: "Mwanzo", 2: "Kutoka", 3: "Walawi", 4: "Hesabu", 5: "Kumbukumbu",
    6: "Yoshua", 7: "Wavyaji", 8: "Ruthi", 9: "1 Samweli", 10: "2 Samweli",
    11: "1 Wafalme", 12: "2 Wafalme", 13: "1 Nyakati", 14: "2 Nyakati",
    15: "Ezira", 16: "Nehemia", 17: "Esta", 18: "Ayubu", 19: "Zaburi",
    20: "Mithali", 21: "Mhubiri", 22: "Wimbo wa Sulemani", 23: "Isaya",
    24: "Yeremia", 25: "Maombolezo", 26: "Ezekieli", 27: "Danieli",
    28: "Hosea", 29: "Yoeli", 30: "Amosi", 31: "Obadia", 32: "Yona",
    33: "Mika", 34: "Nahumu", 35: "Habakuki", 36: "Sefania", 37: "Hagai",
    38: "Zekaria", 39: "Malaki",
    40: "Mathayo", 41: "Mariko", 42: "Luka", 43: "Johana", 44: "Matendo",
    45: "Warumi", 46: "1 Wakorinto", 47: "2 Wakorinto", 48: "Wagalatia",
    49: "Waefeso", 50: "Wafilipi", 51: "Wakolosai", 52: "1 Wathesalonike",
    53: "2 Wathesalonike", 54: "1 Timotheo", 55: "2 Timotheo", 56: "Tito",
    57: "Filemoni", 58: "Waebrania", 59: "Yakobo", 60: "1 Petro",
    61: "2 Petro", 62: "1 Yohana", 63: "2 Yohana", 64: "3 Yohana",
    65: "Yuda", 66: "Ufunuo",
}

BOOK_NAMES_EN = {
    1: "Genesis", 2: "Exodus", 3: "Leviticus", 4: "Numbers", 5: "Deuteronomy",
    6: "Joshua", 7: "Judges", 8: "Ruth", 9: "1 Samuel", 10: "2 Samuel",
    11: "1 Kings", 12: "2 Kings", 13: "1 Chronicles", 14: "2 Chronicles",
    15: "Ezra", 16: "Nehemiah", 17: "Esther", 18: "Job", 19: "Psalms",
    20: "Proverbs", 21: "Ecclesiastes", 22: "Song of Solomon", 23: "Isaiah",
    24: "Jeremiah", 25: "Lamentations", 26: "Ezekiel", 27: "Daniel",
    28: "Hosea", 29: "Joel", 30: "Amos", 31: "Obadiah", 32: "Jonah",
    33: "Micah", 34: "Nahum", 35: "Habakkuk", 36: "Zephaniah", 37: "Haggai",
    38: "Zechariah", 39: "Malachi",
    40: "Matthew", 41: "Mark", 42: "Luke", 43: "John", 44: "Acts",
    45: "Romans", 46: "1 Corinthians", 47: "2 Corinthians", 48: "Galatians",
    49: "Ephesians", 50: "Philippians", 51: "Colossians",
    52: "1 Thessalonians", 53: "2 Thessalonians", 54: "1 Timothy",
    55: "2 Timothy", 56: "Titus", 57: "Philemon", 58: "Hebrews",
    59: "James", 60: "1 Peter", 61: "2 Peter", 62: "1 John",
    63: "2 John", 64: "3 John", 65: "Jude", 66: "Revelation",
}

BOOK_NAMES_SW = {
    1: "Mwanzo", 2: "Kutoka", 3: "Walawi", 4: "Hesabu",
    5: "Kumbukumbu la Torati", 6: "Yoshua", 7: "Waamuzi", 8: "Ruthi",
    9: "1 Samueli", 10: "2 Samueli", 11: "1 Wafalme", 12: "2 Wafalme",
    13: "1 Mambo ya Nyakati", 14: "2 Mambo ya Nyakati", 15: "Ezra",
    16: "Nehemia", 17: "Esta", 18: "Ayubu", 19: "Zaburi", 20: "Mithali",
    21: "Mhubiri", 22: "Wimbo wa Sulemani", 23: "Isaya", 24: "Yeremia",
    25: "Maombolezo", 26: "Ezekieli", 27: "Danieli", 28: "Hosea",
    29: "Yoeli", 30: "Amosi", 31: "Obadia", 32: "Yona", 33: "Mika",
    34: "Nahumu", 35: "Habakuki", 36: "Sefania", 37: "Hagai",
    38: "Zekaria", 39: "Malaki",
    40: "Mathayo", 41: "Mariko", 42: "Luka", 43: "Yohana",
    44: "Matendo ya Mitume", 45: "Warumi", 46: "1 Wakorinto",
    47: "2 Wakorinto", 48: "Wagalatia", 49: "Waefeso", 50: "Wafilipi",
    51: "Wakolosai", 52: "1 Wathesalonike", 53: "2 Wathesalonike",
    54: "1 Timotheo", 55: "2 Timotheo", 56: "Tito", 57: "Filemoni",
    58: "Waebrania", 59: "Yakobo", 60: "1 Petro", 61: "2 Petro",
    62: "1 Yohana", 63: "2 Yohana", 64: "3 Yohana", 65: "Yuda",
    66: "Ufunuo",
}


def seed_books(db: Database) -> None:
    cur = db.conn.cursor()
    cur.executemany(
        "INSERT OR IGNORE INTO books (id, name_kik, name_en, name_sw) VALUES (?,?,?,?)",
        [
            (i, BOOK_NAMES_KIK[i], BOOK_NAMES_EN[i], BOOK_NAMES_SW[i])
            for i in range(1, 67)
        ],
    )
    db.conn.commit()
    print(f"  → seeded {cur.rowcount} book rows")


def load_aliases(db: Database, csv_path: Path) -> None:
    cur = db.conn.cursor()
    inserted = 0
    with open(csv_path, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            cur.execute(
                "INSERT OR IGNORE INTO aliases (alias, book_id, lang) VALUES (?,?,?)",
                (row["alias"].strip(), int(row["book_id"]), row["lang"].strip()),
            )
            inserted += 1
    db.conn.commit()
    print(f"  → loaded {inserted} alias rows")


def main() -> None:
    cfg_path = ROOT / "config.toml"
    with open(cfg_path, "rb") as fh:
        cfg = tomllib.load(fh)

    # Determine XML path
    xml_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / cfg["store"]["bible_xml"]
    if not xml_path.exists():
        print(f"[error] Bible XML not found: {xml_path}")
        sys.exit(1)

    aliases_csv = ROOT / "data" / "aliases" / "aliases.csv"

    db_path = ROOT / cfg["store"]["db_path"]
    print(f"Database : {db_path}")
    print(f"Bible XML: {xml_path}")

    db = Database(str(db_path))

    print("\n[1/3] Seeding books table …")
    seed_books(db)

    print("[2/3] Loading aliases …")
    load_aliases(db, aliases_csv)

    print("[3/3] Parsing Bible XML → verses …")
    count = db.load_bible_xml(xml_path)
    print(f"  → loaded {count:,} verses")

    # Quick sanity check
    cur = db.conn.cursor()
    cur.execute("SELECT COUNT(*) FROM verses")
    total = cur.fetchone()[0]
    cur.execute("SELECT text FROM verses WHERE book_id=43 AND chapter=3 AND verse=16")
    jn316 = cur.fetchone()
    cur.execute("SELECT COUNT(*) FROM aliases")
    alias_count = cur.fetchone()[0]

    print(f"\n✅ Sanity check")
    print(f"   Total verses in DB : {total:,}")
    print(f"   Aliases loaded     : {alias_count}")
    print(f"   John 3:16 (Johana) : {jn316[0] if jn316 else 'NOT FOUND'}")

    db.close()


if __name__ == "__main__":
    main()
