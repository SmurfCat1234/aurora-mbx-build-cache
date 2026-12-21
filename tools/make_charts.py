"""Draw the report's charts as plain SVG files in ../images.

Every number is typed below with its source, so the charts can be redrawn
when a measurement changes:  python tools/make_charts.py
No third-party packages are needed.
"""
from pathlib import Path
from html import escape

OUT = Path(__file__).resolve().parent.parent / "images"
OUT.mkdir(exist_ok=True)

FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
# Dimmed dark theme (close to GitHub's "dark dimmed"), easy on the eyes on light and dark pages.
BG, PANEL, BORDER = "#1b1f25", "#252b33", "#3d444d"
INK, QUIET, AXIS, GRID = "#eef3f8", "#a8b2bd", "#848d97", "#30363d"
GREY, BLUE = "#6e7781", "#539bf5"
BLUES = ["#2f5f9e", "#3f7fd0", "#539bf5", "#96d0ff"]
STATUS = {  # one colour per status, same in every picture
    "released": "#57ab5a",
    "ok": "#57ab5a",
    "review": "#c69026",
    "noreply": "#a8b2bd",
    "rejected": "#636e7b",
    "ours": "#539bf5",
    "problem": "#e5534b",
    "chapter": "#c4ccd4",
}
STATUS_WORDS = {
    "problem": "problem we found",
    "ours": "our test or workaround",
    "released": "released / fixed",
    "review": "waiting for review",
    "noreply": "no reply yet",
    "rejected": "rejected",
}
ICON = {"problem": "\u2757", "ours": "\U0001f52c", "released": "\u2705", "ok": "\u2705",
        "review": "\u23f3", "noreply": "\U0001f4ac", "rejected": "\u274c", "chapter": ""}

# Every link the pictures use. The SVGs are clickable when opened as a page (or with <object>);
# GitHub shows README images as plain <img>, where links and hover do not work.
MBX = "https://github.com/jdx/mr-boxington"
mpr = lambda n: f"{MBX}/pull/{n}"
mis = lambda n: f"{MBX}/issues/{n}"
mdi = lambda n: f"{MBX}/discussions/{n}"
rel = lambda v: f"{MBX}/releases/tag/{v}"
apr = lambda n: f"https://github.com/Aurora-Viewer/Aurora-Viewer/pull/{n}"
FORK6 = "https://github.com/SmurfCat1234/mr-boxington/pull/6"
FORK1307 = "https://github.com/SmurfCat1234/mr-boxington/tree/fix/cc-short-name-manifests"
CHECK1307 = "https://github.com/jdx/mr-boxington/issues/1307#issuecomment-7920770154"
WINGET = "https://github.com/microsoft/winget-pkgs/pull/510776"
CARGO = "https://github.com/rust-lang/cargo/issues/17453"
TOOL = {"sccache": "https://github.com/mozilla/sccache", "kache": "https://github.com/kunobi-ninja/kache",
        "Forge": "https://github.com/0xtlt/forge", "Relax": "https://github.com/makepad/relax",
        "Blaze": "https://github.com/indexable-inc/blaze", "Flint": "https://github.com/Ataraxy-Labs/flint"}
L = lambda name, url: (name, url)  # a linked piece of text

STYLE = (f'<style>a{{cursor:pointer}}.lk{{text-decoration:underline dotted {AXIS}}}'
         f'a:hover .lk,.lk:hover{{fill:#96d0ff;text-decoration:underline solid #96d0ff}}'
         '.node text{pointer-events:none}.node .lk,.node a text{pointer-events:auto}'
         '.box{transition:fill-opacity .15s,stroke-width .15s}.node:hover .box{fill-opacity:.3;stroke-width:2.6}'
         '.vbar{transition:opacity .15s}.vbar:hover{opacity:.75}</style>')


def link_attr(url):
    return f'href="{escape(url)}" xlink:href="{escape(url)}" target="_blank" rel="noopener"'


def rich(x, y, segs, size=13, fill=INK, weight=400, anchor="start"):
    """Text whose pieces may be links: segs = "plain" or ["plain", ("linked", url), ...]."""
    if isinstance(segs, (str, tuple)):
        segs = [segs]
    parts = []
    for s in segs:
        if isinstance(s, tuple):
            parts.append(f'<a {link_attr(s[1])}><tspan class="lk">{escape(s[0])}</tspan></a>')
        else:
            parts.append(f'<tspan>{escape(s)}</tspan>')
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" font-weight="{weight}" '
            f'text-anchor="{anchor}">{"".join(parts)}</text>')


def text(x, y, s, size=13, fill=INK, weight=400, anchor="start", italic=False):
    style = ' font-style="italic"' if italic else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" '
            f'font-weight="{weight}" text-anchor="{anchor}"{style}>{escape(s)}</text>')


def svg(width, height, body, title):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'viewBox="0 0 {width} {height}" '
            f'width="{width}" height="{height}" role="img" aria-label="{escape(title)}" '
            f'font-family="{FONT}">\n<title>{escape(title)}</title>\n{STYLE}\n'
            f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="10" '
            f'fill="{BG}" stroke="{BORDER}"/>\n' + "\n".join(body) + "\n</svg>\n")


# Light theme: the same picture with GitHub's light colours, in images/light/.
# README picks it with <picture> for readers on a light theme; the website has a switch.
LIGHT = {
    "#1b1f25": "#ffffff", "#252b33": "#f6f8fa", "#3d444d": "#d0d7de", "#eef3f8": "#1f2328",
    "#a8b2bd": "#59636e", "#848d97": "#8c959f", "#30363d": "#eaeef2", "#6e7781": "#8c959f",
    "#2f5f9e": "#80ccff", "#3f7fd0": "#54aeff", "#539bf5": "#0969da", "#96d0ff": "#0550ae",
    "#57ab5a": "#1a7f37", "#c69026": "#9a6700", "#636e7b": "#8c959f", "#e5534b": "#cf222e",
    "#c4ccd4": "#57606a", "#1d3048": "#ddf4ff",
}
LIGHT_RE = __import__("re").compile("|".join(LIGHT), __import__("re").I)


