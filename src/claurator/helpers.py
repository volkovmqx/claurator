"""CLI helpers that Claude agent mode can invoke via bash."""

import json
import sqlite3
import sys
from pathlib import Path


def get_db_path():
    return sys.argv[1] if len(sys.argv) > 1 else "./data/claurator.db"


def read_unscored():
    """Print unscored articles as JSON. Called by Claude agent."""
    db_path = get_db_path()
    conn = sqlite3.connect(db_path)
    cur = conn.execute("""
        SELECT s.guid, s.feed_url, s.title, s.link, s.summary, s.category, s.feed_name
        FROM seen s
        WHERE s.scored = 0
        ORDER BY s.fetched_at DESC
    """)
    articles = []
    for row in cur.fetchall():
        articles.append({
            "guid": row[0],
            "feed_url": row[1],
            "title": row[2],
            "link": row[3],
            "summary": (row[4] or "")[:300],
            "category": row[5] or "",
            "source": row[6] or "",
        })
    conn.close()
    print(json.dumps({"count": len(articles), "articles": articles}, indent=2))


def write_scores():
    """Read JSON scores from stdin, write to DB. Called by Claude agent."""
    db_path = get_db_path()
    data = json.load(sys.stdin)
    conn = sqlite3.connect(db_path)

    scores = data if isinstance(data, list) else data.get("scores", [])
    written = 0
    for s in scores:
        guid = s.get("guid")
        if not guid:
            continue
        for persona, score_data in s.get("scores", {}).items():
            sc = score_data if isinstance(score_data, dict) else {"s": score_data, "r": ""}
            conn.execute(
                "INSERT OR REPLACE INTO scores (guid, persona, score, reason) VALUES (?, ?, ?, ?)",
                (guid, persona, int(sc.get("s", 0)), sc.get("r", "")),
            )
            written += 1

    # Mark these articles as scored
    guids = [s["guid"] for s in scores if s.get("guid")]
    if guids:
        placeholders = ",".join("?" * len(guids))
        conn.execute(f"UPDATE seen SET scored = 1 WHERE guid IN ({placeholders})", guids)

    conn.commit()
    conn.close()
    print(json.dumps({"written": written, "articles": len(guids)}))


def count_unscored():
    """Print count of unscored articles. Quick check for agent."""
    db_path = get_db_path()
    conn = sqlite3.connect(db_path)
    count = conn.execute("SELECT COUNT(*) FROM seen WHERE scored = 0").fetchone()[0]
    conn.close()
    print(count)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "help"
    db = sys.argv[2] if len(sys.argv) > 2 else "./data/claurator.db"
    sys.argv = [sys.argv[0], db]

    if cmd == "read":
        read_unscored()
    elif cmd == "write":
        write_scores()
    elif cmd == "count":
        count_unscored()
    else:
        print("Usage: python helpers.py <read|write|count> <db_path>")
