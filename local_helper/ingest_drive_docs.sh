#!/bin/bash
# Write a doc note into 03 Inbox/Drive/ for each Google Drive file recently shared with HD in
# Slack (DMs, mentions, his channels) or linked from his meeting notes.
#
# Replaces the old "Obsidian Ingestion" cloud routine + Drive stubs/ folder + drain step:
# like ingest_zoom.sh, it runs a headless `claude -p` with the claude.ai Slack and Google Drive
# connectors (read-only tools) and writes straight into the vault.
#
# Dedup is by `drive_id:` frontmatter. Usage:
#   ingest_drive_docs.sh               # Slack messages from the last DRIVE_LOOKBACK_DAYS (default 2)
#   ingest_drive_docs.sh 2026-10-01    # backfill from a date (repeat until nothing new is written)

set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VAULT="$HOME/Documents/HD's Vault"
DOCS_DIR="$VAULT/03 Inbox/Drive"
STATE_DIR="$HOME/Library/Application Support/obsidian-sync/state"
MANIFEST="$STATE_DIR/meeting_drive_urls.json"
# IDs Drive could not open (no access / folder / form) — skipped on later runs.
FAILED_IDS="$STATE_DIR/drive_failed_ids.txt"
LOG_DIR="$HOME/Library/Logs/obsidian-sync"
LOG_FILE="$LOG_DIR/drive_docs.log"
CLAUDE="${CLAUDE_BIN:-$HOME/.local/bin/claude}"
MODEL="${DRIVE_INGEST_MODEL:-sonnet}"
MAX_DOCS="${DRIVE_MAX_DOCS:-10}"
BUDGET_USD="${DRIVE_MAX_BUDGET_USD:-3}"

mkdir -p "$LOG_DIR" "$DOCS_DIR" "$STATE_DIR"
touch "$FAILED_IDS"
ts() { date '+%Y-%m-%d %H:%M:%S %Z'; }
log() { echo "[$(ts)] $*" >> "$LOG_FILE"; }

if [ ! -x "$CLAUDE" ]; then
    log "ERROR: claude CLI not found at $CLAUDE"
    exit 1
fi

PROMPT="$(/usr/bin/python3 - "$SCRIPT_DIR/drive_docs_prompt.md" "$DOCS_DIR" "$MANIFEST" "$FAILED_IDS" "${1:-}" "${DRIVE_LOOKBACK_DAYS:-2}" "$MAX_DOCS" <<'PY'
import json, re, sys
from datetime import date, timedelta
from pathlib import Path

tmpl_path, docs_dir, manifest, failed, since_arg, lookback, max_docs = sys.argv[1:8]
since = since_arg or (date.today() - timedelta(days=int(lookback))).isoformat()
ids = set()
for f in Path(docs_dir).glob("*.md"):
    m = re.search(r"^drive_id:\s*(\S+)", f.read_text(errors="ignore"), re.MULTILINE)
    if m:
        ids.add(m.group(1))
ids |= {l.strip() for l in Path(failed).read_text().splitlines() if l.strip()}
meeting = []
try:
    for e in json.loads(Path(manifest).read_text()).get("urls", []):
        if e["file_id"] not in ids:
            src = Path(e["sources"][0]["file"]).stem if e.get("sources") else "?"
            meeting.append(f"- {e['file_id']} → {src}")
except (OSError, ValueError, KeyError):
    pass
t = Path(tmpl_path).read_text()
t = t.replace("{{SINCE_DATE}}", since)
t = t.replace("{{EXISTING_IDS}}", ", ".join(sorted(ids)) or "(none)")
t = t.replace("{{MEETING_IDS}}", "\n".join(meeting) or "(none)")
t = t.replace("{{MAX_DOCS}}", max_docs)
print(t)
PY
)"

before=$(ls "$DOCS_DIR" | wc -l | tr -d ' ')
log "drive docs ingest start (model=$MODEL, since=${1:-last ${DRIVE_LOOKBACK_DAYS:-2}d})"

cd "$VAULT" || exit 1
# Large doc/search results can be spilled to a tool-results file under ~/.claude/projects;
# the agent may Read those (read-only) via --add-dir.
MAX_MCP_OUTPUT_TOKENS="${MAX_MCP_OUTPUT_TOKENS:-40000}" \
"$CLAUDE" -p "$PROMPT" \
    --add-dir "$HOME/.claude/projects" \
    --model "$MODEL" \
    --permission-mode acceptEdits \
    --allowedTools "mcp__claude_ai_Slack__slack_search_public_and_private" \
                   "mcp__claude_ai_Google_Drive__get_file_metadata" \
                   "mcp__claude_ai_Google_Drive__read_file_content" \
                   "Read" "Write" "Glob" \
    --disallowedTools "Bash" "WebFetch" "WebSearch" \
    --max-budget-usd "$BUDGET_USD" \
    --no-session-persistence \
    < /dev/null \
    > "$STATE_DIR/drive_docs_last_run.txt" 2>&1
rc=$?
cat "$STATE_DIR/drive_docs_last_run.txt" >> "$LOG_FILE"
grep -oE '^failed_id: *[A-Za-z0-9_-]+' "$STATE_DIR/drive_docs_last_run.txt" \
    | sed 's/^failed_id: *//' >> "$FAILED_IDS"

# Belt and braces: the model occasionally leaves characters in file names that break wikilinks.
/usr/bin/python3 - "$DOCS_DIR" >> "$LOG_FILE" <<'PY'
import sys
from pathlib import Path
BAD = set('\\/:*?"<>|#^[]')
for f in Path(sys.argv[1]).glob("*.md"):
    clean = "".join("_" if c in BAD else c for c in f.stem)
    if clean != f.stem and not (f.parent / (clean + ".md")).exists():
        f.rename(f.parent / (clean + ".md"))
        print("renamed: %s -> %s.md" % (f.name, clean))
PY

after=$(ls "$DOCS_DIR" | wc -l | tr -d ' ')
log "drive docs ingest done (rc=$rc, notes $before -> $after)"
exit $rc
