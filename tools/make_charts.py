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
BG, PANEL, BORDER = "#171b20", "#1f262e", "#3d444d"
INK, QUIET, AXIS, GRID = "#eef3f8", "#a8b2bd", "#848d97", "#30363d"
GREY, BLUE = "#6e7781", "#539bf5"
ACC, ACC2 = "#e58a57", "#a5603a"  # mbx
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
    "released": "released or merged",
    "review": "still open",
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
FORK7 = "https://github.com/SmurfCat1234/mr-boxington/pull/7"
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
            f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="6" '
            f'fill="{BG}" stroke="{BORDER}"/>\n' + "\n".join(body) + "\n</svg>\n")


# Light theme: the same picture with GitHub's light colours, in images/light/.
# README picks it with <picture> for readers on a light theme; the website has a switch.
LIGHT = {
    "#171b20": "#ffffff", "#1f262e": "#f6f8fa", "#e58a57": "#a8431a", "#a5603a": "#d9a184", "#3d444d": "#d0d7de", "#eef3f8": "#1f2328",
    "#a8b2bd": "#59636e", "#848d97": "#8c959f", "#30363d": "#eaeef2", "#6e7781": "#8c959f",
    "#2f5f9e": "#80ccff", "#3f7fd0": "#54aeff", "#539bf5": "#0969da", "#96d0ff": "#0550ae",
    "#57ab5a": "#1a7f37", "#c69026": "#9a6700", "#636e7b": "#8c959f", "#e5534b": "#cf222e",
    "#c4ccd4": "#57606a", "#33261f": "#fbeee6",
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


def hbar(x, y, w, h, c, tip, dashed=False):
    fill = f'fill="none" stroke="{c}" stroke-width="1.5" stroke-dasharray="4 3"' if dashed else f'fill="{c}"'
    return f'<rect class="vbar" x="{x:.1f}" y="{y}" width="{w:.1f}" height="{h}" rx="2" {fill}><title>{escape(tip)}</title></rect>'


# 0. Overview for the top of the report: what mbx 2.5.1 changes today against plain Cargo.
# Source: benchmark of 20 Dec 2026; second clone with the safe Windows setting: four runs, 21-22 Dec.
def at_a_glance():
    rows = [  # name, sub, plain seconds, mbx seconds (or a range)
        ("Second fresh clone", "same commit, built once before", 746.2, (543.2, 686.6)),
        ("Undo an edit, rebuild", "back to a state built before", 57.0, 6.4),
        ("One-line edit, rebuild", "the normal edit loop", 55.7, 61.7),
        ("First build of a new commit", "once, while the cache fills", 690.1, 870.7),
    ]
    W, left, maxw, y0, bh = 900, 240, 390, 112, 22
    title = "mbx today compared with plain Cargo"
    b = [text(24, 36, title, 18, INK, 600),
         text(24, 58, "Aurora Viewer on Windows 11, mbx 2.5.1, 20-22 Dec 2026. Shorter is better; each pair of bars has its own scale.", 12.5, QUIET)]
    for x, name, c in [(24, "Plain Cargo", GREY), (130, "mbx", ACC)]:
        b.append(f'<rect x="{x}" y="76" width="12" height="12" rx="2" fill="{c}"/>')
        b.append(text(x + 18, 87, name, 12.5, INK))
    y = y0
    pc = lambda v, base: (lambda p: f"\u2212{-p} %" if p < 0 else f"+{p} %")(round((v / base - 1) * 100))
    for name, sub, plain, v in rows:
        b.append(text(24, y + 16, name, 14.5, INK, 600))
        b.append(text(24, y + 34, sub, 12, QUIET))
        lo, hi = v if isinstance(v, tuple) else (v, v)
        k = maxw / max(plain, hi)
        b.append(hbar(left, y, plain * k, bh, GREY, f"Plain Cargo: {mins(plain)}"))
        b.append(text(left + plain * k + 8, y + 16, mins(plain), 12.5, INK))
        y += bh + 4
        b.append(hbar(left, y, lo * k, bh, ACC, f"mbx: {mins(lo)}"))
        if hi > lo:
            b.append(hbar(left + lo * k, y, (hi - lo) * k, bh, ACC, f"up to {mins(hi)}", True))
        b.append(text(left + hi * k + 8, y + 16, mins(lo) + (f" to {mins(hi)}" if hi > lo else ""), 12.5, INK))
        change = pc(lo, plain) + (f" to {pc(hi, plain)}" if hi > lo else "")
        b.append(text(W - 24, y + 16, change, 14, STATUS["released"] if hi < plain else STATUS["review"], 700, anchor="end"))
        y += bh + 26
    b.append(f'<line x1="{left}" x2="{left}" y1="{y0 - 8}" y2="{y - 20}" stroke="{AXIS}"/>')
    b.append(text(24, y + 2, "Second clone: the safe Windows setting, four runs on different Aurora commits, three with a test build. Plain Cargo itself varied from 690 to 746 s.", 11.5, QUIET))
    b.append(text(24, y + 20, "The other rows: one run each on 20 Dec with mbx's default settings.", 11.5, QUIET))
    save("at-a-glance.svg", svg(W, y + 38, b, title))


# 1. Second fresh clone. Sources: benchmark 20 Dec; safe-setting runs 21-22 Dec; fork build f6b2e83 on Aurora b23ec0e9, 22 Dec.
def second_clone():
    rows = [  # name, sub, (low, high), colour, kind
        ("Plain Cargo", "no cache", (746.2, 746.2), GREY, ""),
        ("mbx 2.5.1, safe Windows setting", "build scripts not cached; 3 of 4 runs: test build", (543.2, 686.6), ACC, "recommended today"),
        ("mbx 2.5.1, default settings", ["not safe on Windows (", L("#1306", mis(1306)), ")"], (481.2, 481.2), ACC2, ""),
        ("mbx with both Windows fixes", "our fork build, Dev Drive", (538.2, 538.2), ACC2, "test build"),
        ("The same + a change to Aurora", "local, not published; two runs", (115.2, 120.7), ACC2, "experiment"),
        ("mbx 2.5.1 + share_workspace_root", ["depended on bug ", L("#1306", mis(1306))], (21.6, 21.6), QUIET, "withdrawn"),
    ]
    W, left, maxw, y0, step = 900, 290, 310, 96, 52
    title = "A second clone of a built commit: 12 min 26 s plain, 9 to 11.5 min with mbx today"
    b = [text(24, 36, title, 17, INK, 600),
         text(24, 60, "Full build of a second fresh clone, wall clock, Windows 11, 20-22 Dec 2026 (shorter is better)", 12.5, QUIET)]
    k = maxw / 746.2
    for i, (name, sub, (lo, hi), c, kind) in enumerate(rows):
        y, gone = y0 + i * step, kind == "withdrawn"
        b.append(text(24, y + 12, name, 14, QUIET if gone else INK, 600 if kind.startswith("rec") else 400))
        b.append(rich(24, y + 30, sub, 12, QUIET))
        b.append(hbar(left, y, max(lo * k, 3), 28, c, f"{name}: {mins(lo)}", gone))
        if hi - lo > 20:
            b.append(hbar(left + lo * k, y, (hi - lo) * k, 28, c, f"up to {mins(hi)}", True))
        lab = f"{mins(lo)} to {mins(hi)}" if hi > lo else mins(lo)
        b.append(text(left + hi * k + 10, y + 19, lab + (f" ({kind})" if kind else ""), 13, QUIET if gone else INK, 600 if kind.startswith("rec") else 400))
    b.append(f'<line x1="{left}" x2="{left}" y1="{y0 - 8}" y2="{y0 + len(rows) * step - 16}" stroke="{AXIS}"/>')
    b.append(text(24, y0 + len(rows) * step + 14, "Different Aurora commits and mbx builds, mostly one run each: read it as orders of magnitude, not as a ranking.", 11.5, QUIET))
    save("second-clone.svg", svg(W, y0 + len(rows) * step + 34, b, title))


# 2. Benchmark of 20 Dec in five panels. Source: final-bench-2.5.1 (20 Dec 2026).
def final_benchmark():
    setups = ["Plain Cargo", "mbx, older Aurora", "mbx, current Aurora"]
    colours = [GREY, ACC2, ACC]
    panels = [  # title, unit, values (None = not measured), note on a value
        ("Second clone", "s", [746, 504, 481], {}),
        ("First build, empty cache", "s", [690, 875, 871], {}),
        ("One-line edit", "s", [56, None, 62], {}),
        ("Undo the edit", "s", [57, None, 6.4], {}),
        ("Disk, two clones", "GB", [13.2, 10.6, 10.3], {}),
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


# 3. Tools compared. Source: 18 Dec tool benchmark (older Aurora commit, busy PC) + final benchmark row.
def tools_compared():
    rows = [  # name, sub, first build %, second clone %, no-change rebuild seconds (label)
        ("No cache", "18 Dec", 100, 100, (1, "1 s")),
        ("sccache", "18 Dec", 80, 106, (188, "188 s")),
        ("kache", "18 Dec", None, 53, (122, "122 s")),
        ("mbx 2.2.0", "18 Dec", 86, 82, (24, "24 s")),
        ("mbx 2.5.1", "20-22 Dec, safe setting", 126, 92, (11.5, "3-12 s")),
    ]
    W, left, pw, gap, y0, step = 940, 230, 200, 30, 112, 44
    title = "mbx keeps the no-change rebuild short; the other caches add minutes"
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
        for p, (v, lab, peak) in enumerate([(a, f"{a}%" if a else "", 130), (c, "73-92%" if last else f"{c}%", 130), (s, slabel, 190)]):
            x = left + p * (pw + gap)
            if v is None:
                b.append(text(x + 6, y + 16, "timed out", 12, QUIET, italic=True))
                continue
            w = max(v / peak * (pw - 70), 2)
            b.append(f'<rect class="vbar" x="{x}" y="{y}" width="{w:.1f}" height="22" rx="2" fill="{fill}"><title>{escape(name)}: {lab}</title></rect>')
            b.append(text(x + w + 6, y + 16, lab, 12.5))
    yb = y0 + len(rows) * step
    b.append(text(24, yb + 16, "18 Dec rows: older Aurora commit, a busy PC, mbx not yet able to cache inside Aurora's build gate. Last row: relative to the plain Cargo build", 11.5, QUIET))
    b.append(text(24, yb + 34, "of 20 Dec (690 s first build, 746 s second clone); first build and no-change rebuild measured with default settings.", 11.5, QUIET))
    save("tools-compared.svg", svg(W, yb + 54, b, title))


# 4. Misses in the second clone, run by run. Source: mbx summary + explain, runs 4-7 (19 Dec) and final benchmark (20 Dec).
def misses_by_run():
    rows = [
        ("Run 4", ["mbx with ", L("#1240", mpr(1240)), " + ", L("#1241", mpr(1241)), " only"], 14, 10),
        ("Run 5", "+ fix 1 (inactive without fix 2)", 16, 44),
        ("Run 6", "+ fix 2", 51, 10),
        ("Run 7", "+ fixes 4, 5 and Aurora fix 6", 59, 1),
        ("20 Dec", "all eight fixes; result withdrawn", 60, 1),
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
        b.append(f'<rect x="{left}" y="{y}" width="{wh:.1f}" height="24" fill="{STATUS["released"]}" fill-opacity="0.75" class="vbar"><title>{hits} cached</title></rect>')
        b.append(f'<rect x="{left + wh:.1f}" y="{y}" width="{wm:.1f}" height="24" fill="{STATUS["problem"]}" fill-opacity="0.75" class="vbar"><title>{miss} rebuilt</title></rect>')
        b.append(text(left + wh + wm + 10, y + 17, f"{hits} cached / {miss} rebuilt", 13))
    yb = y0 + len(rows) * step
    b.append(f'<line x1="{left}" x2="{left}" y1="{y0 - 8}" y2="{yb - 14}" stroke="{AXIS}"/>')
    b.append(text(24, yb + 26, "The last two runs had share_workspace_root on. 20 Dec is the withdrawn 22 s result (bug #1306); run 7 probably depended on it in part.", 11.5, QUIET))
    b.append(text(24, yb + 8, "Fresh cache each run, two clones of one commit. Runs 4-7 used pre-release mbx builds; their wall times are not comparable.", 11.5, QUIET))
    save("misses-by-run.svg", svg(W, yb + 46, b, title))


# 6. How one compile goes through mbx (explanation, no data).
def how_mbx_works():
    W, H = 900, 360
    title = "Every compile asks the cache first; a hit is cloned in without compiling"
    b = [text(24, 36, title, 17, INK, 600)]
    b.append('<defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
             f'<path d="M0 0L10 5L0 10z" fill="{AXIS}"/></marker></defs>')

    def box(x, y, w, h, words, accent=False):
        stroke, fill = (ACC, "#33261f") if accent else (AXIS, PANEL)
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
        b += legend_row(24, y, ["problem", "ours", "released", "review", "rejected"])
    save(name, svg(900, H, b, title))


def journey_overview():
    T, Lx, R, w, h = 315, 24, 630, 270, 86   # trunk, left and right columns
    ys = [190, 306, 422, 538]
    p = N(240, 80, 420, 66, "problem", "Every new clone rebuilt Aurora from scratch",
          ["~1,060 build steps each; build folders had grown to ~1.13 TB"])
    trunk = [N(T, ys[0], w, h, "chapter", "1 · Choose a cache tool", [[L("mbx (Mr Boxington)", MBX), " against 6 others"]], "mbx chosen · 18 Dec"),
             N(T, ys[1], w, h, "chapter", "2 · mbx skipped Aurora's gate", [["the gate is a rustc wrapper (", L("#1239", mdi(1239)), ")"]], "18–19 Dec"),
             N(T, ys[2], w, h, "chapter", "3 · Misses between clones", ["10–44 steps rebuilt per clone"], "19–20 Dec"),
             N(T, ys[3], w, h, "chapter", "Benchmark", ["undo 57 s → 6 s; a 22 s clone", "that we later had to withdraw"], "20 Dec")]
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
    grp = Box(24, 664, 852, 130, "4 · Two Windows bugs and five ideas, 21 Dec")
    xs = [40, 251, 462, 673]
    c = [N(xs[0], 698, 195, 80, "problem", "Wrong file restored", [[L("#1306", mis(1306)), ", another clone's"]], "found 21 Dec"),
         N(xs[1], 698, 195, 80, "problem", "aws-lc-sys misses", [[L("#1307", mis(1307)), ", 256 C files"]], "found 21 Dec"),
         N(xs[2], 698, 195, 80, "ok", "Linux check", ["GCC in WSL, C++ part"], "no fix needed"),
         N(xs[3], 698, 187, 80, "ours", "Ideas for mbx",
           [[L("#1299", mdi(1299)), " ", L("#1300", mdi(1300)), " ", L("#1303", mdi(1303))], [L("#1304", mdi(1304)), " ", L("#1305", mis(1305))]])]
    g5 = Box(24, 824, 852, 130, "5 · The fixes arrive, 22 Dec")
    e = [N(xs[0], 858, 195, 80, "released", "A fix for almost all", ["by the mbx maintainer"], [L("merged, not released", mpr(1310))]),
         N(xs[1], 858, 195, 80, "problem", "22 s withdrawn", [["it depended on ", L("#1306", mis(1306))]], "now about 9 min"),
         N(xs[2], 858, 195, 80, "released", "New reports", [[L("#1330", mis(1330)), ", ", L("#1335", mis(1335)), ", short names"]], "merged"),
         N(xs[3], 858, 187, 80, "review", "First edit in a clone", [[L("#1334", mis(1334)), " → ", L("#1337", mpr(1337))]], "still open")]
    links = [(p, trunk[0])] + [(a, z) for a, z in zip(trunk, trunk[1:])] + sides + [(trunk[3], grp), (grp, g5)]
    flow("how-we-got-here.svg", "How we got here: one problem, five chapters, a branch at every step",
         "Overview. Grey boxes are the main steps; coloured boxes branch off them. Underlined words are links.",
         [grp, g5, p, *trunk, *[z for _, z in sides], *c, *e], links, 1010, legend=True)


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
         N(xs[3], 344, w, 80, "review", [L("WinGet", WINGET), " package"], ["for mbx 2.2.0"], "waiting for a moderator", WINGET)]
    flow("chapter-1-tools.svg", "1 · Choosing a cache tool (18 Dec)",
         "Five candidates; installing the chosen one turned up three small fixes. Underlined words are links.",
         [p, *t, *i], [(p, x) for x in t] + [(t[2], x, None) for x in i], 478,
         foot="Minutes from a busy PC and an older Aurora commit: they show the shape, not exact times.")


def journey_gate():
    p = N(200, 80, 500, 64, "problem", "mbx 2.2.0 cached nothing for Aurora",
          ["Aurora's build gate is a rustc wrapper, and mbx stepped aside for wrappers"])
    d = N(300, 186, 300, 64, "ours", ["We asked in discussion ", L("#1239", mdi(1239))], ["with a local workaround"], "", mdi(1239))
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
    gm = Box(24, 184, 560, 244, "In mbx: 6 fixes, each reported in its own discussion")
    ga = Box(600, 184, 276, 244, "In Aurora: 2 pull requests")
    w, xs, ys = 168, [40, 216, 392], [218, 326]
    fx = [("1 · MSVC C objects", 1254, 1260), ("2 · find cl.exe", 1255, 1262), ("3 · app icon resource", 1256, 1259),
          ("4 · git log file", 1257, 1270), ("5 · C++ clone path", 1258, 1261), ("7 · incremental", 1251, 1253)]
    boxes = [N(xs[k % 3], ys[k // 3], w, 92, "released", h, [[L(f"#{d}", mdi(d)), " → ", L(f"#{pr}", mpr(pr))]],
               [L("released in v2.5.0", rel("v2.5.0"))], mpr(pr)) for k, (h, d, pr) in enumerate(fx)]
    au = [N(616, 218, 244, 92, "released", "6 · shader folder", [[L("#6898", apr(6898)), ", found at run time"]], [L("merged 21 Dec", apr(6898))], apr(6898)),
          N(616, 326, 244, 92, "released", "8 · skin and add-on folders", [[L("#6940", apr(6940)), ", found at run time"]], [L("merged 21 Dec", apr(6940))], apr(6940))]
    r = N(200, 472, 500, 66, "ours", "Benchmark, 20 Dec", ["2nd clone: 746 s plain → 481 s mbx; a 22 s run was withdrawn later"])
    flow("chapter-3-misses.svg", "3 · Removing the misses between clones (19–20 Dec)",
         "Discussion → fix for each miss; fixes 1–5 and 7 shipped in mbx v2.5.0, 6 and 8 merged in Aurora", [gm, ga, p, *boxes, *au, r],
         [(p, gm), (p, ga), (gm, r), (ga, r)], 580)


def journey_after():
    p = N(240, 80, 420, 62, "ours", "After the benchmark (20–21 Dec)", ["daily use, a closer look, other systems"])
    xs, w = [24, 241, 458, 675], 201
    c1 = [N(xs[0], 186, w, 96, "problem", "Wrong file restored", [[L("#1306", mis(1306)), " · Windows"], "another clone's locales.rs"], "bug found", mis(1306)),
          N(xs[0], 316, w, 96, "ours", "Workaround in use", ["share off, build scripts", "not cached, a scanner"], "since 21 Dec"),
          N(xs[0], 446, w, 96, "ours", ["Our fix: ", L("fork PR #6", FORK6)], ["looks for every spelling", "of the folder path"], "→ chapter 5", FORK6)]
    c2 = [N(xs[1], 186, w, 96, "problem", "aws-lc-sys always misses", [[L("#1307", mis(1307)), " · Windows"], "8.3 short paths"], "bug found", mis(1307)),
          N(xs[1], 316, w, 96, "ours", ["Our fix: ", L("fork PR #7", FORK7)], ["recognises Windows'", "short folder names"], "our fix", FORK7),
          N(xs[1], 446, w, 96, "ok", "Aurora check passed", ["2nd clone: 0 C misses", "(was 257)"], [L("results on #1307", CHECK1307)], CHECK1307)]
    c3 = [N(xs[2], 186, w, 96, "ours", "Linux check", ["GCC 13.3 in WSL", "C++ part, 4 clones"], "our test"),
          N(xs[2], 316, w, 96, "ok", "Shared across clones", ["4 hits / 0 misses"], "no fix needed")]
    c4 = [N(xs[3], 186, w, 128, "ours", "Five ideas for mbx",
            [[L("#1303", mdi(1303)), " concurrent clones"], [L("#1304", mdi(1304)), " carry incremental"],
             [L("#1299", mdi(1299)), ", ", L("#1300", mdi(1300)), " memory"], [L("#1305", mis(1305)), " hint in explain"]], "→ chapter 5")]
    links = [(p, c1[0]), (p, c2[0]), (p, c3[0]), (p, c4[0]), (c1[0], c1[1]), (c1[1], c1[2]),
             (c2[0], c2[1]), (c2[1], c2[2]), (c3[0], c3[1])]
    flow("chapter-4-after.svg", "4 · What we found after the benchmark (21 Dec)",
         "Two Windows bugs, a good Linux result and five ideas, all reported to mbx. Underlined words are links.",
         [p, *c1, *c2, *c3, *c4], links, 570)


def journey_fixes():
    p = N(200, 80, 500, 62, "released", "22 Dec: the maintainer merges a fix for almost every report",
          [["in mbx main, waiting for the next release (", L("#1310", mpr(1310)), ")"]])
    xs, w = [24, 241, 458, 675], 201
    a = [N(xs[0], 186, w, 96, "released", [L("#1306", mis(1306)), " → ", L("#1320", mpr(1320))], ["each clone gets its own", "generated files"], "merged 22 Dec", mpr(1320)),
         N(xs[0], 322, w, 96, "problem", "Our 22 s was the bug", ["with our fork's fix, a", "clone takes about 9 min"], "withdrawn"),
         N(xs[0], 458, w, 96, "ours", "Aurora's build scripts", ["two write the clone's path;", "a local change avoids it"], "testing: about 2 min")]
    c = [N(xs[1], 322, w, 96, "problem", "Short names, again", ["aws-lc-sys still got the", "first clone's folder"], "found testing #1320"),
         N(xs[1], 458, w, 96, "released", [L("#1333", mpr(1333))], ["restores each clone's", "own short name"], "merged 23 Dec UTC", mpr(1333))]
    d = [N(xs[2], 186, w, 96, "released", [L("#1304", mdi(1304)), " → ", L("#1319", mpr(1319))], ["incremental state for", "a clone at another path"], "merged 22 Dec", mpr(1319)),
         N(xs[2], 322, w, 96, "released", [L("#1330", mis(1330)), " → ", L("#1331", mpr(1331))], ["no gain on Aurora:", "first cause"], "merged 23 Dec UTC", mpr(1331)),
         N(xs[2], 458, w, 96, "review", [L("#1334", mis(1334)), " → ", L("#1337", mpr(1337))], ["second cause; in our test", "first edit 457 → 140 s"], "still open", mpr(1337))]
    f = [N(xs[3], 186, w, 144, "released", "Also merged",
           [[L("#1307", mis(1307)), " → ", L("#1327", mpr(1327)), " aws-lc-sys"], [L("#1303", mdi(1303)), " → ", L("#1321", mpr(1321)), " two builds"],
            [L("#1299", mdi(1299)), " → ", L("#1312", mpr(1312)), " memory"], [L("#1300", mdi(1300)), " → ", L("#1314", mpr(1314)), " low memory"],
            [L("#1305", mis(1305)), " → ", L("#1316", mpr(1316)), " hint"]], "22 Dec"),
         N(xs[3], 370, w, 80, "released", [L("#1335", mis(1335)), " → ", L("#1336", mpr(1336))], ["mbx's own tests only"], "merged 23 Dec UTC", mpr(1336))]
    links = [(p, a[0]), (p, d[0]), (p, f[0]), (a[0], a[1]), (a[1], a[2]), (a[0], c[0]), (c[0], c[1]), (d[0], d[1]), (d[1], d[2]), (f[0], f[1])]
    flow("chapter-5-fixes.svg", "5 · The fixes arrive and the 22 seconds go (22 Dec)",
         "Testing the fixes, ours and the maintainer's, led to new reports and showed that our best number was wrong. Underlined words are links.",
         [p, *a, *c, *d, *f], links, 584)


# 8. Our own disk history (a snapshot, not a benchmark). Source: cleanup log 17-18 Dec, Get-PSDrive and mbx stats 19 Dec.
def disk_history():
    rows = [
        ("All Rust build data on our PC", [("Before: per-clone folders on 3 drives", 1130, "~1,130 GB (102 folders, deleted)", GREY),
                                           ("After: one 300 GB Dev Drive", 234, "234 GB used, incl. test clones", ACC)]),
        ("Cache, all projects", [("if every project kept its own", 160.5, "160.5 GiB if each project kept its own", GREY),
                                 ("shared store", 16.4, "16.4 GiB shared", ACC)]),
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
    how_mbx_works()
    journey_overview()
    journey_tools()
    journey_gate()
    journey_misses()
    journey_after()
    journey_fixes()
    disk_history()
