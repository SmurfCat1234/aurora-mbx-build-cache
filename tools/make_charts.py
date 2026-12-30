"""Draw the report's charts as plain SVG files in ../images.

The measured numbers come from data/measurements.json, so the charts can be redrawn
when a measurement changes:  python tools/make_charts.py
No third-party packages are needed.
"""
import sys
from pathlib import Path
from html import escape

OUT = Path(__file__).resolve().parent.parent / "images"
OUT.mkdir(exist_ok=True)

FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
# Soft grey-blue pictures with solid, deeper boxes. The same colours as the website.
BG, PANEL, BORDER = "#3a4358", "#465069", "#566180"
INK, QUIET, AXIS, GRID = "#f6f8fc", "#c0c9d9", "#a3aec4", "#4c5670"
LINE = "#dbe1ec"  # small text inside a box
MARK = "#10151f"  # the sign inside a status mark
GREY, BLUE = "#949fb6", "#8cbcff"
ACC, ACC2, GOLD = "#7db4ff", "#5b84c6", "#ffd166"  # mbx today, older or special setups, in testing
STATUS = {  # one colour per status, same in every picture
    "step": "#a9b4c8",     # a main step of the story
    "done": "#6fdc93",     # merged, released, checked
    "wait": "#f7c851",     # being worked on or waiting
    "todo": "#8fc0ff",     # next on our side
    "problem": "#ff938c",  # not fixed
    "off": "#efaaa5",      # rejected or withdrawn
}
FILL = {"step": "#232a38", "done": "#154a2c", "wait": "#5a410b", "todo": "#163f78", "problem": "#7a2329", "off": "#4d282d"}  # solid box colours
STATUS_WORDS = {"done": "done", "wait": "in progress or waiting", "todo": "next on our side",
                "problem": "the problem", "off": "rejected or withdrawn"}


def icon(x, y, st):
    """A small round status mark, centred on x, y."""
    c = STATUS[st]
    g = {"done": '<path d="M-3.4 .2L-1 2.7L3.6 -2.5"/>', "wait": '<path d="M0 -3.4V.3L2.6 1.9"/>',
         "todo": '<path d="M-3.3 0H3M.4 -2.8L3.2 0L.4 2.8"/>', "problem": '<path d="M0 -3.6V.8M0 3.2V3.4"/>',
         "off": '<path d="M-2.5 -2.5L2.5 2.5M2.5 -2.5L-2.5 2.5"/>'}.get(st)
    if not g:
        return ""
    return (f'<g transform="translate({x:.1f} {y:.1f})"><circle r="7" fill="{c}"/>'
            f'<g fill="none" stroke="{MARK}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{g}</g></g>')


# Every link the pictures use. The SVGs are clickable when opened as a page (or with <object>);
# GitHub shows README images as plain <img>, where links and hover do not work.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from data import DATA, one, span  # noqa: E402  every measured number is in data/measurements.json

MBX = "https://github.com/jdx/mr-boxington"
mpr = lambda n: f"{MBX}/pull/{n}"
mis = lambda n: f"{MBX}/issues/{n}"
mdi = lambda n: f"{MBX}/discussions/{n}"
rel = lambda v: f"{MBX}/releases/tag/{v}"
apr = lambda n: f"https://github.com/Aurora-Viewer/Aurora-Viewer/pull/{n}"
CHECK1307 = "https://github.com/jdx/mr-boxington/issues/1307#issuecomment-7920770154"
WINGET = "https://github.com/microsoft/winget-pkgs/pull/510776"
CARGO = "https://github.com/rust-lang/cargo/issues/17453"
TOOL = {"sccache": "https://github.com/mozilla/sccache", "kache": "https://github.com/kunobi-ninja/kache",
        "Forge": "https://github.com/0xtlt/forge", "Relax": "https://github.com/makepad/relax",
        "Blaze": "https://github.com/indexable-inc/blaze", "Flint": "https://github.com/Ataraxy-Labs/flint"}
L = lambda name, url: (name, url)  # a linked piece of text

STYLE = (f'<style>a{{cursor:pointer}}.lk{{text-decoration:underline dotted {AXIS}}}'
         f'a:hover .lk,.lk:hover{{fill:#bcd7ff;text-decoration:underline solid #bcd7ff}}'
         '.node text{pointer-events:none}.node .lk,.node a text{pointer-events:auto}'
         '.box{transition:stroke-width .15s}.node:hover .box{stroke-width:3}'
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
            f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="6" '
            f'fill="{BG}" stroke="{BORDER}"/>\n' + "\n".join(body) + "\n</svg>\n")


# Light theme: the same picture with GitHub's light colours, in images/light/.
# README picks it with <picture> for readers on a light theme; the website has a switch.
LIGHT = {
    "#3a4358": "#e6ebf4", "#465069": "#d9e0ec", "#566180": "#bcc7d9", "#f6f8fc": "#141a26", "#c0c9d9": "#4a566b",
    "#a3aec4": "#6b778e", "#4c5670": "#d0d8e6", "#dbe1ec": "#2f3848", "#10151f": "#ffffff", "#949fb6": "#8d98ab", "#8cbcff": "#1f5fcf",
    "#7db4ff": "#2563d9", "#5b84c6": "#86a9e6", "#ffd166": "#dc9d0a", "#a9b4c8": "#556074", "#6fdc93": "#1a6330",
    "#f7c851": "#6f4b00", "#8fc0ff": "#174fae", "#ff938c": "#a9221a", "#efaaa5": "#87403c", "#232a38": "#fbfcfe",
    "#154a2c": "#bfe8ca", "#5a410b": "#fbe09a", "#163f78": "#c3dbff", "#7a2329": "#fac1bd", "#4d282d": "#f3d6d3",
    "#bcd7ff": "#0c428c",
}
LIGHT_RE = __import__("re").compile("|".join(LIGHT), __import__("re").I)


def bigger(content, k=1.12):
    """The front page's pictures: their text a little larger, to sit well beside the page's own text."""
    return __import__("re").sub(r'font-size="([\d.]+)"', lambda m: f'font-size="{float(m.group(1)) * k:.1f}"', content)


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
        out += [icon(x + 7, y - 4, k), text(x + 20, y, STATUS_WORDS[k], 12, QUIET)]
        x += 46 + len(STATUS_WORDS[k]) * 5.9
    return out


def hbar(x, y, w, h, c, tip, dashed=False):
    fill = f'fill="none" stroke="{c}" stroke-width="1.5" stroke-dasharray="4 3"' if dashed else f'fill="{c}"'
    return f'<rect class="vbar" x="{x:.1f}" y="{y}" width="{w:.1f}" height="{h}" rx="2" {fill}><title>{escape(tip)}</title></rect>'


# 0. Overview for the top of the report: mbx 2.6.0 against plain Cargo, both on the laptop, 25 and 26 Dec 2026. Every bar is the mean of its runs.
MEAN = lambda w, keys: (lambda r: sum(r) / len(r))([v for k in keys for v in DATA["measurements"][w + k]["runs"]])


