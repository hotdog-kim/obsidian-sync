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

VAULT = Path.home() / "Vaults" / "HD's Vault"
GRANOLA_DIR = VAULT / "02 Meetings" / "Granola"
DRIVE_QUEUE = (
    Path.home()
    / "Library"
    / "CloudStorage"
    / "GoogleDrive-__DRIVE_ACCOUNT__"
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
    if not GRANOLA_DIR.exists():
        log(f"skip: {GRANOLA_DIR} does not exist")
        return 0

    if not DRIVE_QUEUE.exists():
        log(f"ERROR: Drive queue folder does not exist at {DRIVE_QUEUE}.")
        log("       Is Google Drive Desktop running? Has Apps/obsidian-sync/ synced down?")
        return 1

    # Collect from Granola meetings (and we can extend to other folders later)
    found: dict[str, dict] = {}  # file_id → entry with sources list

    files = sorted(GRANOLA_DIR.glob("*.md"))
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
                "kind": "granola",
                "file": hit["source_file"],
            })

    manifest = {
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "urls": list(found.values()),
    }

    # Write to a tmp file then rename — avoid the cloud routine reading a half-written manifest
    tmp = MANIFEST.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(manifest, indent=2))
    os.replace(tmp, MANIFEST)

    log(f"wrote {len(found)} unique Drive URLs from {len(files)} Granola files → {MANIFEST.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
