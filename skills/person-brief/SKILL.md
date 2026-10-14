---
name: person-brief
description: Everything HD knows about a colleague or contact, pulled from his Obsidian vault, TickTick and the HealthVerity directory — role, how they work, meeting history, commitments both ways, open questions. Use for "who is <name>", "brief me on <person>", "what's my history with <person>", or "remind me about <person>". Arg "enrich" (alone, or with a name) fills blank role/team/manager/email in People notes from the HealthVerity directory.
---

# Person brief

## Sources

- **People notes:** `~/Documents/HD's Vault/04 People/<Name>.md`.
  - Frontmatter: `email, role, team, manager, location, relationship, slack_url, aliases`.
  - Sections: `## About`, `## Working with them`, `## Open threads`.
- **Meetings:** `02 Meetings/{Zoom,Granola}/*.md`, using `linked_people`, `attendees`, and the body text.
- **Other mentions:** `grep -rl "<Name>\|<first name>" '--include=*.md'` across the vault (daily notes, `03 Inbox/Drive` `shared_by`, project notes).
- **TickTick:** `~/Library/CloudStorage/GoogleDrive-hkim@healthverity.com/My Drive/Apps/ticktick-sync/state.json`.
- **Directory:** `mcp__claude_ai_HealthVerity_Curator__find_people` (internal staff only).
- **Calendar:** `mcp__claude_ai_Google_Calendar__list_events` for the next meeting with them (next 14 days).
- **Name canonicalization:** the person table in `~/Codes/todo-agent/config/project_taxonomy.md`.
  - "Andrew"/"AK" means Andrew Kress unless Goldberg is stated.
  - "Ed" is ambiguous; ask, or show both.

## Brief

1. **Resolve the person.**
   - Exact People note, then `aliases`, then first-name match.
   - If several match, list them and stop. If none exists, still answer from meetings and the directory, and offer to create a stub from `00 System/Templates/Person.md`.
2. **Gather:**
   - Directory facts.
   - Every meeting with them (date, title, a one-line summary).
   - Unchecked `HD:` action items from those meetings and open TickTick tasks mentioning them (**HD owes**).
   - `## Waiting on them` lines and `waiting`-tagged tasks (**they owe**).
   - Open `#q` questions linking them.
   - Docs they shared.
   - Their next meeting with HD.
3. **Output:**

```
## <Name> — <role>, <team> (reports to <manager>) · <location>
**Relationship:** how HD knows them / what they do for HD (1–2 lines)
**How they work:** preferences gleaned from notes (e.g. "prefers Slack", "very full calendar — go through Cathy")
**History:** - YYYY-MM-DD [[meeting]] — one line …  (newest first, max 8; "+N more")
**You owe them:** …    **They owe you:** …
**Open questions for them:** …
**Next meeting:** <title, date> — suggest `/meeting-prep <name>`
```

Mark anything inferred rather than stated with "(inferred)". Don't write to the vault in brief mode.

## `enrich`

1. For each People note (or just the named one) with blank `role`, `team`, `manager` or `email`, call `find_people` with the name.
2. Take only a single confident match: same full name, and a HealthVerity email.
3. Fill only blank frontmatter fields and the matching `**Role:**` / `**Team:**` / `**Manager:**` / `**Email:**` body lines. Never overwrite existing values. Write `manager` as `"[[Manager Name]]"` when that person has a note.
4. Edit the files in place.
5. Report a table of name → fields filled, and list any skipped as ambiguous or not found.
