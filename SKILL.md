---
description: Force an immediate refresh of HD's Obsidian vault (~/Documents/HD's Vault/). A local launchd helper (every 4h) pulls Granola meeting notes, Google Calendar into the daily note, people/project links and the weekly review, and drains Drive-doc stubs; a cloud routine "Obsidian Ingestion" (every 3h) finds Drive docs shared in Slack/meetings and writes those stubs to Drive. Invoke when HD wants to bypass the wait — e.g., right after a Zoom meeting or a doc shared in Slack. Args: none/"both" (cloud + local), "local", "cloud", "zoom", "status".
---

# /obsidian-sync

Force an on-demand refresh of HD's Obsidian vault pipelines.

## Background — two pipelines

1. **Local launchd job** `com.hdkim.obsidian-sync` (every 4 hours, plus at login/wake). Each tick runs, in order:
   1. `ingest_granola.sh` — headless `claude -p` + HD's local Granola MCP server (`~/tools/granola-mcp`, key in `~/.granola-api-key`) → new Granola meetings summarized into `02 Meetings/Granola/` (≤8 per run, dedup by `granola_note_id`/Granola URL). Zoom transcripts were turned off on 2026-11-20; `02 Meetings/Zoom/` keeps the older notes.
   2. `fetch_calendar.sh` — once per day, before the daily note: headless `claude -p` (Haiku) + Google Calendar connector → `state/calendar_YYYY-MM-DD.tsv`. (Calendar.app has no Google account on this Mac; it is only the fallback.)
   3. `generate_daily_note.py`, `link_people.py`, `link_projects.py` (keywords in `05 Projects/_project_keywords.md`).
   4. `extract_drive_urls.py` — Drive links in meeting notes → `Apps/obsidian-sync/meeting_drive_urls.json` on Drive.
   5. `drain_drive_stubs.py` — stubs in `Apps/obsidian-sync/stubs/` → `03 Inbox/Drive/`, then moves each stub to `processed/` (skips docs whose `drive_id` is already in the vault).
   6. `generate_weekly_review.py` (Fri pm–Sun); `sync_remarkable.sh` after 8pm (inactive: rmapi not installed).
2. **Cloud routine** `Obsidian Ingestion` (trigger ID `trig_01XmfF4ZSqCVLajwGjZcCK5M`, cron `13 */3 * * *` UTC, Sonnet, Slack + Google Drive connectors). Searches Slack (DMs, mentions of HD, HD's channels; last 2 days) and `meeting_drive_urls.json` for Drive files, and writes `<file ID>.md` stubs to `Apps/obsidian-sync/stubs/` (≤15 per run). Dedup: file IDs already in `stubs/`, `processed/` or `skipped/`; unreadable files get a `skipped/<file ID>.txt` marker. Prompt source: `~/Codes/obsidian-sync/cloud_routine/obsidian_ingestion_prompt.md` (edit there, then `RemoteTrigger update`).

Drive folder IDs: `Apps/obsidian-sync` 1UYjl8Q4eWKea5Vd6P0YFC969LMQe9zFY · `stubs` 1x9qMX_Z222FOwv4aNJN8EmBGAnNwiSPV · `processed` 1in-yF9FSNhhds5zUN3EXFPif3L-3UydN · `skipped` 1Ihd_1VMNSkGgVs9R7P7nXf1mVrhx9Ar1.

Source: `~/Codes/obsidian-sync/` (git repo). Runtime: `~/Library/Application Support/obsidian-sync/`. Logs: `~/Library/Logs/obsidian-sync/` — `sync.log`, `granola.log`, `calendar.log`, `drain_drive_stubs.log`, `daily.log`, `link_people.log`, `link_projects.log`, `weekly_review.log`. Granola is not used: HealthVerity's claude.ai workspace does not offer the Granola connector.

## How to handle the argument

### `/obsidian-sync` or `/obsidian-sync both`

1. Trigger the cloud routine: `RemoteTrigger` action `run`, trigger_id `trig_01XmfF4ZSqCVLajwGjZcCK5M` (load with `ToolSearch select:RemoteTrigger`; don't use curl).
2. Kickstart local: `launchctl kickstart -k gui/$(id -u)/com.hdkim.obsidian-sync`, then wait until `pgrep -f run_obsidian_sync` returns nothing (foreground `until ! pgrep -f run_obsidian_sync; do sleep 5; done`, 10-minute timeout).
3. The cloud run takes ~1–2 min and its stubs need Drive Desktop to sync down, so they usually land on the *next* local tick. Check the run with `RemoteTrigger list_runs` → `get_run_log`; once it has finished and written stubs, run `/obsidian-sync local` to drain them now.
4. Report: `written:`/`skipped:` lines from `granola.log`, `drained:` lines from `drain_drive_stubs.log`, `WARN` lines in the tail of `sync.log`, and the routine link `https://claude.ai/code/routines/trig_01XmfF4ZSqCVLajwGjZcCK5M`.

### `/obsidian-sync local` — steps 2 and 4 only (skip the cloud routine).

### `/obsidian-sync cloud` — step 1 only; give the routine link and remind HD the stubs arrive on the next local tick (or `/obsidian-sync local` after the run finishes).

### `/obsidian-sync granola`

Run `~/Library/Application\ Support/obsidian-sync/ingest_granola.sh` directly. For a backfill pass a start date (`ingest_granola.sh 2026-11-20`) and repeat until nothing new is written. Then run `link_people.py` and `link_projects.py` from the runtime dir.

### `/obsidian-sync status`

Don't trigger anything. Report: last `tick` in `sync.log`; last start/done of `granola.log` and `calendar.log`; routine `last_fired_at` / `next_run_at` from `RemoteTrigger get`; number of files waiting in `Apps/obsidian-sync/stubs/` (`ls ~/Library/CloudStorage/GoogleDrive-hkim@healthverity.com/My\ Drive/Apps/obsidian-sync/stubs | wc -l`); counts in `02 Meetings/Zoom/` and `03 Inbox/Drive/`; whether the job is loaded (`launchctl list | grep obsidian-sync`).

## What not to do

- Don't re-implement the sync logic here — trigger the scripts and the routine.
- Don't reduce the launchd `StartInterval` or the routine cadence; this skill is the escape hatch.
- Don't re-run `install.sh` with `FORCE_REBUILD_APP=1` — rebuilding `obsidian-sync.app` drops its Full Disk Access grant. Plain `install.sh` skips the app.
- Don't write Drive files via tmp+rename — FileProvider rejects the rename. Write directly, then `touch`.

## Common failure modes

- **Tick starts but hangs / nothing in logs.** `obsidian-sync.app` lost Full Disk Access (the vault is in ~/Documents). Re-grant in System Settings → Privacy & Security → Full Disk Access.
- **`Resource deadlock avoided` / "Drive queue folder not reachable".** Google Drive Desktop isn't running or `Apps/obsidian-sync/` hasn't synced. Open Google Drive and retry.
- **`drain_drive_stubs` says "cannot read … Drive may still be syncing".** Normal right after a routine run; the next tick picks it up.
- **Errors in `granola.log`** (key missing or rejected): re-save the key with `pbpaste > ~/.granola-api-key`.
- **Auth errors in `calendar.log`, or the routine log.** A claude.ai connector needs reconnecting: `/mcp` locally, or https://claude.ai/customize/connectors for the routine.
- **Routine ran but no stubs.** Normal when no new Drive links appeared — check its report via `get_run_log`.
