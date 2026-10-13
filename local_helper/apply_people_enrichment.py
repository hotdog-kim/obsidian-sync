#!/usr/bin/env python3
"""Apply enrichment data (from Glean) to Person stub pages in the vault.

Reads JSON enrichment data on stdin (or a path arg), one entry per name:

    {
      "Priya Nair": {
        "title": "Senior Data Product Manager",
        "team": "Data Product",
        "location": "US",
        "manager_name": "HD Kim",
        "manager_email": "hkim@healthverity.com",
        "start_date": "2024-09-04",
        "slack_url": "https://example.slack.com/team/__SLACK_USER_ID_ALT__",
        "type": "FULL_TIME"
      },
      ...
    }

For each name with an enrichment entry AND a matching `04 People/{name}.md`,
updates the frontmatter and the body's labelled lines. Idempotent. Untouched
fields are left as-is. The Glean lookup itself happens upstream (via the
/enrich-people skill or this conversation directly).
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime
from pathlib import Path

VAULT = Path.home() / "Documents" / "HD's Vault"
PEOPLE_DIR = VAULT / "04 People"

LOG_DIR = Path.home() / "Library" / "Logs" / "obsidian-sync"
LOG_FILE = LOG_DIR / "enrich_people.log"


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
    fields = {}
    for line in m.group(1).split("\n"):
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip()
    return fields, text[m.end():]


def render_frontmatter(fields: dict) -> str:
    return "\n".join(f"{k}: {v}" for k, v in fields.items())


def update_body_line(body: str, label: str, value: str) -> str:
    """Replace `**{label}:** ...` line with new value. If not present, leave body unchanged."""
    pattern = re.compile(r"^\*\*" + re.escape(label) + r":\*\*.*$", re.MULTILINE)
    return pattern.sub(f"**{label}:** {value}", body, count=1)


def apply_one(person_name: str, data: dict) -> bool:
    """Update one Person page. Returns True if file was modified."""
    path = PEOPLE_DIR / f"{person_name}.md"
    if not path.exists():
        log(f"  skip: no file for '{person_name}'")
        return False

    text = path.read_text()
    fields, body = parse_frontmatter(text)
    if not fields:
        log(f"  skip: '{person_name}' has no frontmatter")
        return False

    # Update frontmatter
    if data.get("title"):
        fields["role"] = data["title"]
    if data.get("team"):
        fields["team"] = data["team"]
    if data.get("location"):
        fields["location"] = data["location"]
    if data.get("manager_name"):
        fields["manager"] = f"[[{data['manager_name']}]]"
    if data.get("start_date"):
        fields["start_date"] = data["start_date"]
    if data.get("slack_url"):
        fields["slack_url"] = data["slack_url"]
    if data.get("type"):
        fields["employment_type"] = data["type"]

    # Update body lines
    if data.get("title"):
        body = update_body_line(body, "Role", data["title"])
    if data.get("team"):
        body = update_body_line(body, "Team", data["team"])
    if data.get("manager_name"):
        body = update_body_line(body, "Manager", f"[[{data['manager_name']}]]")
    if fields.get("email"):
        body = update_body_line(body, "Email", fields["email"])
    if data.get("slack_url"):
        # Convert slack URL to clickable: "[@user](url)"
        # Slack URL format: https://workspace.slack.com/team/USERID
        slack_user_id = data["slack_url"].rsplit("/", 1)[-1]
        body = update_body_line(body, "Slack", f"[@{slack_user_id}]({data['slack_url']})")

    new_text = f"---\n{render_frontmatter(fields)}\n---\n{body}"
    if new_text != text:
        path.write_text(new_text)
        return True
    return False


def main() -> int:
    if len(sys.argv) > 1:
        enrichment = json.loads(Path(sys.argv[1]).read_text())
    else:
        enrichment = json.loads(sys.stdin.read())

    if not isinstance(enrichment, dict):
        log("ERROR: enrichment data must be a JSON object keyed by name")
        return 1

    updated = 0
    skipped = 0
    for name, data in enrichment.items():
        if apply_one(name, data):
            updated += 1
        else:
            skipped += 1

    log(f"applied {updated} enrichments, {skipped} skipped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
