#!/bin/bash
# Pull recent Granola meetings into 02 Meetings/Granola/ (replaces ingest_zoom.sh, 2026-11-20).
#
# Zoom transcripts are turned off. Granola's claude.ai connector is not enabled for HealthVerity,
# so this uses HD's own read-only Granola MCP server (~/tools/granola-mcp), which calls Granola's
# official API with the personal key in ~/.granola-api-key. It runs a headless `claude -p` with
# only that server's tools plus Read/Write/Glob.
#
# Dedup is by `granola_note_id:` / `granola_id:` / Granola URL in existing files; the lookback
# only bounds the listing. Usage:
#   ingest_granola.sh              # last GRANOLA_LOOKBACK_DAYS (default 3)
#   ingest_granola.sh 2026-11-01   # backfill from a date (repeat until nothing new is written)

set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VAULT="$HOME/Documents/HD's Vault"
OUT_DIR="$VAULT/02 Meetings/Granola"
LOG_DIR="$HOME/Library/Logs/obsidian-sync"
LOG_FILE="$LOG_DIR/granola.log"
CLAUDE="${CLAUDE_BIN:-$HOME/.local/bin/claude}"
MODEL="${GRANOLA_INGEST_MODEL:-sonnet}"
MAX_NOTES="${GRANOLA_MAX_NOTES:-8}"
BUDGET_USD="${GRANOLA_MAX_BUDGET_USD:-3}"
GRANOLA_DIR="${GRANOLA_MCP_DIR:-$HOME/tools/granola-mcp}"
NODE_BIN="$GRANOLA_DIR/bin/node"
command -v node >/dev/null 2>&1 && [ ! -x "$NODE_BIN" ] && NODE_BIN="$(command -v node)"

mkdir -p "$LOG_DIR" "$OUT_DIR"
ts() { date '+%Y-%m-%d %H:%M:%S %Z'; }
log() { echo "[$(ts)] $*" >> "$LOG_FILE"; }

if [ ! -x "$CLAUDE" ]; then log "ERROR: claude CLI not found at $CLAUDE"; exit 1; fi
if [ ! -x "$NODE_BIN" ] || [ ! -f "$GRANOLA_DIR/server/index.js" ]; then
    log "ERROR: Granola MCP server not found under $GRANOLA_DIR"; exit 1
fi
if [ ! -s "$HOME/.granola-api-key" ] && [ -z "${GRANOLA_API_KEY:-}" ]; then
    log "ERROR: no Granola key (~/.granola-api-key)"; exit 1
fi

MCP_CONFIG="$(/usr/bin/python3 -c 'import json,sys; print(json.dumps({"mcpServers":{"granola":{"command":sys.argv[1],"args":[sys.argv[2]]}}}))' "$NODE_BIN" "$GRANOLA_DIR/server/index.js")"

PROMPT="$(/usr/bin/python3 - "$SCRIPT_DIR/granola_ingest_prompt.md" "$OUT_DIR" "${1:-}" "${GRANOLA_LOOKBACK_DAYS:-3}" "$MAX_NOTES" <<'PY'
import re, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

tmpl_path, out_dir, since_arg, lookback, max_notes = sys.argv[1:6]
since = since_arg or (datetime.now(timezone.utc) - timedelta(days=int(lookback))).strftime("%Y-%m-%d")
ids, urls = set(), set()
for f in Path(out_dir).glob("*.md"):
    head = f.read_text(errors="ignore")[:2000]
    for key in ("granola_note_id", "granola_id"):
        m = re.search(rf"^{key}:\s*(\S+)", head, re.MULTILINE)
        if m: ids.add(m.group(1))
    m = re.search(r"^url:\s*(\S+)", head, re.MULTILINE)
    if m and "granola" in m.group(1): urls.add(m.group(1))
t = Path(tmpl_path).read_text()
t = t.replace("{{SINCE_DATE}}", since)
t = t.replace("{{EXISTING_IDS}}", ", ".join(sorted(ids)) or "(none)")
t = t.replace("{{EXISTING_URLS}}", ", ".join(sorted(urls)) or "(none)")
t = t.replace("{{MAX_NOTES}}", max_notes)
print(t)
PY
)"

before=$(ls "$OUT_DIR" | wc -l | tr -d ' ')
log "granola ingest start (model=$MODEL, since=${1:-last ${GRANOLA_LOOKBACK_DAYS:-3}d})"

cd "$VAULT" || exit 1
"$CLAUDE" -p "$PROMPT" \
    --mcp-config "$MCP_CONFIG" \
    --strict-mcp-config \
    --model "$MODEL" \
    --permission-mode acceptEdits \
    --allowedTools "mcp__granola__granola_list_meetings" \
                   "mcp__granola__granola_get_meeting" \
                   "mcp__granola__granola_get_transcript" \
                   "mcp__granola__granola_check_connection" \
                   "Read" "Write" "Glob" \
    --disallowedTools "Bash" "WebFetch" "WebSearch" \
    --max-budget-usd "$BUDGET_USD" \
    --no-session-persistence \
    < /dev/null \
    >> "$LOG_FILE" 2>&1
rc=$?

after=$(ls "$OUT_DIR" | wc -l | tr -d ' ')
log "granola ingest done (rc=$rc, notes $before -> $after)"
exit $rc
