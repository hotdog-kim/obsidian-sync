#!/usr/bin/env python3
"""Seed HD's Obsidian vault: folders, templates, dashboards, config.

Idempotent: never overwrites a file that already exists (so user edits survive),
except files under 00 System/Dashboards which are regenerated each run.

Usage: python3 seed_vault.py [--vault "/path/to/vault"]
"""
import argparse
import json
import sys
from pathlib import Path

DEFAULT_VAULT = Path.home() / "Vaults" / "HD's Vault"

FOLDERS = [
    "00 System/Templates",
    "00 System/Dashboards",
    "00 System/Attachments",
    "01 Daily",
    "01 Daily/Weekly",
    "01 Daily/Monthly",
    "02 Meetings/Granola",
    "02 Meetings/Zoom",
    "02 Meetings/Manual",
    "03 Inbox/Slack",
    "03 Inbox/Email",
    "03 Inbox/Drive",
    "03 Inbox/Clippings",
    "03 Inbox/Confluence",
    "03 Inbox/Linear",
    "04 People",
    "04 People/Personal",
    "05 Projects",
    "06 Areas/Team & Org",
    "06 Areas/Customers",
    "06 Areas/Data Sources",
    "06 Areas/OKRs & Roadmap",
    "06 Areas/Hiring",
    "07 Decisions",
    "08 Knowledge/Data Platform",
    "08 Knowledge/Runbooks",
    "08 Knowledge/Learnings",
    "08 Knowledge/Glossary",
    "08 Knowledge/Industry",
    "09 Personal/Health",
    "09 Personal/Family",
    "09 Personal/Finance",
    "09 Personal/Home",
    "09 Personal/Travel",
    "09 Personal/Learning",
    "09 Personal/Reading",
    "09 Personal/Ideas",
    "09 Personal/Goals & Reviews",
    "10 reMarkable",
    "11 Archive",
]

