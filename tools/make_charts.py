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
BG, PANEL, BORDER = "#22272e", "#2d333b", "#444c56"
INK, QUIET, AXIS, GRID = "#cdd9e5", "#909dab", "#768390", "#373e47"
GREY, BLUE = "#6e7781", "#539bf5"
BLUES = ["#2f5f9e", "#3f7fd0", "#539bf5", "#96d0ff"]
STATUS = {  # one colour per status, same in every picture
    "released": "#57ab5a",
    "ok": "#57ab5a",
    "review": "#c69026",
    "noreply": "#909dab",
    "rejected": "#636e7b",
    "ours": "#539bf5",
    "problem": "#e5534b",
    "chapter": "#adbac7",
}
STATUS_WORDS = {
    "problem": "problem we found",
    "ours": "our test or workaround",
    "released": "released / fixed",
    "review": "waiting for review",
    "noreply": "no reply yet",
    "rejected": "rejected",
}


def text(x, y, s, size=13, fill=INK, weight=400, anchor="start", italic=False):
    style = ' font-style="italic"' if italic else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" '
            f'font-weight="{weight}" text-anchor="{anchor}"{style}>{escape(s)}</text>')


def svg(width, height, body, title):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
            f'width="{width}" height="{height}" role="img" aria-label="{escape(title)}" '
            f'font-family="{FONT}">\n<title>{escape(title)}</title>\n'
            f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="10" '
            f'fill="{BG}" stroke="{BORDER}"/>\n' + "\n".join(body) + "\n</svg>\n")


def save(name, content):
    (OUT / name).write_text(content, encoding="utf-8", newline="\n")
    print("wrote", OUT / name)


def mins(s):
    m, sec = divmod(round(s), 60)
    return f"{m} min {sec} s" if m else f"{s:g} s"


def legend_row(x, y, keys):
    out = []
    for k in keys:
        c = STATUS[k]
        out.append(f'<rect x="{x}" y="{y - 11}" width="14" height="14" rx="3" fill="{c}" fill-opacity="0.18" stroke="{c}" stroke-width="1.5"/>')
        out.append(text(x + 18, y, STATUS_WORDS[k], 12, QUIET))
        x += 30 + len(STATUS_WORDS[k]) * 6.4
    return out


# 1. Hero: second fresh clone. Source: final benchmark 20 Dec 2026 (final-bench-2.5.1).
def second_clone():
    rows = [
        ("Plain Cargo", "no cache", 746.2, GREY),
        ("mbx 2.5.1", "Aurora before 21 Dec", 503.8, BLUES[1]),
        ("mbx 2.5.1 + Aurora main", "#6898, #6940 merged: today*", 481.2, BLUES[2]),
        ("+ share_workspace_root", "needs the #1306 fix released", 21.6, BLUES[3]),
    ]
    W, left, maxw, y0, step = 900, 300, 420, 96, 52
    title = "A second clone of a built commit: 12 min 26 s plain, 8 min with mbx today, 22 s once #1306 ships"
    b = [text(24, 36, title, 17, INK, 600),
         text(24, 60, "Second fresh clone of the same Aurora commit, wall clock, Windows 11, 20 Dec 2026 (shorter is better)", 12.5, QUIET)]
    peak = max(r[2] for r in rows)
    for i, (name, sub, v, c) in enumerate(rows):
        y = y0 + i * step
        b.append(text(24, y + 12, name, 14))
        b.append(text(24, y + 30, sub, 12, QUIET))
        w = max(v / peak * maxw, 3)
        b.append(f'<rect x="{left}" y="{y}" width="{w:.1f}" height="28" rx="3" fill="{c}"/>')
        b.append(text(left + w + 10, y + 19, mins(v), 14, INK, 600 if i == 3 else 400))
    b.append(f'<line x1="{left}" x2="{left}" y1="{y0 - 8}" y2="{y0 + 4 * step - 16}" stroke="{AXIS}"/>')
    b.append(text(24, y0 + 4 * step + 14, "* With build-script caching on (mbx default). Today's safe Windows setting turns it off, which is slower; a clean re-measurement is running.", 11.5, QUIET))
    save("second-clone.svg", svg(W, y0 + 4 * step + 34, b, title))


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
            b.append(f'<rect x="{x}" y="{y}" width="{w:.1f}" height="20" rx="2" fill="{colours[i]}"/>')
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
        b.append(text(24, y + 13, name, 14, INK, 600 if last else 400))
        b.append(text(24, y + 29, sub, 11.5, QUIET))
        fill = BLUE if last else GREY
        for p, (v, lab, peak) in enumerate([(a, f"{a}%" if a else "", 130), (c, f"{c}%", 130), (s, slabel, 190)]):
            x = left + p * (pw + gap)
            if v is None:
                b.append(text(x + 6, y + 16, "timed out", 12, QUIET, italic=True))
                continue
            w = max(v / peak * (pw - 70), 2)
            b.append(f'<rect x="{x}" y="{y}" width="{w:.1f}" height="22" rx="2" fill="{fill}"/>')
            b.append(text(x + w + 6, y + 16, lab, 12.5))
    yb = y0 + len(rows) * step
    b.append(text(24, yb + 16, "18 Dec rows: older Aurora commit, a busy PC, mbx not yet able to cache inside Aurora's build gate. 20 Dec row: final benchmark,", 11.5, QUIET))
    b.append(text(24, yb + 34, "relative to that day's plain Cargo build (690 s cold, 746 s second clone); no-change rebuild 3.3 s (with PRs) to 11.5 s (one-off).", 11.5, QUIET))
    save("tools-compared.svg", svg(W, yb + 54, b, title))


