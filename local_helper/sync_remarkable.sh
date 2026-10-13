#!/bin/bash
# Sync reMarkable cloud documents to ~/Documents/HD's Vault/10 reMarkable/.
#
# Strategy:
#   1. `rmapi geta` first — gives an annotated PDF for PDFs/EPUBs we uploaded
#      and have written on. Best case for "readable in Obsidian".
#   2. If geta fails with "pagedata" error → pure handwritten notebook with no
#      source PDF. Fall back to `rmapi get` which returns the raw .rmdoc archive
#      (zip of reMarkable's binary stroke format). Not viewable as-is, but a
#      complete backup. To make these readable, render with rmrl or similar
#      (not yet integrated — point Claude at this when you need it).
#
# State: last-sync timestamp in ~/Library/Application Support/obsidian-sync/state/remarkable_last_sync
# Idempotent. Runs nightly via launchd, or on demand: bash sync_remarkable.sh

set -uo pipefail

VAULT_DIR="$HOME/Documents/HD's Vault/10 reMarkable"
RMAPI="$HOME/Library/Application Support/obsidian-sync/bin/rmapi"
STATE_DIR="$HOME/Library/Application Support/obsidian-sync/state"
LOG_DIR="$HOME/Library/Logs/obsidian-sync"
LOG_FILE="$LOG_DIR/remarkable.log"
LAST_SYNC_FILE="$STATE_DIR/remarkable_last_sync"

# Path filter: only sync work/work-related notebooks. Cloud path is matched
# case-insensitively against this ERE. To add or remove names, edit the pattern.
# Only sync notebooks whose cloud path matches this filter. Set to '.' for everything.
PATH_FILTER="${REMARKABLE_PATH_FILTER:-.}"

mkdir -p "$VAULT_DIR" "$STATE_DIR" "$LOG_DIR"

ts() { date '+%Y-%m-%d %H:%M:%S %Z'; }
log() { echo "[$(ts)] $*" | tee -a "$LOG_FILE"; }

if [ ! -x "$RMAPI" ]; then
    log "ERROR: rmapi not found at $RMAPI"
    exit 1
fi

# rmapi stores its auth token at $HOME/Library/Application Support/rmapi/rmapi.conf
# on macOS (Go's os.UserConfigDir convention). Accept legacy $HOME/.rmapi as fallback.
if [ ! -f "$HOME/Library/Application Support/rmapi/rmapi.conf" ] && [ ! -f "$HOME/.rmapi" ]; then
    log "ERROR: rmapi not authenticated. Run interactively: $RMAPI"
    log "       then visit https://my.remarkable.com/device/desktop/connect for one-time code"
    exit 2
fi

log "starting reMarkable sync → $VAULT_DIR"

cd "$VAULT_DIR" || { log "ERROR: cannot cd into $VAULT_DIR"; exit 1; }

# rmapi find emits "[d] /path" for dirs and "[f] /path" for files.
if ! cloud_list=$("$RMAPI" -ni find / 2>>"$LOG_FILE"); then
    log "ERROR: rmapi find failed"
    exit 1
fi

pulled_pdf=0
pulled_archive=0
errors=0
skipped_trash=0
skipped_filter=0

while IFS= read -r entry; do
    [ -z "$entry" ] && continue

    # Parse "[X] /path" where X is d or f
    prefix=${entry%% *}            # "[d]" or "[f]"
    cloud_path=${entry#* }         # everything after first space

    # Skip directories
    [ "$prefix" = "[d]" ] && continue
    [ "$prefix" != "[f]" ] && continue

    # Skip trash
    case "$cloud_path" in
        /trash/*) skipped_trash=$((skipped_trash + 1)); continue ;;
    esac

    # Filter to work-related work only
    if ! echo "$cloud_path" | grep -iE "$PATH_FILTER" > /dev/null; then
        skipped_filter=$((skipped_filter + 1))
        continue
    fi

    rel_path="${cloud_path#/}"
    local_dir=$(dirname "$rel_path")
    [ "$local_dir" != "." ] && mkdir -p "$local_dir"

    local_pdf="${rel_path}.pdf"
    local_archive="${rel_path}.rmdoc"

    # Skip if we already have either a PDF or an archive for this entry.
    if [ -s "$local_pdf" ] || [ -s "$local_archive" ]; then
        continue
    fi

    base=$(basename "$cloud_path")

    # Step 1: try geta (rendered PDF)
    pull_log=$("$RMAPI" -ni geta "$cloud_path" 2>&1)
    pull_status=$?

    if [ $pull_status -eq 0 ] && [ -s "$base.pdf" ]; then
        # PDF render succeeded
        if [ "$base.pdf" != "$local_pdf" ]; then
            mv "$base.pdf" "$local_pdf"
        fi
        pulled_pdf=$((pulled_pdf + 1))
        log "  pdf: $cloud_path"
        continue
    fi

    # Clean any zero-byte leftover from failed geta
    [ -f "$base.pdf" ] && [ ! -s "$base.pdf" ] && rm -f "$base.pdf"

    if ! echo "$pull_log" | grep -q "pagedata file"; then
        # Unexpected geta failure (not the "this is a notebook" signal)
        errors=$((errors + 1))
        echo "$pull_log" >> "$LOG_FILE"
        log "  ERROR (geta): $cloud_path"
        continue
    fi

    # Step 2: fall back to raw archive
    pull_log=$("$RMAPI" -ni get "$cloud_path" 2>&1)
    pull_status=$?

    if [ $pull_status -ne 0 ] || [ ! -s "$base.rmdoc" ]; then
        errors=$((errors + 1))
        echo "$pull_log" >> "$LOG_FILE"
        log "  ERROR (get): $cloud_path"
        [ -f "$base.rmdoc" ] && [ ! -s "$base.rmdoc" ] && rm -f "$base.rmdoc"
        continue
    fi

    if [ "$base.rmdoc" != "$local_archive" ]; then
        mv "$base.rmdoc" "$local_archive"
    fi
    pulled_archive=$((pulled_archive + 1))
    log "  archive: $cloud_path (handwritten — install renderer to view)"
done <<< "$cloud_list"

date -u +"%Y-%m-%dT%H:%M:%SZ" > "$LAST_SYNC_FILE"
log "done: $pulled_pdf PDFs, $pulled_archive .rmdoc archives, $skipped_filter non-work skipped, $skipped_trash trash skipped, $errors errors"
