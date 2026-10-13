#!/bin/bash
# Fetch today's events from Google Calendar (claude.ai "Google Calendar" connector, via a
# headless `claude -p`) into state/calendar_YYYY-MM-DD.tsv for generate_daily_note.py.
#
# Calendar.app on this machine has no Google account, so the AppleScript reader finds nothing.
# Output format matches read_calendar_today.applescript: time<TAB>calendar<TAB>title<TAB>location.
#
# Only runs when today's daily note does not exist yet and no TSV was fetched today (the daily
# note is written once per day), so it costs one small call per day. Usage:
#   fetch_calendar.sh            # today, if needed
#   fetch_calendar.sh --force    # refetch today

set -uo pipefail

VAULT="$HOME/Documents/HD's Vault"
STATE_DIR="$HOME/Library/Application Support/obsidian-sync/state"
LOG_DIR="$HOME/Library/Logs/obsidian-sync"
LOG_FILE="$LOG_DIR/calendar.log"
CLAUDE="${CLAUDE_BIN:-$HOME/.local/bin/claude}"
MODEL="${CALENDAR_MODEL:-haiku}"

TODAY="$(date +%Y-%m-%d)"
OUT="$STATE_DIR/calendar_$TODAY.tsv"
RAW="$STATE_DIR/calendar_last_run.txt"

mkdir -p "$LOG_DIR" "$STATE_DIR"
ts() { date '+%Y-%m-%d %H:%M:%S %Z'; }
log() { echo "[$(ts)] $*" >> "$LOG_FILE"; }

if [ "${1:-}" != "--force" ]; then
    if [ -f "$VAULT/01 Daily/$TODAY.md" ] || [ -s "$OUT" ]; then
        exit 0
    fi
fi

if [ ! -x "$CLAUDE" ]; then
    log "ERROR: claude CLI not found at $CLAUDE"
    exit 1
fi

PROMPT="You are running unattended. List HD Kim's (hkim@healthverity.com) Google Calendar events for $TODAY in time zone America/Los_Angeles, from his primary calendar.

Call mcp__claude_ai_Google_Calendar__list_events for that day only (start of day to end of day, America/Los_Angeles). Skip events HD declined, cancelled events, and 'working location' entries.

Reply with ONLY the lines below, nothing before or after:
BEGIN_EVENTS
<HH:MM 24h local start, or all-day>	<calendar name>	<event title>	<location or conference type, may be empty>
...
END_EVENTS

Fields are separated by a single TAB character. One line per event, sorted by start time. If there are no events, output BEGIN_EVENTS and END_EVENTS with nothing between."

log "calendar fetch start ($TODAY, model=$MODEL)"
"$CLAUDE" -p "$PROMPT" \
    --model "$MODEL" \
    --allowedTools "mcp__claude_ai_Google_Calendar__list_events" \
    --disallowedTools "Bash" "Write" "Edit" "WebFetch" "WebSearch" \
    --max-budget-usd 0.5 \
    --no-session-persistence \
    < /dev/null > "$RAW" 2>&1
rc=$?

if grep -q '^BEGIN_EVENTS' "$RAW" && grep -q '^END_EVENTS' "$RAW"; then
    sed -n '/^BEGIN_EVENTS/,/^END_EVENTS/p' "$RAW" | sed '1d;$d' > "$OUT"
    # An empty day still gets a marker line so we do not refetch; the reader skips it.
    [ -s "$OUT" ] || echo "# no events" > "$OUT"
    log "calendar fetch done (rc=$rc, $(grep -vc '^#' "$OUT") events)"
else
    log "WARN: calendar fetch returned no event block (rc=$rc); see $RAW"
    exit 1
fi