# ---------------------------------------------------------------------------
# Templates (Obsidian core Templates syntax: {{date}}, {{title}}, {{time}})
# ---------------------------------------------------------------------------
TEMPLATES = {
"Daily Note.md": """---
type: daily
date: {{date}}
tags: [daily]
---

# {{date}}

## Calendar
<!-- Auto-filled by daily-note-generator each morning. Edit freely. -->

## Tasks from Things
<!-- Auto-filled with today's open Things items. Check off in Things, not here. -->

## Focus
- #1 thing today:

## Notes
-

## Meetings today
```dataview
LIST
FROM "02 Meetings"
WHERE date = date("{{date}}")
SORT file.name ASC
```

## Captured today
```dataview
LIST
FROM "03 Inbox" OR "07 Decisions" OR "08 Knowledge"
WHERE file.cday = date("{{date}}")
```

## End of day
- Win:
- Friction:
- Tomorrow's #1:
""",

"Weekly Review.md": """---
type: weekly
week: {{title}}
week_start:
week_end:
tags: [weekly]
---

# {{title}} Weekly Review

## What happened
-

## Meetings this week
```dataview
TABLE WITHOUT ID file.link AS Meeting, date AS Date, linked_projects AS Projects
FROM "02 Meetings"
WHERE date >= date(this.week_start) AND date <= date(this.week_end)
SORT date ASC
```

## Decisions made
```dataview
LIST
FROM "07 Decisions"
WHERE date >= date(this.week_start) AND date <= date(this.week_end)
```

## Wins
-

## Friction / risks
-

## Next week's #1
-
""",

"Monthly Review.md": """---
type: monthly
month: {{title}}
tags: [monthly]
---

# {{title}} Monthly Review

## Headline
-

## By project
-

## People
-

## Decisions
-

## Personal
-

## Carry forward
-
""",

"Meeting.md": """---
type: meeting
date: {{date}}
source: manual
attendees: []
linked_people: []
linked_projects: []
url:
tags: [meeting]
---

# {{title}}

## Summary
-

## Decisions
-

## Action items
- [ ]

## Notes
-
""",

"1-on-1.md": """---
type: meeting
subtype: 1on1
date: {{date}}
source: manual
attendees: []
linked_people: []
linked_projects: []
tags: [meeting, 1on1]
---

# 1:1 — {{title}}

## Their agenda
-

## My agenda
-

## Growth / career
-

## Decisions
-

## Action items
- [ ]

## Waiting on them
-
""",

"Person.md": """---
type: person
email:
role:
team:
manager:
location:
relationship:
slack_url:
aliases: []
tags: [person]
---

# Person Name

**Role:**
**Team:**
**Manager:**
**Email:**
**Slack:**

## About
-

## Working with them
-

## Open threads
-

## Recent meetings
```dataview
TABLE WITHOUT ID file.link AS Meeting, date AS Date
FROM "02 Meetings"
WHERE contains(linked_people, this.file.link)
SORT date DESC
LIMIT 15
```

## Mentioned in
```dataview
LIST
FROM "03 Inbox" OR "07 Decisions" OR "05 Projects"
WHERE contains(file.outlinks, this.file.link)
SORT file.mtime DESC
LIMIT 15
```
""",

"Project.md": """---
type: project
status: active
area:
owner: HD
things_project:
started:
keywords: []
tags: [project]
---

# Project Name

## Why it matters
-

## Current status
-

## Timeline
| Date | Milestone |
|---|---|
| | |

## Key decisions
```dataview
TABLE WITHOUT ID file.link AS Decision, date AS Date, status AS Status
FROM "07 Decisions"
WHERE contains(project, this.file.link)
SORT date DESC
```

## Open questions
-

## People
-

## Key links
-

## Related meetings
```dataview
TABLE WITHOUT ID file.link AS Meeting, date AS Date
FROM "02 Meetings"
WHERE contains(linked_projects, this.file.link)
SORT date DESC
LIMIT 20
```

## Related docs & threads
```dataview
LIST
FROM "03 Inbox"
WHERE contains(linked_projects, this.file.link)
SORT file.mtime DESC
LIMIT 20
```
""",

"Decision.md": """---
type: decision
date: {{date}}
status: decided
project: []
deciders: []
source:
tags: [decision]
---

# {{title}}

## Context
-

## Decision
-

## Alternatives considered
-

## Consequences / follow-ups
-

## Source
-
""",

"Doc Summary.md": """---
type: doc
source: gdrive
url:
owner:
modified:
doc_type:
linked_projects: []
linked_people: []
tags: [doc]
---

# {{title}}

**Link:**
**Owner:**
**Modified:**

## Summary
-

## Why it matters to me
-

## Where it came up
-
""",

"Customer.md": """---
type: customer
status: active
segment:
things_project: Customer
linked_projects: []
tags: [customer]
---

# {{title}}

## Relationship
-

## Deliverables & deadlines
| Date | Deliverable | Status |
|---|---|---|

## Open issues
-

## Key contacts
-

## Timeline
-

## Related
```dataview
LIST
FROM "02 Meetings" OR "03 Inbox" OR "07 Decisions"
WHERE contains(file.outlinks, this.file.link)
SORT file.mtime DESC
LIMIT 20
```
""",

"Data Source.md": """---
type: data-source
status:
source_type:
onboarding_stage:
tags: [data-source]
---

# {{title}}

## What it is
-

## Status & timeline
| Date | Event |
|---|---|

## Quality notes
-

## Owners
-

## Related
```dataview
LIST
FROM "02 Meetings" OR "03 Inbox" OR "07 Decisions"
WHERE contains(file.outlinks, this.file.link)
SORT file.mtime DESC
LIMIT 20
```
""",

"Slack Digest.md": """---
type: slack-digest
period:
channels: []
linked_projects: []
tags: [slack, digest]
---

# Slack Digest — {{title}}

## Highlights
-

## By project
###

## Decisions & announcements
-

## Threads to remember
-
""",

"Email Digest.md": """---
type: email-digest
period:
linked_projects: []
tags: [email, digest]
---

# Email Digest — {{title}}

## Highlights
-

## By theme
-

## Threads to remember
-
""",

"Personal Journal.md": """---
type: journal
date: {{date}}
mood:
energy:
tags: [personal, journal]
---

# {{date}}

## Gratitude
-

## What happened
-

## Health
- Sleep:
- Movement:

## Family
-

## Thinking about
-
""",

"Book.md": """---
type: book
author:
status: reading
started: {{date}}
finished:
rating:
tags: [personal, reading]
---

# {{title}}

## Why I picked it up
-

## Key ideas
-

## Quotes
>

## How I'll use it
-
""",
}