def at_a_glance():
    P, M, N = "laptop260-cargo.", "laptop260-on.", "laptop260-today-on."
    rows = [  # name, sub, keys, whose mbx numbers, colour, words instead of a percentage
        ("Build a new clone", "of a commit built before", ("new-clone",), M, GOLD, None),
        ("First edit in that clone", "one changed file", ("first-edit",), M, GOLD, "a little slower"),
        ("Later small edits", "two files, three rounds", ("edit-places", "edit-people"), M, GOLD, "2 to 4 s more"),
        ("Very first build", "empty cache", ("first-build",), M, GOLD, "a little slower"),
    ]
    W, left, maxw, y0, bh = 900, 280, 350, 112, 22
    show = lambda v: mins(round(v))
    b = [text(24, 36, "mbx 2.6.0 against plain Cargo", 18, INK, 600),
         text(24, 58, "Aurora Viewer on one Windows 11 laptop, 25 and 26 Dec 2026. Shorter is better; each pair of bars has its own scale.", 12.5, QUIET)]
    x = 24
    for name, col in [("mbx", GOLD), ("Plain Cargo", GREY)]:
        b.append(f'<rect x="{x}" y="76" width="12" height="12" rx="2" fill="{col}"/>')
        b.append(text(x + 18, 87, name, 12.5, INK)); x += 18 + len(name) * 7 + 24
    y = y0
    for name, sub, keys, who, col, say in rows:
        plain, v = min(DATA['measurements'][P + keys[0]]['runs']) if keys == ('first-build',) else MEAN(P, keys), MEAN(who, keys)
        b.append(text(24, y + 16, name, 14.5, INK, 600)); b.append(text(24, y + 34, sub, 12, QUIET))
        k = maxw / max(plain, v)
        b.append(hbar(left, y, max(3, v * k), bh, col, f"mbx: {show(v)}"))
        b.append(text(left + max(3, v * k) + 8, y + 16, show(v), 12.5, INK, 600))
        b.append(hbar(left, y + bh + 4, plain * k, 12, GREY, f"Plain Cargo: {show(plain)}"))
        b.append(text(left + plain * k + 8, y + bh + 14, show(plain), 12, QUIET))
        p = round((v / plain - 1) * 100)
        change = say or ("about the same" if abs(v / plain - 1) < .04 else f"\u2212{-p} %" if p < 0 else f"+{p} %")
        b.append(text(W - 24, y + 16, change, 14, QUIET if change == "about the same" else STATUS["done"] if v < plain and not say else STATUS["wait"], 700, anchor="end"))
        y += bh + 38
    b.append(f'<line x1="{left}" x2="{left}" y1="{y0 - 8}" y2="{y - 16}" stroke="{AXIS}"/>')
    b.append(text(24, y + 8, "One to three runs per number. mbx as our script sets it up. A third file varied too much to compare (section 4).", 11.5, QUIET))
    save("at-a-glance.svg", svg(W, y + 26, b, "mbx 2.6.0 against plain Cargo"))


# 0a. The same laptop: today's Aurora, and Aurora with our patch.
def laptop_steps():
    ways = [("laptop260-cargo.", "Plain Cargo", GREY), ("laptop260-on.", "mbx", GOLD)]
    rows = [("Build a new clone", "of a commit built before", ["new-clone"]), ("First edit in that clone", "one changed file", ["first-edit"]),
            ("Later small edits", "files B and C of the table", ("edit-places", "edit-people")), ("Commit, then edit", "one changed file", ["commit-edit"]),
            ("A clone 10 commits newer", "", ["newer-clone"]), ("Very first build", "empty cache", ["first-build"])]
    have = lambda w, keys: all(w + k in DATA["measurements"] for k in keys)
    bar = lambda w, keys: min(DATA["measurements"][w + keys[0]]["runs"]) if w == "laptop260-cargo." and keys == ["first-build"] else MEAN(w, keys)  # first build: the quiet plain run
    W, left, maxw, y0, bh = 900, 262, 470, 112, 16
    b = [text(24, 36, "All steps on the laptop with mbx 2.6.0", 18, INK, 600),
         text(24, 58, "Aurora Viewer, Windows 11, 25 and 26 Dec 2026. Shorter is better; each group has its own scale.", 12.5, QUIET)]
    x = 24
    for _, name, col in ways:
        b.append(f'<rect x="{x}" y="76" width="12" height="12" rx="2" fill="{col}"/>')
        b.append(text(x + 18, 87, name, 12.5, INK)); x += 18 + len(name) * 7 + 24
    y = y0
    for name, sub, keys in rows:
        k = maxw / max(bar(w, keys) for w, _, _ in ways if have(w, keys))
        b.append(text(24, y + 18, name, 14.5, INK, 600)); b.append(text(24, y + 36, sub, 12, QUIET))
        for w, label, col in ways:
            if not have(w, keys):
                b.append(text(left + 8, y + 13, "not run", 12.5, QUIET)); y += bh + 5; continue
            v = bar(w, keys)
            b.append(hbar(left, y, max(3, v * k), bh, col, f"{label}: {mins(round(v))}"))
            b.append(text(left + max(3, v * k) + 8, y + 13, mins(round(v)), 12.5, INK if col != GREY else QUIET, 600 if col != GREY else 400))
            y += bh + 5
        y += 19
    b.append(f'<line x1="{left}" x2="{left}" y1="{y0 - 8}" y2="{y - 14}" stroke="{AXIS}"/>')
    b.append(text(24, y + 8, "One to three runs per number; bars show their mean, the table below every range. mbx as our script sets it up.", 11.5, QUIET))
    b.append(text(24, y + 26, "First build: plain Cargo's bar is its run on the quiet PC; its other run was disturbed.", 11.5, QUIET))
    save("laptop-steps.svg", svg(W, y + 44, b, "Aurora Viewer on a laptop: plain Cargo against mbx 2.6.0"))


# 0b. On a Mac with mbx 2.6.0: today's Aurora, and Aurora with our patch. Two runs: the bar ends at the slower one.
def on_a_mac():
    ways = [("mac260-today-cargo.", "Plain Cargo (older Aurora)", GREY), ("mac260-on.", "mbx", GOLD)]
    rows = [("Build a new clone", "of a commit built before", "new-clone"), ("First edit in that clone", "one changed file", "first-edit"),
            ("Later edit", "one changed file", "edit"), ("Commit, then edit", "one changed file", "commit-edit"), ("Very first build", "empty cache", "first-build")]
    W, left, maxw, y0, bh = 900, 262, 430, 112, 16
    one = lambda v: f"{v:.1f} s" if v < 10 else f"{v:.0f} s" if v < 60 else mins(v)
    show = lambda lo, hi: one(hi) if one(lo) == one(hi) else f"{lo:.1f} to {hi:.1f} s" if hi < 10 else f"{lo:.0f} to {hi:.0f} s" if hi < 60 else f"{mins(lo)} to {mins(hi)}"
    b = [text(24, 36, "On a Mac with mbx 2.6.0 and our script's settings", 18, INK, 600),
         text(24, 58, "Aurora Viewer on an Apple M4 with 16 GB, 26 Dec 2026. Shorter is better; each group has its own scale.", 12.5, QUIET)]
    x = 24
    for _, name, col in ways:
        b.append(f'<rect x="{x}" y="76" width="12" height="12" rx="2" fill="{col}"/>')
        b.append(text(x + 18, 87, name, 12.5, INK)); x += 18 + len(name) * 7 + 24
    y = y0
    for name, sub, key in rows:
        k = maxw / max(span(w + key)[1] for w, _, _ in ways if w + key in DATA["measurements"])
        b.append(text(24, y + 18, name, 14.5, INK, 600)); b.append(text(24, y + 36, sub, 12, QUIET))
        for w, label, col in ways:
            if w + key not in DATA["measurements"]:
                b.append(text(left + 8, y + 13, "not run", 12.5, QUIET)); y += bh + 5; continue
            lo, hi = span(w + key)
            b.append(hbar(left, y, max(3, lo * k), bh, col, f"{label}: {show(lo, hi)}"))
            if (hi - lo) * k > 6:
                b.append(hbar(left + lo * k, y, (hi - lo) * k, bh, col, f"slower run: {one(hi)}", True))
            b.append(text(left + max(3, hi * k) + 8, y + 13, show(lo, hi), 12.5, INK if w != ways[0][0] else QUIET, 600 if w != ways[0][0] else 400))
            y += bh + 5
        y += 19
    b.append(f'<line x1="{left}" x2="{left}" y1="{y0 - 8}" y2="{y - 14}" stroke="{AXIS}"/>')
    b.append(text(24, y + 8, "One or two runs per number on a fanless machine, warm from hours of building. Dashed: from the faster to the slower run.", 11.5, QUIET))
    save("on-a-mac.svg", svg(W, y + 26, b, "Aurora Viewer on a Mac: plain Cargo against mbx 2.6.0"))


