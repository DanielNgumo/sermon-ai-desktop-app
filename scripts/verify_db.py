"""scripts/verify_db.py — quick sanity checks on the loaded SQLite database."""
import sqlite3

conn = sqlite3.connect("data/kikuyu_bible.db")
cur = conn.cursor()

# 1. Testament verse counts
cur.execute("""
    SELECT CASE WHEN book_id<=39 THEN 'OT (1-39)' ELSE 'NT (40-66)' END t,
           COUNT(*) n
    FROM verses GROUP BY t
""")
print("Testament verse counts:")
for row in cur.fetchall():
    print(f"  {row[0]}: {row[1]:,}")

# 2. Diacritics check
cur.execute("SELECT COUNT(*) FROM verses WHERE text LIKE '%\u0129%' OR text LIKE '%\u0169%'")
diac = cur.fetchone()[0]
print(f"\nVerses containing ĩ or ũ: {diac:,}  (expect > 0)")

# 3. FTS smoke test
cur.execute("""
    SELECT v.book_id, v.chapter, v.verse, v.text
    FROM verses_fts f JOIN verses v ON f.rowid=v.id
    WHERE verses_fts MATCH 'Ngai'
    LIMIT 3
""")
print("\nFTS search for 'Ngai' (top 3):")
for r in cur.fetchall():
    print(f"  {r[0]}:{r[1]}:{r[2]}  {r[3][:70]}")

# 4. Alias lookups
for alias in ["Johana", "John", "Mwanzo", "Genesis", "Matthew", "Mathayo"]:
    cur.execute("SELECT book_id FROM aliases WHERE alias=?", (alias,))
    row = cur.fetchone()
    print(f"  alias '{alias}' -> book_id {row[0] if row else 'NOT FOUND'}")

# 5. Books table
cur.execute("SELECT id, name_kik, name_en, name_sw FROM books ORDER BY id LIMIT 5")
print("\nBooks table (first 5):")
for r in cur.fetchall():
    print(f"  {r[0]:2d}  {r[1]:25s} {r[2]:20s} {r[3]}")

# 6. Total aliases
cur.execute("SELECT COUNT(*) FROM aliases")
print(f"\nTotal aliases: {cur.fetchone()[0]}")

conn.close()
print("\nAll DB checks done.")
