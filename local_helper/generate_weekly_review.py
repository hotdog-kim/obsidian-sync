#!/usr/bin/env python3
"""Generate a snapshot weekly-review note for the current ISO week.

Runs in the hourly tick. Gates on:
  - Today is Friday/Saturday/Sunday (so the review covers the just-finished work week)
  - On Friday, only run after 16:00 local (give the day a chance to play out)
  - This week's review file doesn't already exist

Walks meetings from the past 7 days (and yesterday's daily-note) and writes a
structured snapshot to 01 Daily/Weekly/YYYY-WXX Weekly Review.md.

Snapshot includes:
  - Meetings attended (count, list)
  - Top people met with (from linked_people frontmatter)
  - Top projects discussed (from linked_projects frontmatter)
  - Decisions extracted (from "## Decisions" sections of meeting bodies)
  - Action items extracted (from "## Action items" sections)
"""
from __future__ import annotations

import re
import sys
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

VAULT = Path.home() / "Vaults" / "HD's Vault"
MEETINGS_DIR = VAULT / "02 Meetings" / "Granola"
DAILY_DIR = VAULT / "01 Daily"
WEEKLY_DIR = DAILY_DIR / "Weekly"

LOG_DIR = Path.home() / "Library" / "Logs" / "obsidian-sync"
LOG_FILE = LOG_DIR / "weekly_review.log"


def log(msg: str) -> None:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    with open(LOG_FILE, "a") as f:
        f.write(line + "\n")


FRONTMATTER_RE = re.compile(r"^---\n(.*?)\n---\n", re.DOTALL)


def parse_frontmatter(text: str):
    m = FRONTMATTER_RE.match(text)
    if not m:
        return {}, text
    fields: dict = {}
    current_list_key: str | None = None
    for line in m.group(1).split("\n"):
        if not line.strip():
            current_list_key = None
            continue
        if line.startswith("  - "):
            if current_list_key is None:
                continue
            value = line[4:].strip()
            if (value.startswith('"') and value.endswith('"')) or (value.startswith("'") and value.endswith("'")):
                value = value[1:-1]
            fields.setdefault(current_list_key, []).append(value)
        elif ":" in line and not line.startswith(" "):
            key, _, value = line.partition(":")
            key = key.strip()
            value = value.strip()
            if value == "":
                fields[key] = []
                current_list_key = key
            elif value.startswith("[") and value.endswith("]"):
                # Inline YAML flow list: [a, "b", 'c']
                items = []
                for part in value[1:-1].split(","):
                    part = part.strip()
                    if (part.startswith('"') and part.endswith('"')) or (part.startswith("'") and part.endswith("'")):
                        part = part[1:-1]
                    if part:
                        items.append(part)
                fields[key] = items
                current_list_key = None
            else:
                fields[key] = value
                current_list_key = None
        else:
            current_list_key = None
    return fields, text[m.end():]


SECTION_RE_TPL = r"^#{{2,3}}\s+{name}\s*$(.*?)(?=^#{{1,3}}\s|\Z)"


def extract_section(body: str, name: str) -> str:
    """Return the body content under '## Name' (or '### Name'), trimmed."""
    pattern = re.compile(
        SECTION_RE_TPL.format(name=re.escape(name)),
        re.MULTILINE | re.DOTALL | re.IGNORECASE,
    )
    m = pattern.search(body)
    if not m:
        return ""
    return m.group(1).strip()


def first_meaningful_lines(text: str, max_lines: int = 5) -> list[str]:
    """Return up to `max_lines` non-empty, non-tab-only bullet/text lines."""
    out = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped in {"-", "*"}:
            continue
        out.append(stripped)
        if len(out) >= max_lines:
            break
    return out


def should_run() -> tuple[bool, str]:
    """Return (run, week_str). Gates on day-of-week + time."""
    now = datetime.now()
    weekday = now.weekday()  # Mon=0, Fri=4, Sat=5, Sun=6
    if weekday < 4:
        return False, ""
    if weekday == 4 and now.hour < 16:
        return False, ""

    iso_year, iso_week, _ = now.isocalendar()
    week_str = f"{iso_year}-W{iso_week:02d}"
    return True, week_str


