---
name: meeting-prep
description: Build a prep brief for HD's upcoming meeting(s) from his Obsidian vault, Google Calendar and TickTick — who's attending, history with them, open commitments both ways, open questions, related projects and docs, and a suggested agenda. Use when HD says "prep me for…", "meeting prep", "what's my next meeting about", "1:1 prep with <person>", or "prep tomorrow". Args: none/"next" (next meeting), "today", "tomorrow", a meeting title fragment, a person's name, or a time ("2pm"); add "save" to write the brief into the vault.
---

# Meeting prep

Produce a short, scannable brief HD can read in two minutes before walking in. Read-only unless HD passes `save`.

## Sources

- **Vault:** `~/Documents/HD's Vault/`
  - `02 Meetings/{Zoom,Granola}/YYYY-MM-DD — Title.md`: frontmatter `date, title, host, attendees, linked_people, linked_projects`; sections `## Summary`, `## Decisions`, `## Open questions`, `## Action items`, `## Waiting on them`.
  - `04 People/<Name>.md`: frontmatter `email, role, team, manager`, plus About / Working with them / Open threads.
  - `05 Projects/<Name>.md` and `05 Projects/_project_keywords.md`, which hold the 18 HealthVerity projects and their keywords.
  - `03 Inbox/Drive/*.md`: Drive docs, with frontmatter `url, owner, shared_by, shared_in, shared_on`.
  - `01 Daily/YYYY-MM-DD.md`: open questions tagged `#q` that link `[[Person]]`, from any note: `grep -rn "#q" '--include=*.md'`.
- **Calendar:** `mcp__claude_ai_Google_Calendar__list_events` (primary calendar, America/Los_Angeles). Fall back to `~/Library/Application Support/obsidian-sync/state/calendar_YYYY-MM-DD.tsv` for today.
- **TickTick:** `~/Library/CloudStorage/GoogleDrive-hkim@healthverity.com/My Drive/Apps/ticktick-sync/state.json` (`open[]` items have `name, notes, project, tags, due_date`). The tag `waiting` with a title like `Person: what they owe` means they owe HD.
- **People lookup (optional):** `mcp__claude_ai_HealthVerity_Curator__find_people` gives role, team and manager when the People note is blank.

## Steps

1. **Pick the meeting(s).**
   - List events from now through the end of tomorrow.
   - `next`: the first upcoming event with at least one other attendee.
   - `today` / `tomorrow`: every such event that day, with one compact brief each.
   - A name or title fragment: match the attendee or title; for a name with no upcoming event, prep a 1:1 with that person anyway.
   - Skip declined events, focus blocks, and events without attendees. If the match is ambiguous, list the candidates and pick the soonest.
2. **Attendees.** Map each attendee (email local-part or display name) to `04 People/`.
   - Mark domains other than `healthverity.com` as **external**.
   - For internal people with a blank role, try `find_people`, but don't write to the note unless `save`.
3. **History.**
   - Find meetings whose `linked_people` or `attendees` include the attendee, or whose title is the same recurring series, newest first.
   - Read the newest 3 in full and skim older ones' `## Summary` only.
4. **Commitments.**
   - **HD owes:** unchecked `- [ ] HD: …` lines in those meetings' `## Action items`, plus open TickTick tasks mentioning the person or that meeting.
   - **They owe:** `## Waiting on them` lines naming them, plus TickTick tasks tagged `waiting` starting with their name.
   - Cross-check against `state.json` `completed_recent` and drop anything done.
5. **Context.**
   - Projects: `linked_projects` of past meetings, plus keyword hits from `_project_keywords.md` on the event title and description.
   - Docs: Drive/Docs links in the event description, plus `03 Inbox/Drive` notes shared by attendees or matching the project.
   - Unresolved `## Open questions` and `#q` items linking the person.
6. **Write the brief** in the format below. Be terse: bullets, no filler, and cite meeting notes as `[[YYYY-MM-DD — Title]]` so HD can click through.

## Output format

```
## <Title> — <Day h:mm–h:mm> (<N> min) · <Zoom link if any>
**With:** Name (role, team) · Name (external, Company) …
**Why this meeting:** one line inferred from the title, description and history.

**Last time** ([[date — title]]): 2–3 bullets.
**You owe them:** - [ ] …          **They owe you:** - …
**Open questions to raise:** - …
**Related:** [[Project]] · doc title (link) …
**Suggested agenda:** 1. … 2. … 3. …  (unresolved items first, then new topics)
```

- **First meeting with someone:** replace "Last time" with "**Who they are:**", built from the People note, `find_people`, and how they've come up in other meetings (search the vault for their name).
- **External attendees:** add a "**Watch-outs:**" line (what not to commit to; confidentiality).

## `save`

- Append the brief(s) under `## Meeting prep` in today's daily note `01 Daily/YYYY-MM-DD.md`, creating the heading at the end if missing.
- Write the file directly, never tmp+rename, because the vault is in `~/Documents`.
- Never touch meeting notes; the Granola ingest owns them.