def save(name, content):
    (OUT / name).write_text(content, encoding="utf-8", newline="\n")
    (OUT / "light").mkdir(exist_ok=True)
    light = LIGHT_RE.sub(lambda m: LIGHT[m.group(0).lower()], content)
    (OUT / "light" / name).write_text(light, encoding="utf-8", newline="\n")
    print("wrote", OUT / name, "+ light")


def mins(s):
    m, sec = divmod(round(s), 60)
    return f"{m} min {sec} s" if m else f"{s:g} s"


def legend_row(x, y, keys):
    out = []
    for k in keys:
        c = STATUS[k]
        out.append(f'<rect x="{x}" y="{y - 13}" width="18" height="18" rx="4" fill="{c}" fill-opacity="0.18" stroke="{c}" stroke-width="1.5"/>')
        out.append(text(x + 9, y + 1, ICON[k], 10.5, INK, anchor="middle"))
        out.append(text(x + 24, y, STATUS_WORDS[k], 12, QUIET))
        x += 36 + len(STATUS_WORDS[k]) * 6.4
    return out


# 0. Overview for the top of the report: every measured effect, as change against plain Cargo.
# Source: final benchmark 20 Dec 2026 (final-bench-2.5.1) and the 21 Dec re-check (mbx-share-recheck).
def at_a_glance():
    setups = [("Plain Cargo", GREY), ("mbx today (2.5.1 + Aurora main)", BLUES[2]),
              (["After the ", L("#1306", mis(1306)), " fix (+ share_workspace_root)"], BLUES[3])]
    rows = [  # name, sub, unit, values, extra (label, value) drawn as an outlined bar
        ("Second fresh clone", "same commit, built once before", "time", [746.2, 481.2, 21.6],
         ("Windows today, safe setting", 687.0)),
        ("Undo an edit, rebuild", "back to a state built before", "time", [57, 6.4, 4.0], None),
        ("Disk, two clones", "their build output", "GB", [13.2, 10.3, 7.1], None),
        ("One-line edit, rebuild", "the normal edit loop", "time", [56, 62, 45], None),
        ("First build of a new commit", "once, while the cache fills", "time", [690, 871, 807], None),
    ]
    W, left, maxw, y0, bh, gap = 980, 250, 380, 128, 20, 26
    title = "mbx compared with plain Cargo: what gets faster or smaller, and by how much"
    b = [text(24, 36, title, 18, INK, 600),
         text(24, 60, "Aurora Viewer on Windows 11, 20 Dec 2026 (one sample per bar, shorter is better); % = change against plain Cargo", 12.5, QUIET)]
    x = 24
    for name, c in setups:
        b.append(f'<rect x="{x}" y="{81}" width="12" height="12" rx="2" fill="{c}"/>')
        b.append(rich(x + 18, 92, name, 12.5, INK))
        x += 30 + (len(name) if isinstance(name, str) else 44) * 6.6
    y = y0
    for name, sub, unit, vals, extra in rows:
        n_bars = len(vals) + (1 if extra else 0)
        top = y
        b.append(text(24, y + 14, name, 14.5, INK, 600))
        b.append(text(24, y + 32, sub, 12, QUIET))
        peak = max(vals + ([extra[1]] if extra else []))
        bars = [(vals[i], setups[i][1], False) for i in range(len(vals))]
        if extra:
            bars.insert(2, (extra[1], BLUE, True))
        for k, (v, c, outline) in enumerate(bars):
            w = max(v / peak * maxw, 3)
            fill = f'fill="none" stroke="{c}" stroke-width="1.5" stroke-dasharray="4 3"' if outline else f'fill="{c}"'
            b.append(f'<rect class="vbar" x="{left}" y="{y}" width="{w:.1f}" height="{bh}" rx="2" {fill}/>')
            lab = mins(v) if unit == "time" else f"{v:g} GB"
            if outline:
                lab = f"{lab}  ({extra[0]})"
            b.append(text(left + w + 8, y + 15, lab, 12.5, INK))
            if v != vals[0] or k > 0:
                pct = round((v / vals[0] - 1) * 100)
                if k > 0:
                    good = pct < 0
                    col = STATUS["released"] if good else STATUS["review"]
                    s = f"\u2212{-pct} %" if pct < 0 else f"+{pct} %"
                    b.append(f'<rect x="{W - 112}" y="{y + 1}" width="84" height="{bh - 2}" rx="9" fill="{col}" fill-opacity="0.18" stroke="{col}"/>')
                    b.append(text(W - 70, y + 15, s, 13, col, 700, anchor="middle"))
            y += bh + 4
        b.append(f'<line x1="{left}" x2="{left}" y1="{top - 4}" y2="{y}" stroke="{AXIS}"/>')
        y += gap
    b.append(text(24, y + 2, "Dashed bar: the setting we use on Windows until mbx #1306 is fixed (build scripts not cached), re-checked 21 Dec.", 11.5, QUIET))
    b.append(text(24, y + 20, "The one-line edit with the #1306 fix is the second edit onward; the first edit in a cache-restored clone took 396 s.", 11.5, QUIET))
    save("at-a-glance.svg", svg(W, y + 38, b, title))


