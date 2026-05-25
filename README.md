# Claurator

![Claurator](banner.png)

AI-curated RSS feeds using Claude CLI. Feed your reader only what matters.

Claurator reads your RSS feeds, scores every article against your interests using Claude, and outputs curated feeds you subscribe to in any RSS reader.

## How it works

```
Your OPML ──> Fetch all feeds ──> Push to SQLite ──> Claude agent scores all ──> Curated .xml + .opml
                                                              │
                                                     config.yml defines
                                                     personas with focus/ignore
```

Claurator launches Claude CLI in agent mode. The agent reads unscored articles from the database, scores each one for every persona, and writes results back in batches. It loops until every article is scored, then generates RSS feeds and an OPML file for import.

## Why Claurator?

- **No API key needed** — uses Claude CLI authentication (works on any Claude plan)
- **Multi-persona** — same feeds, different curated outputs per role/person
- **Agent mode** — Claude self-paces through articles, no batch size tuning needed
- **Reader-agnostic** — outputs standard RSS XML + OPML, works with any reader
- **Self-hosted** — your data stays local, runs on cron/systemd/Docker

## Quickstart (Docker)

```bash
git clone https://github.com/volkovmqx/claurator.git
cd claurator

# Configure
cp .env.example .env
mkdir -p config
cp examples/config.yml config/config.yml
cp examples/feeds.opml config/feeds.opml
# Edit config/config.yml with your personas

# Start
docker compose up -d

# Authenticate Claude (one-time)
./scripts/login.sh

# Test run
./scripts/run-now.sh

# Import output/claurator.opml into your RSS reader
```

### Serve over HTTP (for remote readers)

```bash
docker compose --profile http up -d
# Import http://your-server:8080/claurator.opml
```

Set `CLAURATOR_BASE_URL=http://your-server:8080` in `.env` so the OPML points to HTTP URLs instead of local file paths.

## Quickstart (local)

```bash
pip install claurator

# Interactive setup
claurator init

# Login to Claude
claurator login

# Run once
claurator run

# Automate (systemd timer, every 3 hours)
claurator install-timer --interval 3h
```

Then import the generated OPML into your RSS reader:
```
~/.local/share/claurator/output/claurator.opml
```

## Configuration

### config.yml

```yaml
feeds: ./feeds.opml
score_threshold: 7          # Include articles scoring >= 7/10
max_age_hours: 48           # Skip old articles

personas:
  - name: founder
    output_file: founder.xml
    feed_title: "Curated — Founder"
    focus: |
      AI breakthroughs, startup funding, SaaS strategy,
      competitor moves, industry regulation
    ignore: |
      Sports, weather, accidents, celebrity news
```

### Personas

Each persona produces a separate curated feed. Define as many as you need:

- **focus** — topics, keywords, themes that score high
- **ignore** — noise that should score low

Claude scores each article 0-10 per persona. Articles scoring above `score_threshold` appear in that persona's feed.

### Output

Each item in the curated feed includes:
- Score in title: `[8/10] Original Article Title`
- AI reasoning: short explanation of why it was surfaced
- Original link and source attribution
- Feed category from OPML

The pipeline also generates `claurator.opml` — an OPML index that points to all persona feeds. Import this single file into your reader.

## Commands

| Command | Description |
|---------|-------------|
| `claurator init` | Interactive setup wizard |
| `claurator login` | Authenticate Claude CLI |
| `claurator run` | Run curation pipeline once |
| `claurator status` | Show config, stats, timer status |
| `claurator install-timer` | Set up systemd user timer |
| `claurator uninstall-timer` | Remove systemd timer |

## Requirements

- Python 3.11+
- [Claude CLI](https://docs.anthropic.com/en/docs/claude-code) installed and authenticated
- Any RSS reader that supports OPML import (Newsflash, NetNewsWire, Feedly, etc.)

## License

MIT
