#!/bin/bash
# Entrypoint for launchd. Runs hourly.
#
# Two responsibilities:
#   1. Generate today's daily note (no-op if already present).
#   2. Sync reMarkable, but only once per day (after 20:00 local).
#
# Both run independently — a failure in one doesn't block the other.

set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOG_DIR="$HOME/Library/Logs/obsidian-sync"
STATE_DIR="$HOME/Library/Application Support/obsidian-sync/state"
LOG_FILE="$LOG_DIR/sync.log"
LAST_SYNC_FILE="$STATE_DIR/remarkable_last_sync"

mkdir -p "$LOG_DIR" "$STATE_DIR"

ts() { date '+%Y-%m-%d %H:%M:%S %Z'; }
log() { echo "[$(ts)] $*" >> "$LOG_FILE"; }

log "tick"

# 0b) Today's Google Calendar events for the daily note (once per day, before it is written)
if ! "$SCRIPT_DIR/fetch_calendar.sh" >> "$LOG_FILE" 2>&1; then
    log "WARN: fetch_calendar returned non-zero (see calendar.log)"
fi

# 1) Daily note
if ! /usr/bin/env python3 "$SCRIPT_DIR/generate_daily_note.py" >> "$LOG_FILE" 2>&1; then
    log "WARN: daily note generator returned non-zero"
fi

# 0) Pull new Granola meetings into 02 Meetings/Granola/ — runs before the linkers so new
#    meetings get people/project links on the same tick. (Replaced ingest_zoom.sh on
#    2026-11-20 when Zoom transcripts were turned off; existing Zoom notes stay as they are.)
if ! "$SCRIPT_DIR/ingest_granola.sh" >> "$LOG_FILE" 2>&1; then
    log "WARN: ingest_granola returned non-zero (see granola.log)"
fi

# 1b) Backfill People links into meeting frontmatter
if ! /usr/bin/env python3 "$SCRIPT_DIR/link_people.py" >> "$LOG_FILE" 2>&1; then
    log "WARN: link_people returned non-zero"
fi

# 1b2) Auto-detect projects in meetings and link them
if ! /usr/bin/env python3 "$SCRIPT_DIR/link_projects.py" >> "$LOG_FILE" 2>&1; then
    log "WARN: link_projects returned non-zero"
fi

# 1c) Drive URLs from meeting notes → Apps/obsidian-sync/meeting_drive_urls.json on Drive,
#     read by the "Obsidian Ingestion" cloud routine
if ! /usr/bin/env python3 "$SCRIPT_DIR/extract_drive_urls.py" >> "$LOG_FILE" 2>&1; then
    log "WARN: extract_drive_urls returned non-zero"
fi

# 1d) Drain doc stubs the cloud routine wrote to Apps/obsidian-sync/stubs/ → 03 Inbox/Drive/
if ! /usr/bin/env python3 "$SCRIPT_DIR/drain_drive_stubs.py" >> "$LOG_FILE" 2>&1; then
    log "WARN: drain_drive_stubs returned non-zero"
fi

# 1e) Friday-afternoon-onward: generate weekly review (idempotent)
if ! /usr/bin/env python3 "$SCRIPT_DIR/generate_weekly_review.py" >> "$LOG_FILE" 2>&1; then
    log "WARN: generate_weekly_review returned non-zero"
fi

# 2) reMarkable sync — only once per day, only after 20:00 local
hour=$(date +%H)
should_sync=0
if [ "$hour" -ge 20 ]; then
    if [ ! -f "$LAST_SYNC_FILE" ]; then
        should_sync=1
    else
        last_date=$(date -r "$LAST_SYNC_FILE" +%Y%m%d 2>/dev/null || echo "")
        today_date=$(date +%Y%m%d)
        if [ "$last_date" != "$today_date" ]; then
            should_sync=1
        fi
    fi
fi

if [ "$should_sync" = "1" ]; then
    log "running reMarkable sync"
    if ! "$SCRIPT_DIR/sync_remarkable.sh" >> "$LOG_FILE" 2>&1; then
        log "WARN: reMarkable sync returned non-zero (see remarkable.log for detail)"
    fi
fi

# Always exit 0: obsidian-sync.app turns a non-zero exit into a modal error dialog.
exit 0
