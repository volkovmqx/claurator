"""Configuration loading from YAML + environment."""

import os
from pathlib import Path

import yaml

from .models import Config, Persona

DEFAULT_CONFIG_DIR = Path.home() / ".config" / "claurator"
DEFAULT_DATA_DIR = Path.home() / ".local" / "share" / "claurator"


def find_config_path() -> Path:
    env_path = os.environ.get("CLAURATOR_CONFIG")
    if env_path:
        return Path(env_path)
    local = Path("claurator.yml")
    if local.exists():
        return local
    default = DEFAULT_CONFIG_DIR / "config.yml"
    if default.exists():
        return default
    raise FileNotFoundError(
        "No config found. Run 'claurator init' or set CLAURATOR_CONFIG."
    )


def load_config(path: Path | None = None) -> Config:
    if path is None:
        path = find_config_path()

    with open(path) as f:
        raw = yaml.safe_load(f)

    personas = []
    for p in raw.get("personas", []):
        personas.append(
            Persona(
                name=p["name"],
                output_file=p.get("output_file", f"{p['name']}.xml"),
                feed_title=p.get("feed_title", f"Claurator — {p['name']}"),
                feed_description=p.get("feed_description", ""),
                focus=p["focus"],
                ignore=p.get("ignore", ""),
            )
        )

    output_dir = raw.get("output_dir", str(DEFAULT_DATA_DIR / "output"))
    db_path = raw.get("db_path", str(DEFAULT_DATA_DIR / "claurator.db"))

    base_url = raw.get("base_url", "")

    return Config(
        feeds_path=raw["feeds"],
        personas=personas,
        output_dir=os.environ.get("CLAURATOR_OUTPUT_DIR", output_dir),
        base_url=os.environ.get("CLAURATOR_BASE_URL", base_url),
        db_path=os.environ.get("CLAURATOR_DB_PATH", db_path),
        score_threshold=int(os.environ.get("CLAURATOR_THRESHOLD", raw.get("score_threshold", 7))),
        max_age_hours=int(raw.get("max_age_hours", 72)),
        max_items=int(raw.get("max_items", 50)),
        fetch_timeout=int(raw.get("fetch_timeout", 15)),
        fetch_parallel=int(raw.get("fetch_parallel", 10)),
    )
