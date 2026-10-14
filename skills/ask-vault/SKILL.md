---
name: ask-vault
description: Answer questions from HD's Obsidian vault (meetings, people, projects, Drive docs, daily notes) with citations, recap a period, or log a decision. Use for "what did we decide about X", "when did X come up", "what did <person> say about Y", "catch me up on this week", "what happened since Monday", "log a decision", or any question HD expects his notes to answer. Args: a question; "recap [since <date>|this week|last week]"; "decide <summary>" to log a decision.
---

# Ask the vault

Vault: `~/Documents/HD's Vault/`. Folders: `01 Daily`, `02 Meetings/{Zoom,Granola}`, `03 Inbox/{Drive,Slack,Email}`, `04 People`, `05 Projects`, `07 Decisions`, `08 Knowledge`, `09 Personal`. Skip `00 System` (templates and dashboards). Skip `09 Personal` unless the question is personal.

## Question (default)

1. Expand the question into search terms: names (with aliases from the `04 People` frontmatter and the todo-agent person table), project keywords from `05 Projects/_project_keywords.md`, and synonyms (HVID / identity, Symphony / ICON / integration).
2. `grep -rli` across the vault, rank hits newest first, then read the relevant sections. In meeting notes, prefer `## Decisions` and `## Summary`, then `## Discussion`.
3. Answer in 1–5 bullets, each citing `[[note name]]` with its date. Quote briefly when wording matters ("Andrew said…").
   - Say plainly when the vault has nothing, or only partial or conflicting information. For conflicts, show both sides with their dates.
   - Never fill gaps from general knowledge without labeling it.
4. If the answer is a decision with no `07 Decisions` note, offer `decide`.

## `recap`

Default window: since the last weekly review in `01 Daily` / `00 System`, or the last 7 days.
- **Meetings:** one line each: date, title, and the key outcome.
- **Decisions made.**
- **New people met:** People notes created in the window (by file birth time), with role.
- **New docs:** `03 Inbox/Drive` notes in the window.
- **TickTick:** completed vs added, from `state.json` `completed_recent` and `open[].first_seen` at `~/Library/CloudStorage/GoogleDrive-hkim@healthverity.com/My Drive/Apps/ticktick-sync/state.json`.
- **Open loops:** close with the top 3, or suggest `/follow-ups`.

## `decide <summary>`

1. Find the source: the meeting or note where the decision was made (ask if unclear).
2. Create `07 Decisions/YYYY-MM-DD — <Short title>.md` from `00 System/Templates/Decision.md`:
   - `date`, `status: decided`.
   - `project: ["[[Project]]"]`, `deciders: ["[[Person]]"]`.
   - `source: "[[meeting note]]"`.
   - Fill Context, Decision, Alternatives considered (from the discussion, or "—"), and Consequences / follow-ups.
3. Write it directly; no tmp+rename. Show the note path. The project page and the Decisions Log dashboard pick it up through dataview.