# ---------------------------------------------------------------------------
# Dashboards (regenerated every run)
# ---------------------------------------------------------------------------
DASHBOARDS = {
"Home.md": """---
type: dashboard
cssclasses: [dashboard]
---

# Home

**Today:** [[{today}]] · [[00 System/Dashboards/Work|Work]] · [[00 System/Dashboards/Personal|Personal]] · [[00 System/Dashboards/People Radar|People]] · [[00 System/Dashboards/Waiting On|Waiting On]] · [[00 System/Dashboards/Decisions Log|Decisions]] · [[00 System/Dashboards/Docs Index|Docs]] · [[00 System/How this vault works|How this vault works]]

## This week's meetings
```dataview
TABLE WITHOUT ID file.link AS Meeting, date AS Date, linked_projects AS Projects
FROM "02 Meetings"
WHERE date >= date(today) - dur(7 days)
SORT date DESC
```

## Active projects
```dataview
TABLE WITHOUT ID file.link AS Project, status AS Status, file.mtime AS Updated
FROM "05 Projects"
WHERE type = "project" AND status = "active"
SORT file.mtime DESC
```

## Recently captured
```dataview
TABLE WITHOUT ID file.link AS Note, type AS Type, file.mtime AS Modified
FROM "03 Inbox" OR "07 Decisions" OR "08 Knowledge"
WHERE type != "dashboard"
SORT file.mtime DESC
LIMIT 15
```

## Recent daily notes
```dataview
LIST
FROM "01 Daily"
WHERE type = "daily"
SORT file.name DESC
LIMIT 7
```
""",

"Work.md": """---
type: dashboard
---

# Work

## Projects
```dataview
TABLE WITHOUT ID file.link AS Project, status AS Status, area AS Area, things_project AS "Things"
FROM "05 Projects"
WHERE type = "project"
SORT status ASC, file.name ASC
```

## Areas
```dataview
LIST
FROM "06 Areas"
WHERE type = "area" OR type = "customer" OR type = "data-source"
SORT file.folder ASC, file.name ASC
```

## Open decisions
```dataview
TABLE WITHOUT ID file.link AS Decision, date AS Date, project AS Project
FROM "07 Decisions"
WHERE status = "proposed" OR status = "open"
SORT date DESC
```

## Latest Slack & email digests
```dataview
TABLE WITHOUT ID file.link AS Digest, period AS Period
FROM "03 Inbox/Slack" OR "03 Inbox/Email"
SORT period DESC
LIMIT 12
```

## Knowledge, recently touched
```dataview
LIST
FROM "08 Knowledge"
SORT file.mtime DESC
LIMIT 10
```
""",

"Personal.md": """---
type: dashboard
---

# Personal

Quick links: [[09 Personal/Goals & Reviews/Goals|Goals]] · [[09 Personal/Health/Health|Health]] · [[09 Personal/Family/Family|Family]] · [[09 Personal/Finance/Finance|Finance]] · [[09 Personal/Home/Home|Home]] · [[09 Personal/Travel/Travel|Travel]] · [[09 Personal/Learning/Learning|Learning]] · [[09 Personal/Reading/Reading|Reading]] · [[09 Personal/Ideas/Ideas|Ideas]]

## Currently reading
```dataview
TABLE WITHOUT ID file.link AS Book, author AS Author, started AS Started
FROM "09 Personal/Reading"
WHERE type = "book" AND status = "reading"
```

## Recent journal entries
```dataview
LIST
FROM "09 Personal"
WHERE type = "journal"
SORT date DESC
LIMIT 7
```

## Personal notes, recently touched
```dataview
TABLE WITHOUT ID file.link AS Note, file.folder AS Folder, file.mtime AS Modified
FROM "09 Personal"
WHERE type != "journal" AND type != "book"
SORT file.mtime DESC
LIMIT 15
```
""",

"People Radar.md": """---
type: dashboard
---

# People Radar

## Direct reports & key partners
```dataview
TABLE WITHOUT ID file.link AS Person, role AS Role, relationship AS Relationship
FROM "04 People"
WHERE type = "person" AND (relationship = "direct_report" OR relationship = "manager" OR relationship = "eng_partner" OR relationship = "klt_peer")
SORT relationship ASC, file.name ASC
```

## Everyone
```dataview
TABLE WITHOUT ID file.link AS Person, role AS Role, team AS Team, relationship AS Relationship
FROM "04 People"
WHERE type = "person"
SORT relationship ASC, file.name ASC
```

## Met most in the last 30 days
```dataview
TABLE WITHOUT ID rows.file.link[0] AS Person, length(rows) AS Meetings
FROM "02 Meetings"
WHERE date >= date(today) - dur(30 days)
FLATTEN linked_people AS person
GROUP BY person
SORT length(rows) DESC
LIMIT 15
```

## People pages missing a role (run `/enrich-people`)
```dataview
LIST
FROM "04 People"
WHERE type = "person" AND (!role OR role = "")
```
""",

"Waiting On.md": """---
type: dashboard
---

# Waiting On

What the world owes me. Source of truth is the Hotdog EA dashboard ("Waiting on" section) and the Things `Waiting` tag; this page is the vault-side view.

See [[06 Areas/Team & Org/Waiting On Ledger|Waiting On Ledger]] for the backfilled carry-over list.

## Open action items in meeting and daily notes
```dataview
TASK
FROM "02 Meetings" OR "01 Daily"
WHERE !completed
GROUP BY file.link
```
""",

"Decisions Log.md": """---
type: dashboard
---

# Decisions Log

```dataview
TABLE WITHOUT ID file.link AS Decision, date AS Date, status AS Status, project AS Project, deciders AS Deciders
FROM "07 Decisions"
SORT date DESC
```
""",

"Docs Index.md": """---
type: dashboard
---

# Docs Index

Documents captured into the vault (Google Drive, Confluence, Linear), newest first.

## Google Drive
```dataview
TABLE WITHOUT ID file.link AS Doc, doc_type AS Type, owner AS Owner, modified AS Modified, linked_projects AS Projects
FROM "03 Inbox/Drive"
WHERE type = "doc"
SORT modified DESC
```

## Confluence
```dataview
TABLE WITHOUT ID file.link AS Page, space AS Space, owner AS Owner, modified AS Modified, linked_projects AS Projects
FROM "03 Inbox/Confluence"
WHERE type = "doc"
SORT modified DESC
```

## Linear documents
```dataview
TABLE WITHOUT ID file.link AS Doc, project AS Project, owner AS Owner, modified AS Modified, linked_projects AS Projects
FROM "03 Inbox/Linear"
WHERE type = "doc"
SORT modified DESC
```
""",
}

