---
name: follow-ups
description: Audit HD's open loops from recent meetings in his Obsidian vault against TickTick — what HD promised, what others owe him, and which commitments aren't tracked anywhere yet — then optionally queue the missing ones to TickTick. Use for "what do I owe people", "who owes me what", "open loops", "follow-ups from this week", "did I miss any action items", or "draft follow-ups to <person>". Args: a window ("7d", "this week"; default 14d), a person's name to filter, "add" to queue untracked items, "draft" to draft follow-up messages.
---

# Follow-ups

## Sources

- **Meetings:** `~/Documents/HD's Vault/02 Meetings/{Zoom,Granola}/*.md` with `date` in the window.
  - `## Action items`: `- [ ] Owner: task` lines; `- [x]` means done.
  - `## Waiting on them`: `- Person: what they owe` lines.
  - `## Open questions`.
- **Daily notes:** unchecked `- [ ]` lines in `01 Daily/*.md` in the window, excluding the auto-filled `## Tasks from TickTick` section.
- **TickTick:** `~/Library/CloudStorage/GoogleDrive-hkim@healthverity.com/My Drive/Apps/ticktick-sync/state.json` (`open[]`, `completed_recent[]`). Run `bash ~/Library/Application\ Support/ticktick-sync/run_sync.sh` first if `synced_at` is more than 2h old.

## Steps

1. Collect every commitment in the window. Normalize `HD:` / `HD Kim:` items as **HD owes**, and other-owner items plus Waiting-on lines as **they owe HD**. Drop pure third-party items (A owes B, neither is HD) unless HD asked for everything.
2. Match each item against TickTick tasks by meaning, not exact text: same person and the same deliverable. Give it a status:
   - **tracked:** open in TickTick.
   - **done:** checked in the note or in `completed_recent`.
   - **untracked:** neither.
3. Flag aging items: HD-owes older than 5 days, and they-owe older than 7 days.
4. **Output**, grouped by person and oldest first:

```
## Open loops — <window>
### You owe (N, U untracked)
**Veronica Ansolabehere**
- [ ] Set up personal get-to-know time — 2026-10-13 [[source]] · ⚠ untracked
### Owed to you (N)
**Veronica Ansolabehere** — HVID paper, Identity Manager deck … (since 10-13, 1d)
### Done recently (N) — one line each
```

## `add`

1. Build items for the untracked ones in the todo-agent queue format:
   - `{"action":"add","title","notes","tags","project","deadline?"}`
   - `notes` must include `[claude-todo source-id: vault:<meeting filename>:<idx>]` and the meeting link.
   - Pick `project` from the meeting's `linked_projects`, falling back to `Work`.
   - Tags: `waiting` for they-owe items titled `Person: what they owe`; `reply` / `decide` / `prep` by the title rules in `/todo-agent`.
2. Show HD the list and get a yes.
3. Write `{"version":2,"created_at":<UTC ISO>,"source":"follow-ups-skill","items":[…]}` to `…/Apps/ticktick-sync/queue/pending_<UTC yyyymmddThhmmss>_followups.json` on the local Drive mount (direct write, then `touch`).
4. Run `bash ~/Library/Application\ Support/ticktick-sync/run_sync.sh` and report the result from `~/Library/Logs/ticktick-sync/queue.log`.

## `draft`

For each person with they-owe items (or the named person), draft a short, friendly Slack nudge listing what HD is waiting on and when it came up.
- Show the drafts in chat.
- Only if HD approves a specific one, send it with `mcp__claude_ai_Slack__slack_send_message_draft`. That creates a draft in Slack; never send directly.
