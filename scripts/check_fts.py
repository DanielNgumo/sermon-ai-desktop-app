"""scripts/check_fts.py — verify text_flat FTS indexing."""
import sqlite3
conn = sqlite3.connect("data/kikuyu_bible.db")

# text_flat column
cur = conn.execute("SELECT text_flat FROM verses WHERE book_id=43 AND chapter=3 AND verse=16")
row = cur.fetchone()
print("text_flat John 3:16:", row[0] if row else "COLUMN MISSING OR NULL")

# FTS with diacritics-stripped tokens
cur = conn.execute(
    "SELECT v.book_id, v.chapter, v.verse FROM verses_fts f JOIN verses v ON f.rowid=v.id"
    " WHERE verses_fts MATCH 'niendire OR kirindi OR akiruta' LIMIT 15"
)
rows = cur.fetchall()
print(f"\nFTS hits for niendire/kirindi/akiruta ({len(rows)}):")
for r in rows:
    print(" ", r)

hit = [r for r in rows if r[0] == 43 and r[1] == 3 and r[2] == 16]
print("John 3:16 found:", hit)
conn.close()
