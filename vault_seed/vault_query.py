#!/usr/bin/env python3
"""Deterministic context gatherer for HD's Obsidian vault (no LLM).

Subcommands (all print markdown to stdout, sized for a model to synthesize from):

  person "<name>" [--meetings N] [--since YYYY-MM-DD]
      Person page, recurring series shared, last N meetings (with Decisions /
      Action items / Waiting-on sections), open promises from the Waiting On
      Ledger, decisions and digests/docs that mention them, Things items.

  meeting "<title fragment>" [--meetings N]
      Recurring-series row, past notes whose title matches, unchecked action
      items across them, and status bullets of the linked project hubs.

  search "<regex>" [--since YYYY-MM-DD] [--folders "02 Meetings,03 Inbox"] [--max N]
      Grep across the vault; each hit shows the note, its date, and the line.

  decisions [--since YYYY-MM-DD]
      One entry per note in 07 Decisions/, newest first: title, status,
      projects, the Decision line, and Consequences/follow-ups. Use this to
      surface leadership-made calls (org, strategy, roadmap) that a broader
      team meeting's own notes wouldn't otherwise carry.

  today
      Meetings in today's daily note (Calendar section) with a brief for each.

Vault: ~/Documents/HD's Vault
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import date, datetime
from pathlib import Path

VAULT = Path.home() / "Documents" / "HD's Vault"
FM_RE = re.compile(r"^---\n(.*?)\n---\n", re.DOTALL)


def frontmatter(text: str) -> dict:
    m = FM_RE.match(text)
    if not m:
        return {}
    out: dict = {}
    key = None
    for line in m.group(1).split("\n"):
        if line.startswith("  - ") and key:
            out.setdefault(key, []).append(line[4:].strip().strip('"').strip("'"))
        elif ":" in line and not line.startswith(" "):
            k, _, v = line.partition(":")
            key = k.strip()
            v = v.strip()
            if v.startswith("[") and v.endswith("]"):
                out[key] = [x.strip().strip('"').strip("'") for x in v[1:-1].split(",") if x.strip()]
            elif v == "":
                out[key] = []
            else:
                out[key] = v.strip('"')
    return out


def body(text: str) -> str:
    m = FM_RE.match(text)
    return text[m.end():] if m else text


def section(text: str, names: list[str], max_lines: int = 12) -> list[str]:
    """Return bullet lines under any heading matching one of `names`."""
    out: list[str] = []
    for name in names:
        m = re.search(rf"^#{{1,4}}\s+{re.escape(name)}[^\n]*\n(.*?)(?=^#{{1,4}}\s|\Z)", text, re.S | re.M | re.I)
        if m:
            for ln in m.group(1).splitlines():
                s = ln.strip()
                if s.startswith(("-", "*")) and len(s) > 3 and s not in ("- none recorded", "-"):
                    out.append(s)
            if out:
                break
    return out[:max_lines]


def note_date(fm: dict, path: Path) -> str:
    d = fm.get("date") or fm.get("modified") or fm.get("period") or ""
    if isinstance(d, str) and re.match(r"\d{4}-\d{2}-\d{2}", d):
        return d[:10]
    m = re.match(r"(\d{4}-\d{2}-\d{2})", path.stem)
    return m.group(1) if m else ""


def wikilink_name(s: str) -> str:
    return re.sub(r"^\[\[|\]\]$", "", s).split("|")[0].strip()


def find_person_page(name: str) -> Path | None:
    people = VAULT / "04 People"
    exact = people / f"{name}.md"
    if exact.exists():
        return exact
    low = name.lower()
    for p in people.glob("*.md"):
        if p.stem.lower() == low:
            return p
    for p in people.glob("*.md"):
        fm = frontmatter(p.read_text(errors="ignore"))
        aliases = fm.get("aliases") or []
        if isinstance(aliases, str):
            aliases = [aliases]
        if any(a.lower() == low for a in aliases):
            return p
    # first-name match if unique
    cands = [p for p in people.glob("*.md") if p.stem.lower().split(" ")[0] == low]
    return cands[0] if len(cands) == 1 else None


def meetings_for(pred, since: str | None, limit: int):
    rows = []
    for p in sorted((VAULT / "02 Meetings").rglob("*.md"), reverse=True):
        if p.name.startswith("_") or "Calendar" in p.parts:
            continue
        t = p.read_text(errors="ignore")
        fm = frontmatter(t)
        d = note_date(fm, p)
        if since and d and d < since:
            continue
        if pred(p, fm, t):
            rows.append((d, p, fm, t))
    rows.sort(key=lambda r: r[0], reverse=True)
    return rows[:limit]


def render_meeting(d, p, fm, t) -> list[str]:
    out = [f"### {d} — {p.stem.split(' — ', 1)[-1]}  ([[{p.stem}]])"]
    url = fm.get("url")
    if url:
        out.append(f"source: {url}")
    b = body(t)
    dec = section(b, ["Decisions", "Key Decisions"], 6)
    act = section(b, ["Action items", "Action Items", "Next steps", "Next Steps"], 8)
    wait = section(b, ["Waiting on them", "Waiting on"], 6)
    # fall back to first bullets of the summary
    if not (dec or act or wait):
        bullets = [ln.strip() for ln in b.splitlines() if ln.strip().startswith("-")][:6]
        if bullets:
            out.append("summary:")
            out.extend("  " + x for x in bullets)
    if dec:
        out.append("decisions:")
        out.extend("  " + x for x in dec)
    if act:
        out.append("action items:")
        out.extend("  " + x for x in act)
    if wait:
        out.append("waiting on them:")
        out.extend("  " + x for x in wait)
    return out


def grep_vault(pattern: str, folders: list[str], since: str | None, max_hits: int):
    rx = re.compile(pattern, re.I)
    hits = []
    for folder in folders:
        base = VAULT / folder
        if not base.exists():
            continue
        for p in base.rglob("*.md"):
            if p.name.startswith("_"):
                continue
            t = p.read_text(errors="ignore")
            fm = frontmatter(t)
            d = note_date(fm, p)
            if since and d and d < since:
                continue
            in_fm = t.startswith("---")
            for i, ln in enumerate(t.splitlines()):
                if in_fm:
                    if i > 0 and ln.strip() == "---":
                        in_fm = False
                    continue
                if rx.search(ln) and not ln.lstrip().startswith(("**Owner:**", "**Link:**", "linked_people", "attendees")):
                    hits.append((d, str(p.relative_to(VAULT)), ln.strip()[:240]))
    hits.sort(key=lambda h: h[0], reverse=True)
    return hits[:max_hits]


# ------------------------------------------------------------------ person
def cmd_person(args):
    page = find_person_page(args.name)
    if not page:
        print(f"No person page for '{args.name}' in 04 People/.")
        name = args.name
    else:
        name = page.stem
        t = page.read_text(errors="ignore")
        fm = frontmatter(t)
        print(f"# {name}")
        print(f"page: [[{name}]] · role: {fm.get('role','')} · team: {fm.get('team','')} · manager: {fm.get('manager','')} · relationship: {fm.get('relationship','')}")
        about = section(body(t), ["About"], 6) + section(body(t), ["Working with them"], 8)
        if about:
            print("\n".join(about))
        threads = section(body(t), ["Open threads"], 10)
        if threads:
            print("\n## Open threads (from person page)")
            print("\n".join(threads))

    # recurring series
    rec = VAULT / "00 System/Recurring Meetings.md"
    if rec.exists():
        first = name.split(" ")[0]
        rows = [ln for ln in rec.read_text().splitlines() if ln.startswith("|") and (name in ln or first in ln.split("|")[1] or first in ln.split("|")[5] if ln.count("|") > 5 else name in ln)]
        rows = [r for r in rows if "Series title" not in r and "---" not in r]
        if rows:
            print("\n## Recurring meetings together")
            for r in rows[:8]:
                print(r)

    # meetings
    link = f"[[{name}]]"
    first = name.split(" ")[0]

    def pred(p, fm, t):
        lp = fm.get("linked_people") or []
        if isinstance(lp, str):
            lp = [lp]
        att = fm.get("attendees") or []
        if isinstance(att, str):
            att = [att]
        email_local = (fm_email or "").split("@")[0].lower()
        return (link in lp or any(wikilink_name(x) == name for x in lp)
                or (email_local and any(email_local in a.lower() for a in att))
                or (first.lower() in p.stem.lower() and len(first) > 3))

    fm_email = frontmatter(page.read_text()).get("email") if page else ""
    rows = meetings_for(pred, args.since, args.meetings)
    print(f"\n## Last {len(rows)} meetings together")
    for r in rows:
        print("\n".join(render_meeting(*r)))

    # waiting on ledger
    ledger = VAULT / "06 Areas/Team & Org/Waiting On Ledger.md"
    if ledger.exists():
        m = re.search(rf"^## \[\[{re.escape(name)}\]\].*?\n(.*?)(?=^## |\Z)", ledger.read_text(), re.S | re.M)
        if m:
            rows = [ln for ln in m.group(1).splitlines() if ln.startswith("| 20") and "| open |" in ln]
            if rows:
                print(f"\n## Open promises to HD ({len(rows)}, Waiting On Ledger)")
                print("| Since | Promise | Source | Status |\n|---|---|---|---|")
                print("\n".join(rows))

    # decisions / docs / digests mentioning
    hits = grep_vault(rf"\[\[{re.escape(name)}(\|[^\]]*)?\]\]|\b{re.escape(name)}\b", ["07 Decisions", "03 Inbox", "05 Projects", "06 Areas"], args.since, 25)
    if hits:
        print("\n## Mentioned in decisions, digests, docs, project hubs")
        for d, rel, ln in hits:
            print(f"- {d} · {rel} — {ln}")

    # things
    snap = VAULT / "00 System/Things Snapshot.md"
    if snap.exists():
        th = [ln for ln in snap.read_text().splitlines() if ln.startswith("- [") and (name in ln or first in ln)]
        if th:
            print("\n## Open Things items naming them")
            print("\n".join(th[:12]))


# ------------------------------------------------------------------ meeting
def email_to_name(email: str) -> str:
    local = email.split("@")[0]
    parts = [x for x in re.split(r"[._-]+", local) if x and not x.isdigit()]
    return " ".join(w.capitalize() for w in parts)


def people_index() -> dict[str, str]:
    """first-name (lower) -> page stem, only when unique; plus full names."""
    idx: dict[str, str] = {}
    firsts: dict[str, list[str]] = {}
    for p in (VAULT / "04 People").glob("*.md"):
        idx[p.stem.lower()] = p.stem
        firsts.setdefault(p.stem.split(" ")[0].lower(), []).append(p.stem)
        for a in (frontmatter(p.read_text(errors="ignore")).get("aliases") or []):
            if isinstance(a, str) and a:
                idx.setdefault(a.lower(), p.stem)
    for f, stems in firsts.items():
        if len(stems) == 1:
            idx.setdefault(f, stems[0])
    return idx


HD_NAMES = {"hd", "hd kim", "hyung-do kim", "hyungdo kim"}


def cmd_meeting(args):
    frag = args.title.lower().strip()
    rec = VAULT / "00 System/Recurring Meetings.md"
    if rec.exists():
        rows = [ln for ln in rec.read_text().splitlines()
                if ln.startswith("|") and "---" not in ln and ln.count("|") > 2
                and frag in ln.split("|")[1].strip().lower()]
        if rows:
            print("## Recurring series")
            print("\n".join(rows[:5]))

    def title_of(p, fm):
        return (str(fm.get("title") or p.stem.split(" — ", 1)[-1])).lower().strip()

    # exact / prefix matches first; fall back to substring only if nothing found
    def pred_exact(p, fm, t):
        tt = title_of(p, fm)
        return tt == frag or tt.startswith(frag + " ") or tt.startswith(frag + ":") or re.sub(r"\s*\([0-9a-f]{8}\)$", "", tt) == frag
    rows = meetings_for(pred_exact, args.since, args.meetings)
    if not rows:
        rows = meetings_for(lambda p, fm, t: frag in title_of(p, fm), args.since, args.meetings)

    print(f"\n## Past notes matching '{args.title}' ({len(rows)})")
    projects: dict[str, int] = {}
    open_items: list[str] = []
    attendees: dict[str, int] = {}
    named: dict[str, int] = {}
    idx = people_index()
    per_person_items: dict[str, list[str]] = {}
    for r in rows:
        d, p, fm, t = r
        print("\n".join(render_meeting(*r)))
        for pr in (fm.get("linked_projects") or []):
            projects[wikilink_name(pr)] = projects.get(wikilink_name(pr), 0) + 1
        att = fm.get("attendees") or []
        if isinstance(att, str):
            att = [att]
        for a in att:
            n = email_to_name(a)
            if n.lower() in HD_NAMES or "hd.kim" in a or not n:
                continue
            n = idx.get(n.lower(), n)
            attendees[n] = attendees.get(n, 0) + 1
        b = body(t)
        bullets = section(b, ["Decisions", "Key Decisions"], 20) + section(b, ["Action items", "Action Items", "Next steps", "Next Steps"], 30) + section(b, ["Waiting on them", "Waiting on"], 20)
        for ln in b.splitlines():
            if re.match(r"\s*- \[ \] ", ln):
                open_items.append(f"{d} — {ln.strip()}")
        for bl in bullets:
            for w in re.findall(r"\[\[([^\]|]+)", bl):
                n = idx.get(w.lower(), w)
                if n.lower() not in HD_NAMES:
                    named[n] = named.get(n, 0) + 1
                    per_person_items.setdefault(n, []).append(f"{d} — {bl}")
            # known people named anywhere in the bullet ("Alex:", "Reach out to Nick", "Casey & Dana")
            for tok in set(re.findall(r"\b([A-Z][a-z]+(?: [A-Z][a-z]+)?)\b", bl)):
                n = idx.get(tok.lower())
                if n and n.lower() not in HD_NAMES:
                    named[n] = named.get(n, 0) + 1
                    per_person_items.setdefault(n, []).append(f"{d} — {bl}")

    if open_items:
        print(f"\n## Unchecked action items across these notes ({len(open_items)})")
        print("\n".join(open_items[:30]))

    # ---- people in the room
    people = sorted(set(attendees) | set(named), key=lambda n: (-(attendees.get(n, 0) * 2 + named.get(n, 0)), n))
    if people:
        ledger = VAULT / "06 Areas/Team & Org/Waiting On Ledger.md"
        ledger_txt = ledger.read_text() if ledger.exists() else ""
        print(f"\n## People in this meeting ({len(people)}) — role · attended {len(rows)} notes · items · open promises to HD")
        for n in people[:14]:
            page = find_person_page(n)
            role = ""
            if page:
                role = frontmatter(page.read_text(errors="ignore")).get("role", "") or ""
            promises = []
            m = re.search(rf"^## \[\[{re.escape(n)}\]\].*?\n(.*?)(?=^## |\Z)", ledger_txt, re.S | re.M)
            if m:
                promises = [ln for ln in m.group(1).splitlines() if ln.startswith("| 20") and "| open |" in ln]
            link = f"[[{n}]]" if page else n
            tag = f"attended {attendees.get(n, 0)}/{len(rows)}" if attendees.get(n) else "mentioned only"
            print(f"\n### {link} — {role or 'role unknown'} · {tag} · open promises: {len(promises)}")
            for it in per_person_items.get(n, [])[:6]:
                print(f"  - {it}")
            for pr in promises[:3]:
                c = [x.strip() for x in pr.strip("|").split("|")]
                print(f"  - owes HD since {c[0]}: {c[1]}")

    if projects:
        print("\n## Linked project hubs — current status")
        for name, _ in sorted(projects.items(), key=lambda kv: -kv[1])[:4]:
            hub = VAULT / "05 Projects" / f"{name}.md"
            if hub.exists():
                st = section(body(hub.read_text()), ["Current status (as of 2026-09-12)", "Current status"], 6)
                print(f"### [[{name}]]")
                print("\n".join(st) if st else "- (no status bullets)")


# ------------------------------------------------------------------ decisions
def cmd_decisions(args):
    since = args.since
    dec_dir = VAULT / "07 Decisions"
    rows = []
    for p in dec_dir.glob("*.md") if dec_dir.exists() else []:
        if p.name.startswith("_"):
            continue
        t = p.read_text(errors="ignore")
        fm = frontmatter(t)
        d = note_date(fm, p)
        if since and d and d < since:
            continue
        rows.append((d, p, fm, t))
    rows.sort(key=lambda r: r[0], reverse=True)
    print(f"# Decisions since {since or 'start'} ({len(rows)})")
    for d, p, fm, t in rows:
        status = fm.get("status", "")
        proj = fm.get("project") or []
        if isinstance(proj, str):
            proj = [proj]
        b = body(t)
        dec = section(b, ["Decision"], 4)
        cons = section(b, ["Consequences / follow-ups", "Consequences"], 4)
        title = re.sub(r"^\d{4}-\d{2}-\d{2}\s+", "", p.stem)
        print(f"\n### {d} — {title}  ([[{p.stem}]])")
        print(f"status: {status or 'unknown'}" + (f" · projects: {', '.join(proj)}" if proj else ""))
        if dec:
            print("  decision: " + " ".join(dec).lstrip("- ").strip())
        elif b.strip():
            # some decision notes put the line as plain body text, not a bullet
            m = re.search(r"^##\s+Decision\s*\n(.+?)(?=^##\s|\Z)", b, re.S | re.M | re.I)
            if m:
                line = " ".join(x.strip() for x in m.group(1).splitlines() if x.strip())
                print(f"  decision: {line}")
        if cons:
            print("  follow-ups: " + " ".join(cons).lstrip("- ").strip())
        else:
            m = re.search(r"^##\s+Consequences.*?\n(.+?)(?=^##\s|\Z)", b, re.S | re.M | re.I)
            if m:
                line = " ".join(x.strip() for x in m.group(1).splitlines() if x.strip())
                if line:
                    print(f"  follow-ups: {line}")
    if not rows:
        print("(no decision notes in range)")


# ------------------------------------------------------------------ search
def cmd_search(args):
    folders = [f.strip() for f in args.folders.split(",")] if args.folders else [
        "02 Meetings", "03 Inbox", "05 Projects", "06 Areas", "07 Decisions", "08 Knowledge", "01 Daily", "04 People"]
    hits = grep_vault(args.pattern, folders, args.since, args.max)
    print(f"# search /{args.pattern}/ — {len(hits)} hits" + (f" since {args.since}" if args.since else ""))
    for d, rel, ln in hits:
        print(f"- {d or '????-??-??'} · {rel} — {ln}")


# ------------------------------------------------------------------ today
def cmd_today(args):
    d = date.today().isoformat()
    daily = VAULT / "01 Daily" / f"{d}.md"
    if not daily.exists():
        print(f"No daily note for {d}. Run the helper (launchctl kickstart -k gui/$(id -u)/com.hdkim.obsidian-sync).")
        return
    cal = section(body(daily.read_text()), ["Calendar"], 30)
    print(f"# Today {d} — {len(cal)} calendar entries")
    for ln in cal:
        print(ln)
    print("\nFor each meeting above, run: vault_query.py meeting \"<title>\"  (and person \"<name>\" for 1:1s).")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("person"); p.add_argument("name"); p.add_argument("--meetings", type=int, default=4); p.add_argument("--since")
    m = sub.add_parser("meeting"); m.add_argument("title"); m.add_argument("--meetings", type=int, default=4); m.add_argument("--since")
    s = sub.add_parser("search"); s.add_argument("pattern"); s.add_argument("--since"); s.add_argument("--folders"); s.add_argument("--max", type=int, default=60)
    dc = sub.add_parser("decisions"); dc.add_argument("--since")
    sub.add_parser("today")
    args = ap.parse_args()
    {"person": cmd_person, "meeting": cmd_meeting, "search": cmd_search, "decisions": cmd_decisions, "today": cmd_today}[args.cmd](args)


if __name__ == "__main__":
    main()