# 1. Hero: second fresh clone. Source: final benchmark 20 Dec 2026 (final-bench-2.5.1).
def second_clone():
    rows = [
        ("Plain Cargo", "no cache", 746.2, GREY),
        ("mbx 2.5.1", "Aurora before 21 Dec", 503.8, BLUES[1]),
        ("mbx 2.5.1 + Aurora main", [L("#6898", apr(6898)), ", ", L("#6940", apr(6940)), " merged, mbx defaults"], 481.2, BLUES[2]),
        ("Safe Windows setting today", ["build scripts not cached until ", L("#1306", mis(1306)), " ships (21 Dec)"], 687.0, STATUS["ours"]),
        ("+ share_workspace_root", ["needs the ", L("#1306", mis(1306)), " fix released"], 21.6, BLUES[3]),
    ]
    n = len(rows)
    W, left, maxw, y0, step = 900, 300, 420, 96, 52
    title = "A second clone of a built commit: 12 min 26 s plain, 8 min with mbx, 22 s once #1306 ships"
    b = [text(24, 36, title, 17, INK, 600),
         text(24, 60, "Second fresh clone of the same Aurora commit, wall clock, Windows 11, 20–21 Dec 2026 (shorter is better)", 12.5, QUIET)]
    peak = max(r[2] for r in rows)
    for i, (name, sub, v, c) in enumerate(rows):
        y = y0 + i * step
        b.append(text(24, y + 12, name, 14))
        b.append(rich(24, y + 30, sub, 12, QUIET))
        w = max(v / peak * maxw, 3)
        b.append(f'<rect class="vbar" x="{left}" y="{y}" width="{w:.1f}" height="28" rx="3" fill="{c}"><title>{escape(name)}: {mins(v)}</title></rect>')
        b.append(text(left + w + 10, y + 19, mins(v), 14, INK, 600 if i == n - 1 else 400))
    b.append(f'<line x1="{left}" x2="{left}" y1="{y0 - 8}" y2="{y0 + n * step - 16}" stroke="{AXIS}"/>')
    b.append(text(24, y0 + n * step + 14, "Rows 1–3 and 5 are the 20 Dec benchmark; row 4 is a re-check on 21 Dec with the Windows workaround (Aurora main 3ff368e9).", 11.5, QUIET))
    save("second-clone.svg", svg(W, y0 + n * step + 34, b, title))


# 2. Final benchmark in five panels. Source: final-bench-2.5.1 (20 Dec 2026).
def final_benchmark():
    setups = ["Plain Cargo", "mbx 2.5.1", "mbx + PRs", "mbx + PRs + share"]
    colours = [GREY, BLUES[0], BLUES[1], BLUES[3]]
    panels = [  # title, unit, values (None = not measured), note on a value
        ("Second clone", "s", [746, 504, 481, 21.6], {}),
        ("First build, empty cache", "s", [690, 875, 871, 807], {}),
        ("One-line edit", "s", [56, None, 62, 45], {3: "45 s (2nd edit)"}),
        ("Undo the edit", "s", [57, None, 6.4, 4.0], {}),
        ("Disk, two clones", "GB", [13.2, 10.6, 10.3, 7.1], {}),
    ]
    W, left, pw, gap, y0, step = 1040, 180, 152, 18, 110, 40
    title = "mbx wins on clones, undo and disk; the first build of a commit costs 17-27 % more"
    b = [text(24, 36, title, 17, INK, 600),
         text(24, 60, "Final benchmark, 20 Dec 2026, Aurora main 9233d08, one sample per bar (shorter is better)", 12.5, QUIET)]
    for i, s in enumerate(setups):
        y = y0 + i * step
        b.append(f'<rect x="24" y="{y + 3}" width="12" height="12" rx="2" fill="{colours[i]}"/>')
        b.append(text(44, y + 14, s, 13))
    for p, (name, unit, vals, notes) in enumerate(panels):
        x = left + p * (pw + gap)
        b.append(text(x, y0 - 18, name, 12.5, INK, 600))
        b.append(f'<line x1="{x}" x2="{x}" y1="{y0 - 6}" y2="{y0 + 4 * step - 14}" stroke="{AXIS}"/>')
        peak = max(v for v in vals if v is not None)
        for i, v in enumerate(vals):
            y = y0 + i * step
            if v is None:
                b.append(text(x + 6, y + 14, "not measured", 11.5, QUIET, italic=True))
                continue
            w = max(v / peak * (pw - 62), 2)
            b.append(f'<rect class="vbar" x="{x}" y="{y}" width="{w:.1f}" height="20" rx="2" fill="{colours[i]}"><title>{escape(setups[i])}, {escape(name)}: {v:g} {unit}</title></rect>')
            label = notes.get(i, f"{v:g} {unit}")
            b.append(text(x + w + 5, y + 14, label, 11.5, INK))
    b.append(text(24, y0 + 4 * step + 16, "mbx + PRs = Aurora #6898 and #6940, merged into Aurora main on 21 Dec. + share = share_workspace_root on; not safe until mbx #1306 is fixed. The first edit in a cache-restored clone took 396 s.", 11.5, QUIET))
    save("final-benchmark.svg", svg(W, y0 + 4 * step + 36, b, title))