# 1. Second fresh clone. Sources: benchmark 20 Dec; safe-setting runs 21-22 Dec; fork build f6b2e83 on Aurora b23ec0e9, 22 Dec.
def second_clone():
    rows = [  # name, sub, (low, high), colour, kind
        ("Plain Cargo", "no cache", span("plain.second-clone"), GREY, ""),
        ("mbx 2.5.1, safe Windows setting", "build scripts not cached", span("safe.second-clone"), ACC, "older release"),
        ("The same, test build of mbx", "three runs", span("safe-test.second-clone"), ACC2, "test build"),
        ("mbx 2.5.1, default settings", ["not safe on Windows (", L("#1306", mis(1306)), ")"], span("r251.second-clone"), ACC2, ""),
        ("mbx with both Windows fixes", "our fork build, Dev Drive", span("fork.second-clone"), ACC2, "test build"),
        ("The same + a change to Aurora", "first version of #7093; the slow runs: busy PC", (span("fork-patch.second-clone")[0], span("fork-patch.second-clone-busy")[1]), ACC2, "older experiment"),
        ("mbx main of 22 Dec, Aurora unchanged", "the official fixes of that day", span("main.second-clone"), ACC2, "before 2.6.0"),
        ("mbx main of 22 Dec + #7093", "our Aurora patch; six clones", span("patch.second-clone"), GOLD, "in testing"),
        ("mbx 2.5.1 + share_workspace_root", ["depended on bug ", L("#1306", mis(1306))], span("withdrawn.second-clone"), QUIET, "withdrawn"),
    ]
    W, left, maxw, y0, step = 900, 290, 310, 96, 52
    title = "A second clone on PC 1: 12 min 26 s plain, about 40 s in testing (20-22 Dec)"
    b = [text(24, 36, title, 17, INK, 600),
         text(24, 60, "Full build of a second fresh clone, wall clock, Windows 11 desktop (shorter is better)", 12.5, QUIET)]
    k = maxw / one("plain.second-clone")
    for i, (name, sub, (lo, hi), c, kind) in enumerate(rows):
        y, gone = y0 + i * step, kind == "withdrawn"
        b.append(text(24, y + 12, name, 14, QUIET if gone else INK, 600 if kind.startswith(("rec", "in t")) else 400))
        b.append(rich(24, y + 30, sub, 12, QUIET))
        b.append(hbar(left, y, max(lo * k, 3), 28, c, f"{name}: {mins(lo)}", gone))
        if hi - lo > 20:
            b.append(hbar(left + lo * k, y, (hi - lo) * k, 28, c, f"up to {mins(hi)}", True))
        lab = f"{mins(lo)} to {mins(hi)}" if hi > lo else mins(lo)
        b.append(text(left + hi * k + 10, y + 19, lab + (f" ({kind})" if kind else ""), 13, QUIET if gone else INK, 600 if kind.startswith(("rec", "in t")) else 400))
    b.append(f'<line x1="{left}" x2="{left}" y1="{y0 - 8}" y2="{y0 + len(rows) * step - 16}" stroke="{AXIS}"/>')
    b.append(text(24, y0 + len(rows) * step + 14, "Different Aurora commits and mbx builds, mostly one run each: read it as orders of magnitude, not as a ranking.", 11.5, QUIET))
    save("second-clone.svg", svg(W, y0 + len(rows) * step + 34, b, title))


# 2. Benchmark of 20 Dec in five panels. Source: final-bench-2.5.1 (20 Dec 2026).
def final_benchmark():
    setups = ["Plain Cargo", "mbx, older Aurora", "mbx, current Aurora"]
    colours = [GREY, ACC2, ACC]
    who = ["plain", "r251old", "r251"]
    panels = [  # title, unit, values (None = not measured), note on a value
        ("Second clone", "s", [round(one(f"{x}.second-clone")) for x in who], {}),
        ("First build, empty cache", "s", [round(one(f"{x}.first-build")) for x in who], {}),
        ("One-line edit", "s", [round(one("plain.edit")), None, round(one("r251.edit"))], {}),
        ("Undo the edit", "s", [one("plain.undo"), None, one("r251.undo")], {}),
        ("Disk, two clones", "GB", [one(f"{x}.two-clones-disk") for x in who], {}),
    ]
    W, left, pw, gap, y0, step = 1040, 180, 152, 18, 110, 40
    title = "Benchmark of 20 Dec: faster clones and undo, a slower first build"
    b = [text(24, 36, title, 17, INK, 600),
         text(24, 60, "mbx 2.5.1 with default settings (build scripts cached), Aurora main 9233d08, one run per bar (shorter is better)", 12.5, QUIET)]
    for i, s in enumerate(setups):
        y = y0 + i * step
        b.append(f'<rect x="24" y="{y + 3}" width="12" height="12" rx="2" fill="{colours[i]}"/>')
        b.append(text(44, y + 14, s, 13))
    for p, (name, unit, vals, notes) in enumerate(panels):
        x = left + p * (pw + gap)
        b.append(text(x, y0 - 18, name, 12.5, INK, 600))
        b.append(f'<line x1="{x}" x2="{x}" y1="{y0 - 6}" y2="{y0 + 3 * step - 14}" stroke="{AXIS}"/>')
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
    b.append(text(24, y0 + 3 * step + 16, "Current Aurora = with #6898 and #6940, merged on 21 Dec. We do not recommend the default settings on Windows with mbx 2.5.1 (bug #1306).", 11.5, QUIET))
    save("final-benchmark.svg", svg(W, y0 + 3 * step + 36, b, title))


# 3. Tools compared. Source: the laptop, 25 and 26 Dec, Aurora with our patch.
def tools_compared():
    pct = lambda k: MEAN("laptop260-on.", [k]) / (min(DATA["measurements"]["laptop260-cargo." + k]["runs"]) if k == "first-build" else MEAN("laptop260-cargo.", [k])) * 100  # first build: the quiet plain run
    same = MEAN("laptop260-on.", ["no-change"])
    rows = [  # name, sub, first build %, second clone %, no-change rebuild seconds (label)
        *[(r["name"], r["when"] + ", laptop", r["first"], r["clone"], (r["same"], r["same_label"])) for r in DATA["tool_test"]],
        ("mbx 2.6.0", "25 and 26 Dec, laptop", round(pct("first-build")), round(pct("new-clone")), (same, f"{same:.1f} s")),
    ]
    W, left, pw, gap, y0, step = 940, 230, 200, 30, 112, 44
    title = "A second clone: mbx reuses nearly everything"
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
        fill = ACC if last else GREY
        for p, (v, lab, peak) in enumerate([(a, f"{a}%" if a else "", 130), (c, f"{c}%", 130), (s, slabel, 190)]):
            x = left + p * (pw + gap)
            if v is None:
                b.append(text(x + 6, y + 16, "timed out", 12, QUIET, italic=True))
                continue
            w = max(v / peak * (pw - 70), 2)
            b.append(f'<rect class="vbar" x="{x}" y="{y}" width="{w:.1f}" height="22" rx="2" fill="{fill}"><title>{escape(name)}: {lab}</title></rect>')
            b.append(text(x + w + 6, y + 16, lab, 12.5))
    yb = y0 + len(rows) * step
    b.append(text(24, yb + 16, "One laptop, the same Aurora commit with our patch (#7093). First build: against the quiet plain run.", 11.5, QUIET))
    b.append(text(24, yb + 34, f"mbx as our script sets it up. Without the patch its second clone took {round(MEAN('laptop260-today-on.', ['new-clone']) / MEAN('laptop260-today-cargo.', ['new-clone']) * 100)}%; the other two were not timed without it.", 11.5, QUIET))
    save("tools-compared.svg", svg(W, yb + 54, b, title))


