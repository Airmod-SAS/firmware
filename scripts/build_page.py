#!/usr/bin/env python3
"""Génère la page des firmwares Airmod à partir des releases GitHub des forks.

Les releases sont classées par carte grâce au nom des fichiers attachés :
    <firmware>_<version>_<MCU>_<CARTE>[_<suffixe>].<ext>
    ex. betaflight_4.5.5_STM32F405_AIRDRONEF405.hex
Les fichiers qui ne suivent pas ce schéma sont listés dans « Autres fichiers ».

Usage : GITHUB_TOKEN=... python3 scripts/build_page.py --out _site
"""
import argparse
import datetime as dt
import html
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

API = "https://api.github.com"
ROOT = Path(__file__).resolve().parent.parent
ASSET_RE = re.compile(
    r"^(?P<fw>[A-Za-z]+)_(?P<ver>[^_]+)_(?P<mcu>STM32[A-Za-z0-9]+)_"
    r"(?P<board>[A-Za-z0-9-]+)(?:_[^.]*)?\.(?P<ext>[A-Za-z0-9]+)$"
)
PRERELEASE_RE = re.compile(r"(rc|beta|alpha|dev)", re.I)
UNCLASSIFIED = "Autres fichiers"


def api_get(path):
    req = urllib.request.Request(API + path, headers={
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "firmware-page-builder",
    })
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def fetch_releases(repo):
    releases, page = [], 1
    while True:
        batch = api_get(f"/repos/{repo}/releases?per_page=100&page={page}")
        releases += batch
        if len(batch) < 100:
            return [r for r in releases if not r.get("draft")]
        page += 1


def human_size(n):
    for unit in ("o", "Ko", "Mo"):
        if n < 1024:
            return f"{n:.0f} {unit}"
        n /= 1024
    return f"{n:.1f} Go"


def collect(sources):
    """Retourne {carte: {"mcu": str, "firmwares": {firmware: [entrée, ...]}}}."""
    boards = {}
    for src in sources:
        for rel in fetch_releases(src["repo"]):
            if not rel["assets"]:
                print(f"  ignorée (aucun fichier) : {src['repo']} {rel['tag_name']}",
                      file=sys.stderr)
                continue
            for asset in rel["assets"]:
                m = ASSET_RE.match(asset["name"])
                board = m["board"].upper() if m else UNCLASSIFIED
                info = boards.setdefault(board, {"mcu": m["mcu"].upper() if m else "",
                                                 "firmwares": {}})
                entries = info["firmwares"].setdefault(src["firmware"], {})
                entry = entries.setdefault(rel["id"], {
                    "tag": rel["tag_name"],
                    "name": rel["name"] or rel["tag_name"],
                    "url": rel["html_url"],
                    "date": rel["published_at"] or rel["created_at"],
                    "pre": rel["prerelease"] or bool(PRERELEASE_RE.search(rel["tag_name"])),
                    "repo": src["repo"],
                    "assets": [],
                })
                entry["assets"].append({
                    "name": asset["name"],
                    "url": asset["browser_download_url"],
                    "size": human_size(asset["size"]),
                })
    for info in boards.values():
        for fw, entries in info["firmwares"].items():
            info["firmwares"][fw] = sorted(entries.values(), key=lambda e: e["date"],
                                           reverse=True)
    return boards


def render(boards, generated):
    e = html.escape
    sections = []
    order = sorted(b for b in boards if b != UNCLASSIFIED)
    if UNCLASSIFIED in boards:
        order.append(UNCLASSIFIED)
    for board in order:
        info = boards[board]
        fw_blocks = []
        for fw in sorted(info["firmwares"]):
            entries = info["firmwares"][fw]
            latest_stable = next((x for x in entries if not x["pre"]), None)
            rows = []
            for x in entries:
                badges = []
                if x is latest_stable:
                    badges.append('<span class="badge ok">Dernière stable</span>')
                if x["pre"]:
                    badges.append('<span class="badge pre">Pré-version</span>')
                files = "".join(
                    f'<li><a href="{e(a["url"])}" download>{e(a["name"])}</a>'
                    f' <span class="muted">{e(a["size"])}</span></li>'
                    for a in x["assets"])
                rows.append(
                    f'<tr><td><a href="{e(x["url"])}">{e(x["tag"])}</a> {"".join(badges)}'
                    f'<div class="muted small">{e(x["name"])}</div></td>'
                    f'<td class="nowrap">{e(x["date"][:10])}</td>'
                    f'<td><ul class="files">{files}</ul></td></tr>')
            fw_blocks.append(
                f'<h3>{e(fw)}</h3><div class="scroll"><table><thead><tr><th>Version</th>'
                f'<th>Date</th><th>Fichiers</th></tr></thead><tbody>{"".join(rows)}'
                f'</tbody></table></div>')
        mcu = f'<span class="muted">{e(info["mcu"])}</span>' if info["mcu"] else ""
        sections.append(f'<section id="{e(board)}"><h2>{e(board)} {mcu}</h2>'
                        f'{"".join(fw_blocks)}</section>')
    nav = " · ".join(f'<a href="#{e(b)}">{e(b)}</a>' for b in order)
    template = (ROOT / "template.html").read_text(encoding="utf-8")
    return (template
            .replace("{{NAV}}", nav)
            .replace("{{SECTIONS}}", "\n".join(sections) or "<p>Aucune release publiée.</p>")
            .replace("{{GENERATED}}", e(generated)))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="_site")
    args = parser.parse_args()
    sources = json.loads((ROOT / "sources.json").read_text(encoding="utf-8"))
    boards = collect(sources)
    generated = dt.datetime.now(dt.timezone.utc).strftime("%d/%m/%Y %H:%M UTC")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(render(boards, generated), encoding="utf-8")
    (out / "releases.json").write_text(json.dumps(boards, indent=2, ensure_ascii=False),
                                       encoding="utf-8")
    print(f"Page générée dans {out}/ ({len(boards)} carte(s))")


if __name__ == "__main__":
    main()