# 3. Tools compared. Source: 18 Dec tool benchmark (older Aurora commit, busy PC) + final benchmark row.
def tools_compared():
    rows = [  # name, sub, first build %, second clone %, no-change rebuild seconds (label)
        ("No cache", "18 Dec", 100, 100, (1, "1 s")),
        ("sccache", "18 Dec", 80, 106, (188, "188 s")),
        ("kache", "18 Dec", None, 53, (122, "122 s")),
        ("mbx 2.2.0", "18 Dec", 86, 82, (24, "24 s")),
        ("mbx 2.5.1", "20 Dec, current Aurora", 127, 68, (11.5, "3-12 s")),
    ]
    W, left, pw, gap, y0, step = 940, 230, 200, 30, 112, 44
    title = "Only mbx is fast on a second clone and on a no-change rebuild"
    b = [text(24, 36, title, 17, INK, 600),
         text(24, 60, "Build time as % of the same run's no-cache build; no-change rebuild in seconds (shorter is better)", 12.5, QUIET)]
    heads = ["First build, empty cache", "Second clone, same commit", "Rebuild, nothing changed"]
    for p, h in enumerate(heads):
        x = left + p * (pw + gap)
        b.append(text(x, y0 - 18, h, 12.5, INK, 600))
        b.append(f'<line x1="{x}" x2="{x}" y1="{y0 - 6}" y2="{y0 + len(rows) * step - 16}" stroke="{AXIS}"/>')
    for i, (name, sub, a, c, (s, slabel)) in enumerate(rows):
        y = y0 + i * step
        last = i == len(rows) - 1
        url = MBX if name.startswith("mbx") else TOOL.get(name)
        b.append(rich(24, y + 13, [L(name, url)] if url else name, 14, INK, 600 if last else 400))
        b.append(text(24, y + 29, sub, 11.5, QUIET))
        fill = BLUE if last else GREY
        for p, (v, lab, peak) in enumerate([(a, f"{a}%" if a else "", 130), (c, f"{c}%", 130), (s, slabel, 190)]):
            x = left + p * (pw + gap)
            if v is None:
                b.append(text(x + 6, y + 16, "timed out", 12, QUIET, italic=True))
                continue
            w = max(v / peak * (pw - 70), 2)
            b.append(f'<rect class="vbar" x="{x}" y="{y}" width="{w:.1f}" height="22" rx="2" fill="{fill}"><title>{escape(name)}: {lab}</title></rect>')
            b.append(text(x + w + 6, y + 16, lab, 12.5))
    yb = y0 + len(rows) * step
    b.append(text(24, yb + 16, "18 Dec rows: older Aurora commit, a busy PC, mbx not yet able to cache inside Aurora's build gate. 20 Dec row: final benchmark,", 11.5, QUIET))
    b.append(text(24, yb + 34, "relative to that day's plain Cargo build (690 s cold, 746 s second clone); no-change rebuild 3.3 s (with PRs) to 11.5 s (one-off).", 11.5, QUIET))
    save("tools-compared.svg", svg(W, yb + 54, b, title))


# 4. Misses in the second clone, run by run. Source: mbx summary + explain, runs 4-7 (19 Dec) and final benchmark (20 Dec).
def misses_by_run():
    rows = [
        ("Run 4", ["mbx with ", L("#1240", mpr(1240)), " + ", L("#1241", mpr(1241)), " only"], 14, 10),
        ("Run 5", "+ fix 1 (inactive without fix 2)", 16, 44),
        ("Run 6", "+ fix 2", 51, 10),
        ("Run 7", "+ fixes 4, 5 and Aurora fix 6", 59, 1),
        ("20 Dec", "all eight fixes + share_workspace_root", 60, 1),
    ]
    W, left, unit, y0, step = 900, 300, 6.4, 100, 46
    title = "Rebuilt steps in a second clone fell to 1 as the fixes landed"
    b = [text(24, 36, title, 17, INK, 600),
         text(24, 60, "Compile steps mbx looked up in the second clone: green came from the cache, red was rebuilt", 12.5, QUIET)]
    for i, (run, sub, hits, miss) in enumerate(rows):
        y = y0 + i * step
        b.append(text(24, y + 12, run, 14, INK, 600 if i == len(rows) - 1 else 400))
        b.append(rich(24, y + 29, sub, 11.5, QUIET))
        wh, wm = hits * unit, miss * unit
        b.append(f'<rect x="{left}" y="{y}" width="{wh:.1f}" height="24" fill="{STATUS["released"]}" fill-opacity="0.75" class="vbar"><title>{hits} cached</title></rect>')
        b.append(f'<rect x="{left + wh:.1f}" y="{y}" width="{wm:.1f}" height="24" fill="{STATUS["problem"]}" fill-opacity="0.75" class="vbar"><title>{miss} rebuilt</title></rect>')
        b.append(text(left + wh + wm + 10, y + 17, f"{hits} cached / {miss} rebuilt", 13))
    yb = y0 + len(rows) * step
    b.append(f'<line x1="{left}" x2="{left}" y1="{y0 - 8}" y2="{yb - 14}" stroke="{AXIS}"/>')
    b.append(text(24, yb + 8, "Fresh cache each run, two clones of one commit. Runs 4-7 used pre-release mbx builds; their wall times are not comparable.", 11.5, QUIET))
    save("misses-by-run.svg", svg(W, yb + 28, b, title))


# 5. Disk use as clones add up. Source: final benchmark step 5 (two clones measured), projected linearly beyond that.
def disk_projection():
    n = range(1, 11)
    plain = [6.6 * k for k in n]                 # 13.2 GB for two clones -> 6.6 GB each
    mbx = [7.2 + 3.4 * (k - 1) for k in n]       # 7.2 GB first clone (cache + target), +3.4 GB per extra clone
    W, H, x0, x1, ya, yb = 900, 452, 80, 700, 90, 360
    title = "Each extra clone costs about 3.4 GB with mbx on a Dev Drive, 6.6 GB without"
    b = [text(24, 36, title, 17, INK, 600),
         text(24, 60, "New disk space used by N built clones of Aurora, GB (lower is better). Two clones measured, the rest projected.", 12.5, QUIET)]
    top = 70
    X = lambda k: x0 + (k - 1) / 9 * (x1 - x0)
    Y = lambda v: yb - v / top * (yb - ya)
    for t in range(0, top + 1, 10):
        b.append(f'<line x1="{x0}" x2="{x1}" y1="{Y(t):.1f}" y2="{Y(t):.1f}" stroke="{GRID}"/>')
        b.append(text(x0 - 10, Y(t) + 4, str(t), 11.5, QUIET, anchor="end"))
    for k in n:
        b.append(text(X(k), yb + 20, str(k), 11.5, QUIET, anchor="middle"))
    b.append(text((x0 + x1) / 2, yb + 44, "Number of clones built", 12, QUIET, anchor="middle"))
    for series, colour, label, width in [(plain, GREY, f"Plain Cargo: {plain[-1]:.0f} GB", 3), (mbx, BLUE, f"mbx 2.5.1: {mbx[-1]:.0f} GB", 3.5)]:
        pts = " ".join(f"{X(k):.1f},{Y(v):.1f}" for k, v in zip(n, series))
        b.append(f'<polyline points="{pts}" fill="none" stroke="{colour}" stroke-width="{width}"/>')
        b.append(text(x1 + 12, Y(series[-1]) + 4, label, 13, INK))
    b.append(f'<line x1="{X(2):.1f}" x2="{X(2):.1f}" y1="{ya - 6}" y2="{yb}" stroke="{AXIS}" stroke-dasharray="4 4"/>')
    b.append(text(X(2) + 6, ya + 2, "measured up to here", 11.5, QUIET))
    for v in (plain[1], mbx[1]):
        b.append(f'<circle cx="{X(2):.1f}" cy="{Y(v):.1f}" r="4" fill="{INK}"/>')
    b.append(text(24, H - 14, "With share_workspace_root (not safe yet) the second clone added almost nothing (7.1 GB for two), until its first edit (+2.8 GB).", 11.5, QUIET))
    save("disk-projection.svg", svg(W, H, b, title))