PROJECT_KEYWORDS = """# Project keyword config

Read by `link_projects.py` on every helper tick. For each meeting in `02 Meetings/Granola/`, any keyword
matched (case-insensitive, word-boundary) adds `[[Project]]` to that meeting's `linked_projects:` frontmatter
and creates `05 Projects/<Project>.md` from the template if missing.

Format (one per line, under `## Projects`): `- **Canonical Name** | keyword1, keyword2, ...`
Lines starting with `<!--` are ignored. Keep canonical names identical to the Things 3 project names where one exists.

## Projects

- **Home & Family** | home, family, house, repair, appliance, school, kids
- **Finances** | budget, taxes, invoice, insurance, mortgage, retirement, subscription
- **Health & Fitness** | doctor, dentist, appointment, workout, training, prescription
- **Side Project** | side project, prototype, weekend build
- **Learning** | course, reading list, book, tutorial, certification
- **Travel** | flight, hotel, itinerary, passport, visa, booking
- **Admin** | renewal, registration, paperwork, account, password, warranty
- **Personal Systems** | Obsidian, Things 3, todo pipeline, automation
"""

HOW_IT_WORKS = """---
type: system
tags: [system]
---

# How this vault works

This vault is your second brain for work and personal life. Tasks live in **Things 3**; the vault holds context, history, people, decisions, and knowledge. Hotdog EA (the chief-of-staff dashboard) is the *live* operational view; the vault is the *durable* memory both of them draw on.

## The map

| Folder | What goes here | Who writes it |
|---|---|---|
| `00 System` | Templates, Dataview dashboards, this file, attachments | you + seed script |
| `01 Daily` | One note per day (`YYYY-MM-DD`), plus `Weekly/` and `Monthly/` reviews | helper each morning; you during the day |
| `02 Meetings` | One note per meeting. `Granola/` and `Zoom/` are synced; `Manual/` is yours | sync helpers + Claude backfill |
| `03 Inbox` | Raw captures: Slack digests, email digests, Drive / Confluence / Linear doc summaries, web clippings. Process into Projects/Knowledge/Decisions, then leave or archive | cloud routine + Claude |
| `04 People` | One page per colleague (and `Personal/` for family & friends). Backlinks show every meeting and mention | helper creates stubs; `/enrich-people` fills role/team |
| `05 Projects` | One hub page per project, mirroring Things 3 project names. Status, timeline, decisions, open questions, links | Claude synthesis + you |
| `06 Areas` | Ongoing responsibilities that never "finish": Team & Org, Customers, Data Sources, OKRs & Roadmap, Hiring | Claude + you |
| `07 Decisions` | One note per decision (context, decision, alternatives, consequences). Link to the project | you + Claude when a meeting records one |
| `08 Knowledge` | Evergreen notes: how the data platform works, runbooks, learnings from incidents, glossary, industry | Claude (from memory + investigations) + you |
| `09 Personal` | Health, Family, Finance, Home, Travel, Learning, Reading, Ideas, Goals & Reviews | you |
| `10 reMarkable` | Annotated PDFs synced from the tablet (work notebooks only) | helper nightly |
| `11 Archive` | Finished projects and stale captures | you |

## Conventions

- **Wikilinks everywhere.** `[[Person Name]]`, `[[Project Name]]`. Backlinks are the graph; frontmatter lists (`linked_people`, `linked_projects`) are what Dataview queries read.
- **Frontmatter `type`** is on every note: `daily | weekly | monthly | meeting | person | project | area | customer | data-source | decision | doc | slack-digest | email-digest | knowledge | journal | book | dashboard | system`.
- **Meeting file names:** `YYYY-MM-DD — Title.md`. The daily-note generator fuzzy-matches Calendar events to these.
- **People file names** are the display name derived from the email (`priya.nair@` → `Priya Nair`). Do not rename; backlinks depend on it. Use `aliases:` for nicknames.
- **Project names** match Things 3 project names exactly so tasks and context line up. `05 Projects/_project_keywords.md` drives auto-linking.
- **Decisions are notes, not bullets.** When a meeting produces a decision, create a note in `07 Decisions` from the template and link it. The Decisions Log dashboard reads them.
- **Inbox is a staging area.** Digests and doc summaries land here. Move insights into Projects, Knowledge, or Decisions; leave the raw capture where it is.
- **Personal stays in `09 Personal`.** Personal people go in `04 People/Personal`. Nothing automated writes there.

## Daily rhythm

1. Morning: open **Home** (`00 System/Dashboards/Home`). The daily note is already generated with today's calendar and Things items.
2. During meetings: notes flow in from Granola/Zoom. Add a Decision note if one was made.
3. Slack/Gmail/Drive: the "Obsidian Ingestion" cloud routine drops Drive-doc stubs into `03 Inbox/Drive`. Ask Claude Code (`/drive-save <url>`) for anything on demand.
4. Friday afternoon: the weekly review draft appears in `01 Daily/Weekly`. Fill in Wins / Friction / Next week's #1.
5. Monthly: fill the Monthly Review from the weekly ones.

## Automation

- **Local helper** `com.hdkim.obsidian-sync` (launchd, every 4h): daily note, people/project linking, Drive-stub drain, weekly review, nightly reMarkable sync. Source: `~/Codes/claude_code/obsidian_sync/local_helper/`. Logs: `~/Library/Logs/obsidian-sync/`.
- **Cloud routine** "Obsidian Ingestion" (every 3h): scans tracked Slack channels for Drive links and writes stubs to Drive `Apps/obsidian-sync/stubs/`.
- **Claude Code skills:** `/obsidian-sync` (force refresh), `/drive-save` (pull a doc), `/enrich-people` (Glean org data).
- **Vault location must stay outside `~/Documents`** (macOS blocks launchd jobs there).

## Plugins

Dataview (dashboards), Calendar (daily-note navigation), Periodic Notes (weekly/monthly). Core: Daily notes, Templates, Backlinks, Outgoing links, Graph, Bookmarks, Properties.

## Backfill

See [[00 System/Backfill Log]] for what was imported for the 6 months ending 2026-09-12, from which sources, and known gaps.
"""