# 4. Misses in the second clone, run by run. Source: mbx summary + explain, runs 4-7 (19 Dec) and final benchmark (20 Dec).
def misses_by_run():
    rows = [
        ("Run 4", "mbx with #1240 + #1241 only", 14, 10),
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
        b.append(text(24, y + 29, sub, 11.5, QUIET))
        wh, wm = hits * unit, miss * unit
        b.append(f'<rect x="{left}" y="{y}" width="{wh:.1f}" height="24" fill="{STATUS["released"]}" fill-opacity="0.75"/>')
        b.append(f'<rect x="{left + wh:.1f}" y="{y}" width="{wm:.1f}" height="24" fill="{STATUS["problem"]}" fill-opacity="0.75"/>')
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


class N:  # a box in a flow
    def __init__(self, x, y, w, h, st, head, lines=(), tag=""):
        self.x, self.y, self.w, self.h, self.st, self.head, self.lines, self.tag = x, y, w, h, st, head, lines, tag

    cx = property(lambda s: s.x + s.w / 2)

    def draw(self):
        c = STATUS[self.st]
        dash = ' stroke-dasharray="5 4"' if self.st == "rejected" else ""
        out = [f'<rect x="{self.x}" y="{self.y}" width="{self.w}" height="{self.h}" rx="8" fill="{c}" '
               f'fill-opacity="0.13" stroke="{c}" stroke-width="1.5"{dash}/>',
               text(self.x + 12, self.y + 22, self.head, 13.5, INK, 600)]
        for i, line in enumerate(self.lines):
            out.append(text(self.x + 12, self.y + 40 + i * 16, line, 12, QUIET))
        if self.tag:
            out.append(text(self.x + 12, self.y + self.h - 11, self.tag, 12, c, 600))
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
    T, L, R, w, h = 315, 24, 630, 270, 86   # trunk, left and right columns
    ys = [190, 306, 422, 538]
    p = N(240, 80, 420, 66, "problem", "Every new clone rebuilt Aurora from scratch",
          ["~1,060 build steps each; build folders had grown to ~1.13 TB"])
    trunk = [N(T, ys[0], w, h, "chapter", "1 · Choose a cache tool", ["sccache, kache, mbx and 4 more"], "mbx chosen · 18 Dec"),
             N(T, ys[1], w, h, "chapter", "2 · mbx skipped Aurora's gate", ["the gate is a rustc wrapper"], "18–19 Dec"),
             N(T, ys[2], w, h, "chapter", "3 · Misses between clones", ["10–44 steps rebuilt per clone"], "19–20 Dec"),
             N(T, ys[3], w, h, "chapter", "Final benchmark", ["2nd clone: 746 s → 504 s → 22 s"], "20 Dec")]
    side = [(0, L, "rejected", "Other tools rejected", ["sccache, kache, Forge,", "Relax, Blaze, Flint"], ""),
            (0, R, "released", "Install fixes on the way", ["doctor, Scoop docs, WinGet"], "2 released · 1 waiting"),
            (1, L, "released", "Two mbx fixes", ["#1241 wrapper, #1240 /EXPORT"], "released in v2.4.0"),
            (1, R, "ours", "First cache hits", ["14 cached, 10 rebuilt"], "run 4 · 19 Dec"),
            (2, L, "released", "Six fixes in mbx", ["fixes 1–5 and 7"], "released in v2.5.0"),
            (2, R, "released", "Two fixes in Aurora", ["#6898 and #6940"], "merged 21 Dec"),
            (3, L, "ours", "Random compiler crashes", ["PC hardware: CPU back to", "defaults, rerun once"], "our workaround"),
            (3, R, "problem", "22 s needs a setting", ["share_workspace_root, which", "led to bug #1306"], "see chapter 4")]
    sides = [(trunk[k], N(x, ys[k], 246, h, st, hd, ln, tg)) for k, x, st, hd, ln, tg in side]
    grp = Box(24, 664, 852, 146, "4 · After the benchmark, 21 Dec")
    xs = [40, 251, 462, 673]
    c = [N(xs[0], 698, 195, 96, "problem", "Wrong file restored", ["#1306 · Windows only", "another clone's file"], "fix waiting for review"),
         N(xs[1], 698, 195, 96, "problem", "aws-lc-sys misses", ["#1307 · Windows only", "256 C files rebuilt"], "fix being tested"),
         N(xs[2], 698, 195, 96, "ok", "Linux check", ["GCC 13.3 in WSL", "C++ part of Aurora"], "no fix needed"),
         N(xs[3], 698, 187, 96, "noreply", "Ideas for mbx", ["#1299 #1300 #1303", "#1304 #1305"], "no reply yet")]
    links = [(p, trunk[0])] + [(a, z) for a, z in zip(trunk, trunk[1:])] + sides + [(trunk[3], grp)]
    flow("how-we-got-here.svg", "How we got here: one problem, four chapters, a branch at every step",
         "Overview. Grey boxes are the main steps; coloured boxes branch off them. Each chapter has its own picture and links below.",
         [grp, p, *trunk, *[z for _, z in sides], *c], links, 872, legend=True)


def journey_tools():
    p = N(240, 80, 420, 62, "problem", "We need builds reused across clones", ["one fresh clone per task, ~1,060 build steps each"])
    xs, w = [24, 194, 364, 534, 704], 160
    t = [N(xs[0], 186, w, 96, "rejected", "sccache", ["2nd clone 52 min", "vs 49 min no cache"], "little gain"),
         N(xs[1], 186, w, 96, "rejected", "kache", ["2nd clone 26 min", "no-change rebuild 2 min"], "slower than mbx"),
         N(xs[2], 186, w, 96, "ok", "mbx 2.2.0", ["2nd clone 40 min", "no-change rebuild 24 s"], "chosen"),
         N(xs[3], 186, w, 96, "rejected", "Forge · Relax", ["Blaze · Flint", "no Windows / no gate"], "rejected"),
         N(xs[4], 186, w, 96, "noreply", "Cargo shared storage", ["nightly only", "saves disk, not time"], "watching")]
    i = [N(xs[1], 336, w, 80, "released", "doctor on NTFS", ["claimed hard links"], "fixed in v2.3.0"),
         N(xs[2], 336, w, 80, "released", "Scoop install docs", ["missing from docs"], "fixed in v2.3.0"),
         N(xs[3], 336, w, 80, "review", "WinGet package", ["for mbx 2.2.0"], "waiting for review")]
    flow("chapter-1-tools.svg", "1 · Choosing a cache tool (18 Dec)",
         "Five candidates; installing the chosen one turned up three small fixes",
         [p, *t, *i], [(p, x) for x in t] + [(t[2], x, None) for x in i], 470,
         foot="Minutes from a busy PC and an older Aurora commit: they show the shape, not exact times.")


def journey_gate():
    p = N(200, 80, 500, 64, "problem", "mbx 2.2.0 cached nothing for Aurora",
          ["Aurora's build gate is a rustc wrapper, and mbx stepped aside for wrappers"])
    d = N(300, 186, 300, 64, "ours", "We asked in discussion #1239", ["with a working patch"], "")
    a = N(120, 296, 300, 80, "released", "#1241 · cache inside the wrapper", ["new setting wrap_existing_wrapper"], "released in v2.4.0")
    b2 = N(480, 296, 300, 80, "released", "#1240 · /EXPORT: link flags", ["so the viewer exe can be cached"], "released in v2.4.0")
    r = N(300, 420, 300, 80, "ours", "First cache hits for Aurora", ["2nd clone: 14 cached, 10 rebuilt"], "run 4 · 19 Dec")
    flow("chapter-2-gate.svg", "2 · Making mbx cache inside Aurora's build gate (18–19 Dec)",
         "One discussion, two fixes, both released a day later", [p, d, a, b2, r],
         [(p, d), (d, a), (d, b2), (a, r), (b2, r)], 530)


def journey_misses():
    p = N(200, 80, 500, 64, "problem", "A second clone still rebuilt 10–44 steps",
          ["clone paths, timestamps and git files got into the cache keys"])
    gm = Box(24, 184, 560, 244, "In mbx: 6 fixes, each sent as a discussion with a patch")
    ga = Box(600, 184, 276, 244, "In Aurora: 2 pull requests")
    w, xs, ys = 168, [40, 216, 392], [218, 326]
    fx = [("1 · MSVC C objects", "paths, timestamps"), ("2 · find cl.exe", "from a plain terminal"),
          ("3 · app icon resource", ".res file in the link"), ("4 · git log file", "aurora-version inputs"),
          ("5 · C++ clone path", "with share_workspace_root"), ("7 · incremental", "at opt-level 1")]
    boxes = [N(xs[k % 3], ys[k // 3], w, 92, "released", h, [l], "released in v2.5.0") for k, (h, l) in enumerate(fx)]
    au = [N(616, 218, 244, 92, "released", "6 · shader folder", ["#6898, found at run time"], "merged 21 Dec"),
          N(616, 326, 244, 92, "released", "8 · skin and add-on folders", ["#6940, found at run time"], "merged 21 Dec")]
    r = N(200, 472, 500, 66, "ours", "Final benchmark, 20 Dec", ["2nd clone: 746 s plain → 504 s mbx → 22 s with every fix + share"])
    flow("chapter-3-misses.svg", "3 · Removing the misses between clones (19–20 Dec)",
         "Each miss had one cause; fixes 1–5 and 7 shipped in mbx v2.5.0, fixes 6 and 8 merged in Aurora", [gm, ga, p, *boxes, *au, r],
         [(p, gm), (p, ga), (gm, r), (ga, r)], 580)


def journey_after():
    p = N(240, 80, 420, 62, "ours", "After the final benchmark (20–21 Dec)", ["daily use, a closer look, other systems"])
    xs, w = [24, 241, 458, 675], 201
    c1 = [N(xs[0], 186, w, 96, "problem", "Wrong file restored", ["#1306 · Windows", "another clone's locales.rs"], "bug found"),
          N(xs[0], 316, w, 96, "ours", "Workaround in use", ["share off, build scripts", "not cached, a scanner"], "since 21 Dec"),
          N(xs[0], 446, w, 96, "review", "Fix: fork PR #6", ["every path spelling", "tests 13/13 locally"], "waiting for review")]
    c2 = [N(xs[1], 186, w, 96, "problem", "aws-lc-sys always misses", ["#1307 · Windows", "8.3 short paths"], "bug found"),
          N(xs[1], 316, w, 96, "ours", "Fix on a fork branch", ["probe: 256 of 256 hit"], "Aurora check running"),
          N(xs[1], 446, w, 96, "noreply", "Upstream PR", ["after the Aurora check"], "not opened yet")]
    c3 = [N(xs[2], 186, w, 96, "ours", "Linux check", ["GCC 13.3 in WSL", "C++ part, 4 clones"], "our test"),
          N(xs[2], 316, w, 96, "ok", "Shared across clones", ["4 hits / 0 misses"], "no fix needed")]
    c4 = [N(xs[3], 186, w, 112, "noreply", "Ideas for mbx", ["#1303 concurrent clones", "#1304 carry incremental", "#1299 #1300 #1305"], "no reply yet")]
    links = [(p, c1[0]), (p, c2[0]), (p, c3[0]), (p, c4[0]), (c1[0], c1[1]), (c1[1], c1[2]),
             (c2[0], c2[1]), (c2[1], c2[2]), (c3[0], c3[1])]
    flow("chapter-4-after.svg", "4 · What we found after the benchmark (21 Dec)",
         "Two Windows bugs with fixes waiting, one good Linux result, four ideas",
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
