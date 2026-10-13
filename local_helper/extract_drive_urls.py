#!/usr/bin/env python3
"""Scan meeting notes for Google Drive URLs and write a local manifest.

Walks 02 Meetings/{Granola,Zoom}/ for Drive URLs, dedupes by Drive file_id, and writes
~/Library/Application Support/obsidian-sync/state/meeting_drive_urls.json. The
ingest_drive_docs.sh step reads it and writes a doc note for each file not yet in
03 Inbox/Drive/ (dedup by `drive_id:` frontmatter).

(Previously this went to a Drive folder for a cloud routine; on the HealthVerity machine the
doc ingest runs locally, so nothing is written to Google Drive.)

Idempotent — writes the full current set every tick.
"""
from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

VAULT = Path.home() / "Documents" / "HD's Vault"
MEETING_DIRS = [VAULT / "02 Meetings" / "Granola", VAULT / "02 Meetings" / "Zoom"]
STATE_DIR = Path.home() / "Library" / "Application Support" / "obsidian-sync" / "state"
MANIFEST = STATE_DIR / "meeting_drive_urls.json"

LOG_DIR = Path.home() / "Library" / "Logs" / "obsidian-sync"
LOG_FILE = LOG_DIR / "extract_drive_urls.log"

# Match Google Drive URLs in a few shapes:
#   docs.google.com/document/d/<id>/...
#   docs.google.com/spreadsheets/d/<id>/...
#   docs.google.com/presentation/d/<id>/...
#   docs.google.com/forms/d/<id>/...
#   drive.google.com/file/d/<id>/...
#   drive.google.com/open?id=<id>
DRIVE_URL_RE = re.compile(
    r"https?://"
    r"(?:docs|drive|sheets|slides)\.google\.com/"
    r"(?:(?:document|spreadsheets|presentation|forms|file)/d/|open\?id=)"
    r"([a-zA-Z0-9_\-]{15,})"
)


def log(msg: str) -> None:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    with open(LOG_FILE, "a") as f:
        f.write(line + "\n")


def normalize_url(file_id: str) -> str:
    """Canonical Drive URL for a given file_id (used for storage; routine still gets full original URL too)."""
    return f"https://drive.google.com/file/d/{file_id}/view"


def scan_file(path: Path) -> list[dict]:
    """Returns list of {url, file_id, source_file} for URLs found in this file."""
    try:
        text = path.read_text(errors="ignore")
    except Exception:
        return []
    out = []
    for m in DRIVE_URL_RE.finditer(text):
        url = m.group(0)
        file_id = m.group(1)
        out.append({
            "url": url,
            "file_id": file_id,
            "source_file": str(path.relative_to(VAULT)),
        })
    return out


def main() -> int:
    STATE_DIR.mkdir(parents=True, exist_ok=True)

    # Collect from Granola meetings (and we can extend to other folders later)
    found: dict[str, dict] = {}  # file_id → entry with sources list

    files = sorted(f for d in MEETING_DIRS if d.exists() for f in d.glob("*.md"))
    for f in files:
        for hit in scan_file(f):
            fid = hit["file_id"]
            if fid not in found:
                found[fid] = {
                    "file_id": fid,
                    "url": normalize_url(fid),
                    "first_seen_url": hit["url"],
                    "sources": [],
                }
            found[fid]["sources"].append({
                "kind": f.parent.name.lower(),
                "file": hit["source_file"],
            })

    manifest = {
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "urls": list(found.values()),
    }

    MANIFEST.write_text(json.dumps(manifest, indent=2))

    log(f"wrote {len(found)} unique Drive URLs from {len(files)} meeting files → {MANIFEST.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
