#!/bin/bash
# Pull recent Zoom "My Notes" (attendee-side transcripts) into 02 Meetings/Zoom/.
#
# Granola's claude.ai connector is not enabled for the HealthVerity workspace, so meetings
# come from the "Zoom for Claude" connector instead. claude.ai connectors are only reachable
# through Claude, so this runs a headless `claude -p` with the Zoom read tools and Write.
#
# Dedup is by `zoom_note_id:` frontmatter in existing files; the lookback window only bounds
# the search. Usage:
#   ingest_zoom.sh                 # last ZOOM_LOOKBACK_DAYS (default 3)
#   ingest_zoom.sh 2026-09-01      # backfill from a date (repeat until nothing new is written)

set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VAULT="$HOME/Documents/HD's Vault"
ZOOM_DIR="$VAULT/02 Meetings/Zoom"
LOG_DIR="$HOME/Library/Logs/obsidian-sync"
LOG_FILE="$LOG_DIR/zoom.log"
CLAUDE="${CLAUDE_BIN:-$HOME/.local/bin/claude}"
MODEL="${ZOOM_INGEST_MODEL:-sonnet}"
MAX_NOTES="${ZOOM_MAX_NOTES:-8}"
BUDGET_USD="${ZOOM_MAX_BUDGET_USD:-3}"

mkdir -p "$LOG_DIR" "$ZOOM_DIR"
ts() { date '+%Y-%m-%d %H:%M:%S %Z'; }
log() { echo "[$(ts)] $*" >> "$LOG_FILE"; }

if [ ! -x "$CLAUDE" ]; then
    log "ERROR: claude CLI not found at $CLAUDE"
    exit 1
fi

PROMPT="$(/usr/bin/python3 - "$SCRIPT_DIR/zoom_ingest_prompt.md" "$ZOOM_DIR" "${1:-}" "${ZOOM_LOOKBACK_DAYS:-3}" "$MAX_NOTES" <<'PY'
import re, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

tmpl_path, zoom_dir, since_arg, lookback, max_notes = sys.argv[1:6]
if since_arg:
    since = datetime.strptime(since_arg, "%Y-%m-%d").replace(tzinfo=timezone.utc)
else:
    since = datetime.now(timezone.utc) - timedelta(days=int(lookback))
ids = []
for f in Path(zoom_dir).glob("*.md"):
    m = re.search(r"^zoom_note_id:\s*(\S+)", f.read_text(errors="ignore"), re.MULTILINE)
    if m:
        ids.append(m.group(1))
t = Path(tmpl_path).read_text()
t = t.replace("{{SINCE_UTC}}", since.strftime("%Y-%m-%dT%H:%M:%SZ"))
t = t.replace("{{EXISTING_IDS}}", ", ".join(sorted(ids)) or "(none)")
t = t.replace("{{MAX_NOTES}}", max_notes)
print(t)
PY
)"

before=$(ls "$ZOOM_DIR" | wc -l | tr -d ' ')
log "zoom ingest start (model=$MODEL, since=${1:-last ${ZOOM_LOOKBACK_DAYS:-3}d})"

cd "$VAULT" || exit 1
# Long meetings produce 100K+ char transcripts. Raise the MCP output cap so most fit inline;
# anything bigger is spilled to a tool-results file under ~/.claude/projects, which the
# agent is allowed to Read (read-only) via --add-dir.
MAX_MCP_OUTPUT_TOKENS="${MAX_MCP_OUTPUT_TOKENS:-60000}" \
"$CLAUDE" -p "$PROMPT" \
    --add-dir "$HOME/.claude/projects" \
    --model "$MODEL" \
    --permission-mode acceptEdits \
    --allowedTools "mcp__claude_ai_Zoom_for_Claude__search" \
                   "mcp__claude_ai_Zoom_for_Claude__my_notes_get_note_content" \
                   "mcp__claude_ai_Zoom_for_Claude__get_meeting_assets" \
                   "Read" "Write" "Glob" \
    --disallowedTools "Bash" "WebFetch" "WebSearch" \
    --max-budget-usd "$BUDGET_USD" \
    --no-session-persistence \
    < /dev/null \
    >> "$LOG_FILE" 2>&1
rc=$?

after=$(ls "$ZOOM_DIR" | wc -l | tr -d ' ')
log "zoom ingest done (rc=$rc, notes $before -> $after)"
exit $rc
