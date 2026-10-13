---
description: Force an immediate refresh of HD's Obsidian vault (~/Documents/HD's Vault/). A local launchd helper runs every 4 hours and pulls Zoom meeting notes, Drive docs shared in Slack, daily notes, people/project links and the weekly review. Invoke this skill when HD wants to bypass that wait — e.g., right after a Zoom meeting ended or a doc was shared in Slack. Args: none or "local" (run the full pipeline now), "zoom" (meetings only), "docs" (Slack/Drive docs only), "status" (show last-run info without triggering anything).
---

# /obsidian-sync

Force an on-demand refresh of HD's Obsidian vault pipelines.

## Background — one local pipeline

**Local launchd job** `com.hdkim.obsidian-sync` (every 4 hours, plus at login/wake). Each tick runs, in order:

1. `ingest_zoom.sh` — headless `claude -p` + the claude.ai "Zoom for Claude" connector → new Zoom My Notes transcripts summarized into `02 Meetings/Zoom/` (≤8 per run, dedup by `zoom_note_id`).
2. `generate_daily_note.py`, `link_people.py`, `link_projects.py` (keywords in `05 Projects/_project_keywords.md`).
3. `extract_drive_urls.py` — Drive links in meeting notes → `state/meeting_drive_urls.json`.
4. `ingest_drive_docs.sh` — headless `claude -p` + Slack and Google Drive connectors → a doc note in `03 Inbox/Drive/` for each Drive file shared in HD's DMs, mentions, channels, or meetings (≤10 per run, dedup by `drive_id`; unreadable IDs remembered in `state/drive_failed_ids.txt`).
5. `generate_weekly_review.py` (Fri pm–Sun), and `sync_remarkable.sh` after 8pm (inactive: rmapi not installed).

Source: `~/Codes/obsidian-sync/local_helper/` (git repo). Runtime: `~/Library/Application Support/obsidian-sync/`. Logs: `~/Library/Logs/obsidian-sync/` — `sync.log`, `zoom.log`, `drive_docs.log`, `daily.log`, `link_people.log`, `link_projects.log`, `weekly_review.log`.

There is no cloud routine on this machine and nothing is written to Google Drive. Granola is not used: HealthVerity's claude.ai workspace does not offer the Granola connector.

## How to handle the argument

### `/obsidian-sync` or `/obsidian-sync local`

1. `launchctl kickstart -k gui/$(id -u)/com.hdkim.obsidian-sync`
2. Wait until `pgrep -f run_obsidian_sync` returns nothing (the two Claude steps take ~1–3 min each). Use a foreground `until ! pgrep -f run_obsidian_sync; do sleep 5; done` with a 10-minute timeout.
3. Report from the logs: notes written by `zoom.log` and `drive_docs.log` since the kickstart (the `written:`/`skipped:` lines), plus any `WARN` lines in the tail of `sync.log`.

### `/obsidian-sync zoom` / `/obsidian-sync docs`

Run just that step directly: `~/Library/Application\ Support/obsidian-sync/ingest_zoom.sh` or `.../ingest_drive_docs.sh`. For a backfill, pass a start date (`ingest_zoom.sh 2026-10-01`) and repeat until a run writes nothing new. Then run `link_people.py` and `link_projects.py` from the runtime dir so new meetings get links.

### `/obsidian-sync status`

Don't trigger anything. Report: last `tick` in `sync.log`; last start/done lines of `zoom.log` and `drive_docs.log`; counts of files in `02 Meetings/Zoom/` and `03 Inbox/Drive/`; whether the job is loaded (`launchctl list | grep obsidian-sync`).

## What not to do

- Don't re-implement the sync logic here — trigger the scripts.
- Don't reduce the launchd `StartInterval`; this skill is the escape hatch.
- Don't re-run `install.sh` with `FORCE_REBUILD_APP=1` — rebuilding `obsidian-sync.app` drops its Full Disk Access grant. To ship script changes, re-run plain `install.sh` (it skips the app) or copy files into the runtime dir.

## Common failure modes

- **Tick starts but nothing happens / hangs on the first step.** `obsidian-sync.app` lost Full Disk Access (the vault is in ~/Documents, which macOS protects). Re-grant it in System Settings → Privacy & Security → Full Disk Access.
- **`zoom.log` / `drive_docs.log` show auth errors.** A claude.ai connector needs re-authentication: run `/mcp` and reconnect Zoom for Claude, Slack, or Google Drive.
- **`claude` not found.** The scripts call `~/.local/bin/claude`; set `CLAUDE_BIN` in the plist if it moved.
- **Calendar section empty in the daily note.** Calendar.app must be running and subscribed to HD's Google Calendar.
