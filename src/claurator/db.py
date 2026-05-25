"""SQLite database for deduplication and score history."""

import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

from .models import Article, Score

SCHEMA = """
CREATE TABLE IF NOT EXISTS seen (
    guid        TEXT PRIMARY KEY,
    feed_url    TEXT NOT NULL,
    feed_name   TEXT,
    category    TEXT,
    title       TEXT,
    link        TEXT,
    summary     TEXT,
    published   TEXT,
    scored      INTEGER DEFAULT 0,
    fetched_at  TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS scores (
    guid        TEXT NOT NULL,
    persona     TEXT NOT NULL,
    score       INTEGER NOT NULL,
    reason      TEXT,
    scored_at   TEXT DEFAULT (datetime('now')),
    PRIMARY KEY (guid, persona)
);

CREATE INDEX IF NOT EXISTS idx_scores_persona_score ON scores(persona, score DESC);
CREATE INDEX IF NOT EXISTS idx_seen_fetched ON seen(fetched_at);
CREATE INDEX IF NOT EXISTS idx_seen_scored ON seen(scored);
"""


class Database:
    def __init__(self, path: str):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path)
        self.conn.executescript(SCHEMA)
        self._migrate()

    def _migrate(self):
        """Add columns if upgrading from older schema."""
        cols = {row[1] for row in self.conn.execute("PRAGMA table_info(seen)")}
        if "scored" not in cols:
            self.conn.execute("ALTER TABLE seen ADD COLUMN scored INTEGER DEFAULT 0")
        if "feed_name" not in cols:
            self.conn.execute("ALTER TABLE seen ADD COLUMN feed_name TEXT")
        if "category" not in cols:
            self.conn.execute("ALTER TABLE seen ADD COLUMN category TEXT")
        self.conn.commit()

    def filter_unseen(self, articles: list[Article]) -> list[Article]:
        if not articles:
            return []
        guids = [a.guid for a in articles]
        placeholders = ",".join("?" * len(guids))
        cur = self.conn.execute(
            f"SELECT guid FROM seen WHERE guid IN ({placeholders})", guids
        )
        seen_guids = {row[0] for row in cur.fetchall()}
        return [a for a in articles if a.guid not in seen_guids]

    def insert_articles(self, articles: list[Article]) -> int:
        """Insert new articles as unscored. Returns count inserted."""
        self.conn.executemany(
            "INSERT OR IGNORE INTO seen "
            "(guid, feed_url, feed_name, category, title, link, summary, published, scored) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)",
            [
                (a.guid, a.feed_url, a.feed_name, a.category, a.title, a.link,
                 a.summary[:500], a.published.isoformat() if a.published else None)
                for a in articles
            ],
        )
        self.conn.commit()
        return self.conn.total_changes

    def count_unscored(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM seen WHERE scored = 0").fetchone()[0]

    def prune(self, retention_days: int = 7) -> int:
        cutoff = (datetime.now() - timedelta(days=retention_days)).isoformat()
        cur = self.conn.execute(
            "DELETE FROM seen WHERE scored = 1 AND fetched_at < ?", (cutoff,)
        )
        self.conn.execute(
            "DELETE FROM scores WHERE guid NOT IN (SELECT guid FROM seen)"
        )
        self.conn.commit()
        return cur.rowcount

    def close(self):
        self.conn.close()
