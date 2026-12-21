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
INK, QUIET, AXIS, GRID = "#1f2328", "#59636e", "#8c959f", "#d8dee4"
GREY, BLUE = "#bdbab0", "#2f6fd6"
BLUES = ["#9cbcf0", "#5f92e6", "#2f6fd6", "#1d4fa8"]
STATUS = {  # one colour per status, same in every picture
    "released": "#2e9e4f",
    "review": "#d99a1e",
    "noreply": "#9aa1a9",
    "ours": "#2f6fd6",
    "problem": "#d1453b",
}
STATUS_WORDS = {
    "released": "released",
    "review": "open, waiting for review",
    "noreply": "posted, no reply yet",
    "ours": "our own test or workaround",
    "problem": "problem found",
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
            f'fill="#ffffff" stroke="{GRID}"/>\n' + "\n".join(body) + "\n</svg>\n")


def save(name, content):
    (OUT / name).write_text(content, encoding="utf-8", newline="\n")
    print("wrote", OUT / name)


def mins(s):
    m, sec = divmod(round(s), 60)
    return f"{m} min {sec} s" if m else f"{s:g} s"


def legend_row(x, y, keys):
    out = []
    for k in keys:
        out.append(f'<circle cx="{x + 6}" cy="{y - 4}" r="6" fill="{STATUS[k]}"/>')
        out.append(text(x + 18, y, STATUS_WORDS[k], 12, QUIET))
        x += 30 + len(STATUS_WORDS[k]) * 6.4
    return out


# 1. Hero: second fresh clone. Source: final benchmark 20 Dec 2026 (final-bench-2.5.1).
def second_clone():
    rows = [
        ("Plain Cargo", "no cache", 746.2, GREY),
        ("mbx 2.5.1, default settings", "what you get today*", 503.8, BLUES[1]),
        ("mbx + Aurora #6898, #6940", "PRs in review", 481.2, BLUES[1]),
        ("+ share_workspace_root", "needs the #1306 fix released", 21.6, BLUES[3]),
    ]
    W, left, maxw, y0, step = 900, 300, 420, 96, 52
    title = "A second clone of a built commit: 12 min 26 s with plain Cargo, 22 s with every fix"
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
    b.append(text(24, y0 + 4 * step + 16, "mbx + PRs = Aurora #6898 and #6940 applied. + share = share_workspace_root on; not safe until mbx #1306 is fixed. The first edit in a cache-restored clone took 396 s.", 11.5, QUIET))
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
        stroke, fill = (BLUE, "#e8f0fc") if accent else (AXIS, "#ffffff")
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
    b.append(f'<polygon points="{cx - 92},{cy} {cx},{cy - 42} {cx + 92},{cy} {cx},{cy + 42}" fill="#ffffff" stroke="{AXIS}" stroke-width="1.25"/>')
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


# 7. The journey, as a time line coloured by status. Links are in the table under it in the README.
JOURNEY = [
    ("17-18 Dec", "problem", "Every task clone rebuilt Aurora from scratch", "~1,060 build units per clone; build folders had grown to about 1.13 TB"),
    ("18 Dec", "ours", "Benchmarked sccache, kache and mbx; tried Forge, Relax, Blaze, Flint", "mbx looked best, but it cached nothing for Aurora yet"),
    ("18 Dec", "released", "First-install fixes: PRs #1231 and #1228", "doctor warning on NTFS, Scoop in the docs; released in v2.3.0"),
    ("18 Dec", "problem", "mbx stepped aside for Aurora's build gate", "the gate is a rustc wrapper, and mbx did not cache behind wrappers"),
    ("18-19 Dec", "released", "Discussion #1239 led to PRs #1241 and #1240", "mbx caches inside a project's own wrapper; released in v2.4.0"),
    ("19 Dec", "problem", "A second clone still rebuilt 10-44 steps", "clone paths, timestamps and git files leaked into the cache keys"),
    ("19-20 Dec", "released", "Six fixes, each a discussion with a working fix", "PRs #1253, #1259-#1262, #1266, #1270; released in v2.5.0"),
    ("20 Dec", "review", "Two Aurora PRs: #6898 and #6940", "shader and skin folders found at run time; CI green, waiting for review"),
    ("20 Dec", "ours", "Final benchmark", "second clone: 746 s plain, 504 s with mbx 2.5.1, 22 s with every fix and the share setting"),
    ("21 Dec", "released", "Aurora #6879 merged (dev profile lto = off)", "incremental builds under mbx need no extra environment variable"),
    ("21 Dec", "problem", "#1306: a clone compiled another clone's generated file", "found after turning share_workspace_root on for daily use (Windows only)"),
    ("21 Dec", "ours", "Workaround and a guard", "setting off, build-script caching off, 80 bad cache entries quarantined"),
    ("21 Dec", "review", "Fix for #1306 in fork PR #6", "every path spelling, incl. 8.3 short names; tests pass locally; no reply yet"),
    ("21 Dec", "problem", "#1307: aws-lc-sys's 256 C files miss on every Windows build", "8.3 short include paths make the lookup key differ from the stored key"),
    ("21 Dec", "ours", "Fix for #1307 on a fork branch", "probe: 256 of 256 now hit; Aurora check running; PR not opened yet"),
    ("21 Dec", "ours", "Linux check (GCC, WSL)", "Aurora's C++ is shared across clones; no extra fix needed"),
    ("20-21 Dec", "noreply", "Ideas posted: #1299, #1300, #1303, #1304, #1305", "Windows memory, concurrent clones, incremental state, an explain hint"),
]


def journey():
    W, x_date, x_line, x_text, y0, step = 900, 24, 132, 156, 112, 58
    title = "How we got here: from a full rebuild in every clone to a 22-second clone"
    b = [text(24, 36, title, 17, INK, 600)]
    b += legend_row(24, 70, ["problem", "ours", "released", "review", "noreply"])
    y_end = y0 + (len(JOURNEY) - 1) * step
    b.append(f'<line x1="{x_line}" x2="{x_line}" y1="{y0}" y2="{y_end}" stroke="{GRID}" stroke-width="3"/>')
    for i, (date, st, head, line) in enumerate(JOURNEY):
        y = y0 + i * step
        b.append(text(x_date, y + 5, date, 12.5, QUIET))
        b.append(f'<circle cx="{x_line}" cy="{y}" r="9" fill="{STATUS[st]}" stroke="#ffffff" stroke-width="2"/>')
        b.append(text(x_text, y + 5, head, 14.5, INK, 600))
        b.append(text(x_text, y + 24, line, 12.5, QUIET))
    save("journey.svg", svg(W, y_end + 48, b, title))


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
    journey()
    disk_history()