# 6. How one compile goes through mbx (explanation, no data).
def how_mbx_works():
    W, H = 900, 360
    title = "Every compile asks the cache first; a hit is cloned in without compiling"
    b = [text(24, 36, title, 17, INK, 600)]
    b.append('<defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
             f'<path d="M0 0L10 5L0 10z" fill="{AXIS}"/></marker></defs>')

    def box(x, y, w, h, words, accent=False):
        stroke, fill = (BLUE, "#1d3048") if accent else (AXIS, PANEL)
        out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="{stroke}" stroke-width="{2 if accent else 1.25}"/>']
        lines = words.split("\n")
        for i, line in enumerate(lines):
            out.append(text(x + w / 2, y + h / 2 + 5 + (i - (len(lines) - 1) / 2) * 17, line, 13.5, INK, 600 if accent else 400, "middle"))
        return out

    def arrow(d, label=None, lx=0, ly=0):
        out = [f'<path d="{d}" fill="none" stroke="{AXIS}" stroke-width="1.4" marker-end="url(#arr)"/>']
        if label:
            out.append(text(lx, ly, label, 12, QUIET))
        return out

    y1, bw, bh = 70, 180, 52
    xs = [24, 252, 480, 708]
    for x, words in zip(xs, ["cargo build", "mbx Cargo shim", "Aurora build gate\n(its rustc wrapper)", "mbx compile step"]):
        b += box(x, y1, 168, bh, words)
    for a, c in zip(xs, xs[1:]):
        b += arrow(f"M{a + 168} {y1 + bh / 2}H{c - 4}")
    # decision
    cx, cy = 792, 200
    b.append(f'<polygon points="{cx - 92},{cy} {cx},{cy - 42} {cx + 92},{cy} {cx},{cy + 42}" fill="{PANEL}" stroke="{AXIS}" stroke-width="1.25"/>')
    b.append(text(cx, cy - 2, "Same inputs", 13.5, INK, 400, "middle"))
    b.append(text(cx, cy + 15, "seen before?", 13.5, INK, 400, "middle"))
    b += arrow(f"M{cx} {y1 + bh}V{cy - 46}")
    b += box(380, cy - 26, 210, 52, "Compile\n(rustc or cl.exe)")
    b += arrow(f"M{cx - 92} {cy}H{594}", "no: a miss", 610, cy - 8)
    b += box(380, 292, 210, 52, "Store the result\nin the cache")
    b += arrow(f"M485 {cy + 26}V288")
    b += box(660, 292, 216, 52, "Clone the result into\nthis clone's target", accent=True)
    b += arrow(f"M{cx} {cy + 42}V288")
    b.append(text(cx - 8, 262, "yes: a hit, seconds", 12, QUIET, anchor="end"))
    b += arrow("M590 318H656", "then", 604, 310)
    b.append(text(24, 236, "The cache lives on a disk that", 12, QUIET))
    b.append(text(24, 253, "can clone files: a Dev Drive on", 12, QUIET))
    b.append(text(24, 270, "Windows, APFS on macOS, btrfs or", 12, QUIET))
    b.append(text(24, 287, "XFS on Linux. A clone shares the", 12, QUIET))
    b.append(text(24, 304, "same disk blocks, so it is fast", 12, QUIET))
    b.append(text(24, 321, "and costs almost no space.", 12, QUIET))
    save("how-mbx-works.svg", svg(W, H, b, title))


# 7. How we got here: one overview and four chapter diagrams, drawn as branching flows.
#    Links for every item are in the README text under each picture.
ARROW = ('<defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
         f'orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="{AXIS}"/></marker></defs>')


class N:  # a box in a flow; head, lines and tag may hold links (see rich), href links the whole box
    def __init__(self, x, y, w, h, st, head, lines=(), tag="", href=None):
        self.x, self.y, self.w, self.h, self.st, self.head, self.lines, self.tag, self.href = x, y, w, h, st, head, lines, tag, href

    cx = property(lambda s: s.x + s.w / 2)

    def draw(self):
        c = STATUS[self.st]
        dash = ' stroke-dasharray="5 4"' if self.st == "rejected" else ""
        rect = (f'<rect class="box" x="{self.x}" y="{self.y}" width="{self.w}" height="{self.h}" rx="8" fill="{c}" '
                f'fill-opacity="0.13" stroke="{c}" stroke-width="1.5"{dash}/>')
        out = ['<g class="node">']
        if self.href:
            out.append(f'<a {link_attr(self.href)}><title>{escape(self.href)}</title>{rect}</a>')
        else:
            out.append(rect)
        out.append(rich(self.x + 12, self.y + 22, self.head, 13.5, INK, 600))
        for i, line in enumerate(self.lines):
            out.append(rich(self.x + 12, self.y + 40 + i * 16, line, 12, QUIET))
        if self.tag:
            tag = self.tag if isinstance(self.tag, list) else [self.tag]
            icon = ICON.get(self.st, "")
            out.append(rich(self.x + 12, self.y + self.h - 11, ([icon + " "] if icon else []) + tag, 12, c, 600))
        out.append('</g>')
        return out


