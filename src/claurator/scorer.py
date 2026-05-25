"""Launch Claude agent mode to score all unscored articles."""

import os
import subprocess
import sys
from pathlib import Path

from .models import Persona


def build_agent_prompt(personas: list[Persona], db_path: str) -> str:
    helpers = Path(__file__).parent / "helpers.py"

    personas_block = ""
    for p in personas:
        ignore = p.ignore.strip() or "Nothing specific."
        personas_block += f"\n[{p.name}]\nFOCUS: {p.focus.strip()}\nIGNORE: {ignore}\n"

    return f"""You are an RSS feed curator agent. Your job is to score unscored articles in a database.

PERSONAS TO SCORE FOR:
{personas_block}

SCORING GUIDE:
  8-10: Must read for this persona
  5-7:  Worth skimming
  0-4:  Skip

TOOLS AVAILABLE:
- Read unscored articles: python3 {helpers} read {db_path}
- Write scores: echo '<json>' | python3 {helpers} write {db_path}
- Check remaining: python3 {helpers} count {db_path}

WORKFLOW:
1. Run the count command to see how many articles need scoring
2. Run the read command to get unscored articles
3. Score each article for ALL personas
4. Write scores in batches using the write command. JSON format for stdin:
   {{"scores": [{{"guid": "article-guid", "scores": {{"persona1": {{"s": 8, "r": "reason"}}, "persona2": {{"s": 3, "r": "reason"}} }} }}]}}
5. After writing, run count again. If > 0, repeat from step 2.
6. Stop when count returns 0.

RULES:
- Process ALL articles. Do not stop until count is 0.
- Write scores in chunks (20-50 at a time) to avoid losing progress.
- Use short reasons (under 10 words).
- Score based on the persona focus/ignore areas above.
- Do not read file contents from links. Score based on title, source, and summary only."""


def run_agent(personas: list[Persona], db_path: str):
    """Launch Claude in agent mode to score articles."""
    prompt = build_agent_prompt(personas, db_path)

    env = os.environ.copy()
    claude_config = os.environ.get("CLAURATOR_CLAUDE_CONFIG_DIR")
    if claude_config:
        env["CLAUDE_CONFIG_DIR"] = claude_config

    result = subprocess.run(
        [
            "claude",
            "--print",
            prompt,
            "--model", "sonnet",
            "--allowedTools", "Bash(python3*),Read",
            "--max-turns", "50",
        ],
        env=env,
        timeout=900,
    )

    if result.returncode != 0:
        raise RuntimeError(f"Claude agent exited with code {result.returncode}")