PERSONAL_HUBS = {
"09 Personal/Goals & Reviews/Goals.md": """---
type: personal-hub
tags: [personal, goals]
---

# Goals

## This year
-

## This quarter
-

## Someday / maybe
-

## Quarterly reviews
```dataview
LIST FROM "09 Personal/Goals & Reviews" WHERE file.name != "Goals" SORT file.name DESC
```
""",
"09 Personal/Health/Health.md": """---
type: personal-hub
tags: [personal, health]
---

# Health

## Routines
- Sleep target:
- Movement:

## Providers & appointments
| Date | Who | Notes |
|---|---|---|

## Tracking
-
""",
"09 Personal/Family/Family.md": """---
type: personal-hub
tags: [personal, family]
---

# Family

Family & friends have pages in `04 People/Personal/`.

## Important dates
| Date | Event |
|---|---|

## Ongoing
-

## Kids
-
""",
"09 Personal/Finance/Finance.md": """---
type: personal-hub
tags: [personal, finance]
---

# Finance

## Accounts & where things live
-

## Recurring
| What | Amount | When |
|---|---|---|

## Decisions & plans
-

## Annual checklist
- [ ] Taxes
- [ ] Insurance review
- [ ] 401k / equity review
""",
"09 Personal/Home/Home.md": """---
type: personal-hub
tags: [personal, home]
---

# Home

## Maintenance log
| Date | What | Who |
|---|---|---|

## Vendors
-

## Projects
-
""",
"09 Personal/Travel/Travel.md": """---
type: personal-hub
tags: [personal, travel]
---

# Travel

## Upcoming
-

## Ideas
-

## Past trips
-
""",
"09 Personal/Learning/Learning.md": """---
type: personal-hub
tags: [personal, learning]
---

# Learning

## Currently learning
-

## Courses / talks
-

## Skills to build
-
""",
"09 Personal/Reading/Reading.md": """---
type: personal-hub
tags: [personal, reading]
---

# Reading

New book: use the **Book** template in this folder.

## Reading
```dataview
TABLE WITHOUT ID file.link AS Book, author AS Author, started AS Started
FROM "09 Personal/Reading" WHERE type = "book" AND status = "reading"
```

## Finished
```dataview
TABLE WITHOUT ID file.link AS Book, author AS Author, finished AS Finished, rating AS Rating
FROM "09 Personal/Reading" WHERE type = "book" AND status = "finished" SORT finished DESC
```

## Want to read
-
""",
"09 Personal/Ideas/Ideas.md": """---
type: personal-hub
tags: [personal, ideas]
---

# Ideas

Capture first, sort later.

-
""",
}