class Box:  # a container around a group of boxes
    def __init__(self, x, y, w, h, label):
        self.x, self.y, self.w, self.h, self.label = x, y, w, h, label

    cx = property(lambda s: s.x + s.w / 2)

    def draw(self):
        return [f'<rect x="{self.x}" y="{self.y}" width="{self.w}" height="{self.h}" rx="10" fill="{PANEL}" '
                f'fill-opacity="0.6" stroke="{BORDER}" stroke-width="1.25"/>',
                text(self.x + 14, self.y + 22, self.label, 13, INK, 600)]


def link(a, b, label=None):
    """Arrow from a to b: down-and-across when b is lower, straight across when on the same row."""
    if b.y >= a.y + a.h:
        sy, ey = a.y + a.h, b.y
        mid = sy + 14 if label is None else (sy + ey) / 2
        d = f"M{a.cx:.1f} {sy}V{mid:.1f}H{b.cx:.1f}V{ey - 3}"
    elif b.x > a.x:
        d = f"M{a.x + a.w} {a.y + a.h / 2}H{b.x - 3}"
    else:
        d = f"M{a.x} {a.y + a.h / 2}H{b.x + b.w + 3}"
    out = [f'<path d="{d}" fill="none" stroke="{AXIS}" stroke-width="1.4" marker-end="url(#arr)"/>']
    if label:
        out.append(text(b.cx + 8, (a.y + a.h + b.y) / 2 + 16, label, 11.5, QUIET))
    return out


def flow(name, title, sub, items, links, H, legend=False, foot=None):
    b = [ARROW, text(24, 36, title, 17, INK, 600), text(24, 58, sub, 12.5, QUIET)]
    for it in items:
        if isinstance(it, Box):
            b += it.draw()
    for a, z, *lab in links:
        b += link(a, z, *lab)
    for it in items:
        if isinstance(it, N):
            b += it.draw()
    y = H - 20
    if foot:
        b.append(text(24, y, foot, 11.5, QUIET))
        y -= 22
    if legend:
        b += legend_row(24, y, ["problem", "ours", "released", "review", "noreply", "rejected"])
    save(name, svg(900, H, b, title))


def journey_overview():
    T, Lx, R, w, h = 315, 24, 630, 270, 86   # trunk, left and right columns
    ys = [190, 306, 422, 538]
    p = N(240, 80, 420, 66, "problem", "Every new clone rebuilt Aurora from scratch",
          ["~1,060 build steps each; build folders had grown to ~1.13 TB"])
    trunk = [N(T, ys[0], w, h, "chapter", "1 · Choose a cache tool", [[L("mbx (Mr Boxington)", MBX), " against 6 others"]], "mbx chosen · 18 Dec"),
             N(T, ys[1], w, h, "chapter", "2 · mbx skipped Aurora's gate", [["the gate is a rustc wrapper (", L("#1239", mdi(1239)), ")"]], "18–19 Dec"),
             N(T, ys[2], w, h, "chapter", "3 · Misses between clones", ["10–44 steps rebuilt per clone"], "19–20 Dec"),
             N(T, ys[3], w, h, "chapter", "Final benchmark", ["2nd clone: 746 s → 504 s → 22 s"], "20 Dec")]
    side = [(0, Lx, "rejected", "Other tools rejected",
             [[L("sccache", TOOL["sccache"]), ", ", L("kache", TOOL["kache"]), ", ", L("Forge", TOOL["Forge"]), ","],
              [L("Relax", TOOL["Relax"]), ", ", L("Blaze", TOOL["Blaze"]), ", ", L("Flint", TOOL["Flint"])]], "rejected", None),
            (0, R, "released", "Install fixes on the way",
             [[L("doctor", mpr(1231)), ", ", L("Scoop docs", mpr(1228)), ", ", L("WinGet", WINGET)]],
             [L("2 released", rel("v2.3.0")), " · 1 waiting"], None),
            (1, Lx, "released", "Two mbx fixes", [[L("#1241", mpr(1241)), " wrapper, ", L("#1240", mpr(1240)), " /EXPORT"]],
             [L("released in v2.4.0", rel("v2.4.0"))], None),
            (1, R, "ours", "First cache hits", ["14 cached, 10 rebuilt"], "run 4 · 19 Dec", None),
            (2, Lx, "released", "Six fixes in mbx",
             [["fixes ", L("1", mpr(1260)), ", ", L("2", mpr(1262)), ", ", L("3", mpr(1259)), ", ", L("4", mpr(1270)), ", ",
               L("5", mpr(1261)), " and ", L("7", mpr(1253))]], [L("released in v2.5.0", rel("v2.5.0"))], None),
            (2, R, "released", "Two fixes in Aurora", [[L("#6898", apr(6898)), " and ", L("#6940", apr(6940))]], "merged 21 Dec", None),
            (3, Lx, "ours", "Random compiler crashes", ["PC hardware: CPU back to", "defaults, rerun once"], "our workaround", None),
            (3, R, "problem", "22 s needs a setting", ["share_workspace_root, which", ["led to bug ", L("#1306", mis(1306))]], "see chapter 4", None)]
    sides = [(trunk[k], N(x, ys[k], 246, h, st, hd, ln, tg, hr)) for k, x, st, hd, ln, tg, hr in side]
    grp = Box(24, 664, 852, 146, "4 · After the benchmark, 21 Dec")
    xs = [40, 251, 462, 673]
    c = [N(xs[0], 698, 195, 96, "problem", "Wrong file restored", [[L("#1306", mis(1306)), " · Windows only"], "another clone's file"],
           [L("fix waiting for review", FORK6)]),
         N(xs[1], 698, 195, 96, "problem", "aws-lc-sys misses", [[L("#1307", mis(1307)), " · Windows only"], "256 C files rebuilt"],
           [L("fix passed on Aurora", CHECK1307)]),
         N(xs[2], 698, 195, 96, "ok", "Linux check", ["GCC 13.3 in WSL", "C++ part of Aurora"], "no fix needed"),
         N(xs[3], 698, 187, 96, "noreply", "Ideas for mbx",
           [[L("#1299", mdi(1299)), " ", L("#1300", mdi(1300)), " ", L("#1303", mdi(1303))], [L("#1304", mdi(1304)), " ", L("#1305", mis(1305))]],
           "no reply yet")]
    links = [(p, trunk[0])] + [(a, z) for a, z in zip(trunk, trunk[1:])] + sides + [(trunk[3], grp)]
    flow("how-we-got-here.svg", "How we got here: one problem, four chapters, a branch at every step",
         "Overview. Grey boxes are the main steps; coloured boxes branch off them. Underlined words are links.",
         [grp, p, *trunk, *[z for _, z in sides], *c], links, 872, legend=True)


