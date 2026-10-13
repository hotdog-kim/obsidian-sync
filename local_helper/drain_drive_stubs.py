#!/usr/bin/env python3
"""Move Drive-doc stub markdown files from the cloud-routine queue into the vault.

Reads files from Apps/obsidian-sync/stubs/ on Drive Desktop sync, writes them to
~/Documents/HD's Vault/03 Inbox/Drive/, and then moves the source stub into
Apps/obsidian-sync/processed/ so it isn't re-drained next tick.

The cloud routine is responsible for not writing duplicates (it dedupes against
its own list of processed_drive_ids in state.json). This script trusts the queue.
"""
from __future__ import annotations

import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

VAULT = Path.home() / "Documents" / "HD's Vault"
INBOX_DRIVE = VAULT / "03 Inbox" / "Drive"
DRIVE_BASE = (
    Path.home()
    / "Library"
    / "CloudStorage"
    / "GoogleDrive-hkim@healthverity.com"
    / "My Drive"
    / "Apps"
    / "obsidian-sync"
)
STUBS_DIR = DRIVE_BASE / "stubs"
PROCESSED_DIR = DRIVE_BASE / "processed"

LOG_DIR = Path.home() / "Library" / "Logs" / "obsidian-sync"
LOG_FILE = LOG_DIR / "drain_drive_stubs.log"


def log(msg: str) -> None:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    with open(LOG_FILE, "a") as f:
        f.write(line + "\n")


def safe_filename(title: str, fallback: str) -> str:
    cleaned = title.strip()
    if not cleaned:
        return fallback
    # Strip characters that don't play well in filenames
    cleaned = "".join(c if c not in '/\\:*?"<>|#^[]' else "_" for c in cleaned)
    # Trim absurdly long titles
    if len(cleaned) > 120:
        cleaned = cleaned[:120].rstrip()
    return f"{cleaned}.md" if not cleaned.endswith(".md") else cleaned


MIME_TO_TYPE = {
    "application/vnd.google-apps.document": "doc",
    "application/vnd.google-apps.presentation": "slides",
    "application/vnd.google-apps.spreadsheet": "sheet",
    "application/pdf": "pdf",
}


def normalize_stub(text: str) -> str:
    """Make cloud-routine stubs conform to the vault's doc-note frontmatter
    (type/source/url/doc_type/tags) so Dataview dashboards pick them up."""
    m = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    if not m:
        return text
    fm = m.group(1)
    fields = dict(
        (k.strip(), v.strip()) for k, v in
        (line.split(":", 1) for line in fm.splitlines() if ":" in line)
    )
    add = []
    if "type" not in fields:
        add.append("type: doc")
    if "source" not in fields:
        add.append("source: gdrive")
    if "url" not in fields and fields.get("drive_id"):
        add.append(f"url: https://drive.google.com/open?id={fields['drive_id']}")
    if "doc_type" not in fields:
        add.append(f"doc_type: {MIME_TO_TYPE.get(fields.get('mime_type', ''), 'file')}")
    if "modified" in fields and len(fields["modified"]) > 10 and "modified_date" not in fields:
        add.append(f"modified_date: {fields['modified'][:10]}")
    if "tags" not in fields:
        add.append("tags: [doc, gdrive]")
    if not add:
        return text
    return "---\n" + fm + "\n" + "\n".join(add) + "\n---\n" + text[m.end():]


def extract_title(text: str) -> str | None:
    """Pull the H1 from the markdown body (used as filename)."""
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("# "):
            return line[2:].strip()
    return None


def main() -> int:
    if not DRIVE_BASE.exists():
        log(f"ERROR: Drive queue folder does not exist at {DRIVE_BASE}")
        log("       Is Google Drive Desktop running? Has Apps/obsidian-sync/ synced down?")
        return 1

    STUBS_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    INBOX_DRIVE.mkdir(parents=True, exist_ok=True)

    # Drive IDs already in the vault — a stub for one of these is just moved to processed/.
    # Guards against duplicates when a previous tick wrote the note but failed the move.
    in_vault = set()
    for f in INBOX_DRIVE.glob("*.md"):
        m = re.search(r"^drive_id:\s*(\S+)", f.read_text(errors="ignore"), re.MULTILINE)
        if m:
            in_vault.add(m.group(1))

    stubs = sorted(STUBS_DIR.glob("*.md"))
    if not stubs:
        log("no new stubs to drain")
        return 0

    drained = 0
    skipped = 0
    for stub in stubs:
        try:
            text = stub.read_text()
        except OSError as e:
            # Common when Drive Desktop hasn't synced the content yet (EDEADLK)
            log(f"  WARN: cannot read {stub.name} yet (Drive may still be syncing): {e}")
            skipped += 1
            continue

        m = re.search(r"^drive_id:\s*(\S+)", text, re.MULTILINE)
        if (m.group(1) if m else stub.stem) in in_vault:
            try:
                shutil.move(str(stub), str(PROCESSED_DIR / stub.name))
            except OSError:
                pass
            log(f"  already in vault: {stub.name}")
            continue

        title = extract_title(text) or stub.stem
        out_name = safe_filename(title, stub.stem)
        dest = INBOX_DRIVE / out_name

        # If a same-name file already exists in vault, append the Drive ID for disambiguation
        if dest.exists():
            dest = INBOX_DRIVE / f"{Path(out_name).stem} ({stub.stem}).md"

        dest.write_text(normalize_stub(text))

        # Move the stub to processed/ so we don't re-drain
        processed_dest = PROCESSED_DIR / stub.name
        try:
            shutil.move(str(stub), str(processed_dest))
        except OSError:
            # If the move fails, the next tick will retry; we already wrote the vault copy
            log(f"  WARN: moved {stub.name} to vault but failed to move stub to processed/")
            continue

        drained += 1
        log(f"  drained: {stub.name} → {dest.name}")

    log(f"done: {drained} drained, {skipped} skipped (Drive Desktop sync delay)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
