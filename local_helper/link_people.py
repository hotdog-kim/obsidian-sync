#!/usr/bin/env python3
"""Post-process Granola meeting files: backfill `linked_people:` frontmatter wikilinks
and auto-create Person stubs in `04 People/`.

What it does for each .md file in `02 Meetings/Granola/`:
  1. Parses YAML frontmatter.
  2. For each email in `attendees:`, skips HD's own emails, then derives a display
     name (e.g. `priya.nair@healthverity.com` → "Priya Nair").
  3. Creates `04 People/<Name>.md` from the Person template if it doesn't exist.
  4. Rewrites the meeting's frontmatter to add a `linked_people:` list of wikilinks.
     This is what Obsidian's backlinks panel uses to surface meetings on Person pages.

Idempotent — safe to run on every helper tick. If Granola Sync overwrites a meeting
file with fresh content, the next tick re-adds the linked_people field.

Only modifies the frontmatter (between the leading `---` fences), so the body is
untouched and Granola's content is preserved verbatim.
"""
from __future__ import annotations

import re
import sys
from datetime import datetime
from pathlib import Path

VAULT = Path.home() / "Documents" / "HD's Vault"
MEETING_DIRS = [VAULT / "02 Meetings" / "Granola", VAULT / "02 Meetings" / "Zoom"]
PEOPLE_DIR = VAULT / "04 People"
PERSON_TEMPLATE = VAULT / "00 System" / "Templates" / "Person.md"

SELF_EMAILS = {
    "hkim@healthverity.com",
    "call911hotdog@gmail.com",
}
# Zoom notes list attendees by display name rather than email.
SELF_NAMES = {"hd kim", "hd"}
# Never create Person stubs for these senders (scheduling bots, no-reply, calendar resources).
SKIP_EMAIL_PATTERNS = ("greenhouse.io", "calendly", "noreply", "no-reply", "notifications@", "resource.calendar", "schedule@", "scheduling@")

LOG_DIR = Path.home() / "Library" / "Logs" / "obsidian-sync"
LOG_FILE = LOG_DIR / "link_people.log"


def log(msg: str) -> None:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    with open(LOG_FILE, "a") as f:
        f.write(line + "\n")


def email_to_name(email: str) -> str | None:
    """Convert email local-part to a display name.
    `priya.nair@healthverity.com` → "Priya Nair"
    `johndoe@gmail.com` → "Johndoe" (no separator)
    Returns None if the email is unusable.
    """
    if "@" not in email:
        return None
    local = email.split("@", 1)[0].strip()
    if not local:
        return None
    # Strip leading +tag if Gmail-style
    if "+" in local:
        local = local.split("+", 1)[0]
    parts = re.split(r"[._\-]+", local)
    parts = [p for p in parts if p and not p.isdigit()]
    if not parts:
        return None
    return " ".join(p.capitalize() for p in parts)


FRONTMATTER_RE = re.compile(r"^---\n(.*?)\n---\n", re.DOTALL)


def parse_frontmatter(text: str) -> tuple[dict, str, str]:
    """Returns (fields, raw_frontmatter_block, body). If no frontmatter, returns ({}, "", text)."""
    m = FRONTMATTER_RE.match(text)
    if not m:
        return {}, "", text
    raw = m.group(1)
    body = text[m.end():]

    # Lightweight YAML parser — handles `key: value` and `key:\n  - item\n  - item`.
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
            # Strip quotes if present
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
                    # Quote wikilinks so YAML doesn't choke on the brackets
                    if item.startswith("[[") and item.endswith("]]"):
                        lines.append(f'  - "{item}"')
                    else:
                        lines.append(f"  - {item}")
        else:
            lines.append(f"{key}: {value}")
    return "\n".join(lines)


def ensure_person_stub(name: str, email: str) -> bool:
    """Create 04 People/{name}.md from the Person template if it doesn't exist.
    Returns True if a new file was created."""
    PEOPLE_DIR.mkdir(parents=True, exist_ok=True)
    target = PEOPLE_DIR / f"{name}.md"
    if target.exists():
        return False
    if not PERSON_TEMPLATE.exists():
        log(f"WARN: Person template missing at {PERSON_TEMPLATE}; writing minimal stub")
        target.write_text(
            f"---\ntype: person\nemail: {email}\n---\n\n# {name}\n\n**Email:** {email}\n"
        )
        return True
    tmpl = PERSON_TEMPLATE.read_text()
    # Replace the "Person Name" placeholder in the H1 and frontmatter, and inject email
    tmpl = tmpl.replace("# Person Name", f"# {name}")
    if "email:" not in tmpl.split("---", 2)[1]:
        # Inject email into frontmatter
        tmpl = tmpl.replace("---\ntype: person", f"---\ntype: person\nemail: {email}", 1)
    else:
        tmpl = re.sub(r"^email:.*$", f"email: {email}", tmpl, count=1, flags=re.MULTILINE)
    target.write_text(tmpl)
    return True


def process_meeting(path: Path) -> tuple[int, int]:
    """Returns (people_linked, new_stubs_created)."""
    text = path.read_text()
    fields, raw_fm, body = parse_frontmatter(text)
    if not fields:
        return 0, 0

    attendees = fields.get("attendees") or []
    if not isinstance(attendees, list):
        return 0, 0

    linked = []
    stubs_made = 0
    for email in attendees:
        if "@" not in email:
            # Display name (Zoom): drop pronoun/role parentheticals like "(she/her)".
            name = re.sub(r"\s*\(.*?\)", "", email).strip()
            if not name or name.lower() in SELF_NAMES:
                continue
            email = ""
        else:
            if any(pat in email.lower() for pat in SKIP_EMAIL_PATTERNS):
                continue
            email = email.strip().lower()
            if not email or email in SELF_EMAILS:
                continue
            name = email_to_name(email)
            if not name:
                continue
        if ensure_person_stub(name, email):
            stubs_made += 1
        wikilink = f"[[{name}]]"
        if wikilink not in linked:
            linked.append(wikilink)

    if not linked:
        return 0, stubs_made

    # Update frontmatter idempotently
    existing = fields.get("linked_people")
    if isinstance(existing, list) and set(existing) == set(linked):
        return len(linked), stubs_made  # no change

    fields["linked_people"] = linked
    new_text = f"---\n{render_frontmatter(fields)}\n---\n{body}"
    if new_text != text:
        path.write_text(new_text)
    return len(linked), stubs_made


def main() -> int:
    files = sorted(f for d in MEETING_DIRS if d.exists() for f in d.glob("*.md"))
    if not files:
        log("skip: no meeting files")
        return 0

    total_links = 0
    total_stubs = 0
    processed = 0
    for f in files:
        try:
            links, stubs = process_meeting(f)
            total_links += links
            total_stubs += stubs
            processed += 1
        except Exception as e:
            log(f"WARN: {f.name}: {e}")

    log(f"processed {processed} meetings, {total_links} attendee-links applied, {total_stubs} new Person pages")
    return 0


if __name__ == "__main__":
    sys.exit(main())