def journey_tools():
    p = N(240, 80, 420, 62, "problem", "We need builds reused across clones", ["one fresh clone per task, ~1,060 build steps each"])
    xs, w = [24, 194, 364, 534, 704], 160
    t = [N(xs[0], 186, w, 104, "rejected", [L("sccache", TOOL["sccache"])], ["2nd clone 52 min", "vs 49 min no cache"], "little gain", TOOL["sccache"]),
         N(xs[1], 186, w, 104, "rejected", [L("kache", TOOL["kache"])], ["2nd clone 26 min", "no-change rebuild 2 min"], "slower than mbx", TOOL["kache"]),
         N(xs[2], 186, w, 104, "ok", [L("mbx", MBX), " 2.2.0"], [[L("(Mr Boxington)", MBX)], "2nd clone 40 min", "no-change rebuild 24 s"], "chosen", MBX),
         N(xs[3], 186, w, 104, "rejected", [L("Forge", TOOL["Forge"]), " · ", L("Relax", TOOL["Relax"])],
           [[L("Blaze", TOOL["Blaze"]), " · ", L("Flint", TOOL["Flint"])], "no Windows / no gate"], "rejected"),
         N(xs[4], 186, w, 104, "noreply", "Cargo shared storage", ["nightly only", "saves disk, not time"], [L("watching cargo#17453", CARGO)], CARGO)]
    i = [N(xs[1], 344, w, 80, "released", [L("doctor", mpr(1231)), " on NTFS"], ["claimed hard links"], [L("fixed in v2.3.0", rel("v2.3.0"))], mpr(1231)),
         N(xs[2], 344, w, 80, "released", [L("Scoop", mpr(1228)), " install docs"], ["missing from docs"], [L("fixed in v2.3.0", rel("v2.3.0"))], mpr(1228)),
         N(xs[3], 344, w, 80, "review", [L("WinGet", WINGET), " package"], ["for mbx 2.2.0"], "waiting for review", WINGET)]
    flow("chapter-1-tools.svg", "1 · Choosing a cache tool (18 Dec)",
         "Five candidates; installing the chosen one turned up three small fixes. Underlined words are links.",
         [p, *t, *i], [(p, x) for x in t] + [(t[2], x, None) for x in i], 478,
         foot="Minutes from a busy PC and an older Aurora commit: they show the shape, not exact times.")


def journey_gate():
    p = N(200, 80, 500, 64, "problem", "mbx 2.2.0 cached nothing for Aurora",
          ["Aurora's build gate is a rustc wrapper, and mbx stepped aside for wrappers"])
    d = N(300, 186, 300, 64, "ours", ["We asked in discussion ", L("#1239", mdi(1239))], ["with a working patch"], "", mdi(1239))
    a = N(120, 296, 300, 80, "released", [L("#1241", mpr(1241)), " · cache inside the wrapper"], ["new setting wrap_existing_wrapper"],
          [L("released in v2.4.0", rel("v2.4.0"))], mpr(1241))
    b2 = N(480, 296, 300, 80, "released", [L("#1240", mpr(1240)), " · /EXPORT: link flags"], ["so the viewer exe can be cached"],
           [L("released in v2.4.0", rel("v2.4.0"))], mpr(1240))
    r = N(300, 420, 300, 80, "ours", "First cache hits for Aurora", ["2nd clone: 14 cached, 10 rebuilt"], "run 4 · 19 Dec")
    flow("chapter-2-gate.svg", "2 · Making mbx cache inside Aurora's build gate (18–19 Dec)",
         "One discussion, two fixes, both released a day later. Underlined words are links.", [p, d, a, b2, r],
         [(p, d), (d, a), (d, b2), (a, r), (b2, r)], 530)


