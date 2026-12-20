#!/usr/bin/env python3
# Export the three tables the Worker needs from BoardLib's tension.sqlite3
# into a plain SQL file ready for `wrangler d1 execute`.
#
# Usage:
#   python3 scripts/build-catalog.py ~/Desktop/tension-comp/tension.sqlite3 > catalog.sql
#
# Then import it into Cloudflare D1:
#   wrangler d1 execute tension-catalog --remote --file=catalog.sql
import sqlite3
import sys

if len(sys.argv) != 2:
    print("Usage: build-catalog.py <tension.sqlite3>", file=sys.stderr)
    sys.exit(2)

src = sqlite3.connect(sys.argv[1])
cur = src.cursor()

def sql_str(v):
    if v is None:
        return "NULL"
    if isinstance(v, (int, float)):
        return str(v)
    s = str(v).replace("'", "''")
    return f"'{s}'"


# Schema: three tables matching what the Worker queries.
print("""DROP TABLE IF EXISTS climbs;
CREATE TABLE climbs (uuid TEXT PRIMARY KEY, name TEXT);
DROP TABLE IF EXISTS climb_stats;
CREATE TABLE climb_stats (
  climb_uuid TEXT,
  angle INTEGER,
  display_difficulty REAL,
  benchmark_difficulty REAL,
  PRIMARY KEY (climb_uuid, angle)
);
DROP TABLE IF EXISTS difficulty_grades;
CREATE TABLE difficulty_grades (difficulty INTEGER PRIMARY KEY, boulder_name TEXT);
""")


def dump(table, cols, rows_iter, batch=200):
    rows = list(rows_iter)
    if not rows:
        return
    cols_str = ", ".join(cols)
    for i in range(0, len(rows), batch):
        values = []
        for row in rows[i : i + batch]:
            values.append("(" + ", ".join(sql_str(v) for v in row) + ")")
        print(f"INSERT INTO {table} ({cols_str}) VALUES\n" + ",\n".join(values) + ";")


# climbs: uuid → name (one row per climb)
rows = cur.execute("SELECT uuid, name FROM climbs WHERE uuid IS NOT NULL AND name IS NOT NULL").fetchall()
dump("climbs", ["uuid", "name"], rows)
print(f"-- {len(rows)} climbs loaded", file=sys.stderr)

# climb_stats: (climb_uuid, angle) → display_difficulty + benchmark_difficulty
rows = cur.execute(
    "SELECT climb_uuid, angle, display_difficulty, benchmark_difficulty FROM climb_stats "
    "WHERE display_difficulty IS NOT NULL"
).fetchall()
dump("climb_stats", ["climb_uuid", "angle", "display_difficulty", "benchmark_difficulty"], rows)
print(f"-- {len(rows)} climb_stats loaded", file=sys.stderr)

# difficulty_grades: difficulty → grade string ("7a/V6" etc.)
rows = cur.execute("SELECT difficulty, boulder_name FROM difficulty_grades").fetchall()
dump("difficulty_grades", ["difficulty", "boulder_name"], rows)
print(f"-- {len(rows)} difficulty_grades loaded", file=sys.stderr)

src.close()
