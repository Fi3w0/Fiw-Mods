#!/usr/bin/env python3
"""Update the FIW Mods README and dashboard from CurseForge.

CurseForge's own API needs a key, so the numbers come from the public CFWidget mirror.
Every download count is CurseForge only. previous_downloads in mods.json is the final Modrinth
count (2026-12-30), shown once as a side note and never added in.
"""

import html
import json
import re
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODS = ROOT / "mods.json"
README = ROOT / "README.md"
HERO = ROOT / "assets" / "hero.svg"
START = "<!-- stats:start -->"
END = "<!-- stats:end -->"
USER_AGENT = "Fiw-Mods/1.0 (https://github.com/Fi3w0/Fiw-Mods)"
API = "https://api.cfwidget.com"
PAGE = "https://www.curseforge.com/minecraft/mc-mods"
PROFILE = "https://www.curseforge.com/members/fi3w0/projects"

LOADERS = {
    "fabric": "Fabric",
    "neoforge": "NeoForge",
    "forge": "Forge",
    "quilt": "Quilt",
}

COLORS = ["#3fb950", "#2f81f7", "#a371f7", "#d29922", "#f778ba", "#79c0ff", "#8b949e", "#ff7b72"]
FONT = "system-ui, -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"


def esc(value):
    return html.escape(str(value), quote=True)


def get_json(url):
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    request = urllib.request.Request(url, headers=headers)
    for attempt in range(4):
        # CFWidget answers 202 without data while it fetches a project it has not cached.
        with urllib.request.urlopen(request, timeout=30) as response:
            if response.status == 200:
                return json.load(response)
        time.sleep(5 * (attempt + 1))
    raise RuntimeError("no data yet")


def file_version(file):
    """Mod version out of a file title such as 'Fiw Graves 1.3.0 (Fabric 26.3)'."""
    match = re.search(r"(\d+(?:\.\d+)+\S*) \(", file.get("display", ""))
    return match.group(1) if match else ""


def minecraft_key(version):
    return tuple(int(part) for part in re.findall(r"\d+", version))


