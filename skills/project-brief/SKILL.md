---
name: project-brief
description: Status brief for one of HD's HealthVerity projects (HV–Symphony Integration, Product Rationalization, Open Claims, Identity Manager & HVID, Oncology, Roadmap & OKRs, etc.) pulled from his Obsidian vault and TickTick — what's been said, decisions, open questions, who's involved, tasks, docs. Use for "where are we on <project>", "project status", "brief me on <project>", or "what do I know about <topic>". Arg "update" also refreshes the project note's Current status section; "all" gives a one-line pulse per project.
---

# Project brief

## Sources

- **Project list and keywords:** `~/Documents/HD's Vault/05 Projects/_project_keywords.md`. The TickTick list name is the same as the project name.
- **Project note:** `05 Projects/<Name>.md`, with sections `## Why it matters`, `## Current status`, `## Timeline`.
- **Meetings:** `02 Meetings/{Zoom,Granola}/*.md` where `linked_projects` contains `[[<Name>]]`, plus a keyword grep for meetings the linker missed.
- **Decisions:** `07 Decisions/*.md` with `project` containing the project, plus `## Decisions` sections of the matched meetings.
- **Docs:** `03 Inbox/Drive/*.md` matching the keywords.
- **TickTick:** `~/Library/CloudStorage/GoogleDrive-hkim@healthverity.com/My Drive/Apps/ticktick-sync/state.json`. Use `open[]` / `completed_recent[]` where `project == <Name>`.

## Steps

1. **Resolve the project.** Fuzzy-match the arg against the project names and keywords (e.g. "HVID" → Identity Manager & HVID, "Symphony" → ask whether it's HV–Symphony Integration or Symphony Legacy Portfolio). If the topic matches no project, run the same brief over the raw keyword hits and say it isn't a tracked project. Offer `/todo-agent add-project`.
2. **Gather and read.** Read the matched meetings, newest first: in full for the last 30 days, summaries only before that. Pull out:
   - **Facts and status:** what exists, scale, owners.
   - **Decisions:** date and source.
   - **Open questions and risks.**
   - **People involved:** who talks about it, and their role in it.
   - **Commitments:** HD's and others'.
3. **Output:**

```
## <Project> — status as of <date>
**In one line:** …
**What I know:** - … ([[source]])
**Decisions so far:** - YYYY-MM-DD … ([[source]])
**Open questions / risks:** - …
**People:** Name — role in this project …
**Tasks:** open N (list ≤5, flag overdue) · completed this week N
**Docs:** - title (link) — why it matters
**Gaps:** what HD doesn't know yet and who could answer it
```

Cite every claim with its source note. With no meetings or tasks yet, say so plainly and list the keywords being watched.

## `update`

Replace the bullets under `## Current status` in `05 Projects/<Name>.md` with 3–6 dated bullets: `- (YYYY-MM-DD) … [[source]]`. Leave the other sections and the dataview blocks untouched. Write directly; no tmp+rename.

## `all`

Give one line per project from `_project_keywords.md`: meetings in the last 14 days · open tasks · last activity date. Sort by most recent activity, and flag projects with open tasks but no activity in 14+ days.
