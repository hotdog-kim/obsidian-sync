---
description: Force an immediate refresh of HD's Obsidian vault (~/Documents/HD's Vault/). The vault has both a local launchd helper and a cloud routine ("Obsidian Ingestion") that normally run every 3–4 hours. Invoke this skill when HD wants to bypass that wait — e.g., right after a Zoom meeting ended, or right after a doc was shared in Slack. With no arg, triggers both local and cloud refreshes. Args: "local" (kickstart launchd only), "cloud" (run cloud routine only), "status" (show last-run timestamps without triggering anything).
---

# /obsidian-sync

Force an on-demand refresh of HD's Obsidian vault pipelines.

## Background — the pipelines you can trigger

1. **Local launchd job** `com.hdkim.obsidian-sync` (every 4 hours). Each tick runs, in order: `ingest_zoom.sh` (headless `claude -p` + the claude.ai "Zoom for Claude" connector → new Zoom My Notes transcripts summarized into `02 Meetings/Zoom/`), `generate_daily_note.py`, `link_people.py`, `link_projects.py`, `extract_drive_urls.py`, `drain_drive_stubs.py`, `generate_weekly_review.py`, and (after 8pm local, once/day) `sync_remarkable.sh`. Source: `~/Codes/obsidian-sync/local_helper/`. Runtime: `~/Library/Application Support/obsidian-sync/`. Logs: `~/Library/Logs/obsidian-sync/` (`zoom.log` for the meeting ingest).
2. **Cloud routine** `Obsidian Ingestion` — **not set up on this machine yet** (trigger ID `__OBSIDIAN_TRIGGER_ID__` is still a placeholder). It scanned Slack for Drive doc URLs and wrote stubs to `Apps/obsidian-sync/stubs/` on Drive. Until it exists, treat `both` as `local` and tell HD the cloud half is skipped.

Granola is not used here: HealthVerity's claude.ai workspace does not offer the Granola connector. Meetings come from Zoom My Notes (attendee-side transcripts); the meetings have no cloud recordings or AI summaries.

Zoom backfill for a range: `~/Library/Application\ Support/obsidian-sync/ingest_zoom.sh 2026-10-01` (processes up to 8 notes per call, dedups by `zoom_note_id`; repeat until nothing new is written).

## How to handle the argument

Parse the arg (default: empty → "both").

### `/obsidian-sync` or `/obsidian-sync both`

Trigger both pipelines, then wait for completion and report.

1. Kickstart the local launchd job:
   ```bash
   launchctl kickstart -k gui/$(id -u)/com.hdkim.obsidian-sync
   ```

2. In parallel, trigger the cloud routine. Use the `RemoteTrigger` tool with action=`run` and trigger_id=`__OBSIDIAN_TRIGGER_ID__`. (Don't use `curl` — RemoteTrigger has the OAuth token built in.) Load the tool first if needed: `ToolSearch query="select:RemoteTrigger"`.

3. Poll for local completion: wait until `pgrep -f run_obsidian_sync` returns nothing (the Zoom step can take 1–3 min). Use Bash with `run_in_background: true` for the wait, or a tight `until ! pgrep -f ...; do sleep 3; done` loop with timeout.

4. Tail the recent logs to confirm what happened. Show the last ~20 lines of `~/Library/Logs/obsidian-sync/sync.log`. If there's a `zoom.log`, `daily.log`, `link_people.log`, `link_projects.log`, `extract_drive_urls.log`, `drain_drive_stubs.log`, or `weekly_review.log` with new entries since the kickstart, show their tails too.

5. For the cloud routine, link the user to the run history: `https://claude.ai/code/routines/__OBSIDIAN_TRIGGER_ID__` — its result writes to `Apps/obsidian-sync/stubs/`, which is picked up on the *next* local tick. So if the user wants the cloud-discovered Drive docs in their vault immediately, they may need to invoke `/obsidian-sync local` once the cloud routine has completed (typically <2 min).

6. Confirm to the user: "✅ Local helper kicked. Cloud routine triggered (will write stubs to Drive in ~2 min; run `/obsidian-sync local` after to pull them into the vault)."

### `/obsidian-sync local`

Skip the cloud routine. Just kickstart launchd + wait + tail logs. Use this after the cloud routine has finished (it shows up in its run history at claude.ai/code/routines), or when only doing meeting/people/project backfill work that doesn't depend on the cloud.

### `/obsidian-sync cloud`

Skip launchd. Just trigger the cloud routine via `RemoteTrigger run`. Tell the user the routine's URL so they can watch its progress, and remind them they'll need to invoke `/obsidian-sync local` (or wait up to 4h) for the new stubs to appear in the vault.

### `/obsidian-sync status`

Don't trigger anything. Just report:

- Last local tick (from the latest `[ts]` entry in `~/Library/Logs/obsidian-sync/sync.log`).
- Last cloud routine run (from `RemoteTrigger get trigger_id=__OBSIDIAN_TRIGGER_ID__` → `last_fired_at` field).
- Next scheduled cloud run (`next_run_at` from the same get response).
- Count of stubs currently waiting in `Apps/obsidian-sync/stubs/` (`ls ~/Library/CloudStorage/GoogleDrive-hkim@healthverity.com/My\ Drive/Apps/obsidian-sync/stubs/ | wc -l`).
- Count of files in `03 Inbox/Drive/` (so the user can see if anything's been freshly drained).

Format as a short status block.

## What not to do

- Don't re-implement the sync logic in this skill — the scripts already exist. Just trigger them.
- Don't run the scripts directly (`python3 .../generate_daily_note.py`) — go through launchctl so the job's environment, logging, and idempotency contract are preserved.
- Don't reduce the launchd `StartInterval` to "fix" needing this skill. The whole point of cutting the background cadence to 4 hours is to keep things quiet; this skill is the escape hatch.
- Don't try to query/edit `state.json` for cloud-routine state — state is filename-based in `stubs/` + `processed/`, not a mutable file.

## Common failure modes

- **launchctl kickstart returns immediately but nothing happens in logs.** Check `launchctl list | grep obsidian-sync` — if it's not listed, the plist isn't loaded. Re-run `bash ~/Codes/obsidian-sync/local_helper/install.sh`.
- **Calendar.app section in the daily note is empty after sync.** Calendar.app needs to be running AND subscribed to HD's Google Calendar. Either open Calendar.app first or accept that the next tick will fill it in.
- **Cloud routine triggered but nothing in `stubs/` afterward.** This is normal if no new Drive URLs appeared in Slack since the last run — the routine dedups against existing stub filenames. To verify it ran, check `last_fired_at` via `RemoteTrigger get`.
- **`drain_drive_stubs.py` says "WARN: cannot read ... Drive may still be syncing".** Google Drive Desktop is in the middle of syncing the cloud-routine output down. Re-run `/obsidian-sync local` in a minute.
