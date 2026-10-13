#!/usr/bin/env python3
"""Auto-detect project mentions in Granola meeting notes and backlink them.

Reads keyword config from `05 Projects/_project_keywords.md`. For each Granola
meeting body, finds keyword matches (case-insensitive, word-boundary). For each
match, ensures a stub Project page exists at `05 Projects/{Canonical Name}.md`
and adds `linked_projects:` wikilinks to the meeting's frontmatter.

Mirrors link_people.py pattern. Idempotent — safe to run every tick. Body content
is never modified (Granola Sync owns it); only frontmatter gets touched.
"""
from __future__ import annotations

import re
import sys
from datetime import datetime
from pathlib import Path

VAULT = Path.home() / "Documents" / "HD's Vault"
MEETING_DIRS = [VAULT / "02 Meetings" / "Granola", VAULT / "02 Meetings" / "Zoom"]
PROJECTS_DIR = VAULT / "05 Projects"
KEYWORDS_FILE = PROJECTS_DIR / "_project_keywords.md"
PROJECT_TEMPLATE = VAULT / "00 System" / "Templates" / "Project.md"

LOG_DIR = Path.home() / "Library" / "Logs" / "obsidian-sync"
LOG_FILE = LOG_DIR / "link_projects.log"


def log(msg: str) -> None:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    with open(LOG_FILE, "a") as f:
        f.write(line + "\n")


# Matches lines like `- **Canonical Name** | keyword1, keyword2` under the
# `## Projects` section. Skips commented-out lines.
PROJECT_LINE_RE = re.compile(
    r"^\s*-\s*\*\*(?P<name>[^*]+?)\*\*\s*\|\s*(?P<keywords>[^\n]+)$",
    re.MULTILINE,
)


def parse_keywords() -> dict[str, list[str]]:
    """Returns {canonical_name: [keyword, keyword, ...]}.
    Returns empty dict if config file missing or no projects defined."""
    if not KEYWORDS_FILE.exists():
        log(f"skip: keywords config missing at {KEYWORDS_FILE}")
        return {}

    text = KEYWORDS_FILE.read_text()
    # Limit search to content after "## Projects" header to avoid matching examples in the format section
    m = re.search(r"^##\s*Projects\s*$", text, re.MULTILINE)
    if m:
        text = text[m.end():]

    projects: dict[str, list[str]] = {}
    for m in PROJECT_LINE_RE.finditer(text):
        line_start = text.rfind("\n", 0, m.start()) + 1
        line = text[line_start:m.start()]
        # Skip lines starting with HTML comment open inside the block
        if "<!--" in line and "-->" not in line:
            continue

        canonical = m.group("name").strip()
        keywords = [k.strip() for k in m.group("keywords").split(",") if k.strip()]
        if canonical and keywords:
            projects[canonical] = keywords
    return projects


FRONTMATTER_RE = re.compile(r"^---\n(.*?)\n---\n", re.DOTALL)


def parse_frontmatter(text: str):
    m = FRONTMATTER_RE.match(text)
    if not m:
        return {}, "", text
    raw = m.group(1)
    body = text[m.end():]

    fields: dict = {}
    current_list_key: str | None = None
    for line in raw.split("\n"):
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

    return fields, raw, body


def render_frontmatter(fields: dict) -> str:
    lines = []
    for key, value in fields.items():
        if isinstance(value, list):
            if not value:
                lines.append(f"{key}: ")
            else:
                lines.append(f"{key}:")
                for item in value:
                    if item.startswith("[[") and item.endswith("]]"):
                        lines.append(f'  - "{item}"')
                    else:
                        lines.append(f"  - {item}")
        else:
            lines.append(f"{key}: {value}")
    return "\n".join(lines)


def ensure_project_stub(name: str) -> bool:
    """Create 05 Projects/{name}.md from template if missing. Returns True if created."""
    PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
    target = PROJECTS_DIR / f"{name}.md"
    if target.exists():
        return False
    if not PROJECT_TEMPLATE.exists():
        target.write_text(
            f"---\ntype: project\nstatus: active\n---\n\n# {name}\n\n*Auto-created from meeting mentions. Fill in details when you have a moment.*\n"
        )
        return True
    tmpl = PROJECT_TEMPLATE.read_text()
    # The template H1 says "Project Name" — replace with actual name
    tmpl = tmpl.replace("# Project Name", f"# {name}")
    target.write_text(tmpl)
    return True


def build_keyword_regex(keywords: list[str]) -> re.Pattern:
    """Build a single compiled regex matching any keyword, case-insensitive, word-bounded."""
    # Escape each keyword and join with |
    parts = [re.escape(kw) for kw in keywords]
    pattern = r"(?<![A-Za-z0-9])(?:" + "|".join(parts) + r")(?![A-Za-z0-9])"
    return re.compile(pattern, re.IGNORECASE)


def process_meeting(path: Path, project_regexes: dict[str, re.Pattern]) -> tuple[list[str], int]:
    """Returns (linked_canonicals, stubs_created)."""
    try:
        text = path.read_text()
    except OSError:
        return [], 0
    fields, raw_fm, body = parse_frontmatter(text)
    if not fields:
        return [], 0

    linked = []
    stubs_made = 0
    for canonical, regex in project_regexes.items():
        if regex.search(body):
            wikilink = f"[[{canonical}]]"
            if wikilink not in linked:
                linked.append(wikilink)
            if ensure_project_stub(canonical):
                stubs_made += 1

    existing = fields.get("linked_projects")
    if not linked:
        # Keywords changed and nothing matches any more: drop the stale links.
        if existing:
            del fields["linked_projects"]
            path.write_text(f"---\n{render_frontmatter(fields)}\n---\n{body}")
        return [], stubs_made

    if isinstance(existing, list) and set(existing) == set(linked):
        return linked, stubs_made

    fields["linked_projects"] = linked
    new_text = f"---\n{render_frontmatter(fields)}\n---\n{body}"
    if new_text != text:
        path.write_text(new_text)
    return linked, stubs_made


def main() -> int:
    projects = parse_keywords()
    if not projects:
        log("skip: no projects defined in keyword config")
        return 0

    project_regexes = {name: build_keyword_regex(kws) for name, kws in projects.items()}

    files = sorted(f for d in MEETING_DIRS if d.exists() for f in d.glob("*.md"))
    total_links = 0
    total_stubs = 0
    meetings_touched = 0
    for f in files:
        try:
            linked, stubs = process_meeting(f, project_regexes)
            total_links += len(linked)
            total_stubs += stubs
            if linked:
                meetings_touched += 1
        except Exception as e:
            log(f"WARN: {f.name}: {e}")

    log(
        f"processed {len(files)} meetings, {meetings_touched} got project links, "
        f"{total_links} project-links applied, {total_stubs} new Project stubs"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
