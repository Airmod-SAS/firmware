#!/usr/bin/env python3
"""Génère la page des firmwares Airmod à partir des releases GitHub des forks.

Classement : logiciel (ordre de sources.json), puis carte, puis release (la plus
récente d'abord). Chaque logiciel garde la convention de nommage de son projet
open source (clé « naming » de sources.json) :
    betaflight  betaflight_<version>_<MCU>_<CARTE>[_<révision>].hex
                ex. betaflight_4.5.5_STM32F405_AIRDRONEF405.hex
    inav        inav_<version>_<CIBLE>.hex
                ex. inav_10.0.0-rc2_AIRDRONEF405.hex
    ardupilot   fichiers du build (arducopter.apj, arducopter_with_bl.hex...) ;
                la carte est le début du tag : <CARTE>-<version>,
                ex. AirdroneFC1H562-4.8.0-dev-rc2
Les fichiers qui ne suivent pas la convention de leur logiciel sont listés dans
« Autres fichiers ».

Usage : GITHUB_TOKEN=... python3 scripts/build_page.py --out _site
"""
import argparse
import datetime as dt
import html
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

API = "https://api.github.com"
ROOT = Path(__file__).resolve().parent.parent
# Fichier -> carte (et MCU quand le nom le donne), selon la convention du projet.
ASSET_RES = {
    # Build par carte de Betaflight ; un build local ajoute la révision git.
    "betaflight": re.compile(
        r"^betaflight_(?P<ver>[^_]+)_(?P<mcu>[A-Z]+32[A-Z0-9]+)_"
        r"(?P<board>[A-Za-z0-9_-]+?)(?:_[0-9a-f]{7,40})?\.(?:hex|bin)$"),
    "inav": re.compile(r"^inav_(?P<ver>[^_]+)_(?P<board>[A-Za-z0-9_-]+)\.hex$"),
}
# Tag -> carte, pour les projets dont les fichiers ne nomment pas la carte.
TAG_RES = {
    # Les tags upstream (Copter-4.6.0...) nomment le véhicule, pas la carte.
    "ardupilot": re.compile(
        r"^(?!(?:Copter|Plane|Rover|Sub|Tracker|AntennaTracker|Blimp|AP_Periph)-)"
        r"(?P<board>[A-Za-z][A-Za-z0-9_]*)-\d"),
}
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
        try:
            batch = api_get(f"/repos/{repo}/releases?per_page=100&page={page}")
        except urllib.error.HTTPError as err:
            if err.code != 404:
                raise
            print(f"  dépôt introuvable, ignoré : {repo}", file=sys.stderr)
            return []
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


def classify(naming, tag, asset_name):
    """Retourne (carte, MCU) du fichier, ou (UNCLASSIFIED, "")."""
    m = ASSET_RES.get(naming, re.compile(r"$^")).match(asset_name)
    if m:
        return m["board"].upper(), m.groupdict().get("mcu") or ""
    m = TAG_RES.get(naming, re.compile(r"$^")).match(tag)
    if m:
        return m["board"].upper(), ""
    return UNCLASSIFIED, ""


def collect(sources):
    """Retourne {logiciel: {carte: {"mcu": str, "releases": [entrée, ...]}}}."""
    firmwares = {}
    for src in sources:
        boards = firmwares.setdefault(src["firmware"], {})
        for rel in fetch_releases(src["repo"]):
            if not rel["assets"]:
                print(f"  ignorée (aucun fichier) : {src['repo']} {rel['tag_name']}",
                      file=sys.stderr)
                continue
            placed = [(asset, *classify(src.get("naming", ""), rel["tag_name"], asset["name"]))
                      for asset in rel["assets"]]
            # Les fichiers annexes d'une release (SHA256SUMS, notes...) vont avec
            # les cartes de cette release.
            rel_boards = sorted({b for _, b, _ in placed if b != UNCLASSIFIED})
            expanded = []
            for asset, board, mcu in placed:
                targets = [board] if board != UNCLASSIFIED or not rel_boards else rel_boards
                expanded += [(asset, t, mcu) for t in targets]
            for asset, board, mcu in expanded:
                info = boards.setdefault(board, {"mcu": "", "releases": {}})
                info["mcu"] = info["mcu"] or mcu.upper()
                entry = info["releases"].setdefault(rel["id"], {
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
    for boards in firmwares.values():
        for info in boards.values():
            info["releases"] = sorted(info["releases"].values(), key=lambda e: e["date"],
                                      reverse=True)
    return firmwares


def slug(*parts):
    return "-".join(re.sub(r"[^a-z0-9]+", "-", p.lower()).strip("-") for p in parts)


def release_table(entries):
    e = html.escape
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
    return ('<div class="scroll"><table><thead><tr><th>Release</th><th>Date</th>'
            f'<th>Fichiers</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>')


def render(firmwares, generated):
    e = html.escape
    sections, nav = [], []
    for fw, boards in firmwares.items():
        if not boards:
            continue
        order = sorted(b for b in boards if b != UNCLASSIFIED)
        if UNCLASSIFIED in boards:
            order.append(UNCLASSIFIED)
        blocks = []
        for board in order:
            info = boards[board]
            mcu = f' <span class="muted">{e(info["mcu"])}</span>' if info["mcu"] else ""
            blocks.append(f'<h3 id="{e(slug(fw, board))}">{e(board)}{mcu}</h3>'
                          f'{release_table(info["releases"])}')
        sections.append(f'<section id="{e(slug(fw))}"><h2>{e(fw)}</h2>'
                        f'{"".join(blocks)}</section>')
        links = " · ".join(f'<a href="#{e(slug(fw, b))}">{e(b)}</a>' for b in order)
        nav.append(f'<li><a href="#{e(slug(fw))}"><strong>{e(fw)}</strong></a> : {links}</li>')
    template = (ROOT / "template.html").read_text(encoding="utf-8")
    return (template
            .replace("{{NAV}}", f'<ul>{"".join(nav)}</ul>' if nav else "")
            .replace("{{SECTIONS}}", "\n".join(sections) or "<p>Aucune release publiée.</p>")
            .replace("{{GENERATED}}", e(generated)))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="_site")
    args = parser.parse_args()
    sources = json.loads((ROOT / "sources.json").read_text(encoding="utf-8"))
    firmwares = collect(sources)
    generated = dt.datetime.now(dt.timezone.utc).strftime("%d/%m/%Y %H:%M UTC")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(render(firmwares, generated), encoding="utf-8")
    (out / "releases.json").write_text(json.dumps(firmwares, indent=2, ensure_ascii=False),
                                       encoding="utf-8")
    count = sum(len(b) for b in firmwares.values())
    print(f"Page générée dans {out}/ ({len(firmwares)} logiciel(s), {count} carte(s))")


if __name__ == "__main__":
    main()