def journey_misses():
    p = N(200, 80, 500, 64, "problem", "A second clone still rebuilt 10–44 steps",
          ["clone paths, timestamps and git files got into the cache keys"])
    gm = Box(24, 184, 560, 244, "In mbx: 6 fixes, each sent as a discussion with a patch")
    ga = Box(600, 184, 276, 244, "In Aurora: 2 pull requests")
    w, xs, ys = 168, [40, 216, 392], [218, 326]
    fx = [("1 · MSVC C objects", 1254, 1260), ("2 · find cl.exe", 1255, 1262), ("3 · app icon resource", 1256, 1259),
          ("4 · git log file", 1257, 1270), ("5 · C++ clone path", 1258, 1261), ("7 · incremental", 1251, 1253)]
    boxes = [N(xs[k % 3], ys[k // 3], w, 92, "released", h, [[L(f"#{d}", mdi(d)), " → ", L(f"#{pr}", mpr(pr))]],
               [L("released in v2.5.0", rel("v2.5.0"))], mpr(pr)) for k, (h, d, pr) in enumerate(fx)]
    au = [N(616, 218, 244, 92, "released", "6 · shader folder", [[L("#6898", apr(6898)), ", found at run time"]], [L("merged 21 Dec", apr(6898))], apr(6898)),
          N(616, 326, 244, 92, "released", "8 · skin and add-on folders", [[L("#6940", apr(6940)), ", found at run time"]], [L("merged 21 Dec", apr(6940))], apr(6940))]
    r = N(200, 472, 500, 66, "ours", "Final benchmark, 20 Dec", ["2nd clone: 746 s plain → 504 s mbx → 22 s with every fix + share"])
    flow("chapter-3-misses.svg", "3 · Removing the misses between clones (19–20 Dec)",
         "Discussion → fix for each miss; fixes 1–5 and 7 shipped in mbx v2.5.0, 6 and 8 merged in Aurora", [gm, ga, p, *boxes, *au, r],
         [(p, gm), (p, ga), (gm, r), (ga, r)], 580)


def journey_after():
    p = N(240, 80, 420, 62, "ours", "After the final benchmark (20–21 Dec)", ["daily use, a closer look, other systems"])
    xs, w = [24, 241, 458, 675], 201
    c1 = [N(xs[0], 186, w, 96, "problem", "Wrong file restored", [[L("#1306", mis(1306)), " · Windows"], "another clone's locales.rs"], "bug found", mis(1306)),
          N(xs[0], 316, w, 96, "ours", "Workaround in use", ["share off, build scripts", "not cached, a scanner"], "since 21 Dec"),
          N(xs[0], 446, w, 96, "review", ["Fix: ", L("fork PR #6", FORK6)], ["every path spelling", "tests 13/13 locally"], "waiting for review", FORK6)]
    c2 = [N(xs[1], 186, w, 96, "problem", "aws-lc-sys always misses", [[L("#1307", mis(1307)), " · Windows"], "8.3 short paths"], "bug found", mis(1307)),
          N(xs[1], 316, w, 96, "ours", [L("Fix on a fork branch", FORK1307)], ["probe: 256 of 256 hit"], "our fix", FORK1307),
          N(xs[1], 446, w, 96, "ok", "Aurora check passed", ["2nd clone: 0 C misses", "(was 257); PR not opened"], [L("results on #1307", CHECK1307)], CHECK1307)]
    c3 = [N(xs[2], 186, w, 96, "ours", "Linux check", ["GCC 13.3 in WSL", "C++ part, 4 clones"], "our test"),
          N(xs[2], 316, w, 96, "ok", "Shared across clones", ["4 hits / 0 misses"], "no fix needed")]
    c4 = [N(xs[3], 186, w, 112, "noreply", "Ideas for mbx",
            [[L("#1303", mdi(1303)), " concurrent clones"], [L("#1304", mdi(1304)), " carry incremental"],
             [L("#1299", mdi(1299)), " ", L("#1300", mdi(1300)), " ", L("#1305", mis(1305))]], "no reply yet")]
    links = [(p, c1[0]), (p, c2[0]), (p, c3[0]), (p, c4[0]), (c1[0], c1[1]), (c1[1], c1[2]),
             (c2[0], c2[1]), (c2[1], c2[2]), (c3[0], c3[1])]
    flow("chapter-4-after.svg", "4 · What we found after the benchmark (21 Dec)",
         "Two Windows bugs (one fix waiting for review, one tested), a good Linux result, four ideas",
         [p, *c1, *c2, *c3, *c4], links, 580)


# 8. Our own disk history (a snapshot, not a benchmark). Source: cleanup log 17-18 Dec, Get-PSDrive and mbx stats 19 Dec.
def disk_history():
    rows = [
        ("All Rust build data on our PC", [("Before: per-clone folders on 3 drives", 1130, "~1,130 GB (102 folders, deleted)", GREY),
                                           ("After: one 300 GB Dev Drive", 234, "234 GB used, incl. test clones", BLUE)]),
        ("Cache, all projects", [("if every project kept its own", 160.5, "160.5 GiB if each project kept its own", GREY),
                                 ("shared store", 16.4, "16.4 GiB shared", BLUE)]),
    ]
    W, left, maxw, y0 = 900, 250, 380, 96
    title = "Our build data went from about 1.13 TB on three drives to one shared store"
    b = [text(24, 36, title, 17, INK, 600),
         text(24, 60, "A snapshot of our own PC on 19 Dec 2026, not a benchmark: the two sides cover different weeks and work", 12.5, QUIET)]
    y = y0
    for group, bars in rows:
        b.append(text(24, y + 26, group, 14))
        for _, v, lab, c in bars:
            w = max(v / 1130 * maxw, 3)
            b.append(f'<rect x="{left}" y="{y}" width="{w:.1f}" height="24" rx="2" fill="{c}"/>')
            b.append(text(left + w + 8, y + 17, lab, 13))
            y += 32
        y += 22
    b.append(f'<line x1="{left}" x2="{left}" y1="{y0 - 8}" y2="{y - 30}" stroke="{AXIS}"/>')
    save("disk-history.svg", svg(W, y + 4, b, title))


if __name__ == "__main__":
    at_a_glance()
    second_clone()
    final_benchmark()
    tools_compared()
    misses_by_run()
    disk_projection()
    how_mbx_works()
    journey_overview()
    journey_tools()
    journey_gate()
    journey_misses()
    journey_after()
    disk_history()
