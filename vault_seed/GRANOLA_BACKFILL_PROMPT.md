# Granola meeting backfill — agent prompt

Run this once the claude.ai Granola connector is signed in
(Settings → Connectors → Granola). Launch Haiku 4.5 general-purpose agents, ONE PER WEEK-SIZED WINDOW (≤30 meetings each; a
Haiku agent runs out of context after ~40 notes because get_meetings payloads are large).
Run at most 2 agents at a time: the Granola API rate-limits bursts. Each agent must fetch
≤5 ids per get_meetings call, write those notes immediately, then foreground `sleep 25`;
on a rate-limit error sleep 90 and retry once, then 180 once, then record as failed.
After the first pass, run a GAP SWEEP per month (list_meetings → compare against existing
filenames by date+title → fetch only the missing).
Then run the local helper once (`/obsidian-sync local`) so `link_people.py` / `link_projects.py`
add `linked_people` / `linked_projects` and create any missing Person/Project stubs.

---

First read `/private/tmp/.../scratchpad/AGENT_PREAMBLE.md` (or `~/Codes/claude_code/obsidian_sync/vault_seed/AGENT_PREAMBLE.md`) and follow it.

TASK: Backfill Granola meeting notes for **<START> through <END>** into `02 Meetings/Granola/`.

Tools: ToolSearch "select:mcp__claude_ai_Granola__list_meetings,mcp__claude_ai_Granola__get_meetings". `list_meetings` with `time_range: "custom"`, `custom_start`, `custom_end` (split into 2-week windows if a call returns 100+ items; there is no pagination). Then `get_meetings` in batches of ≤10 ids.

For each meeting write `02 Meetings/Granola/YYYY-MM-DD — <Title>.md` (skip if the file exists). Frontmatter:
```
type: meeting
source: granola
granola_id: <id>
date: YYYY-MM-DD
time: HH:MM   (PT)
title: "<title>"
attendees: [<every known_participants email>]
url: https://notes.granola.ai/d/<id>
tags: [meeting, granola]
```
(Do NOT write `linked_people` / `linked_projects` — the local helper derives them from `attendees` and the body.)

Body: `# <Title>` then the Granola `summary` markdown verbatim (it already has sections like Key Takeaways / Next Steps). If the summary has no explicit `## Decisions` or `## Action items` heading, add at the end:
- `## Decisions` — bullets you can extract verbatim from the summary (or "- none recorded")
- `## Action items` — `- [ ] Owner: item` bullets extracted verbatim (or "- none recorded")
- `## Waiting on them` — commitments others made TO HD only (or "-")

Rules: copy names as Granola gives them; never invent attendees; convert the `date` field ("Sep 10, 2026 2:00 PM PDT") to ISO date + 24h time. Never use run_in_background or Monitor for pauses — foreground `sleep` only. Report written / skipped / failed with failed titles.

Final report: count per month, any skipped, any meetings without a summary.
