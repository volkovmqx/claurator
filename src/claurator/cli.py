"""CLI interface for Claurator."""

import subprocess
import sys
from pathlib import Path

import click
from rich.console import Console

from . import __version__
from .config import DEFAULT_CONFIG_DIR, DEFAULT_DATA_DIR

console = Console()

CONFIG_TEMPLATE = """# Claurator configuration
# Docs: https://github.com/volkovmqx/claurator

# Path to your OPML file (absolute or relative to this config)
feeds: {feeds_path}

# Scoring settings
score_threshold: 7        # Minimum score (0-10) to include in curated feed
max_age_hours: 48         # Ignore articles older than this
max_items: 50             # Max articles per curated feed
fetch_timeout: 15         # Per-feed fetch timeout (seconds)
fetch_parallel: 10        # Concurrent feed fetches

# Output
output_dir: {output_dir}
db_path: {db_path}

# Personas — define one or more reader profiles
personas:
  - name: default
    output_file: curated.xml
    feed_title: "Claurator — Curated Feed"
    feed_description: "AI-scored articles based on your interests"
    focus: |
      {focus}
    ignore: |
      {ignore}
"""

SYSTEMD_TIMER = """[Unit]
Description=Claurator RSS curation timer

[Timer]
OnBootSec=5min
OnUnitActiveSec={interval}
Persistent=true

[Install]
WantedBy=timers.target
"""

SYSTEMD_SERVICE = """[Unit]
Description=Claurator RSS curation
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
ExecStart={claurator_path} run
Environment="PATH={path_env}"
"""


@click.group()
@click.version_option(__version__)
def main():
    """Claurator — AI-curated RSS feeds using Claude CLI."""


@main.command()
def init():
    """Interactive setup wizard. Creates config file."""
    console.print("[bold]Claurator Setup[/]\n")

    # Feeds path
    feeds_path = click.prompt(
        "Path to your OPML file",
        default=str(Path.home() / "feeds.opml"),
    )
    if not Path(feeds_path).exists():
        console.print(f"[yellow]Warning: {feeds_path} does not exist yet.[/]")

    # Focus areas
    console.print("\n[bold]What topics are relevant to you?[/]")
    console.print("[dim]Describe in plain language what you want to read about.[/]")
    focus = click.prompt("Focus areas", default="AI, technology, startup news")

    # Ignore
    console.print("\n[bold]What should be filtered out?[/]")
    ignore = click.prompt(
        "Ignore topics",
        default="Sports, weather, celebrity gossip, accidents",
    )

    # Output location
    output_dir = str(DEFAULT_DATA_DIR / "output")
    db_path = str(DEFAULT_DATA_DIR / "claurator.db")

    # Write config
    config_dir = DEFAULT_CONFIG_DIR
    config_dir.mkdir(parents=True, exist_ok=True)
    config_path = config_dir / "config.yml"

    config_content = CONFIG_TEMPLATE.format(
        feeds_path=feeds_path,
        output_dir=output_dir,
        db_path=db_path,
        focus=focus,
        ignore=ignore,
    )

    config_path.write_text(config_content)
    console.print(f"\n[green]Config written to: {config_path}[/]")

    # Ensure output dir
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    console.print(f"[green]Output dir created: {output_dir}[/]")

    console.print("\n[bold]Next steps:[/]")
    console.print("  1. Run [cyan]claurator login[/] to authenticate Claude CLI")
    console.print("  2. Run [cyan]claurator run[/] to test")
    console.print("  3. Run [cyan]claurator install-timer[/] to automate")
    console.print(
        f"  4. Add to your RSS reader: [cyan]file://{output_dir}/curated.xml[/]"
    )


@main.command()
def login():
    """Open Claude CLI login flow."""
    console.print("Opening Claude CLI authentication...\n")
    try:
        subprocess.run(["claude", "login"], check=True)
        console.print("\n[green]Authenticated successfully.[/]")
    except FileNotFoundError:
        console.print("[red]Error: 'claude' CLI not found.[/]")
        console.print("Install it: https://docs.anthropic.com/en/docs/claude-code")
        sys.exit(1)
    except subprocess.CalledProcessError:
        console.print("[red]Authentication failed.[/]")
        sys.exit(1)