# 4. Misses in the second clone, run by run. Source: mbx summary + explain, runs 4-7 (19 Dec) and final benchmark (20 Dec).
def misses_by_run():
    M = DATA["hits_and_misses"]
    rows = [
        ("Run 4", ["mbx with ", L("#1240", mpr(1240)), " + ", L("#1241", mpr(1241)), " only"], *M["Run 4"]),
        ("Run 5", "+ fix 1 (inactive without fix 2)", *M["Run 5"]),
        ("Run 6", "+ fix 2", *M["Run 6"]),
        ("Run 7", "+ fixes 4, 5 and Aurora fix 6", *M["Run 7"]),
        ("20 Dec", "all eight fixes; result withdrawn", *M["20 Dec"]),
    ]
    W, left, unit, y0, step = 900, 300, 6.4, 100, 46
    title = "Rebuilt steps in a second clone, run by run"
    b = [text(24, 36, title, 17, INK, 600),
         text(24, 60, "Compile steps mbx looked up in the second clone: green came from the cache, red was rebuilt", 12.5, QUIET)]
    for i, (run, sub, hits, miss) in enumerate(rows):
        y = y0 + i * step
        b.append(text(24, y + 12, run, 14, INK, 600 if i == len(rows) - 1 else 400))
        b.append(rich(24, y + 29, sub, 11.5, QUIET))
        wh, wm = hits * unit, miss * unit
        b.append(f'<rect x="{left}" y="{y}" width="{wh:.1f}" height="24" fill="{STATUS["done"]}" fill-opacity="0.75" class="vbar"><title>{hits} cached</title></rect>')
        b.append(f'<rect x="{left + wh:.1f}" y="{y}" width="{wm:.1f}" height="24" fill="{STATUS["problem"]}" fill-opacity="0.75" class="vbar"><title>{miss} rebuilt</title></rect>')
        b.append(text(left + wh + wm + 10, y + 17, f"{hits} cached / {miss} rebuilt", 13))
    yb = y0 + len(rows) * step
    b.append(f'<line x1="{left}" x2="{left}" y1="{y0 - 8}" y2="{yb - 14}" stroke="{AXIS}"/>')
    b.append(text(24, yb + 26, "The last two runs had share_workspace_root on. 20 Dec is the withdrawn 22 s result (bug #1306); run 7 probably depended on it in part.", 11.5, QUIET))
    b.append(text(24, yb + 8, "Fresh cache each run, two clones of one commit. Runs 4-7 used pre-release mbx builds; their wall times are not comparable.", 11.5, QUIET))
    save("misses-by-run.svg", svg(W, yb + 46, b, title))


# 6. How one compile goes through mbx (explanation, no data).
def how_mbx_works():
    W, H = 900, 396
    title = "How mbx works: compile a step once, copy it everywhere else"
    logo = (OUT / "mbx-logo.svg").read_text(encoding="utf-8")
    logo = "".join(l for l in logo.split("\n")[1:-2] if "<title" not in l and "<desc" not in l)
    a = N(24, 96, 236, 92, "wait", "Clone 1: cargo build", ["everything is compiled", "and stored"], "compiled once")
    e = N(24, 268, 236, 92, "wait", "You change some code", ["only what depends on it", "is compiled again"], "compiled once")
    c1 = N(640, 96, 236, 92, "done", "Clone 2: cargo build", ["already compiled files", "are put in place"], "copied, not compiled")
    c2 = N(640, 268, 236, 92, "done", "You undo the change", ["still in the cache:", "nothing to compile"], "copied, not compiled")
    b = [ARROW, text(24, 36, title, 17, INK, 600),
         text(24, 58, "You keep typing cargo build.", 14, QUIET),
         f'<rect x="340" y="84" width="220" height="288" rx="14" fill="{PANEL}" stroke="{BORDER}" stroke-width="1.5"/>',
         f'<svg x="400" y="104" width="100" height="100" viewBox="0 0 128 128">{logo}</svg>',
         text(450, 232, "The mbx cache", 15, INK, 600, "middle"), text(450, 254, "one folder for all clones", 12.5, LINE, anchor="middle"),
         text(450, 322, "same input =", 15, STATUS["done"], 700, "middle"), text(450, 344, "same result", 15, STATUS["done"], 700, "middle")]
    for n, lab in ((a, "store"), (e, "store")):
        y = n.y + 46
        b += [f'<path d="M260 {y}H335" fill="none" stroke="{AXIS}" stroke-width="2" marker-end="url(#arr)"/>', text(298, y - 9, lab, 12, QUIET, anchor="middle")]
    for n in (c1, c2):
        y = n.y + 46
        b += [f'<path d="M560 {y}H635" fill="none" stroke="{AXIS}" stroke-width="2" marker-end="url(#arr)"/>', text(598, y - 9, "reuse", 12, QUIET, anchor="middle")]
    for n in (a, e, c1, c2):
        b += n.draw()
    save("how-mbx-works.svg", bigger(svg(W, H, b, title)))


# 7. How we got here: one overview and five chapter diagrams, drawn as branching flows.
#    Links for every item are in the README text under each picture.
ARROW = ('<defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
         f'orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="{AXIS}"/></marker></defs>')


class N:  # a box in a flow; head, lines and tag may hold links (see rich), href links the whole box
    def __init__(self, x, y, w, h, st, head, lines=(), tag="", href=None):
        self.x, self.y, self.w, self.h, self.st, self.head, self.lines, self.tag, self.href = x, y, w, h, st, head, lines, tag, href

    cx = property(lambda s: s.x + s.w / 2)

    def draw(self):
        c = STATUS[self.st]
        dash = ' stroke-dasharray="5 4"' if self.st == "off" else ""
        rect = (f'<rect class="box" x="{self.x}" y="{self.y}" width="{self.w}" height="{self.h}" rx="10" fill="{FILL[self.st]}" '
                f'stroke="{c}" stroke-width="1.5"{dash}/>')
        out = ['<g class="node">']
        if self.href:
            out.append(f'<a {link_attr(self.href)}><title>{escape(self.href)}</title>{rect}</a>')
        else:
            out.append(rect)
        out.append(rich(self.x + 13, self.y + 23, self.head, 13.5, INK, 600))
        for i, line in enumerate(self.lines):
            out.append(rich(self.x + 13, self.y + 42 + i * 16, line, 12, LINE))
        if self.tag:
            mark = icon(self.x + 20, self.y + self.h - 16, self.st)
            out.append(mark)
            out.append(rich(self.x + (32 if mark else 13), self.y + self.h - 12, self.tag, 12, c, 600))
        out.append('</g>')
        return out


