"""Generate curated RSS/Atom feeds from scored articles."""

from datetime import datetime, timezone
from pathlib import Path
from xml.etree.ElementTree import Element, SubElement, ElementTree, indent

from feedgen.feed import FeedGenerator

from .models import Article, Persona, Score


def generate_feed(
    articles: list[Article],
    scores: list[Score],
    persona: Persona,
    output_dir: str,
    max_items: int = 50,
) -> Path:
    """Generate a curated RSS feed for a persona."""
    score_map = {s.guid: s for s in scores}

    scored_articles = []
    for article in articles:
        if article.guid in score_map:
            scored_articles.append((article, score_map[article.guid]))

    scored_articles.sort(key=lambda x: x[1].score, reverse=True)
    scored_articles = scored_articles[:max_items]

    fg = FeedGenerator()
    fg.id(f"claurator-{persona.name}")
    fg.title(persona.feed_title)
    fg.description(persona.feed_description or f"AI-curated feed for {persona.name}")
    fg.link(href=f"https://github.com/volkovmqx/claurator", rel="alternate")
    fg.link(href=f"file://{Path(output_dir).resolve()}/{persona.output_file}", rel="self")
    fg.language("en")
    fg.lastBuildDate(datetime.now(timezone.utc))
    fg.generator("Claurator")

    for article, score in scored_articles:
        fe = fg.add_entry()
        fe.id(article.guid)
        fe.title(f"[{score.score}/10] {article.title}")
        fe.link(href=article.link)

        description = f"⚡ {score.reason}\n---\n{article.summary}"
        fe.description(description)

        fe.source(url=article.feed_url, title=article.feed_name)

        if article.published:
            fe.published(article.published)

        if article.category:
            fe.category(term=article.category)

    output_path = Path(output_dir) / persona.output_file
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fg.rss_file(str(output_path), pretty=True)

    return output_path


def generate_opml(
    personas: list[Persona], output_dir: str, base_url: str | None = None,
) -> Path:
    """Generate an OPML file pointing to all persona feeds."""
    opml = Element("opml", version="2.0")
    head = SubElement(opml, "head")
    SubElement(head, "title").text = "Claurator Curated Feeds"
    SubElement(head, "dateCreated").text = datetime.now(timezone.utc).strftime(
        "%a, %d %b %Y %H:%M:%S +0000"
    )

    body = SubElement(opml, "body")
    folder = SubElement(body, "outline", text="Claurator", title="Claurator")

    if base_url is None:
        base_url = f"file://{Path(output_dir).resolve()}"
    base_url = base_url.rstrip("/")

    for p in personas:
        SubElement(
            folder,
            "outline",
            type="rss",
            text=p.feed_title,
            title=p.feed_title,
            xmlUrl=f"{base_url}/{p.output_file}",
        )

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    tree = ElementTree(opml)
    indent(tree, space="  ")
    opml_path = out / "claurator.opml"
    tree.write(str(opml_path), encoding="unicode", xml_declaration=True)

    return opml_path
