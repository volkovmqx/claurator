"""Data models for Claurator."""

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Article:
    guid: str
    feed_url: str
    feed_name: str
    category: str
    title: str
    link: str
    summary: str
    published: datetime | None = None


@dataclass
class Persona:
    name: str
    output_file: str
    feed_title: str
    feed_description: str
    focus: str
    ignore: str


@dataclass
class Score:
    guid: str
    persona: str
    score: int
    reason: str


@dataclass
class Config:
    feeds_path: str
    personas: list[Persona] = field(default_factory=list)
    output_dir: str = "./output"
    base_url: str = ""
    db_path: str = "./data/claurator.db"
    score_threshold: int = 7
    max_age_hours: int = 48
    max_items: int = 50
    fetch_timeout: int = 15
    fetch_parallel: int = 10