class Box:  # a container around a group of boxes
    def __init__(self, x, y, w, h, label):
        self.x, self.y, self.w, self.h, self.label = x, y, w, h, label

    cx = property(lambda s: s.x + s.w / 2)

    def draw(self):
        return [f'<rect x="{self.x}" y="{self.y}" width="{self.w}" height="{self.h}" rx="10" fill="{PANEL}" '
                f'stroke="{BORDER}" stroke-width="1.25"/>',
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


def flow(name, title, sub, items, links, H, legend=False, foot=None, extra=()):
    b = [ARROW, text(24, 36, title, 17, INK, 600), text(24, 58, sub, 12.5, QUIET), *extra]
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
        b += legend_row(24, y, legend if isinstance(legend, list) else ["done", "wait", "todo", "off"])
    save(name, svg(900, H, b, title))


def fix(rep, prs):
    """"#1306 -> #1320, #1333" with links; rep = (kind function, number)."""
    out = [L(f"#{rep[1]}", rep[0](rep[1])), " \u2192 "]
    for k, n in enumerate(prs):
        out += ([", "] if k else []) + [L(f"#{n}", mpr(n))]
    return out


def journey_overview():
    T, Lx, R, w, h, sw, step = 315, 24, 630, 270, 88, 246, 116   # trunk, left and right columns
    y0 = 216
    p = N(240, 80, 420, 64, "problem", "Every new clone rebuilt Aurora from scratch",
          ["~1,060 build steps each; build folders had grown to ~1.13 TB"])
    trunk = [N(T, y0 + k * step, w, h, "step", hd, ln, tg) for k, (hd, ln, tg) in enumerate([
        ("1 \u00b7 Choose a cache tool", [[L("mbx (Mr Boxington)", MBX), " against 6 others"]], "18 Dec"),
        ("2 \u00b7 Get past Aurora's build gate", [["mbx skipped builds with a wrapper (", L("#1239", mdi(1239)), ")"]], "18\u201319 Dec"),
        ("3 \u00b7 Remove the misses between clones", ["10\u201344 steps rebuilt in a second clone"], "19\u201320 Dec"),
        ("4 \u00b7 Benchmark, then two Windows bugs", ["undoing an edit: 57 s \u2192 6 s"], "20\u201323 Dec"),
        ("5 \u00b7 Five ideas for mbx", ["memory, parallel builds, first edits"], "21\u201323 Dec"),
        ("6 \u00b7 Five reports in one day", ["builds after a commit, first edits"], "24 Dec"),
        ("7 \u00b7 What is left", ["patch merged, two follow-ups open"], "today")])]
    side = [(0, R, "off", "Other tools",
             [[L("sccache", TOOL["sccache"]), ", ", L("kache", TOOL["kache"]), ", ", L("Forge", TOOL["Forge"]), ","],
              [L("Relax", TOOL["Relax"]), ", ", L("Blaze", TOOL["Blaze"]), ", ", L("Flint", TOOL["Flint"])]], "did not fit"),
            (0, Lx, "done", "Two small install fixes",
             [[L("doctor", mpr(1231)), " on NTFS, ", L("Scoop", mpr(1228)), " docs"]], [L("released in v2.3.0", rel("v2.3.0"))]),
            (1, Lx, "done", "Two fixes in mbx", [[L("#1241", mpr(1241)), " wrapper, ", L("#1240", mpr(1240)), " link flags"]],
             [L("released in v2.4.0", rel("v2.4.0"))]),
            (1, R, "done", "First cache hits for Aurora", ["14 steps cached, 10 rebuilt"], "19 Dec"),
            (2, Lx, "done", "Six fixes in mbx",
             [[L("#1253", mpr(1253)), ", ", L("#1259", mpr(1259)), ", ", L("#1260", mpr(1260)), ","],
              [L("#1261", mpr(1261)), ", ", L("#1262", mpr(1262)), ", ", L("#1270", mpr(1270))]], [L("released in v2.5.0", rel("v2.5.0"))]),
            (2, R, "done", "Two fixes in Aurora", [[L("#6898", apr(6898)), " shaders, ", L("#6940", apr(6940)), " skins"]], "merged 21 Dec"),
            (3, Lx, "done", "Both bugs fixed in mbx", [fix((mis, 1306), [1320, 1333]), fix((mis, 1307), [1327])], [L("released in v2.6.0", rel("v2.6.0"))]),
            (3, R, "wait", "The 22 s second clone", [["it needed the bug ", L("#1306", mis(1306))], "and is withdrawn"], "honest: 14 s, with our patch"),
            (4, Lx, "done", "All five are in mbx 2.6.0",
             [[L("#1312", mpr(1312)), ", ", L("#1314", mpr(1314)), ", ", L("#1316", mpr(1316)), ","], [L("#1319", mpr(1319)), ", ", L("#1321", mpr(1321))]],
             [L("released in v2.6.0", rel("v2.6.0"))]),
            (4, R, "done", "Four more reports followed", [[L("#1330", mis(1330)), ", ", L("#1334", mis(1334)), ","], [L("#1335", mis(1335)), ", ", L("#1339", mis(1339))]], "all four fixed"),
            (5, Lx, "done", "All five fixed in mbx 2.6.0",
             [[L("#1346", mpr(1346)), ", ", L("#1347", mpr(1347)), ", ", L("#1350", mpr(1350)), ","], [L("#1352", mpr(1352)), ", ", L("#1353", mpr(1353)), ", ", L("#1360", mpr(1360))]], [L("released in v2.6.0", rel("v2.6.0"))]),
            (5, R, "done", "Build after a commit", ["371 s before the fixes,", ["about 50 s now, with ", L("#1353", mpr(1353)), " on"]], "timed with 2.6.0, laptop"),
            (6, Lx, "done", "In mbx", ["release 2.7.1 is out, with the", "fixes for our public reports"], [L("released in v2.7.1", rel("v2.7.1"))]),
            (6, R, "done", "In Aurora", [["our patch ", L("#7093", apr(7093))], "new clones in 14 s with it"], "merged 29 Dec")]
    sides = [(trunk[k], N(x, y0 + k * step, sw, h, st, hd, ln, tg)) for k, x, st, hd, ln, tg in side]
    heads = [text(Lx, 196, "In mbx", 13, QUIET, 600), text(R, 196, "In Aurora, and our own tests", 13, QUIET, 600)]
    links = [(p, trunk[0])] + [(a, z) for a, z in zip(trunk, trunk[1:])] + sides
    flow("how-we-got-here.svg", "How we got here, step by step",
         "The grey boxes are the steps, top to bottom. Left: what changed in mbx. Right: Aurora and our tests. Underlined words are links.",
         [p, *trunk, *[z for _, z in sides]], links, y0 + 7 * step + 26, legend=True, extra=heads)


def journey_tools():
    p = N(240, 80, 420, 62, "problem", "We need builds reused across clones", ["one fresh clone per task, ~1,060 build steps each"])
    xs, w = [24, 194, 364, 534, 704], 160
    t = [N(xs[0], 186, w, 106, "off", [L("sccache", TOOL["sccache"])], ["reused nothing in", "a second clone"], "no gain", TOOL["sccache"]),
         N(xs[1], 186, w, 106, "off", [L("kache", TOOL["kache"])], ["faster second clone,", "no-change rebuild 2 min"], "slower rebuilds", TOOL["kache"]),
         N(xs[2], 186, w, 106, "done", [L("mbx", MBX)], ["all systems, C and C++,", "keeps edits incremental"], "chosen", MBX),
         N(xs[3], 186, w, 106, "off", [L("Forge", TOOL["Forge"]), " \u00b7 ", L("Relax", TOOL["Relax"])],
           [[L("Blaze", TOOL["Blaze"]), " \u00b7 ", L("Flint", TOOL["Flint"])], "no Windows / no gate"], "did not fit"),
         N(xs[4], 186, w, 106, "wait", "Cargo shared storage", ["nightly only", "saves disk, not time"], [L("watching #17453", CARGO)], CARGO)]
    i = [N(xs[1], 346, w, 84, "done", [L("doctor", mpr(1231)), " on NTFS"], ["claimed hard links"], [L("fixed in v2.3.0", rel("v2.3.0"))], mpr(1231)),
         N(xs[2], 346, w, 84, "done", [L("Scoop", mpr(1228)), " install"], ["missing from the docs"], [L("fixed in v2.3.0", rel("v2.3.0"))], mpr(1228)),
         N(xs[3], 346, w, 84, "wait", [L("WinGet", WINGET), " package"], ["passed validation"], "needs a moderator", WINGET)]
    z = N(194, 484, 500, 66, "done", "mbx today: 2.6.0 and newer", ["has the fixes for our reports; the next chapters show how they came about"])
    flow("chapter-1-tools.svg", "1 \u00b7 Choosing a cache tool (18 Dec)",
         "Eight candidates; installing the chosen one turned up three small things to fix. Underlined words are links.",
         [p, *t, *i, z], [(p, x) for x in t] + [(t[2], x, None) for x in i] + [(i[0], z), (i[1], z)], 590, legend=["done", "wait", "off"])


def journey_gate():
    p = N(200, 80, 500, 64, "problem", "At first mbx cached nothing for Aurora",
          ["Aurora's build gate is a rustc wrapper, and mbx stepped aside for wrappers"])
    d = N(300, 186, 300, 84, "done", ["We asked in discussion ", L("#1239", mdi(1239))], ["with a local workaround and numbers"], "answered the same day", mdi(1239))
    a = N(120, 316, 300, 86, "done", [L("#1241", mpr(1241)), " \u00b7 cache inside the wrapper"], ["new setting wrap_existing_wrapper"],
          [L("released in v2.4.0", rel("v2.4.0"))], mpr(1241))
    b2 = N(480, 316, 300, 86, "done", [L("#1240", mpr(1240)), " \u00b7 /EXPORT: link flags"], ["so the viewer exe can be cached"],
           [L("released in v2.4.0", rel("v2.4.0"))], mpr(1240))
    r = N(300, 448, 300, 86, "done", "First cache hits for Aurora", ["2nd clone: 14 steps cached, 10 rebuilt"], "19 Dec")
    t = N(300, 580, 300, 86, "done", "Today", ["our install script turns the setting on;", "the gate itself did not have to change"], "works since mbx 2.4.0")
    flow("chapter-2-gate.svg", "2 \u00b7 Making mbx cache inside Aurora's build gate (18\u201319 Dec)",
         "One question, two fixes, both released within a day. Underlined words are links.", [p, d, a, b2, r, t],
         [(p, d), (d, a), (d, b2), (a, r), (b2, r), (r, t)], 692)


def journey_misses():
    p = N(200, 80, 500, 64, "problem", "A second clone still rebuilt 10\u201344 steps",
          ["clone paths, timestamps and git files got into the cache keys"])
    gm = Box(24, 184, 560, 244, "In mbx: 6 fixes, each reported in its own discussion")
    ga = Box(600, 184, 276, 244, "In Aurora: 2 pull requests")
    w, xs, ys = 168, [40, 216, 392], [218, 326]
    fx = [("1 \u00b7 MSVC C objects", 1254, 1260), ("2 \u00b7 find cl.exe", 1255, 1262), ("3 \u00b7 app icon resource", 1256, 1259),
          ("4 \u00b7 git log file", 1257, 1270), ("5 \u00b7 C++ clone path", 1258, 1261), ("7 \u00b7 incremental", 1251, 1253)]
    boxes = [N(xs[k % 3], ys[k // 3], w, 92, "done", h, [[L(f"#{d}", mdi(d)), " \u2192 ", L(f"#{pr}", mpr(pr))]],
               [L("released in v2.5.0", rel("v2.5.0"))], mpr(pr)) for k, (h, d, pr) in enumerate(fx)]
    au = [N(616, 218, 244, 92, "done", "6 \u00b7 shader folder", [[L("#6898", apr(6898)), ", found at run time"]], "merged 21 Dec", apr(6898)),
          N(616, 326, 244, 92, "done", "8 \u00b7 skin and add-on folders", [[L("#6940", apr(6940)), ", found at run time"]], "merged 21 Dec", apr(6940))]
    r = N(24, 474, 276, 86, "done", "Follow-ups in mbx", [["edge cases of fix 1: ", L("#1266", mpr(1266)), ", ", L("#1289", mpr(1289))]], [L("released in v2.5.0", rel("v2.5.0"))])
    b = N(316, 474, 268, 86, "done", "Benchmark, 20 Dec", ["2nd clone, all 8 fixes: 746 \u2192 481 s"], "next: chapter 4")
    a2 = N(600, 474, 276, 86, "wait", "Follow-up in Aurora", [[L("#6988", apr(6988)), ": a clone inside another clone"]], "waiting for a review slot", apr(6988))
    flow("chapter-3-misses.svg", "3 \u00b7 Removing the misses between clones (19\u201320 Dec)",
         "Each miss was traced to one cause. Fixes 1\u20135 and 7 are in mbx v2.5.0, 6 and 8 in Aurora.", [gm, ga, p, *boxes, *au, r, b, a2],
         [(p, gm), (p, ga), (gm, r), (gm, b), (ga, a2)], 618, legend=["done", "wait"])


def journey_after():
    p = N(200, 80, 500, 64, "step", "Benchmark on Aurora, 20 Dec", ["undoing an edit 57 s \u2192 6 s; a second clone in 22 s (withdrawn 22 Dec)"])
    xs, w, ys, h = [24, 241, 458, 675], 201, [188, 326, 464], 100
    a = [N(xs[0], ys[0], w, h, "off", "Second clone in 22 s", ["possible only because it", "reused another clone's files"], "withdrawn 22 Dec"),
         N(xs[0], ys[1], w, h, "done", "Without the bug", ["about 9 min: two Aurora build", "scripts write the clone's folder"], "corrected 22 Dec"),
         N(xs[0], ys[2], w, h, "done", "With our Aurora patch", ["14 s on the laptop;", "plain Cargo 10 min 49 s"], ["merged: ", L("#7093", apr(7093))])]
    b = [N(xs[1], ys[0], w, h, "done", "Wrong file restored", [[L("#1306", mis(1306)), " \u00b7 Windows: another"], "clone's translation list"], ["fixed in ", L("#1320", mpr(1320))], mis(1306)),
         N(xs[1], ys[1], w, h, "done", "Short names, left over", ["aws-lc-sys still got the first", "clone's folder (MYPROJ~1)"], ["fixed in ", L("#1333", mpr(1333))], mpr(1333)),
         N(xs[1], ys[2], w, h, "done", "Checked on our PC", ["small project, 2 drives, 19", "builds: every path was right"], "passed 23 Dec")]
    c = [N(xs[2], ys[0], w, h, "done", "aws-lc-sys never cached", [[L("#1307", mis(1307)), " \u00b7 Windows: 256 C"], "files compiled every time"], ["fixed in ", L("#1327", mpr(1327))], mis(1307)),
         N(xs[2], ys[1], w, h, "done", "Checked twice", ["maintainer: 258 misses \u2192 2", ["our own fix: ", L("257 \u2192 0", CHECK1307)]], "passed 21 and 22 Dec")]
    d = [N(xs[3], ys[0], w, h, "done", "Linux check", ["GCC in WSL, C++ part:", "4 hits, 0 misses"], "no fix needed"),
         N(xs[3], ys[1], w, h, "wait", "Random compiler crashes", ["our PC's hardware, not mbx;", "a crashed build runs again"], "watching until January")]
    z = N(xs[1], 602, 418, 84, "done", "mbx 2.6.0", ["has all three fixes"], "released 26 Dec", rel("v2.6.0"))
    links = [(p, a[0]), (p, b[0]), (p, c[0]), (p, d[0]), (a[0], a[1]), (a[1], a[2]), (b[0], b[1]), (b[1], b[2]), (c[0], c[1]), (b[2], z), (c[1], z)]
    flow("chapter-4-after.svg", "4 \u00b7 The benchmark, and two Windows bugs (20\u201323 Dec)",
         "First three columns, top to bottom: what we found, how it was fixed, how it was checked. Underlined words are links.",
         [p, *a, *b, *c, *d, z], links, 756, legend=["done", "wait", "off"], foot="Dates are UTC.")


def journey_fixes():
    xs, w, h, y0, step = [24, 241, 458, 675], 201, 88, 112, 108
    rows = [  # (status, head, lines, tag, href) or None
        [("done", "A hint in mbx explain", [[L("#1305", mis(1305)), ": say which setting"], "would help"], "reported 21 Dec"),
         ("done", [L("#1316", mpr(1316))], ["names share_workspace_root", "when it applies"], "merged 22 Dec")],
        [("done", "Two clones at once", [[L("#1303", mdi(1303)), ": wait for each other"], "instead of compiling twice"], "reported 21 Dec"),
         ("done", [L("#1321", mpr(1321))], ["the second build waits for", "the first one's result"], "merged 22 Dec"),
         ("step", "Tested: no gain yet", ["with the default settings 14", "of 15 steps still run twice"], "22 Dec")],
        [("done", "Measure compiler memory", [[L("#1299", mdi(1299)), ": Windows had no"], "numbers at all"], "reported 21 Dec"),
         ("done", [L("#1312", mpr(1312))], ["measures every compiler", "and linker"], "merged 22 Dec"),
         ("done", "Tested: works", ["the fourth 15 GB build", "waited for free memory"], "22 Dec")],
        [("done", "Notice low memory", [[L("#1300", mdi(1300)), ": pause new work"], "before memory runs out"], "reported 21 Dec"),
         ("done", [L("#1314", mpr(1314))], ["reads free memory", "on Windows"], "merged 22 Dec"),
         ("done", ["Tested: ", L("#1339", mis(1339))], ["four first links started at", "about once; 0.14 GB was left"], ["fixed in ", L("#1340", mpr(1340))]),
         ("done", [L("#1341", mpr(1341))], ["closes three gaps found in", "the review of #1340"], "merged 23 Dec")],
        [("done", "A faster first edit", [[L("#1304", mdi(1304)), ": take incremental"], "state to the next clone"], "reported 21 Dec"),
         ("done", [L("#1319", mpr(1319))], ["optional setting", ""], "merged 22 Dec"),
         ("done", ["Tested: ", L("#1330", mis(1330))], ["no gain, first cause:", "path mapping flags"], ["fixed in ", L("#1331", mpr(1331))]),
         ("done", [L("#1334", mis(1334)), " \u2192 ", L("#1337", mpr(1337))], ["second cause. Our test with", "both fixed: 457 \u2192 140\u2013179 s"], "merged 23 Dec")],
        [("done", "mbx's own tests", [[L("#1335", mis(1335)), ": they replaced"], "our real cargo command"], "reported 23 Dec"),
         ("done", [L("#1336", mpr(1336))], ["tests use their own", "folder now"], "merged 23 Dec")],
    ]
    items, links = [], []
    for k, row in enumerate(rows):
        prev = None
        for c, (st, hd, ln, tg) in enumerate(row):
            n = N(xs[c], y0 + k * step, w, h, st, hd, ln, tg)
            items.append(n)
            if prev:
                links.append((prev, n))
            prev = n
    heads = [text(x, 98, t, 13, QUIET, 600) for x, t in zip(xs, ["What we asked for", "What the maintainer built", "What our test showed", "Follow-up"])]
    flow("chapter-5-fixes.svg", "5 \u00b7 Five ideas for mbx, and what testing them found (21\u201323 Dec)",
         "One row per report, left to right. The last row came up while testing. Underlined words are links.",
         items, links, y0 + 6 * step + 48, legend=["done", "wait"], foot="Dates are UTC.", extra=heads)


def journey_day():
    xs, w, h, y0, step = [24, 241, 458, 675], 201, 88, 112, 108
    rows = [
        [("done", "First builds", [[L("#1344", mis(1344)), ": PATH read 2,000"], "times per C file"], "reported"),
         ("done", [L("#1347", mpr(1347))], ["looks up each folder", "only once"], "merged"),
         ("done", "Tested: works", ["one C-heavy crate:", "40.5 \u2192 36.9 s"], "second PC")],
        [("done", "Edits, optional setting", [[L("#1345", mis(1345)), ": lost state,"], "ripgrep 1.6 \u2192 3.1 s"], "reported"),
         ("done", [L("#1346", mpr(1346))], ["keeps the clone's", "own state"], "merged")],
        [("done", "Builds standing still", [[L("#1348", mis(1348)), ": waiting for mbx's"], "clean-up, once 10 minutes"], "reported"),
         ("done", [L("#1350", mpr(1350))], ["the clean-up goes on", "in the background"], "merged")],
        [("done", "First build after a commit", [[L("#1349", mis(1349)), ": 6 minutes"], "instead of 41 s"], "reported"),
         ("done", [L("#1352", mpr(1352))], ["keeps the state when only", "the version text changes"], "merged"),
         ("problem", ["Tested: ", L("#1357", mis(1357))], ["no help for Aurora, which", "has inline assembly"], "reported"),
         ("done", [L("#1360", mpr(1360))], ["allows harmless assembly;", "Aurora: 371 \u2192 67 s"], "merged")],
        [("done", "First edit in a new clone", [[L("#1351", mdi(1351)), ": store the state"], "once, not on every edit"], "our idea"),
         ("done", [L("#1353", mpr(1353))], ["optional setting; Linux", "test 32.3 \u2192 4.0 s"], "merged"),
         ("done", "Works on Aurora", ["first edit 351 \u2192 69 s,", "laptop"], "tested 24 Dec")],
    ]
    items, links = [], []
    for k, row in enumerate(rows):
        prev = None
        for c, (st, hd, ln, tg) in enumerate(row):
            n = N(xs[c], y0 + k * step, w, h, st, hd, ln, tg)
            items.append(n)
            if prev:
                links.append((prev, n))
            prev = n
    heads = [text(x, 98, t, 13, QUIET, 600) for x, t in zip(xs, ["What we reported", "What the maintainer built", "What our test showed", "Follow-up"])]
    flow("chapter-6-reports.svg", "6 \u00b7 Five reports in one day (24 Dec)",
         "One row per report, left to right, all on 24 Dec. All of it is in mbx 2.6.0. Underlined words are links.",
         items, links, y0 + 5 * step + 48, legend=["done", "problem", "todo"], extra=heads)


def journey_left():
    xs, w, h = [24, 316, 608], 268, 100
    ys = [122, 262, 402]
    m = [N(xs[0], ys[0], w, h, "done", "mbx 2.6.0 to 2.7.1", ["fixes of chapters 4 to 6; then", "Mac first edit, 2.6.1's problem"], "newest: 29 Dec", rel("v2.7.1")),
         N(xs[0], ys[1], w, h, "done", [L("#1360", mpr(1360)), " \u00b7 build after a commit"], [["for ", L("#1357", mis(1357)), ": keeps the state in"], "programs with harmless assembly"], "in 2.6.0", mpr(1360)),
         N(xs[0], ys[2], w, h, "done", [L("#1353", mpr(1353)), " \u00b7 first edits"], ["the state is stored once, with", "the unedited build"], "in 2.6.0", mpr(1353))]
    o = [N(xs[1], ys[0], w, h, "done", "The install command", ["always downloads the newest", "release, nothing to compile"], "ready"),
         N(xs[1], ys[2], w, h, "done", "Aurora timed again", ["with 2.6.0: build, tests, disk,", "next to sccache and kache"], "done 26 Dec"),
         N(xs[1], ys[1], w, h, "done", ["Aurora ", L("#7093", apr(7093)), ": no clone paths"], ["behind the fast clone: two build", "scripts stop writing the clone's folder"], "merged 29 Dec", apr(7093))]
    e = [N(xs[2], ys[0], w, h, "wait", ["WinGet package ", L("#510776", WINGET)], ["validation passed"], "needs a moderator", WINGET),
         N(xs[2], ys[1], w, h, "wait", ["Aurora ", L("#6988", apr(6988))], ["the shader and skin search stops", "at the nearest clone"], "waiting for a review slot", apr(6988)),
         N(xs[2], ys[2], w, h, "done", "macOS and Linux", ["Mac: timed with 2.6.0;", "Linux: not planned for now"], "Mac timed on 26 Dec")]
    heads = [text(x, 104, t, 13, QUIET, 600) for x, t in zip(xs, ["In mbx", "On our side", "Elsewhere"])]
    flow("chapter-7-left.svg", "7 \u00b7 What is left (as of 29 Dec)", "Left: what is done in mbx. Middle: what we do with it. Underlined words are links.",
         [*m, *o, *e], [(m[0], o[0]), (m[2], o[1]), (o[2], o[1])], 556, legend=["done", "wait"], extra=heads)


# 8. Our own disk history (a snapshot, not a benchmark). Source: cleanup log 17-18 Dec, Get-PSDrive and mbx stats 19 Dec.
def extra_disk_boxes():
    """The extra disk of a second clone, drawn to scale: one box is 0.3 GB."""
    import art
    title = "Extra disk for a second clone"
    b = [text(24, 36, title, 17, INK, 600), text(24, 58, "One box = 0.3 GB. mbx 2.6.0, Dev Drive. Before any edit; the first edit then adds about 2.7 GB.", 14, QUIET)]
    for j in range(2):
        for i in range(11 + (j == 0)):
            b.append(art.crate(46 + 43 * i + (j == 0) * 4, 126 + 46 * j, 34, art.OLD))
    b += [text(24, 214, "Plain Cargo: 7.0 GB", 14, INK, 600),
          f'<path d="M580 84V228" stroke="{BORDER}" stroke-width="1.5"/>', art.crate(636, 172, 34), art.crate(680, 172, 34),
          text(616, 214, "mbx: 0.6 GB", 14, INK, 600)]
    save("extra-disk-boxes.svg", bigger(svg(900, 248, b, title)))


def extra_disk_boxes_271():
    """The extra disk of one more clone with mbx 2.7.1, drawn to scale: one box is 0.3 GB."""
    import art
    title = "Extra disk for one more clone"
    b = [text(24, 36, title, 17, INK, 600), text(24, 58, "One box = 0.3 GB. mbx 2.7.1, Dev Drive, before any edit.", 14, QUIET)]
    for j in range(2):
        for i in range(12):
            b.append(art.crate(46 + 43 * i + 0, 126 + 46 * j, 34, art.OLD))
    b += [text(24, 214, "Plain Cargo: 7.2 GB", 14, INK, 600),
          f'<path d="M580 84V228" stroke="{BORDER}" stroke-width="1.5"/>', art.crate(640, 182, 22),
          text(616, 214, "mbx: 0.12 GB", 14, INK, 600)]
    save("extra-disk-boxes-271.svg", bigger(svg(900, 248, b, title)))


def disk_history():
    rows = [
        ("All Rust build data on our PC", [("Before: per-clone folders on 3 drives", DATA["own_disk"]["before"], "~1,130 GB (102 folders, deleted)", GREY),
                                           ("After: one 300 GB Dev Drive", DATA["own_disk"]["after"], "234 GB used, incl. test clones", ACC)]),
        ("Cache, all projects", [("if every project kept its own", DATA["own_disk"]["separate"], "160.5 GiB if each project kept its own", GREY),
                                 ("shared store", DATA["own_disk"]["shared"], "16.4 GiB shared", ACC)]),
    ]
    W, left, maxw, y0 = 900, 250, 380, 96
    title = "Our own PC before and after we deleted old build folders and moved to one shared store"
    b = [text(24, 36, title, 17, INK, 600),
         text(24, 60, "A snapshot of our own PC on 19 Dec 2026, not a benchmark: the two sides cover different weeks and work", 12.5, QUIET)]
    y = y0
    for group, bars in rows:
        b.append(text(24, y + 26, group, 14))
        for _, v, lab, c in bars:
            w = max(v / DATA["own_disk"]["before"] * maxw, 3)
            b.append(f'<rect x="{left}" y="{y}" width="{w:.1f}" height="24" rx="2" fill="{c}"/>')
            b.append(text(left + w + 8, y + 17, lab, 13))
            y += 32
        y += 22
    b.append(f'<line x1="{left}" x2="{left}" y1="{y0 - 8}" y2="{y - 30}" stroke="{AXIS}"/>')
    save("disk-history.svg", svg(W, y + 4, b, title))


# The front page's tool comparison: few words, mbx stands out.
def front_tools():
    rows = [("Plain Cargo", "laptop260-cargo.", GREY), ("sccache", "laptop260-sccache.", GREY), ("kache", "laptop260-kache.", GREY), ("mbx (we use it)", "laptop260-on.", GOLD)]
    W, left, maxw, y0, step = 900, 190, 600, 82, 34
    title = "A second clone of Aurora Viewer: build time"
    b = [text(24, 36, title, 17, INK, 600), text(24, 58, "Same commit. Shorter is better.", 13, QUIET)]
    top = max(MEAN(w, ["new-clone"]) for _, w, _ in rows)
    for i, (name, w, col) in enumerate(rows):
        y = y0 + i * step
        v = MEAN(w, ["new-clone"])
        me = w == "laptop260-on."
        url = MBX if me else TOOL.get(name)
        b.append(rich(24, y + 15, [L(name, url)] if url else name, 14, INK, 700 if me else 400))
        bw = max(6, v / top * maxw)
        b.append(hbar(left, y, bw, 20, col, f"{name}: {mins(round(v))}"))
        b.append(text(left + bw + 10, y + 15, mins(round(v)), 14, INK, 700 if me else 400))
    y = y0 + len(rows) * step
    b.append(text(24, y + 14, "One Windows laptop, 25 and 26 Dec 2026. mbx 2.6.0 with our settings; the others with their default settings.", 11.5, QUIET))
    save("front-tools.svg", bigger(svg(W, y + 30, b, title)))


if __name__ == "__main__":
    at_a_glance()
    laptop_steps()
    on_a_mac()
    second_clone()
    final_benchmark()
    tools_compared()
    misses_by_run()
    how_mbx_works()
    journey_overview()
    journey_tools()
    journey_gate()
    journey_misses()
    journey_after()
    journey_fixes()
    journey_day()
    journey_left()
    extra_disk_boxes()
    extra_disk_boxes_271()
    disk_history()
    front_tools()