def meeting_date_from_filename(stem: str) -> date | None:
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})\s", stem)
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def main() -> int:
    run, week_str = should_run()
    if not run:
        log("skip: outside the Friday-afternoon-through-Sunday window")
        return 0

    WEEKLY_DIR.mkdir(parents=True, exist_ok=True)
    out_path = WEEKLY_DIR / f"{week_str} Weekly Review.md"
    if out_path.exists():
        log(f"skip: {out_path.name} already exists")
        return 0

    if not MEETINGS_DIR.exists():
        log(f"skip: {MEETINGS_DIR} does not exist")
        return 0

    today = date.today()
    week_start = today - timedelta(days=today.weekday())  # Monday of this week
    week_end = week_start + timedelta(days=6)

    # Collect this week's meetings
    week_meetings: list[tuple[date, Path, dict, str]] = []
    for path in MEETINGS_DIR.glob("*.md"):
        d = meeting_date_from_filename(path.stem)
        if d is None or not (week_start <= d <= week_end):
            continue
        try:
            text = path.read_text()
        except OSError:
            continue
        fields, body = parse_frontmatter(text)
        week_meetings.append((d, path, fields, body))
    week_meetings.sort(key=lambda t: t[0])

    # Aggregate
    people_counter: Counter[str] = Counter()
    projects_counter: Counter[str] = Counter()
    decisions: list[tuple[str, str]] = []  # (meeting_stem, decision line)
    action_items: list[tuple[str, str]] = []  # (meeting_stem, action line)

    for d, path, fields, body in week_meetings:
        for p in fields.get("linked_people") or []:
            people_counter[p] += 1
        for pr in fields.get("linked_projects") or []:
            projects_counter[pr] += 1

        dec_section = extract_section(body, "Decisions")
        for line in first_meaningful_lines(dec_section, max_lines=3):
            decisions.append((path.stem, line))

        act_section = extract_section(body, "Action items") or extract_section(body, "Action Items") or extract_section(body, "Next steps")
        for line in first_meaningful_lines(act_section, max_lines=3):
            action_items.append((path.stem, line))

    # Render
    lines = []
    lines.append("---")
    lines.append(f"type: weekly-review")
    lines.append(f"week: {week_str}")
    lines.append(f"generated_at: {datetime.now().isoformat()}")
    lines.append(f"covers: {week_start.isoformat()} to {week_end.isoformat()}")
    lines.append("---")
    lines.append("")
    lines.append(f"# Week {week_str} review")
    lines.append("")
    lines.append(f"**Covers:** {week_start.isoformat()} (Mon) through {week_end.isoformat()} (Sun)")
    lines.append(f"**Meetings logged:** {len(week_meetings)}")
    lines.append("")

    lines.append("## Top people")
    if people_counter:
        for person, count in people_counter.most_common(10):
            lines.append(f"- {person} — {count} meeting{'s' if count != 1 else ''}")
    else:
        lines.append("*(no people backlinks found)*")
    lines.append("")

    lines.append("## Top projects")
    if projects_counter:
        for project, count in projects_counter.most_common(10):
            lines.append(f"- {project} — {count} meeting{'s' if count != 1 else ''}")
    else:
        lines.append("*(no project backlinks found — edit `05 Projects/_project_keywords.md` to extend)*")
    lines.append("")

    lines.append("## Meetings")
    if week_meetings:
        for d, path, fields, _ in week_meetings:
            lines.append(f"- {d.isoformat()} — [[{path.stem}]]")
    else:
        lines.append("*(no meetings logged this week)*")
    lines.append("")

    lines.append("## Decisions snapshot")
    if decisions:
        for meeting_stem, line in decisions[:15]:
            lines.append(f"- {line}  *(from [[{meeting_stem}]])*")
    else:
        lines.append("*(no decisions sections found in this week's meetings)*")
    lines.append("")

    lines.append("## Action items snapshot")
    if action_items:
        for meeting_stem, line in action_items[:15]:
            lines.append(f"- {line}  *(from [[{meeting_stem}]])*")
    else:
        lines.append("*(no action-items sections found in this week's meetings)*")
    lines.append("")

    lines.append("## Your reflections")
    lines.append("- **Wins:** ")
    lines.append("- **What I'd change:** ")
    lines.append("- **Next week's #1:** ")
    lines.append("")
    lines.append("---")
    lines.append(f"*Auto-generated snapshot. Edit freely — won't be regenerated.*")
    lines.append("")

    out_path.write_text("\n".join(lines))
    log(f"wrote {out_path.name}: {len(week_meetings)} meetings, {len(people_counter)} people, {len(projects_counter)} projects, {len(decisions)} decisions")
    return 0


if __name__ == "__main__":
    sys.exit(main())
