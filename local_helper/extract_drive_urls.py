#!/usr/bin/env python3
"""Scan vault for Google Drive URLs and write them to the cloud-routine queue.

Walks the Granola meeting folder (and a few other vault locations) for Drive URLs,
dedupes by Drive file_id, and writes a JSON manifest to the Drive Desktop sync mount
at Apps/obsidian-sync/granola_drive_urls.json. The cloud routine picks this up, fetches
metadata via the Drive MCP, and writes stub markdown files back to stubs/ for the
local drain step to pull into the vault.

Idempotent — writes the full current set every tick. The cloud routine dedupes
against its own processed_drive_ids list.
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
DRIVE_QUEUE = (
    Path.home()
    / "Library"
    / "CloudStorage"
    / "GoogleDrive-hkim@healthverity.com"
    / "My Drive"
    / "Apps"
    / "obsidian-sync"
)
MANIFEST = DRIVE_QUEUE / "granola_drive_urls.json"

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
    if not DRIVE_QUEUE.exists():
        log(f"ERROR: Drive queue folder does not exist at {DRIVE_QUEUE}.")
        log("       Is Google Drive Desktop running? Has Apps/obsidian-sync/ synced down?")
        return 1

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

    # Write directly, never tmp+rename — Drive's FileProvider rejects the rename with
    # "Operation not permitted". touch() so Drive picks up a fresh mtime.
    MANIFEST.write_text(json.dumps(manifest, indent=2))
    MANIFEST.touch()

    log(f"wrote {len(found)} unique Drive URLs from {len(files)} meeting files → {MANIFEST.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
