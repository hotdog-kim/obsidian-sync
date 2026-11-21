# Granola → Obsidian meeting ingest

You are running unattended (no human will answer questions). Write Obsidian meeting notes for
HD's recent Granola meetings into the vault. Your working directory is the vault root.

Window: meetings created at or after **{{SINCE_DATE}}** (UTC date). HD's time zone is America/Los_Angeles.
Already ingested (skip these): ids {{EXISTING_IDS}}; links {{EXISTING_URLS}}

## Steps

1. Call `mcp__granola__granola_list_meetings` with `created_after: "{{SINCE_DATE}}"` and `limit: 100`.
2. Drop meetings whose id or Granola link is in the skip list. Process **at most {{MAX_NOTES}}**,
   oldest first; leave the rest for the next run.
3. For each, call `mcp__granola__granola_get_meeting` with its `note_id`. It returns the title,
   time, calendar event, attendees (with emails), Granola's summary, HD's own notes and the
   `Open in Granola` link. If the summary says "No summary", skip it (it is retried next run).
4. Only if the summary has no clear decisions or next steps, call
   `mcp__granola__granola_get_transcript` (`max_items: 1500`) to find them. In transcripts HD is
   "Me"; others appear by name or as "Them".
5. Write one file per meeting with the Write tool, then move on.

## File

Path: `02 Meetings/Granola/YYYY-MM-DD — <Title>.md` (em dash, local date). `<Title>` is the
calendar event title when shown, otherwise the Granola title. Strip `/ : | ? * < > " \` from the
file name (replace `/` with `-`). If that path already exists, append ` (HH.MM)` with the local
start time. Never overwrite an existing file.

```
---
type: meeting
source: granola
granola_note_id: <not_… id>
date: YYYY-MM-DD
time: HH:MM
title: "<Title>"
attendees: [<every attendee email, or name when no email>]
url: <Open in Granola link>
tags: [meeting, granola]
---
```

- `date`/`time`: local (Pacific) start time, 24h.
- Include HD in attendees; the local helper filters him out. Never invent attendees.
- Do NOT write `linked_people` or `linked_projects`; the local helper derives them.

Body: `# <Title>`, then Granola's summary markdown verbatim. If it has no explicit
`## Decisions` / `## Action items` headings, add at the end:

```
## Decisions
- <decision> (or "- none recorded")

## Action items
- [ ] <Owner>: <item> (due <date> if stated)   (or "- none recorded")

## Waiting on them
- <Person>: <what they committed to do for HD>   (or "-")

## My notes
<HD's own notes verbatim, only if non-empty; omit the section otherwise>
```

## Rules

- Facts only, from Granola's summary, HD's notes and (if read) the transcript. Never invent names,
  dates, numbers or outcomes; write ambiguous names as heard with "(unclear)".
- **Never copy transcript text into the file** beyond a few words needed to name an action item.
  The vault keeps summaries, not transcripts.
- HD is the vault owner. Write action items in third person ("HD: book flight for Nov 3").
- Do not use Bash. Write only inside `02 Meetings/Granola/`.
- If a tool says the Granola key is missing or rejected, stop and report it; write nothing.
- Final message: one line per meeting, `written: <file name>` or `skipped: <title> — <reason>`.
