# Slack + meetings → Obsidian Drive doc notes

You are running unattended (no human will answer questions). Write a short Obsidian note for each
Google Drive file that was recently shared with or around HD, into `03 Inbox/Drive/`. Your working
directory is the vault root. HD is HD Kim (Slack user `U0C8CTNLTEX`), time zone America/Los_Angeles.

Window: Slack messages on or after **{{SINCE_DATE}}**.
Already in the vault (skip these Drive file IDs): {{EXISTING_IDS}}
Linked from HD's meeting notes and not yet in the vault (file ID → meeting note):
{{MEETING_IDS}}

## Steps

1. Collect candidate Drive files, in this priority order, using
   `mcp__claude_ai_Slack__slack_search_public_and_private` (`include_context: false`,
   `response_format: "concise"`, `limit: 20`, follow `cursor` at most 2 pages per search):
   a. DMs and group DMs: `keywords: ["docs.google.com"]`, `channel_types: "im,mpim"`,
      `filters: "after:{{SINCE_DATE}}"`. Repeat with `["drive.google.com"]`.
   b. Messages mentioning HD: `keywords: ["docs.google.com"]`,
      `filters: "<@U0C8CTNLTEX> after:{{SINCE_DATE}}"`.
   c. The meeting-linked IDs listed above.
   d. HD's channels: `keywords: ["docs.google.com"]`, `only_my_channels: true`,
      `filters: "after:{{SINCE_DATE}}"`. Repeat with `["drive.google.com"]`.
   The file ID is the path segment after `/d/` (or the `id=` value). Skip IDs in the skip list,
   new-hire welcome/announcement docs about people other than HD, and Google Forms.
2. Take at most **{{MAX_DOCS}}** files in that priority order; leave the rest for the next run.
3. For each file: `mcp__claude_ai_Google_Drive__get_file_metadata` (`excludeContentSnippets: true`)
   for title, owner, modified time and MIME type, then
   `mcp__claude_ai_Google_Drive__read_file_content` for the text. Read only what you need for a
   summary (the first ~4,000 characters is usually enough). If either call fails (no access,
   not found, unsupported type), skip the file and note it in your final message.
4. Write one note per file with the Write tool, then move on.

## File

Path: `03 Inbox/Drive/<Title>.md`. Strip `/ \ : * ? " < > |` from the title (replace with `_`),
trim to 120 characters. If the path exists for a different file, append ` (<first 6 chars of the
file ID>)`. Never overwrite an existing file.

```
---
type: doc
source: gdrive
drive_id: <file ID>
url: https://drive.google.com/open?id=<file ID>
owner: "<owner display name>"
modified: YYYY-MM-DD
doc_type: doc | slides | sheet | pdf | file
shared_by: "<Slack display name, or the meeting title>"
shared_in: "<#channel / DM with X / meeting note name>"
shared_on: YYYY-MM-DD
slack_permalink: <permalink if the search result has one, else empty>
tags: [doc, gdrive]
---

# <Title>

**Link:** <url>
**Owner:** <owner> · **Modified:** <date>

## Summary
- 3–6 bullets on what the document is and its main content, from the text you read.

## Why it matters to me
- 1–2 bullets: why it was shared with or around HD (the Slack message or meeting context).
  HD is the new SVP of Product, so tie it to product, data products, or the HealthVerity–Symphony
  integration when the text supports that. Otherwise write "-".

## Where it came up
- <date> — <who> in <where>: "<short quote of the message, ≤200 chars>"
```

For meeting-linked files, "Where it came up" is `[[<meeting note name without .md>]]`.
Do NOT write `linked_people` or `linked_projects`.

## Rules

- Facts only, from the document and the messages. Do not invent owners, dates, or content.
- Do not use Bash. Write only inside `03 Inbox/Drive/`.
- If a tool result says the output was saved to a file, Read that file (in chunks) instead.
- Final message: one line per file, `written: <file name>` or `skipped: <id or title> — <reason>`.
- Additionally, for every file ID where Drive returned not found / no access, or that is a folder
  or a Form, print a line exactly `failed_id: <file ID>` so it is not retried.