def parse_date(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def relative_date(value):
    date = parse_date(value)
    if not date:
        return "—"
    days = (datetime.now(timezone.utc) - date).days
    if days <= 0:
        return "today"
    if days == 1:
        return "1d ago"
    if days < 30:
        return f"{days}d ago"
    if days < 365:
        return f"{days // 30}mo ago"
    return f"{days // 365}y ago"


def short_name(name):
    return name[4:] if name.startswith("FIW ") else name


def mc_range(versions):
    if not versions:
        return "—"
    ordered = sorted(versions, key=minecraft_key)
    if len(ordered) == 1:
        return f"{ordered[0]} (1 version)"
    return f"{ordered[0]} to {ordered[-1]} ({len(ordered)} versions)"


def loaders_text(loaders):
    return " · ".join(LOADERS.get(loader, loader.title()) for loader in loaders) or "—"


def previous_text(previous):
    return f"+{previous:,} earlier on Modrinth" if previous else "across all mods"


def build_hero(results, total, previous, loaders_union, latest_mc, version_count, checked):
    successful = [mod for mod in results if mod["downloads"] >= 0]
    by_downloads = sorted(successful, key=lambda mod: mod["downloads"], reverse=True)

    latest_release = max(
        (mod for mod in successful if mod["latest_date_parsed"]),
        key=lambda mod: mod["latest_date_parsed"],
        default=None,
    )
    if latest_release:
        release_name = short_name(latest_release["name"])
        release_version = latest_release["latest_version"]
        release_date = (latest_release["latest_date"] or "")[:10]
        release_sub = f"v{release_version} · {release_date}"
    else:
        release_name = "—"
        release_sub = "no release data"

    tiles = [
        ("CURSEFORGE DOWNLOADS", f"{total:,}", previous_text(previous), "#3fb950"),
        ("CATALOG", f"{len(results)} mods", loaders_union, "#8b949e"),
        ("LATEST MINECRAFT", latest_mc, f"{version_count} versions covered", "#8b949e"),
        ("LATEST RELEASE", release_name, release_sub, "#8b949e"),
    ]
    tile_markup = []
    for index, (label, value, subtext, subcolor) in enumerate(tiles):
        x = 32 + index * 288
        # Monospace glyphs are about 0.62 em wide; keep long names inside the 236 px tile.
        value_size = min(26 if index == 3 else 34, int(236 / (0.62 * max(len(value), 1))))
        tile_markup.append(
            f'<rect x="{x}" y="94" width="272" height="104" rx="10" fill="#151c27" stroke="#263040"/>'
            f'<text x="{x + 18}" y="120" fill="#8b949e" font-size="14" font-family="{MONO}" letter-spacing="0.8">{esc(label)}</text>'
            f'<text x="{x + 18}" y="160" fill="#f0f6fc" font-size="{value_size}" font-weight="700" font-family="{MONO}">{esc(value)}</text>'
            f'<text x="{x + 18}" y="184" fill="{subcolor}" font-size="15" font-family="{FONT}">{esc(subtext)}</text>'
        )

    share_mods = [mod for mod in by_downloads if mod["downloads"] > 0]
    segments = []
    legend = []
    if share_mods and total:
        widths = [round(1136 * mod["downloads"] / total) for mod in share_mods]
        widths[-1] += 1136 - sum(widths)
        x = 32
        slot = 1136 / len(share_mods)
        legend_size = 15 if len(share_mods) <= 7 else 13
        for index, (mod, width) in enumerate(zip(share_mods, widths)):
            color = COLORS[index % len(COLORS)]
            segments.append(f'<rect x="{x}" y="244" width="{width}" height="18" fill="{color}"/>')
            percent = round(100 * mod["downloads"] / total)
            lx = 32 + index * slot
            legend.append(
                f'<rect x="{lx:.1f}" y="276" width="8" height="8" rx="2" fill="{color}"/>'
                f'<text x="{lx + 14:.1f}" y="284" fill="#c9d1d9" font-size="{legend_size}" font-family="{FONT}">'
                f'{esc(short_name(mod["name"]))} {percent}%</text>'
            )
            x += width
    else:
        segments.append('<rect x="32" y="244" width="1136" height="18" rx="5" fill="#263040"/>')

    total_text = f"{total:,}"
    aria = (
        f"FIW Mods dashboard: {total_text} CurseForge downloads across {len(results)} mods, "
        f"latest Minecraft {latest_mc}, checked {checked}."
    )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="320" viewBox="0 0 1200 320" role="img" aria-label="{esc(aria)}">
<title>FIW Mods dashboard</title>
<desc>{esc(aria)}</desc>
<defs>
<clipPath id="card"><rect x="1" y="1" width="1198" height="318" rx="14"/></clipPath>
<clipPath id="share-bar"><rect x="32" y="244" width="1136" height="18" rx="5"/></clipPath>
<linearGradient id="accent" x1="0" y1="0" x2="1" y2="0">
<stop offset="0" stop-color="#3fb950"/>
<stop offset="1" stop-color="#2f81f7"/>
</linearGradient>
<pattern id="grid" width="32" height="32" patternUnits="userSpaceOnUse">
<path d="M 32 0 L 0 0 0 32" fill="none" stroke="#192230" stroke-width="1"/>
</pattern>
</defs>
<rect x="1" y="1" width="1198" height="318" rx="14" fill="#0f141c"/>
<g clip-path="url(#card)">
<rect x="1" y="1" width="1198" height="318" fill="url(#grid)" opacity="0.35"/>
<circle cx="1100" cy="30" r="220" fill="#3fb950" opacity="0.06"/>
<circle cx="980" cy="320" r="260" fill="#2f81f7" opacity="0.05"/>
<rect x="1" y="1" width="1198" height="3" fill="url(#accent)" opacity="0.9"/>
</g>
<rect x="1" y="1" width="1198" height="318" rx="14" fill="none" stroke="#263040" stroke-width="1.5"/>
<text x="32" y="48" fill="#f0f6fc" font-size="32" font-weight="700" font-family="{FONT}">FIW MODS</text>
<text x="212" y="48" fill="#8b949e" font-size="18" font-family="{FONT}">Mostly server-side, multi-loader. By Fi3w0.</text>
<rect x="900" y="26" width="268" height="30" rx="15" fill="#151c27" stroke="#263040"/>
<circle cx="918" cy="41" r="4.5" fill="#3fb950"/>
<text x="932" y="46" fill="#c9d1d9" font-size="14" font-family="{MONO}">SYNCED {esc(checked)}</text>
<line x1="32" y1="76" x2="1168" y2="76" stroke="#1e2736"/>
{''.join(tile_markup)}
<text x="32" y="232" fill="#8b949e" font-size="14" font-family="{MONO}" letter-spacing="0.8">DOWNLOAD SHARE BY MOD</text>
<text x="1168" y="232" text-anchor="end" fill="#6e7681" font-size="14" font-family="{MONO}">Updated daily from CurseForge</text>
<g clip-path="url(#share-bar)">
{''.join(segments)}
</g>
{''.join(legend)}
</svg>
'''


def build_card(mod):
    name = esc(mod["name"])
    summary = esc(mod["summary"])
    page = mod["page"]
    links = [("CurseForge", page)] if mod["on_curseforge"] else []
    if mod["repo"]:
        links.append(("GitHub", f"https://github.com/{mod['repo']}"))
    link_markup = " · ".join(f'<a href="{esc(url)}">{label}</a>' for label, url in links)
    banner = f"assets/banners/{mod['curseforge']}.jpg"
    art = ""
    if (ROOT / banner).exists():
        art = f'<a href="{esc(page)}"><img src="{banner}" width="100%" alt="{name} banner"></a><br>\n'
    icon = ""
    if mod.get("icon_url"):
        icon = (
            f'<a href="{esc(page)}"><img src="{esc(mod["icon_url"])}" width="40" height="40" '
            f'align="left" alt="{name} icon"></a>'
        )

    downloads = f"{mod['downloads']:,}" if mod["downloads"] >= 0 else "—"
    if mod["latest_version"]:
        latest = (
            f'<a href="{esc(mod["latest_url"])}"><code>v{esc(mod["latest_version"])}</code></a>'
        )
    else:
        latest = "—"

    stats = f'<a href="{esc(page)}"><strong>{downloads}</strong></a> downloads · {latest}'
    if not mod["on_curseforge"]:
        stats = "Not on CurseForge yet"

    updated = f"Updated {relative_date(mod['latest_date'])}" if mod["latest_date"] else "No release data"
    mc = mc_range(mod["game_versions"])
    loaders = loaders_text(mod["loaders"])

    return f'''<td width="50%" valign="top">
{art}{icon}<strong><a href="{esc(page)}">{name}</a></strong><br>
<sub>{stats}</sub>
<br><br>
{summary}<br>
<sub>{esc(updated)} · MC {esc(mc)}</sub><br>
<sub>{esc(loaders)}</sub><br>
<sub>{link_markup}</sub>
</td>'''


def build_utility_card(results, total, version_count):
    return f'''<td width="50%" valign="top">
<strong>All {len(results)} projects</strong><br>
<sub>Daily snapshot from CurseForge</sub>
<br><br>
Each mod has its own GitHub repo and CurseForge page.<br>
<sub>{total:,} CurseForge downloads · {version_count} Minecraft versions</sub><br>
<sub><a href="https://github.com/Fi3w0">GitHub profile</a> · <a href="{PROFILE}">CurseForge profile</a> · <a href="mods.json">mods.json</a> · <a href="https://github.com/Fi3w0/Fiw-Mods/actions/workflows/update.yml">Sync status</a></sub>
</td>'''


def build_cards(results, total, version_count):
    cards = [build_card(mod) for mod in results]
    if len(cards) % 2:
        cards.append(build_utility_card(results, total, version_count))

    rows = []
    for index in range(0, len(cards), 2):
        rows.append("<tr>\n" + "\n".join(cards[index:index + 2]) + "\n</tr>")
    return "<table>\n" + "\n".join(rows) + "\n</table>"


def build_matrix(results):
    lines = [
        "<details>",
        "<summary><strong>Full Minecraft version and loader matrix</strong></summary>",
        "",
        "| Mod | Latest | Released | Minecraft | Loaders | CurseForge downloads |",
        "| --- | --- | --- | --- | --- | ---: |",
    ]
    for mod in results:
        name = esc(mod["name"])
        page = mod["page"]
        latest = (
            f'[v{mod["latest_version"]}]({mod["latest_url"]})'
            if mod["latest_version"]
            else "—"
        )
        released = (mod["latest_date"] or "")[:10] or "—"
        versions = ", ".join(mod["game_versions"]) or "—"
        loaders = ", ".join(LOADERS.get(loader, loader.title()) for loader in mod["loaders"]) or "—"
        downloads = f"{mod['downloads']:,}" if mod["downloads"] >= 0 else "—"
        lines.append(
            f"| [{name}]({page}) | {latest} | {released} | {versions} | {loaders} | {downloads} |"
        )

    lines += ["", "</details>"]
    return "\n".join(lines)


def build_block(results, total, previous, loaders_union, latest_mc, version_count, checked):
    alt = (
        f"FIW Mods dashboard: {total:,} CurseForge downloads across {len(results)} mods, "
        f"supporting {loaders_union.replace(' / ', ', ')}; latest Minecraft {latest_mc}."
    )
    return "\n".join(
        [
            f'<p><a href="{PROFILE}"><img src="assets/hero.svg" alt="{esc(alt)}"></a></p>',
            "",
            "## Mods",
            "",
            f"**{total:,} CurseForge downloads** · **{len(results)} mods** · {esc(loaders_union)} · latest **Minecraft {esc(latest_mc)}**",
            "",
            build_cards(results, total, version_count),
            "",
            build_matrix(results),
            "",
            f'<sub>Checked {esc(checked)} · stats from CurseForge ({previous_text(previous)}, not counted here) · generated by <a href="scripts/update.py">scripts/update.py</a> from <a href="mods.json">mods.json</a>.</sub>',
        ]
    )


def main():
    mods = json.loads(MODS.read_text(encoding="utf-8"))
    results = []
    total = 0
    previous = sum(mod.get("previous_downloads", 0) for mod in mods)

    for mod in mods:
        name = mod["name"]
        slug = mod["curseforge"]
        repo = mod.get("repo")  # left out when the source is private
        summary = mod.get("summary", "—")
        page = f"{PAGE}/{slug}"

        if "curseforge_id" not in mod:      # not published there yet: the card links to the source
            results.append({
                "name": name, "repo": repo, "curseforge": slug, "summary": summary, "icon_url": mod.get("icon"),
                "page": f"https://github.com/{repo}", "on_curseforge": False, "downloads": -1,
                "latest_version": "", "latest_url": "", "latest_date": None, "latest_date_parsed": None,
                "game_versions": mod.get("game_versions", []), "loaders": mod.get("loaders", []),
            })
            continue

        try:
            project = get_json(f"{API}/{mod['curseforge_id']}")
            files = project["files"]
            downloads = project["downloads"]["total"]
        except Exception as error:
            print(f"{slug}: {error}")
            results.append({
                "name": name,
                "repo": repo,
                "curseforge": slug,
                "summary": summary,
                "page": page,
                "on_curseforge": True,
                "icon_url": mod.get("icon"),
                "downloads": -1,
                "latest_version": "",
                "latest_url": page,
                "latest_date": None,
                "latest_date_parsed": None,
                "game_versions": [],
                "loaders": [],
            })
            continue

        total += downloads
        latest = max(files, key=lambda file: file.get("uploaded_at", "")) if files else None
        latest_date = latest.get("uploaded_at") if latest else None
        tags = {tag for file in files for tag in file.get("versions", [])}

        results.append({
            "name": name,
            "repo": repo,
            "curseforge": slug,
            "summary": summary,
            "page": page,
            "on_curseforge": True,
            "icon_url": project.get("thumbnail"),
            "downloads": downloads,
            "latest_version": file_version(latest) if latest else "",
            "latest_url": latest["url"] if latest else f"{page}/files",
            "latest_date": latest_date,
            "latest_date_parsed": parse_date(latest_date),
            "game_versions": sorted(
                (tag for tag in tags if tag[0].isdigit()), key=minecraft_key, reverse=True
            ),
            "loaders": sorted(key for key, label in LOADERS.items() if label in tags),
        })

    if not any(mod["downloads"] >= 0 for mod in results):
        raise SystemExit("all CurseForge requests failed")

    results.sort(key=lambda mod: (-mod["downloads"], mod["name"].lower()))
    game_versions = sorted(
        {game for mod in results for game in mod["game_versions"]},
        key=minecraft_key,
        reverse=True,
    )
    latest_mc = game_versions[0] if game_versions else "—"
    loader_names = sorted(
        {LOADERS.get(loader, loader.title()) for mod in results for loader in mod["loaders"]},
        key=str.lower,
    )
    loaders_union = " / ".join(loader_names) or "—"
    checked = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    HERO.parent.mkdir(parents=True, exist_ok=True)
    HERO.write_text(
        build_hero(results, total, previous, loaders_union, latest_mc, len(game_versions), checked),
        encoding="utf-8",
    )

    block = build_block(results, total, previous, loaders_union, latest_mc, len(game_versions), checked)
    text = README.read_text(encoding="utf-8")
    if START not in text or END not in text:
        raise SystemExit("README markers missing")

    before, rest = text.split(START, 1)
    _, after = rest.split(END, 1)
    README.write_text(f"{before}{START}\n{block}\n{END}{after}", encoding="utf-8")
    print(f"updated {len(results)} mods, {total:,} downloads")


if __name__ == "__main__":
    main()