@main.command()
@click.option("--config", "-c", type=click.Path(exists=True), help="Config file path")
def run(config):
    """Run the curation pipeline once."""
    from .pipeline import run as run_pipeline

    config_path = Path(config) if config else None
    try:
        stats = run_pipeline(config_path)
        console.print(f"\n[bold green]Done.[/] {stats['new']} new articles processed.")
    except FileNotFoundError as e:
        console.print(f"[red]Error: {e}[/]")
        sys.exit(1)
    except RuntimeError as e:
        console.print(f"[red]Claude CLI error: {e}[/]")
        console.print("Run [cyan]claurator login[/] to re-authenticate.")
        sys.exit(1)


@main.command(name="install-timer")
@click.option("--interval", default="3h", help="Run interval (e.g. 2h, 30min)")
def install_timer(interval):
    """Install systemd user timer for automatic runs."""
    systemd_dir = Path.home() / ".config" / "systemd" / "user"
    systemd_dir.mkdir(parents=True, exist_ok=True)

    claurator_path = subprocess.run(
        ["which", "claurator"], capture_output=True, text=True
    ).stdout.strip()

    if not claurator_path:
        console.print("[red]Error: claurator not found in PATH.[/]")
        sys.exit(1)

    path_env = subprocess.run(
        ["bash", "-c", "echo $PATH"], capture_output=True, text=True
    ).stdout.strip()

    # Write service
    service_path = systemd_dir / "claurator.service"
    service_path.write_text(
        SYSTEMD_SERVICE.format(claurator_path=claurator_path, path_env=path_env)
    )

    # Write timer
    timer_path = systemd_dir / "claurator.timer"
    timer_path.write_text(SYSTEMD_TIMER.format(interval=interval))

    # Enable and start
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=True)
    subprocess.run(["systemctl", "--user", "enable", "--now", "claurator.timer"], check=True)

    console.print(f"[green]Timer installed and started (every {interval})[/]")
    console.print(f"  Service: {service_path}")
    console.print(f"  Timer:   {timer_path}")
    console.print("\nCheck status: [cyan]systemctl --user status claurator.timer[/]")
    console.print("View logs:    [cyan]journalctl --user -u claurator.service[/]")


@main.command(name="uninstall-timer")
def uninstall_timer():
    """Remove systemd user timer."""
    subprocess.run(["systemctl", "--user", "disable", "--now", "claurator.timer"])
    systemd_dir = Path.home() / ".config" / "systemd" / "user"
    (systemd_dir / "claurator.service").unlink(missing_ok=True)
    (systemd_dir / "claurator.timer").unlink(missing_ok=True)
    subprocess.run(["systemctl", "--user", "daemon-reload"])
    console.print("[green]Timer removed.[/]")


@main.command()
def status():
    """Show current status and stats."""
    from .config import load_config, find_config_path
    from .db import Database

    try:
        config_path = find_config_path()
        config = load_config(config_path)
    except FileNotFoundError:
        console.print("[red]Not configured. Run 'claurator init' first.[/]")
        sys.exit(1)

    console.print(f"[bold]Claurator v{__version__}[/]\n")
    console.print(f"Config:    {config_path}")
    console.print(f"Feeds:     {config.feeds_path}")
    console.print(f"Output:    {config.output_dir}")
    console.print(f"Threshold: ≥{config.score_threshold}/10")
    console.print(f"Personas:  {', '.join(p.name for p in config.personas)}")

    db_path = Path(config.db_path)
    if db_path.exists():
        db = Database(config.db_path)
        seen_count = db.conn.execute("SELECT COUNT(*) FROM seen").fetchone()[0]
        score_count = db.conn.execute("SELECT COUNT(*) FROM scores").fetchone()[0]
        db.close()
        console.print(f"\n[dim]Database: {seen_count} articles seen, {score_count} scores[/]")

    # Check timer
    result = subprocess.run(
        ["systemctl", "--user", "is-active", "claurator.timer"],
        capture_output=True, text=True,
    )
    timer_status = result.stdout.strip()
    if timer_status == "active":
        console.print("[green]Timer: active ✓[/]")
    else:
        console.print("[yellow]Timer: not running[/]")
