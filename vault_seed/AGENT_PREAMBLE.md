# Shared brief for Obsidian backfill agents

You are backfilling the owner's Obsidian vault. The owner (email hkim@healthverity.com, Slack user __SLACK_USER_ID__, display name "HD"). Backfill window: **2026-03-12 through 2026-09-12**. Today is 2026-09-12.

## Vault
- Path: `/Users/hdkim/Documents/HD's Vault/` (note the apostrophe; quote paths).
- Templates live in `00 System/Templates/`. Read the relevant template once and follow its frontmatter + section structure. Read `00 System/How this vault works.md` once for conventions.
- Write files with the Write tool (or bash heredoc). **Never overwrite a file that already exists** unless your task explicitly says so; append or skip instead.
- File names: no `/`, `:`, `|`, `?`, `*`, `<`, `>`, `"`, `\`. Trim to 120 chars. Meeting notes: `YYYY-MM-DD — Title.md` (em dash). Digest notes: `2026-MM <Kind> Digest.md`.

## Frontmatter rules (every note)
- Always include `type:` (meeting | person | project | area | customer | data-source | decision | doc | slack-digest | email-digest | knowledge | daily | monthly).
- Dates as `YYYY-MM-DD`. Lists as YAML lists, e.g. `linked_projects: ["[[Side Project]]", "[[Learning]]"]`.
- `linked_people` uses the person's display name as the wikilink: `"[[Priya Nair]]"`. Derive from email local part (`first.last@` → `First Last`). HD himself is never linked.
- `linked_projects` must use canonical names from `05 Projects/_project_keywords.md` (read it once). Match keywords case-insensitively; a note can link several projects.
- Include a `source:` and a `url:` / permalink whenever you have one.

## Writing rules
- Facts only, from what the tool returned. Do not invent names, dates, numbers, or outcomes. If unsure, say "unclear" rather than guess.
- Names: copy exactly as returned. Canonical spellings: Alex Rivera, Tom Delgado, Priya Nair, Rae, Jo, Priya Nair, Dana Reed, Sky Nolan, Tom Delgado, Morgan Hayes (file name; also known as Morgan Hayes), Casey Bell, Alex Rivera, Kristen Shaw.
- Wikilink people and projects inline in prose too: `[[Tom Delgado]]`, `[[Side Project]]`.
- Concise. Bullets of one or two sentences. Always keep the source link next to the claim so HD can click through.
- Every digest or summary note ends with a `## Sources` section listing the searches/queries you ran (so the backfill is reproducible).

## Cost discipline
- You are a low-cost model on purpose. Keep tool outputs small: use limits/page sizes, read excerpts not whole documents (first ~4,000 chars is enough for a doc summary), and stop when you have enough to write a good note.
- Do not retry a failing tool more than twice. Log failures in your final report instead.
- Do not read other agents' output folders. Stay within the folders your task names.

## Final report
End with a short report (under 300 words): files written (count + folder), notable gaps or tool failures, and any structured data you were asked to leave in `/private/tmp/claude-502/-Users-hd-kim-Codes/f6ee19ae-465b-497d-9bab-0c36543e6f95/scratchpad/`.
