#!/usr/bin/env python3
"""Refresh the dynamic blocks in README.md.

PROJECTS block: repositories listed in projects.json by their permanent
GitHub repository id. The name and URL are read live, so a renamed repo keeps
working. Repos that were deleted, made private or archived are skipped.

RECENT block: the most recently updated public repositories.

SOCIALS block: badge row built from socials.json.

Needs the `gh` CLI and GH_TOKEN. Rewrites README.md only if a table changed.
"""
import base64
import json
import pathlib
import re
import subprocess
import sys
from urllib.parse import quote
from datetime import datetime, timezone

OWNER = "momagdinayel"
ROOT = pathlib.Path(__file__).resolve().parent.parent
README = ROOT / "README.md"


def gh(path):
    r = subprocess.run(["gh", "api", path], capture_output=True, text=True)
    if r.returncode != 0:
        return None
    return json.loads(r.stdout)


def socials_row():
    """Badge row from socials.json. Icons come from shields.io (`logo`) or
    from a local SVG file (`icon_file`) for sites shields.io does not carry."""
    items = json.loads((ROOT / "socials.json").read_text(encoding="utf-8"))
    out = []
    for it in items:
        label = quote(it["label"].replace("-", "--").replace("_", "__"), safe="")
        url = f"https://img.shields.io/badge/{label}-{it['color']}?style=for-the-badge"
        if it.get("icon_file"):
            svg = (ROOT / it["icon_file"]).read_bytes()
            url += "&logo=" + quote("data:image/svg+xml;base64," + base64.b64encode(svg).decode(), safe="")
        elif it.get("logo"):
            url += f"&logo={quote(it['logo'], safe='')}&logoColor=white"
        out.append(f"[![{it['label']}]({url})]({it['url']})")
    return "\n".join(out)


def esc(text):
    return (text or "—").replace("|", "\\|").replace("\n", " ").strip()


def projects_table():
    rows = []
    for item in json.loads((ROOT / "projects.json").read_text(encoding="utf-8")):
        repo = gh(f"repositories/{item['id']}")
        if not repo or repo.get("private") or repo.get("archived"):
            print(f"skip id {item['id']} (missing, private or archived)", file=sys.stderr)
            continue
        rows.append(
            f"| [{repo['name']}]({repo['html_url']}) | {esc(item['summary'])} | {esc(item['stack'])} |"
        )
    if not rows:
        return None
    return "\n".join(["| Project | What it shows | Stack |", "|---|---|---|", *rows])


def recent_table():
    repos = gh(f"users/{OWNER}/repos?sort=updated&per_page=8&type=owner")
    if not repos:
        return None
    rows = []
    for r in repos:
        if r["name"] == OWNER or r.get("archived") or r.get("fork"):
            continue
        rows.append(
            f"| [{r['name']}]({r['html_url']}) | {esc(r.get('description'))} | "
            f"{r.get('language') or '—'} | {r['updated_at'][:10]} |"
        )
    rows = rows[:6]
    if not rows:
        return None
    return "\n".join(["| Repository | What it is | Language | Updated |", "|---|---|---|---|", *rows])


def replace_block(text, name, table, footer=""):
    pattern = re.compile(rf"(<!-- {name}:START -->\n)(.*?)(<!-- {name}:END -->)", re.S)
    m = pattern.search(text)
    if not m or table is None:
        return text
    # Unchanged table: keep the block (and its date) as it is.
    if table in m.group(2):
        return text
    body = table + "\n" + (f"\n{footer}\n" if footer else "")
    return text[: m.start()] + m.group(1) + body + m.group(3) + text[m.end():]


def main():
    text = README.read_text(encoding="utf-8")
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    text = replace_block(text, "SOCIALS", socials_row())
    text = replace_block(text, "PROJECTS", projects_table())
    text = replace_block(text, "RECENT", recent_table(), f"_Last refreshed: {today}_")
    README.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
