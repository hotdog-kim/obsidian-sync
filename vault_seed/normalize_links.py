#!/usr/bin/env python3
"""Vault link hygiene:
  1. Report wikilink targets that do not resolve to a note (top N by count).
  2. Apply a canonical-name map (aliases → the file name that exists), so
     [[Tom Delgado]] becomes [[Tom Delgado]] etc. Adds the alias to the
     target Person page's `aliases:` list so Obsidian also resolves it.
  3. Strip self-links to HD.

Usage: python3 normalize_links.py [--apply]
"""
import re
import sys
from collections import Counter
from pathlib import Path

VAULT = Path.home() / "Documents" / "HD's Vault"
LINK_RE = re.compile(r"\[\[([^\]|#]+)(#[^\]|]*)?(\|[^\]]*)?\]\]")

# alias → canonical file stem (only applied when the canonical file exists)
CANON = {
    # alias -> canonical file stem (applied only when the canonical file exists)
    # Fill from your own vault. Both people and projects go here.
    # "Chris": "Chris Smith",
    # "Proj X": "Project X",

}
SELF = {"HD", "HD Kim", "Hd Kim", "Hyung-Do Kim", "hd.kim"}


def all_notes():
    return [p for p in VAULT.rglob("*.md") if ".obsidian" not in p.parts]


def stems(notes):
    s = {}
    for p in notes:
        s.setdefault(p.stem, p)
    return s


def add_alias(page: Path, alias: str) -> None:
    t = page.read_text()
    m = re.search(r"^aliases:\s*\[(.*?)\]\s*$", t, re.M)
    if not m:
        return
    cur = [a.strip() for a in m.group(1).split(",") if a.strip()]
    if alias in cur or alias == page.stem:
        return
    cur.append(alias)
    t = t[: m.start()] + f"aliases: [{', '.join(cur)}]" + t[m.end():]
    page.write_text(t)


def main(apply: bool) -> int:
    notes = all_notes()
    existing = stems(notes)
    unresolved = Counter()
    changed = 0
    for p in notes:
        t = p.read_text()
        orig = t

        def repl(m):
            target, sub, alias = m.group(1).strip(), m.group(2) or "", m.group(3) or ""
            if target in SELF:
                return alias[1:] if alias else target
            canon = CANON.get(target)
            if canon and canon in existing:
                if apply:
                    add_alias(existing[canon], target)
                return f"[[{canon}{sub}{alias}]]"
            if target not in existing:
                unresolved[target] += 1
            return m.group(0)

        t = LINK_RE.sub(repl, t)
        if apply and t != orig:
            p.write_text(t)
            changed += 1
    print(f"notes: {len(notes)}  changed: {changed if apply else '(dry run)'}")
    print("top unresolved link targets:")
    for k, v in unresolved.most_common(40):
        print(f"  {v:4d}  {k}")
    return 0


if __name__ == "__main__":
    sys.exit(main("--apply" in sys.argv))