OBSIDIAN_CONFIG = {
    "app.json": {
        "newFileLocation": "folder",
        "newFileFolderPath": "03 Inbox",
        "attachmentFolderPath": "00 System/Attachments",
        "useMarkdownLinks": False,
        "alwaysUpdateLinks": True,
        "showUnsupportedFiles": True,
        "promptDelete": False,
        "strictLineBreaks": False,
    },
    "daily-notes.json": {
        "folder": "01 Daily",
        "format": "YYYY-MM-DD",
        "template": "00 System/Templates/Daily Note",
        "autorun": False,
    },
    "templates.json": {"folder": "00 System/Templates", "dateFormat": "YYYY-MM-DD", "timeFormat": "HH:mm"},
    "core-plugins.json": {
        "file-explorer": True, "global-search": True, "switcher": True, "graph": True,
        "backlink": True, "outgoing-link": True, "tag-pane": True, "properties": True,
        "page-preview": True, "daily-notes": True, "templates": True, "note-composer": True,
        "command-palette": True, "editor-status": True, "bookmarks": True, "outline": True,
        "word-count": True, "file-recovery": True, "canvas": True, "random-note": False,
        "slides": False, "audio-recorder": False, "workspaces": False, "zk-prefixer": False,
        "publish": False, "sync": False, "markdown-importer": False, "webviewer": False,
    },
    "community-plugins.json": ["dataview", "calendar", "periodic-notes"],
    "plugins/dataview/data.json": {
        "enableDataviewJs": False, "enableInlineDataview": True, "prettyRenderInlineFields": True,
        "renderNullAs": "\\-", "warnOnEmptyResult": False, "refreshEnabled": True, "refreshInterval": 2500,
        "defaultDateFormat": "yyyy-MM-dd", "defaultDateTimeFormat": "yyyy-MM-dd HH:mm",
    },
    "plugins/periodic-notes/data.json": {
        "showGettingStartedBanner": False, "hasMigratedDailyNoteSettings": True, "hasMigratedWeeklyNoteSettings": True,
        "daily": {"format": "YYYY-MM-DD", "folder": "01 Daily", "template": "00 System/Templates/Daily Note", "enabled": True},
        "weekly": {"format": "YYYY-[W]WW", "folder": "01 Daily/Weekly", "template": "00 System/Templates/Weekly Review", "enabled": True},
        "monthly": {"format": "YYYY-MM", "folder": "01 Daily/Monthly", "template": "00 System/Templates/Monthly Review", "enabled": True},
        "quarterly": {"enabled": False}, "yearly": {"enabled": False},
    },
    "plugins/calendar/data.json": {"shouldConfirmBeforeCreate": False, "weekStart": "monday", "showWeeklyNote": True,
                                   "weeklyNoteFormat": "YYYY-[W]WW", "weeklyNoteFolder": "01 Daily/Weekly",
                                   "weeklyNoteTemplate": "00 System/Templates/Weekly Review"},
}


