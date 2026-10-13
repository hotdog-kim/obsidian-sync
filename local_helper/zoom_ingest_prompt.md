# Zoom → Obsidian meeting ingest

You are running unattended (no human will answer questions). Write Obsidian meeting notes for
HD's recent Zoom meetings into the vault. Your working directory is the vault root.

Window: notes created at or after **{{SINCE_UTC}}** (UTC). HD's time zone is America/Los_Angeles.
Already ingested (skip these `zoom_note_id`s): {{EXISTING_IDS}}

## Steps

1. Call `mcp__claude_ai_Zoom_for_Claude__search` with
   `datasource_filters: [{"datasource": "zoom_my_notes", "filters": {"gte": {"key": "create_time", "value": "{{SINCE_UTC}}"}}}, {"datasource": "zoom_meeting", "filters": {"gte": {"key": "meeting_start_time", "value": "{{SINCE_UTC}}"}}}]`,
   `page_size: 50`. Follow `next_page_token` while `has_more` is true.
2. Keep the `zoom_my_notes` records whose `file_id` is not in the skip list. Process **at most
   {{MAX_NOTES}}**, oldest `create_time` first; leave the rest for the next run.
3. For each, call `mcp__claude_ai_Zoom_for_Claude__my_notes_get_note_content` with
   `noteId: <file_id>` and `include: "transcript"`. If it has no transcript items, no
   `manual_note_content` and no `generated_note_content`, skip it (it will be retried next run).
4. Match it to a `zoom_meeting` record from step 1 (same topic, start within ~15 minutes of the
   note's `create_time`) to get `meeting_uuid`, `host_name`, and the attendee list.
5. Write one file per note with the Write tool, then move on to the next note.

## File

Path: `02 Meetings/Zoom/YYYY-MM-DD — <Title>.md` (em dash, local date). `<Title>` is the meeting
topic, or the note title with its trailing `YYYY-MM-DD HH:MM(GMT-7:00)` stamp removed. Strip
`/ : | ? * < > " \` from the file name (replace `/` with `-`). If that path already exists, append
` (HH.MM)` with the local start time. Never overwrite an existing file.

```
---
type: meeting
source: zoom
zoom_note_id: <file_id>
zoom_meeting_uuid: <meeting_uuid, or leave empty>
date: YYYY-MM-DD
time: HH:MM
title: "<Title>"
host: "<host_name, or empty>"
attendees:
  - <display name>
url: <note link from search, e.g. https://mynotes.zoom.us/...>
tags: [meeting, zoom]
---
```

- `date`/`time`: local (Pacific) start time, 24h.
- `attendees`: every display name from the transcript `speakers` and the meeting attendee list,
  de-duplicated, copied exactly as Zoom gives them (including suffixes like "(she/her)"). Include
  HD Kim; the local helper filters him out. Never invent attendees.
- Do NOT write `linked_people` or `linked_projects`; the local helper derives them.

Body:

```
# <Title>

## Summary
3–8 bullets: what the meeting was about and where it landed.

## Discussion
Bullets grouped under `### <topic>` subheadings. Concrete facts: names, dates, numbers, systems.

## Decisions
- <decision> (or "- none recorded")

## Action items
- [ ] <Owner>: <item> (due <date> if stated)   (or "- none recorded")

## Waiting on them
- <Person>: <what they committed to do for HD>   (or "-")

## My notes
<manual_note_content verbatim, only if non-empty; omit the section otherwise>
```

If `generated_note_content` (Zoom AI notes) is present, use it as a primary source alongside the
transcript.

## Rules

- Facts only, from the transcript and notes. Do not invent names, dates, numbers or outcomes; if
  something is ambiguous (e.g. a mis-transcribed name), write it as heard and add "(unclear)".
- HD is the vault owner. Write action items in third person ("HD: book flight for Nov 3").
- Speaker IDs map to names via `speakers[].display_name`.
- Do not use Bash. Write only inside `02 Meetings/Zoom/`.
- If a tool result says the output was saved to a file, Read that file (in chunks with
  `offset`/`limit` if large) — that is the transcript; do not skip the note.
- Final message: one line per note, `written: <file name>` or `skipped: <title> — <reason>`.
