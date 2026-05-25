"""Main pipeline orchestration."""

import asyncio
import sqlite3
from datetime import datetime, timezone, timedelta
from pathlib import Path

from rich.console import Console

from .config import load_config
from .db import Database
from .fetcher import parse_opml, fetch_all
from .generator import generate_feed, generate_opml
from .models import Article, Score
from .scorer import run_agent

console = Console()


def filter_by_age(articles: list[Article], max_hours: int) -> list[Article]:
    cutoff = datetime.now(timezone.utc) - timedelta(hours=max_hours)
    return [
        a for a in articles
        if a.published is None or a.published >= cutoff
    ]


def load_scores_from_db(db_path: str, persona: str, threshold: int) -> list[Score]:
    """Read scored articles from DB for feed generation."""
    conn = sqlite3.connect(db_path)
    cur = conn.execute(
        "SELECT guid, persona, score, reason FROM scores WHERE persona = ? AND score >= ?",
        (persona, threshold),
    )
    scores = [Score(guid=r[0], persona=r[1], score=r[2], reason=r[3]) for r in cur.fetchall()]
    conn.close()
    return scores


def load_articles_from_db(db_path: str) -> list[Article]:
    """Read all recent articles from DB for feed generation."""
    conn = sqlite3.connect(db_path)
    cur = conn.execute(
        "SELECT guid, feed_url, feed_name, category, title, link, summary, published "
        "FROM seen WHERE scored = 1"
    )
    articles = []
    for r in cur.fetchall():
        published = None
        if r[7]:
            try:
                published = datetime.fromisoformat(r[7])
            except ValueError:
                pass
        articles.append(Article(
            guid=r[0], feed_url=r[1], feed_name=r[2] or "", category=r[3] or "",
            title=r[4] or "", link=r[5] or "", summary=r[6] or "", published=published,
        ))
    conn.close()
    return articles


def run(config_path=None) -> dict:
    """Execute the full curation pipeline."""
    config = load_config(config_path)
    db = Database(config.db_path)
    stats = {"feeds": 0, "fetched": 0, "new": 0, "personas": {}}

    try:
        # 1. Fetch feeds and push to DB
        feeds = parse_opml(config.feeds_path)
        stats["feeds"] = len(feeds)
        console.print(f"[bold]Fetching {len(feeds)} feeds...[/]")

        articles = asyncio.run(
            fetch_all(feeds, timeout=config.fetch_timeout, parallel=config.fetch_parallel)
        )
        stats["fetched"] = len(articles)
        console.print(f"  Fetched {len(articles)} articles total")

        new_articles = db.filter_unseen(articles)
        recent = filter_by_age(new_articles, config.max_age_hours)
        console.print(f"  {len(recent)} new articles within {config.max_age_hours}h")

        if recent:
            db.insert_articles(recent)
        stats["new"] = len(recent)

        # 2. Launch agent on unscored articles
        unscored = db.count_unscored()
        if unscored > 0:
            console.print(f"\n[bold cyan]Launching agent to score {unscored} articles...[/]")
            run_agent(config.personas, config.db_path)
            remaining = db.count_unscored()
            console.print(f"  Agent done. {remaining} unscored remaining.")
        else:
            console.print("[dim]No unscored articles. Skipping agent.[/]")

        # 3. Generate feeds from scored DB
        console.print(f"\n[bold]Generating feeds...[/]")
        scored_articles = load_articles_from_db(config.db_path)

        for persona in config.personas:
            scores = load_scores_from_db(config.db_path, persona.name, config.score_threshold)
            console.print(f"  {persona.name}: {len(scores)} articles ≥{config.score_threshold}")

            output_path = generate_feed(
                scored_articles, scores, persona, config.output_dir, config.max_items
            )
            console.print(f"    → [green]{output_path}[/]")
            stats["personas"][persona.name] = len(scores)

        opml_path = generate_opml(
            config.personas, config.output_dir, config.base_url or None,
        )
        console.print(f"    → [green]{opml_path}[/]")

        # 4. Prune old scored articles
        pruned = db.prune(retention_days=7)
        if pruned:
            console.print(f"\n[dim]Pruned {pruned} old entries[/]")

    finally:
        db.close()

    return stats
