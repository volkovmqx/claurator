"""OPML parsing and parallel feed fetching."""

import asyncio
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from time import mktime

import aiohttp
import feedparser

from .models import Article


def parse_opml(path: str) -> list[dict]:
    """Parse OPML file into list of {url, name, category}."""
    tree = ET.parse(path)
    root = tree.getroot()
    feeds = []

    for category_outline in root.iter("outline"):
        if category_outline.get("xmlUrl"):
            feeds.append({
                "url": category_outline.get("xmlUrl"),
                "name": category_outline.get("text", ""),
                "category": "",
            })
            continue

        category = category_outline.get("text", "Uncategorized")
        for feed_outline in category_outline.findall("outline"):
            url = feed_outline.get("xmlUrl")
            if url:
                feeds.append({
                    "url": url,
                    "name": feed_outline.get("text", ""),
                    "category": category,
                })

    return feeds


async def fetch_feed(
    session: aiohttp.ClientSession,
    feed_info: dict,
    timeout: int,
) -> list[Article]:
    """Fetch and parse a single feed."""
    url = feed_info["url"]
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=timeout)) as resp:
            if resp.status != 200:
                return []
            content = await resp.text()
    except (aiohttp.ClientError, asyncio.TimeoutError):
        return []

    parsed = feedparser.parse(content)
    articles = []

    for entry in parsed.entries:
        guid = entry.get("id") or entry.get("link") or entry.get("title", "")
        if not guid:
            continue

        published = None
        if hasattr(entry, "published_parsed") and entry.published_parsed:
            published = datetime.fromtimestamp(
                mktime(entry.published_parsed), tz=timezone.utc
            )

        summary = entry.get("summary", "") or entry.get("description", "")
        if len(summary) > 500:
            summary = summary[:497] + "..."

        articles.append(
            Article(
                guid=guid,
                feed_url=url,
                feed_name=feed_info["name"],
                category=feed_info["category"],
                title=entry.get("title", "No title"),
                link=entry.get("link", ""),
                summary=summary,
                published=published,
            )
        )

    return articles


async def fetch_all(
    feeds: list[dict],
    timeout: int = 15,
    parallel: int = 10,
) -> list[Article]:
    """Fetch all feeds in parallel with concurrency limit."""
    semaphore = asyncio.Semaphore(parallel)
    articles: list[Article] = []

    async def bounded_fetch(session, feed_info):
        async with semaphore:
            return await fetch_feed(session, feed_info, timeout)

    async with aiohttp.ClientSession(
        headers={"User-Agent": "Claurator/0.1 (+https://github.com/volkovmqx/claurator)"}
    ) as session:
        tasks = [bounded_fetch(session, f) for f in feeds]
        results = await asyncio.gather(*tasks, return_exceptions=True)

    for result in results:
        if isinstance(result, list):
            articles.extend(result)

    return articles