def write_if_missing(path: Path, content: str, force: bool = False) -> bool:
    if path.exists() and not force:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)
    return True


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault", default=str(DEFAULT_VAULT))
    ap.add_argument("--force-templates", action="store_true")
    args = ap.parse_args()
    vault = Path(args.vault)
    from datetime import date
    today = date.today().isoformat()

    created = 0
    for f in FOLDERS:
        (vault / f).mkdir(parents=True, exist_ok=True)
    for name, body in TEMPLATES.items():
        created += write_if_missing(vault / "00 System" / "Templates" / name, body, force=args.force_templates)
    for name, body in DASHBOARDS.items():
        created += write_if_missing(vault / "00 System" / "Dashboards" / name, body.replace("{today}", today), force=True)
    created += write_if_missing(vault / "05 Projects" / "_project_keywords.md", PROJECT_KEYWORDS)
    created += write_if_missing(vault / "00 System" / "How this vault works.md", HOW_IT_WORKS)
    for rel, body in PERSONAL_HUBS.items():
        created += write_if_missing(vault / rel, body)
    for rel, obj in OBSIDIAN_CONFIG.items():
        p = vault / ".obsidian" / rel
        created += write_if_missing(p, json.dumps(obj, indent=2) + "\n")
    print(f"seeded {vault} ({created} files written)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
