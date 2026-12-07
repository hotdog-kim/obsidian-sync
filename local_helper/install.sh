#!/bin/bash
# Installs the Obsidian sync helper.
#
# What this does:
#   1. Copies runtime scripts to ~/Library/Application Support/obsidian-sync/
#      (avoids macOS TCC blocks on launchd jobs running scripts in ~/Documents)
#   2. Generates the launchd plist
#   3. Loads it via launchctl (runs every 60 min while Mac is awake)
#
# Idempotent — safe to re-run. The rmapi binary is already at
# ~/Library/Application Support/obsidian-sync/bin/rmapi (installed separately).

set -euo pipefail

SOURCE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUNTIME_DIR="$HOME/Library/Application Support/obsidian-sync"
PLIST_NAME="com.hdkim.obsidian-sync.plist"
PLIST_DST="$HOME/Library/LaunchAgents/$PLIST_NAME"
LABEL="com.hdkim.obsidian-sync"

echo "==> Installing Obsidian sync helper"

# 1. Copy scripts to runtime location
mkdir -p "$RUNTIME_DIR"
cp "$SOURCE_DIR/read_calendar_today.applescript" "$RUNTIME_DIR/"
cp "$SOURCE_DIR/generate_daily_note.py" "$RUNTIME_DIR/"
cp "$SOURCE_DIR/link_people.py" "$RUNTIME_DIR/"
cp "$SOURCE_DIR/extract_drive_urls.py" "$RUNTIME_DIR/"
cp "$SOURCE_DIR/drain_drive_stubs.py" "$RUNTIME_DIR/"
cp "$SOURCE_DIR/apply_people_enrichment.py" "$RUNTIME_DIR/"
cp "$SOURCE_DIR/link_projects.py" "$RUNTIME_DIR/"
cp "$SOURCE_DIR/generate_weekly_review.py" "$RUNTIME_DIR/"
cp "$SOURCE_DIR/sync_remarkable.sh" "$RUNTIME_DIR/"
cp "$SOURCE_DIR/run_obsidian_sync.sh" "$RUNTIME_DIR/"
# Retired Zoom ingest: remove old copies so nothing can pull from Zoom.
rm -f "$RUNTIME_DIR/ingest_zoom.sh" "$RUNTIME_DIR/zoom_ingest_prompt.md"
cp "$SOURCE_DIR/ingest_granola.sh" "$RUNTIME_DIR/"
cp "$SOURCE_DIR/granola_ingest_prompt.md" "$RUNTIME_DIR/"
cp "$SOURCE_DIR/fetch_calendar.sh" "$RUNTIME_DIR/"
chmod +x "$RUNTIME_DIR"/*.sh "$RUNTIME_DIR"/*.py "$RUNTIME_DIR"/*.js
echo "  - Copied scripts to $RUNTIME_DIR"

# 1b. Build the .app wrapper. launchd-spawned bare shells cannot touch the Google Drive
# FileProvider mount on macOS Tahoe without Full Disk Access; an .app can be granted FDA.
# Grant it ONCE: System Settings → Privacy & Security → Full Disk Access → + → this .app.
# Rebuilding changes the adhoc code signature and DROPS the grant, so only build if missing.
APP_PATH="$RUNTIME_DIR/obsidian-sync.app"
APP_EXEC="$APP_PATH/Contents/MacOS/applet"
if [ -x "$APP_EXEC" ] && [ "${FORCE_REBUILD_APP:-0}" != "1" ]; then
    echo "  - Wrapper app already present: $APP_PATH (skipping rebuild, preserving FDA grant)"
else
    SCPT_TMP="$(mktemp -t obsidian-sync-wrapper).applescript"
    cat > "$SCPT_TMP" <<EOF
set scriptPath to "$RUNTIME_DIR/run_obsidian_sync.sh"
do shell script (quoted form of scriptPath)
EOF
    osacompile -o "$APP_PATH" "$SCPT_TMP"
    rm -f "$SCPT_TMP"
    echo "  - Built wrapper app: $APP_PATH — grant it Full Disk Access in System Settings"
fi

# 2. Generate plist
mkdir -p "$HOME/Library/LaunchAgents" "$HOME/Library/Logs/obsidian-sync"
if [ -f "$PLIST_DST" ] || [ -L "$PLIST_DST" ]; then
    echo "  - Unloading existing job"
    launchctl unload "$PLIST_DST" 2>/dev/null || true
    rm -f "$PLIST_DST"
fi

cat > "$PLIST_DST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>$LABEL</string>
    <key>ProgramArguments</key>
    <array>
        <string>$APP_EXEC</string>
    </array>
    <key>StartInterval</key>
    <integer>14400</integer>
    <key>RunAtLoad</key>
    <true/>
    <key>StandardOutPath</key>
    <string>$HOME/Library/Logs/obsidian-sync/stdout.log</string>
    <key>StandardErrorPath</key>
    <string>$HOME/Library/Logs/obsidian-sync/stderr.log</string>
    <key>EnvironmentVariables</key>
    <dict>
        <key>PATH</key>
        <string>/usr/bin:/bin:/usr/sbin:/sbin:/usr/local/bin:/opt/homebrew/bin</string>
    </dict>
</dict>
</plist>
EOF
echo "  - Wrote plist: $PLIST_DST"

# 3. Load launchd job
launchctl load "$PLIST_DST"
echo "  - Loaded launchd job: $LABEL (runs every 4 hours while Mac is awake, plus once on each Mac wake/login)"

echo ""
echo "==> Done. First run starts momentarily (RunAtLoad=true)."
echo ""
echo "Verify with:"
echo "  launchctl list | grep obsidian-sync"
echo "  tail -f ~/Library/Logs/obsidian-sync/sync.log"
echo ""
echo "First run gotchas:"
echo "  - Grant Full Disk Access to $APP_PATH (System Settings → Privacy & Security → Full Disk Access → + → navigate to the .app)."
echo "    Without it, every step that touches the vault in ~/Documents hangs or fails with 'Operation not permitted'."
echo "  - macOS will prompt for Calendar access — click OK."
echo "  - macOS will prompt for TickTick automation access — click OK."
echo "  - reMarkable sync is skipped until you complete one-time rmapi auth:"
echo "      $RUNTIME_DIR/bin/rmapi  (then enter code from my.remarkable.com/device/desktop/connect)"
