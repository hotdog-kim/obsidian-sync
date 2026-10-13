#!/usr/bin/env python3
"""Generate today's daily note in the Obsidian vault.

- Idempotent: if today's note exists, exits without modifying.
- Pulls today's open Things items via JXA (read_things_today.js).
- Pulls today's Calendar.app events via AppleScript (read_calendar_today.applescript).
- Renders from template at 00 System/Templates/Daily Note.md with sections filled in.

Failure modes degrade gracefully — missing calendar or Things data is logged and
the corresponding section is left empty with a hint.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path

VAULT = Path.home() / "Documents" / "HD's Vault"
DAILY_DIR = VAULT / "01 Daily"
TEMPLATE_PATH = VAULT / "00 System" / "Templates" / "Daily Note.md"
MEETING_DIRS = [VAULT / "02 Meetings" / "Granola", VAULT / "02 Meetings" / "Zoom"]
SCRIPT_DIR = Path(__file__).resolve().parent
STATE_DIR = Path.home() / "Library" / "Application Support" / "obsidian-sync" / "state"
LOG_DIR = Path.home() / "Library" / "Logs" / "obsidian-sync"
LOG_FILE = LOG_DIR / "daily.log"

GRANOLA_MATCH_THRESHOLD = 0.7


def log(msg: str) -> None:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    with open(LOG_FILE, "a") as f:
        f.write(line + "\n")


def read_things_today() -> list[dict]:
    script = SCRIPT_DIR / "read_things_today.js"
    try:
        result = subprocess.run(
            ["osascript", "-l", "JavaScript", str(script)],
            capture_output=True, text=True, timeout=20, check=True,
        )
        data = json.loads(result.stdout)
        return data.get("items", [])
    except subprocess.TimeoutExpired:
        log("WARN: Things read timed out")
    except subprocess.CalledProcessError as e:
        log(f"WARN: Things read failed: {e.stderr.strip()}")
    except json.JSONDecodeError as e:
        log(f"WARN: Things JSON parse failed: {e}")
    return []


def read_calendar_today() -> list[dict]:
    # Preferred: today's Google Calendar events fetched by fetch_calendar.sh (claude.ai
    # Google Calendar connector). Fallback: Calendar.app via AppleScript.
    tsv = STATE_DIR / f"calendar_{datetime.now().strftime('%Y-%m-%d')}.tsv"
    if tsv.exists():
        return parse_calendar_lines(tsv.read_text())

    script = SCRIPT_DIR / "read_calendar_today.applescript"
    try:
        result = subprocess.run(
            ["osascript", str(script)],
            capture_output=True, text=True, timeout=60, check=True,
        )
    except subprocess.TimeoutExpired:
        log("WARN: Calendar read timed out (Calendar.app may not be running)")
        return []
    except subprocess.CalledProcessError as e:
        log(f"WARN: Calendar read failed: {e.stderr.strip()}")
        return []
    return parse_calendar_lines(result.stdout)


def parse_calendar_lines(text: str) -> list[dict]:
    """Parse `time<TAB>calendar<TAB>title[<TAB>location]` lines; `#` lines are comments."""
    events = []
    seen = set()
    for line in text.splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        time_ = parts[0].strip()
        cal = parts[1].strip()
        title = parts[2].strip()
        location = parts[3].strip() if len(parts) > 3 else ""

        key = (time_, title)
        if key in seen:
            continue
        seen.add(key)
        events.append({"time": time_, "calendar": cal, "title": title, "location": location})

    events.sort(key=lambda e: (e["time"], e["title"]))
    return events


def format_things(items: list[dict]) -> str:
    if not items:
        return "*(no open Things items for today)*"
    lines = []
    for it in items:
        name = it["name"]
        project = it.get("project") or it.get("area")
        tags = it.get("tags") or ""
        # Build Things deep link
        link = f"things:///show?id={it['id']}"
        parts = [f"- [ ] [{name}]({link})"]
        if project:
            parts.append(f"— [[{project}]]")
        if tags:
            parts.append(f" #{tags.replace(', ', ' #')}")
        lines.append(" ".join(parts))
    return "\n".join(lines)


def _normalize_for_match(s: str) -> str:
    s = s.lower()
    s = re.sub(r"[_/\-.,!?:;|]", " ", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def find_granola_match(event_title: str, date_str: str) -> Path | None:
    """Fuzzy-match a calendar event title to a Granola file for the same date.
    Returns the Path of the best match if its score >= GRANOLA_MATCH_THRESHOLD."""
    candidates = [c for d in MEETING_DIRS if d.exists() for c in d.glob(f"{date_str} — *.md")]
    if not candidates:
        return None

    event_norm = _normalize_for_match(event_title)
    if not event_norm:
        return None

    best: Path | None = None
    best_score = 0.0
    for c in candidates:
        # Strip leading "YYYY-MM-DD — " from filename stem
        stem = re.sub(r"^\d{4}-\d{2}-\d{2}\s*—\s*", "", c.stem)
        stem_norm = _normalize_for_match(stem)
        score = SequenceMatcher(None, event_norm, stem_norm).ratio()
        # Big bonus if one fully contains the other (handles "Weekly Dana / HD" vs "Dana / HD")
        if event_norm in stem_norm or stem_norm in event_norm:
            score = max(score, 0.9)
        if score > best_score:
            best_score = score
            best = c

    return best if best_score >= GRANOLA_MATCH_THRESHOLD else None


def format_calendar(events: list[dict], date_str: str) -> str:
    if not events:
        return "*(no events on Calendar.app today — if you expect events, ensure Google Calendar is added in Calendar.app → Settings → Accounts)*"
    lines = []
    for e in events:
        loc = f" — {e['location']}" if e["location"] else ""
        match = find_granola_match(e["title"], date_str)
        if match:
            title_md = f"[[{match.stem}|{e['title']}]]"
        else:
            title_md = e["title"]
        lines.append(f"- **{e['time']}** {title_md}{loc}")
    return "\n".join(lines)


def render_template(date_str: str, calendar_md: str, things_md: str) -> str:
    if not TEMPLATE_PATH.exists():
        log(f"ERROR: template not found at {TEMPLATE_PATH}")
        sys.exit(1)
    tmpl = TEMPLATE_PATH.read_text()
    # Obsidian's {{date}} placeholder
    tmpl = tmpl.replace("{{date}}", date_str)

    # Inject calendar + things into the auto-fill sections.
    # The template has "## Calendar" and "## Tasks from Things" headings followed by
    # an HTML comment placeholder. We replace each comment with the rendered content.
    tmpl = tmpl.replace(
        "<!-- Auto-filled by daily-note-generator each morning. Edit freely. -->",
        calendar_md,
    )
    tmpl = tmpl.replace(
        "<!-- Auto-filled with today's open Things items. Check off in Things, not here. -->",
        things_md,
    )
    return tmpl


def main() -> int:
    DAILY_DIR.mkdir(parents=True, exist_ok=True)
    date_str = datetime.now().strftime("%Y-%m-%d")
    note_path = DAILY_DIR / f"{date_str}.md"

    if note_path.exists():
        log(f"skip: {note_path.name} already exists")
        return 0

    log(f"generating: {note_path.name}")
    things_items = read_things_today()
    cal_events = read_calendar_today()
    log(f"  things: {len(things_items)} open, calendar: {len(cal_events)} events")

    content = render_template(
        date_str=date_str,
        calendar_md=format_calendar(cal_events, date_str),
        things_md=format_things(things_items),
    )
    note_path.write_text(content)
    log(f"  wrote: {note_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
