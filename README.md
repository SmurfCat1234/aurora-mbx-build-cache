# Faster Rust builds for Aurora Viewer with mbx

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/" title="Open the website version"><img src="images/social-card.png" alt="Second fresh clone of Aurora Viewer: plain Cargo 12 min 26 s, mbx today 8 min 1 s (-36 %), mbx with the #1306 fix 22 s (-97 %); undo an edit -89 %; disk for two clones -22 %" width="820"></a></p> <!-- site:skip -->

*As of 21 Dec 2026. Measured on one Windows 11 PC, plus one Linux check in WSL. Linux and macOS install steps follow [mbx's documentation](https://github.com/jdx/mr-boxington/blob/v2.5.1/docs/installation.md).*

**Clickable version:** [smurfcat1234.github.io/aurora-mbx-build-cache](https://smurfcat1234.github.io/aurora-mbx-build-cache/), the same report with live diagrams (every box and label links to its pull request, issue or release) and a dark/light switch. On GitHub the diagrams are plain pictures: click one to open its clickable version there. <!-- site:skip -->

**Just want to set it up?** One command does it on Windows, Linux and macOS: see [Install and use](#7-install-and-use). <!-- site:skip -->

**Contents**

1. [Background](#1-background-why-we-did-this): why we did this
2. [Summary](#2-summary-what-mbx-changed): the numbers at a glance
3. [Compared with other tools](#3-compared-with-other-tools): why mbx
4. [Results](#4-results)
   - [Final benchmark, 20 Dec](#41-final-benchmark-20-dec)
   - [Disk space](#42-disk-space)
5. [How we got here](#5-how-we-got-here)
   - [Chapter 1: Choosing a cache tool](#chapter-1-choosing-a-cache-tool)
   - [Chapter 2: Caching inside Aurora's build gate](#chapter-2-making-mbx-cache-inside-auroras-build-gate)
   - [Chapter 3: Removing the misses between clones](#chapter-3-removing-the-misses-between-clones)
   - [Chapter 4: What we found after the benchmark](#chapter-4-what-we-found-after-the-benchmark)
6. [Status today](#6-status-today)
   - [Works today](#61-works-today) · [In progress](#62-in-progress)
   - [Known problems](#63-known-problems) · [Try our fixes now](#64-try-our-fixes-now-unofficial)
7. [Install and use](#7-install-and-use)
   - [One command does all the steps](#-one-command-does-all-the-steps)
   - [Check it before you run it](#-check-it-before-you-run-it) · [Why one option uses our fork](#-why-one-option-uses-our-fork-of-mbx)
   - [Everyday commands](#everyday-commands)
8. [Reference](#8-reference)
   - [Our eight fixes](#81-our-eight-fixes) · [Other issues and ideas](#82-other-issues-and-ideas)
   - [Earlier numbers](#83-earlier-numbers-outdated) · [How this was measured](#84-how-this-was-measured) · [Sources](#85-sources)

## 1. Background: why we did this

[Aurora Viewer](https://github.com/Aurora-Viewer/Aurora-Viewer) is a large Rust app: about 1,060 build steps, with C and C++ parts. We work on many tasks at once, each in its own fresh clone, and plain Cargo shares nothing between clones:

- **Every new clone built everything from zero: about 12 minutes each** (11 min 30 s to 12 min 26 s on our PC), even for a commit another clone had already built. A branch switch or `cargo clean` cost the same again.
- **Every clone kept its own 6.6–7.2 GB `target` folder.** Our build folders grew to **about 1.13 TB on three drives** (102 folders).
- **We had to clean up by hand** to get space back, and then paid the full rebuild again.
- **The usual answers did not help:** sccache gave no gain on Aurora (second clone 52 vs 49 min in our tool test), and Cargo's shared `build-dir` reused a stale crate across clones.

### 🎯 Our goal: build each commit once, reuse it in every clone, store it once

mbx does exactly that. The summary below shows how much it saves; the rest of the report shows what we had to fix and how to set it up.

## 2. Summary: what mbx changed

[mbx (Mr Boxington)](https://github.com/jdx/mr-boxington) is a build cache that sits under Cargo: anything compiled once, in any clone, is reused instead of compiled again. Measured on Aurora Viewer (Windows 11, 20–21 Dec 2026), against plain Cargo:

- **A second fresh clone of a built commit: 12 min 26 s → 8 min 1 s (−36 %)** with mbx 2.5.1 and Aurora main.
- **The same once mbx bug [#1306](https://github.com/jdx/mr-boxington/issues/1306) is fixed: 22 s (−97 %)**, with `share_workspace_root` on.
- **Undo an edit and rebuild: 57 s → 6 s (−89 %).** Switching back to anything built before is near instant.
- **Build output of two clones: 13.2 → 10.3 GB (−22 %)**, 7.1 GB (−46 %) after the #1306 fix.
- **The cost: the first build of a new commit is 26 % slower, once** (11 min 30 s → 14 min 31 s) while the cache fills. One-line edits stay about the same (56 → 62 s).
- ❗ **Windows today:** until #1306 is fixed, Windows needs a safe setting that skips caching build scripts; with it a second clone takes **11 min 27 s (−8 %)**. Undo and disk savings are not affected. Details: [known problems](#63-known-problems).
- 🔬 **Want the fixes before the release?** One command builds mbx from [our fork](https://github.com/SmurfCat1234/mr-boxington)'s `main`. Our two Windows fixes ([#1306](https://github.com/jdx/mr-boxington/issues/1306), [#1307](https://github.com/jdx/mr-boxington/issues/1307)) arrive there once [fork PR #6](https://github.com/SmurfCat1234/mr-boxington/pull/6) and [fork PR #7](https://github.com/SmurfCat1234/mr-boxington/pull/7) are merged; until then it is the same code as official mbx. Unofficial; [details](#64-try-our-fixes-now-unofficial).

   ```
   cargo install --git https://github.com/SmurfCat1234/mr-boxington mbx --locked
   ```
- ✅ **All eight of our fixes are upstream:** six in mbx 2.5.1, two in Aurora main ([#6898](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6898), [#6940](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6940), merged 21 Dec).
- **Nothing changes in how you build:** after a one-time setup you keep typing `cargo build`.

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#2-summary-what-mbx-changed" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="images/light/at-a-glance.svg"><img src="images/at-a-glance.svg" alt="mbx compared with plain Cargo. Second fresh clone: 12 min 26 s plain, 8 min 1 s with mbx today (−36 %), 11 min 27 s with the safe Windows setting (−8 %), 21.6 s after the #1306 fix (−97 %). Undo an edit: 57 s, 6.4 s (−89 %), 4 s (−93 %). Disk for two clones: 13.2, 10.3 (−22 %), 7.1 GB (−46 %). One-line edit: 56 s, 62 s (+11 %), 45 s (−20 %). First build of a new commit: 11 min 30 s, 14 min 31 s (+26 %), 13 min 27 s (+17 %)." width="900"></picture></a></p>

## 3. Compared with other tools

- **mbx is the only one of the nine tools and Cargo options we tried that does all four:** runs on stable Rust on Windows, Linux and macOS; works inside Aurora's build gate; reuses C/C++ objects across clones; keeps incremental compilation.
- **The others:** sccache gave no gain on Aurora (second clone 52 vs 49 min); kache was slower than mbx; Cargo's shared `build-dir` reused a stale crate across clones; Cargo's nightly shared storage only saves disk (−9 %); Forge, Relax, Blaze and Flint do not work on Windows or with Aurora's build gate.
- **An active maintainer:** mbx shipped 5 releases from 16 to 21 Dec, with eight changes from our reports (fixes 1–5 and 7, plus [#1240](https://github.com/jdx/mr-boxington/pull/1240) and [#1241](https://github.com/jdx/mr-boxington/pull/1241)).

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#3-compared-with-other-tools" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="images/light/tools-compared.svg"><img src="images/tools-compared.svg" alt="Build time as percent of no-cache: sccache 80 and 106 percent, kache timed out and 53 percent, mbx 2.2.0 86 and 82 percent, mbx 2.5.1 127 and 68 percent; no-change rebuild 1, 188, 122, 24 and 3 to 12 seconds" width="900"></picture></a></p>

The upper rows come from our 18 Dec tool benchmark (older Aurora commit, busy PC); the mbx 2.5.1 row is the final benchmark. "Gate" = works with Aurora's build gate (a `rustc-wrapper`).

| Tool | Windows | Linux | macOS | Stable Rust | Gate | Reuse across clones | C/C++ | Incremental | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| **[mbx (Mr Boxington)](https://github.com/jdx/mr-boxington)** | ✅ | ✅ | ✅ | ✅ | ✅ since 2.4.0 | ✅ dependencies today; Aurora's own crates once #1306 ships | ✅ (⚠️ aws-lc-sys) | ✅ | **Chosen.** Very active: 5 releases 16–21 Dec |
| [sccache](https://github.com/mozilla/sccache) | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ none on Aurora (2nd clone 52 vs 49 min) | ✅ | ❌ | Little gain; uninstalled |
| [kache](https://github.com/kunobi-ninja/kache) | ✅ | – | – | ✅ | ⚠️ | ⚠️ 2nd clone 26 vs 49 min, no-change rebuild 2 min | – | – | Slower than mbx |
| Cargo shared [`build-dir`](https://doc.rust-lang.org/cargo/reference/build-cache.html) | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ builds take turns; reused a stale crate (E0432) | ✅ | ✅ | Not safe across clones |
| Cargo `-Zshared-object-storage` ([cargo#17453](https://github.com/rust-lang/cargo/issues/17453)) | ✅ | ✅ | ✅ | ❌ nightly | ✅ | ❌ disk only (−9 %) | ❌ | ❌ | Watch |
| [Forge](https://github.com/0xtlt/forge) | ⚠️ experimental | ✅ | ✅ | ⚠️ | ❌ replaces it | ✅ small test | – | – | Rejected: bypasses the gate |
| [Relax](https://github.com/makepad/relax) | ⚠️ untested upstream | ✅ | ✅ | ✅ | ❌ | ⚠️ per package | ❌ | – | Rejected: JIT runner, no binaries |
| [Blaze](https://github.com/indexable-inc/blaze) | ❌ | ✅ | ✅ | ❌ | ❌ | – | – | – | Rejected: no Windows |
| [Flint](https://github.com/Ataraxy-Labs/flint) | ❌ | ✅ | ✅ | ❌ nightly | – | – | ❌ | – | Rejected: does not build on Windows |

## 4. Results

- **Second clone:** 746 s plain, 481 s with mbx today, 21.6 s with the #1306 fix; 687 s with the safe Windows setting.
- **Edit loop:** undo 57 → 6.4 s; a one-line edit 56 → 62 s (45 s with the fix, from the second edit).
- **Disk:** two clones 13.2 → 10.3 GB; a Dev Drive block-clones the cache into each clone (3.4 GiB per extra clone vs 6.6 GB plain).
- **Cost:** the first build of a commit takes 17–27 % longer, once.

### 4.1 Final benchmark, 20 Dec

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#41-final-benchmark-20-dec" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="images/light/second-clone.svg"><img src="images/second-clone.svg" alt="Second fresh clone of the same commit: plain Cargo 12 min 26 s, mbx 8 min 24 s, mbx with Aurora main (#6898, #6940 merged) 8 min 1 s, safe Windows setting today 11 min 27 s, plus share_workspace_root 21.6 s (needs the #1306 fix)" width="860"></picture></a></p>

One clean run on a quiet PC, every mbx variant starting from an empty cache, Aurora main `9233d08`, `cargo build -p aurora-viewer --locked` (dev profile). **+ PRs** = Aurora [#6898](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6898) and [#6940](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6940) applied (both merged into Aurora main on 21 Dec, so this column is what a current clone gets); **+ share** = also `share_workspace_root` on. Build-script caching was on (the mbx default) in every mbx variant.

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#41-final-benchmark-20-dec" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="images/light/final-benchmark.svg"><img src="images/final-benchmark.svg" alt="Final benchmark in five panels: second clone, first build, one-line edit, undo, disk, for plain Cargo, mbx, mbx with PRs and mbx with PRs and share" width="960"></picture></a></p>

| | Plain Cargo | mbx (Aurora before 21 Dec) | mbx + PRs (Aurora main now) | mbx + PRs + share |
|---|---|---|---|---|
| First build, empty cache | 690 s | 875 s (+27 %) | 871 s (+26 %) | 807 s (+17 %) |
| Second fresh clone, same commit | 746 s | 504 s (55 hits / 7 misses) | 481 s (56 / 6) | **21.6 s (60 / 1)** |
| One-line edit, rebuild | 56 s | not measured | 62 s | 396 s first edit, then 47 s and 45 s |
| Undo that edit, rebuild | 57 s | not measured | 6.4 s | 4.0 s |
| Rebuild, nothing changed | 2.7 s | 11.5 s (one-off) | 3.3 s | 2.3 s |
| Disk for two clones' build output | 13.2 GB | 10.6 GB | 10.3 GB | 7.1 GB |

- **The PRs need the setting:** without `share_workspace_root`, #6898 and #6940 save only about 23 s, because the C++ object of `aurora_assets` still holds the clone's path on Windows and everything built on it recompiles.
- **First edit in a cache-restored clone** compiles the app crate fully (396 s), because it arrives without incremental state; later edits take 45 s.
- **Caveats:** one sample per cell. Two fully cold plain builds differed by 8 % (690 vs 746 s). Today's safe Windows setting (build-script caching off) is slower than the "mbx + PRs" column: a re-check on 21 Dec (Aurora main 3ff368e9) took 11 min 27 s for the second clone, the same with or without `share_workspace_root`.

### 4.2 Disk space

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#42-disk-space" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="images/light/disk-projection.svg"><img src="images/disk-projection.svg" alt="Projected new disk space for 1 to 10 clones: plain Cargo 6.6 GB per clone, 66 GB for ten; mbx 7.2 GB for the first and 3.4 GB per extra clone, 38 GB for ten" width="860"></picture></a></p>

- **Per clone:** a plain `target` folder was 6.6–7.2 GB; an mbx managed target 3.4 GiB, because its files are block-cloned from the cache on a [Dev Drive](https://learn.microsoft.com/en-us/windows/dev-drive/). Two clones measured; the rest is a straight projection. The source checkouts (about 3.6 GB each) are not counted.
- **A Dev Drive file grows but does not shrink** when files inside are deleted; `diskpart` › `compact vdisk` gives space back ([details](docs/setup-windows.md)).

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#42-disk-space" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="images/light/disk-history.svg"><img src="images/disk-history.svg" alt="Our own PC: about 1,130 GB of build folders on three drives before; 234 GB on one Dev Drive after; cache 160.5 GiB if every project kept its own vs 16.4 GiB shared" width="860"></picture></a></p>

The second chart is a snapshot of our own PC on 19 Dec, not a benchmark: the 1.13 TB built up over weeks of many projects. With one shared store and a size budget, build data no longer piles up per clone.

## 5. How we got here

- **Chapter 1, choosing a tool (18 Dec):** benchmarked sccache, kache and mbx on Aurora and tried four newer tools on Windows; only mbx fit.
- **Chapter 2, the build gate:** mbx 2.2.0 cached nothing because Aurora builds through its own `rustc-wrapper`; our patch became mbx [#1241](https://github.com/jdx/mr-boxington/pull/1241) and [#1240](https://github.com/jdx/mr-boxington/pull/1240), released the next day.
- **Chapter 3, the misses:** a second clone still rebuilt 10–44 steps; we traced each to one cause and fixed all eight (six in mbx, two in Aurora). Result: 1 miss, 22 s.
- **Chapter 4, after the benchmark:** daily use found two Windows bugs ([#1306](https://github.com/jdx/mr-boxington/issues/1306), [#1307](https://github.com/jdx/mr-boxington/issues/1307)), both with fixes waiting; a Linux check needed no fix.

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#5-how-we-got-here" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="images/light/how-we-got-here.svg"><img src="images/how-we-got-here.svg" alt="Overview: from every clone rebuilding Aurora, through choosing a tool, making mbx cache inside Aurora's gate, removing misses between clones and the final benchmark, to two Windows bugs, a Linux check and ideas; each step has side branches" width="900"></picture></a></p>

The work was not a straight line: each main step (grey) branched into fixes, tests and new problems (coloured). The four chapters below show each part on its own, with who found what and where it was reported.

### Chapter 1: Choosing a cache tool

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#chapter-1-choosing-a-cache-tool" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="images/light/chapter-1-tools.svg"><img src="images/chapter-1-tools.svg" alt="Five candidates: sccache little gain, kache slower, mbx chosen, Forge Relax Blaze Flint rejected, Cargo shared storage watched; installing mbx led to doctor and Scoop fixes and a WinGet package" width="900"></picture></a></p>

Every task got its own fresh clone, and each one rebuilt Aurora's ~1,060 build steps; build folders had grown to about 1.13 TB. On 18 Dec we benchmarked [sccache](https://github.com/mozilla/sccache), [kache](https://github.com/kunobi-ninja/kache) and mbx 2.2.0 on Aurora, tried [Forge](https://github.com/0xtlt/forge), [Relax](https://github.com/makepad/relax), [Blaze](https://github.com/indexable-inc/blaze) and [Flint](https://github.com/Ataraxy-Labs/flint) on Windows, and measured Cargo's nightly shared object storage (Windows data prepared for [cargo#17453](https://github.com/rust-lang/cargo/issues/17453), not posted). mbx was the only option that looked right. Installing it turned up two small problems we reported with fixes: `mbx doctor` claimed hard links on NTFS ([discussion #1226](https://github.com/jdx/mr-boxington/discussions/1226) → [#1231](https://github.com/jdx/mr-boxington/pull/1231)) and the docs missed Scoop ([discussion #1227](https://github.com/jdx/mr-boxington/discussions/1227) → [#1228](https://github.com/jdx/mr-boxington/pull/1228)), both ✅ in [v2.3.0](https://github.com/jdx/mr-boxington/releases/tag/v2.3.0). A WinGet package ([winget-pkgs#510776](https://github.com/microsoft/winget-pkgs/pull/510776)) is ⏳ still waiting for review, now at an old version.

### Chapter 2: Making mbx cache inside Aurora's build gate

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#chapter-2-making-mbx-cache-inside-auroras-build-gate" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="images/light/chapter-2-gate.svg"><img src="images/chapter-2-gate.svg" alt="mbx 2.2.0 cached nothing because Aurora's gate is a rustc wrapper; discussion #1239 led to #1241 and #1240, both released in v2.4.0; run 4 gave the first hits" width="900"></picture></a></p>

mbx 2.2.0 cached nothing for Aurora: Aurora builds through its own `rustc-wrapper` (the "build gate"), and mbx stepped aside for any existing wrapper. We described it with a working patch in [discussion #1239](https://github.com/jdx/mr-boxington/discussions/1239). The maintainer turned it into two pull requests: [#1241](https://github.com/jdx/mr-boxington/pull/1241) (cache inside a project's own wrapper, setting `wrap_existing_wrapper`) and [#1240](https://github.com/jdx/mr-boxington/pull/1240) (accept `/EXPORT:` link flags, so the viewer exe can be cached), both ✅ in [v2.4.0](https://github.com/jdx/mr-boxington/releases/tag/v2.4.0) the next day. Our run 4 then got the first cache hits for Aurora: 14 cached, 10 rebuilt in a second clone.

### Chapter 3: Removing the misses between clones

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#chapter-3-removing-the-misses-between-clones" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="images/light/chapter-3-misses.svg"><img src="images/chapter-3-misses.svg" alt="A second clone still rebuilt 10 to 44 steps; six fixes in mbx released in v2.5.0 and two Aurora pull requests merged; the final benchmark measured 746 s, 504 s and 22 s" width="900"></picture></a></p>

A second clone still rebuilt 10–44 steps, because things that differ between clones (folder paths, timestamps, git files) got into the cache keys. We tracked each miss to one cause and sent each mbx cause as its own discussion with a working fix; the maintainer merged his own versions within a day:

- Fix 1, MSVC objects and archives: [discussion #1254](https://github.com/jdx/mr-boxington/discussions/1254) → [#1260](https://github.com/jdx/mr-boxington/pull/1260), [#1266](https://github.com/jdx/mr-boxington/pull/1266), edge cases [#1289](https://github.com/jdx/mr-boxington/pull/1289)
- Fix 2, find `cl.exe` from a plain terminal: [#1255](https://github.com/jdx/mr-boxington/discussions/1255) → [#1262](https://github.com/jdx/mr-boxington/pull/1262)
- Fix 3, the app icon resource: [#1256](https://github.com/jdx/mr-boxington/discussions/1256) → [#1259](https://github.com/jdx/mr-boxington/pull/1259)
- Fix 4, git's log file in `aurora-version`: [#1257](https://github.com/jdx/mr-boxington/discussions/1257) → [#1270](https://github.com/jdx/mr-boxington/pull/1270)
- Fix 5, the clone path in C++ objects: [#1258](https://github.com/jdx/mr-boxington/discussions/1258) → [#1261](https://github.com/jdx/mr-boxington/pull/1261)
- Fix 7, incremental builds at opt-level 1: [#1251](https://github.com/jdx/mr-boxington/discussions/1251) → [#1253](https://github.com/jdx/mr-boxington/pull/1253)

All six are released in [v2.5.0](https://github.com/jdx/mr-boxington/releases/tag/v2.5.0) and [v2.5.1](https://github.com/jdx/mr-boxington/releases/tag/v2.5.1). The two remaining causes were in Aurora itself, which baked its source folder into the code; we opened [#6898](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6898) (shader folder, fix 6) and [#6940](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6940) (skin and Blender add-on folders, fix 8). Aurora maintainer circuskid reviewed both ("ready to merge") and ✅ merged them into Aurora main on 21 Dec. With everything applied, the [final benchmark](#41-final-benchmark-20-dec) measured a second clone at 22 s.

### Chapter 4: What we found after the benchmark

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#chapter-4-what-we-found-after-the-benchmark" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="images/light/chapter-4-after.svg"><img src="images/chapter-4-after.svg" alt="After the benchmark: #1306 led to a workaround and fork PR #6; #1307 led to a fix on a fork branch with an Aurora check that passed; a Linux check found no fix needed; four ideas got no reply yet" width="900"></picture></a></p>

Four branches started from the benchmark:

- **Daily use with `share_workspace_root` on** showed a clone compiling another clone's generated file. We reported [#1306](https://github.com/jdx/mr-boxington/issues/1306), switched to a workaround (setting off, build-script caching off, a local scanner that quarantined 80 bad cache entries), and sent a fix as [fork PR #6](https://github.com/SmurfCat1234/mr-boxington/pull/6), ⏳ waiting for review. Details in [known problems](#63-known-problems).
- **A closer look at the remaining misses** found aws-lc-sys's 256 C files missing on every build ([#1307](https://github.com/jdx/mr-boxington/issues/1307)). The fix is on a fork branch; its [Aurora check passed](https://github.com/jdx/mr-boxington/issues/1307#issuecomment-7920770154) (0 C-object misses in a second clone, was 257). It is in [fork PR #7](https://github.com/SmurfCat1234/mr-boxington/pull/7), waiting for review.
- **Other systems:** a Linux check (GCC in WSL) showed Aurora's C++ reused across clones with no extra fix ([Linux section](#7-install-and-use)). macOS is untested.
- **Ideas** posted to mbx, 💬 no reply yet: Windows memory accounting ([#1299](https://github.com/jdx/mr-boxington/discussions/1299), [#1300](https://github.com/jdx/mr-boxington/discussions/1300)), two clones of one commit built at once ([#1303](https://github.com/jdx/mr-boxington/discussions/1303)), carrying incremental state between clones ([#1304](https://github.com/jdx/mr-boxington/discussions/1304)), and an `mbx explain` hint ([#1305](https://github.com/jdx/mr-boxington/issues/1305)).

Aurora [#6879](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6879) (dev profile `lto = "off"`, by another contributor; we posted a Windows test) was merged the same day. Every item with its cause and follow-up: [docs/timeline.md](docs/timeline.md).

## 6. Status today

<sub>✅ done · 🔬 our own test or workaround · ⏳ waiting for review · 💬 no reply yet · ❗ problem we found · ❌ rejected</sub>

- ✅ **Works today** with the official mbx 2.5.1: caching inside Aurora's gate, dependencies and C/C++ reused in every new clone, fast undo, incremental builds, smaller build folders.
- ⏳ **Waiting:** the [#1306](https://github.com/jdx/mr-boxington/issues/1306) fix ([fork PR #6](https://github.com/SmurfCat1234/mr-boxington/pull/6)), which unlocks the 22-second clone ([try it now](#64-try-our-fixes-now-unofficial), unofficial); the [#1307](https://github.com/jdx/mr-boxington/issues/1307) fix ([fork PR #7](https://github.com/SmurfCat1234/mr-boxington/pull/7), Aurora check passed).
- ❗ **On Windows, until #1306 ships:** keep `share_workspace_root` off and set `build_script_execution = false`.

### 6.1 Works today

With mbx 2.5.1, the official release:

- Caching inside Aurora's own build gate (`wrap_existing_wrapper`, mbx [#1241](https://github.com/jdx/mr-boxington/pull/1241)).
- Dependency crates restored in every new clone, after branch switches and after `cargo clean`.
- C and C++ from build scripts (ring, mimalloc, ogg, hidapi, V-HACD) reused across clones on Windows, also from a plain terminal. Exception: aws-lc-sys ([#1307](https://github.com/jdx/mr-boxington/issues/1307)).
- The app crate can be cached, so undoing an edit or returning to a built state takes seconds.
- Incremental compilation at Aurora's opt-level 1.
- Aurora main no longer builds its source folder into `aurora_render` and `aurora_viewer` ([#6898](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6898), [#6940](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6940), merged 21 Dec). On Windows this pays off fully once `share_workspace_root` is safe.
- Smaller build folders: one shared cache, block-cloned into each clone.

### 6.2 In progress

| What | What it would add | Status on 21 Dec |
|---|---|---|
| Fix for mbx [#1306](https://github.com/jdx/mr-boxington/issues/1306): [fork PR #6](https://github.com/SmurfCat1234/mr-boxington/pull/6) | Safe build-script caching on Windows; `share_workspace_root` usable again | ⏳ waiting for review |
| Fix for mbx [#1307](https://github.com/jdx/mr-boxington/issues/1307) | aws-lc-sys's 256 C files reused on Windows | 🔬 Aurora check passed: 2nd clone 0 C misses, was 257 ([results](https://github.com/jdx/mr-boxington/issues/1307#issuecomment-7920770154)); [fork PR #7](https://github.com/SmurfCat1234/mr-boxington/pull/7) waiting for review |
| Re-measuring today's safe Windows setting | A clean "today" number for the second clone | 🔬 done 21 Dec: 11 min 27 s with build scripts not cached; `share_workspace_root` changes nothing there |
| `share_workspace_root` | The 22-second second clone | waits for the #1306 fix in a release |

### 6.3 Known problems

**❗ `share_workspace_root` can restore another clone's generated files on Windows ([#1306](https://github.com/jdx/mr-boxington/issues/1306)).** An earlier version of this report recommended the setting; that advice is withdrawn until the fix is released.

- **What happens:** Aurora's `aurora-i18n` build script writes file paths into its output with `{:?}`, which doubles every backslash. mbx 2.5.1 looks for the checkout path only in its literal spelling, misses the escaped one, and restores one clone's generated `locales.rs` into other clones. Those then compile the *first* clone's locale files: 17 errors once that clone was deleted, or silently someone else's strings while it exists.
- **It is not only that setting:** with it off, a rebuild still restored a foreign `locales.rs`, because the build-script result is keyed the same way in every clone.
- **What to set on Windows until the fix is released:** `share_workspace_root` off and `build_script_execution = false` (build scripts always run locally). Already used the setting? In each Aurora checkout run `cargo clean -p aurora-i18n`, then build once with `MBX_BUILD_SCRIPT_EXECUTION=0`.
- **The fix:** match every spelling of the checkout path (escaped, forward slashes, JSON, 8.3 short names) and change the cache-key version so old entries are never reused. Tests pass locally (Windows end-to-end 13/13). It is in [fork PR #6](https://github.com/SmurfCat1234/mr-boxington/pull/6), linked on the issue, because mbx only accepts pull requests from collaborators.
- **Linux and macOS** are most likely not affected: their paths have no backslashes to escape (inferred, not tested).

**❗ aws-lc-sys's C files never hit the cache on Windows ([#1307](https://github.com/jdx/mr-boxington/issues/1307)).** Its build script passes 8.3 short include paths, the compiler reports long ones, and the two keys never match: 256 C files recompile on every build, even in the same clone. A fix on a fork branch made a probe hit 256 of 256 (55–65 s → 33 s); an Aurora second clone with it had 0 C-object misses (was 257; [results on the issue](https://github.com/jdx/mr-boxington/issues/1307#issuecomment-7920770154)). Not fixed in a release yet.

### 6.4 Try our fixes now (unofficial)

[Our fork's `main`](https://github.com/SmurfCat1234/mr-boxington) follows the official mbx `main`. It carries our two unreleased Windows fixes once their pull requests are merged into it: [#1306](https://github.com/jdx/mr-boxington/issues/1306) (build-script output restored into other clones; [fork PR #6](https://github.com/SmurfCat1234/mr-boxington/pull/6)) and [#1307](https://github.com/jdx/mr-boxington/issues/1307) (aws-lc-sys's 256 C files never cached; [fork PR #7](https://github.com/SmurfCat1234/mr-boxington/pull/7)). **Until both are merged, the command below installs the same code as official mbx**, so keep the Windows safe setting (`build_script_execution = false`). The fork's [commit list](https://github.com/SmurfCat1234/mr-boxington/commits/main) shows whether they are in. One command builds and installs it (Rust 1.91 or newer, about 6 minutes):

```
cargo install --git https://github.com/SmurfCat1234/mr-boxington mbx --locked
```

- **Unofficial:** the mbx maintainer has not reviewed these fixes yet, and they go into the fork's `main` only after review there. If you would rather wait, watch [#1306](https://github.com/jdx/mr-boxington/issues/1306) and [#1307](https://github.com/jdx/mr-boxington/issues/1307); the official release will have its own fixes, and nothing below is needed then.
- **Make it the one that runs:** `cargo install` puts `mbx` in `~/.cargo/bin` (Windows: `%USERPROFILE%\.cargo\bin`). Make sure that folder comes before any Scoop or other copy on your `PATH`, then run `mbx setup` again and open a new terminal. `mbx --version` shows the official version number; `cargo install --list` shows the fork as its source.
- **What it lets you do, once both fork PRs are merged:** drop `build_script_execution = false` and turn `share_workspace_root` back on, which is what gave the 22-second second clone, and aws-lc-sys's C files are reused too.
- **What we tested:** on 21 Dec we ran mbx's own tests on a build with both fixes combined: 1,795 of 1,796 unit tests passed (the other is timing-dependent and passed on rerun), and 135 of 142 build tests; the same 7 also fail on official `main` on our PC, so they come from our machine, not from the fixes. Each fix on its own: #1306 on a two-clone probe (Windows end-to-end tests 13/13), #1307 on an Aurora second clone (0 C-object misses, was 257). A full Aurora second clone with the combined build is not measured yet.
- **Old cache entries are safe:** the #1306 fix changes the cache-key version, so entries stored by older versions are never reused; the first build after switching is a normal cold build. If you used `share_workspace_root` before, run `cargo clean -p aurora-i18n` once in each Aurora checkout.
- **Going back:** once an official release has the fixes, `cargo install mbx --locked` (or `scoop update mr-boxington`) replaces it.

## 7. Install and use

**In one sentence:** install mbx, run `mbx setup` once, open a new terminal, and keep building exactly as before. Nothing in Aurora has to change.

| | 🪟 Windows 11 | 🐧 Linux | 🍎 macOS |
|---|---|---|---|
| One-line install | `scoop install mr-boxington` | `cargo install mbx --locked` | `cargo install mbx --locked` |
| Prebuilt download | x86_64 + ARM64 `.zip` | x86_64 + ARM64, glibc or static musl | Apple Silicon only (Intel: use cargo) |
| Disk saving | ⚙️ one-time setup: a [Dev Drive](https://learn.microsoft.com/en-us/windows/dev-drive/) + [Developer Mode](https://learn.microsoft.com/en-us/windows/apps/get-started/enable-your-device-for-development) (steps 2–3 below) | ✅ built in on btrfs / XFS / ZFS; ✅ most of it on ext4 | ✅ built in (APFS), nothing to set up |
| Settings | 3 lines (below) | 1 line | 1 line |
| Tested by us with Aurora | ✅ every number in this report | 🔬 one check (C++ part, in WSL) | ⏳ waiting for a tester |

### ⚡ One command does all the steps

**🪟 Windows 11:** open PowerShell **as Administrator** (Start › type `PowerShell` › right-click › *Run as administrator*), paste this line and press Enter:

```powershell
irm https://raw.githubusercontent.com/SmurfCat1234/aurora-mbx-build-cache/main/install/windows.ps1 | iex
```

**🐧 Linux and 🍎 macOS:** paste this into a terminal (no `sudo` needed):

```sh
curl -fsSL https://raw.githubusercontent.com/SmurfCat1234/aurora-mbx-build-cache/main/install/unix.sh | sh
```

Then open a **new** terminal and build as usual. Click your system below to see what the script does, step by step.

#### 🔍 Check it before you run it

- **Read the script yourself:** [install/windows.ps1](https://github.com/SmurfCat1234/aurora-mbx-build-cache/blob/main/install/windows.ps1) · [install/unix.sh](https://github.com/SmurfCat1234/aurora-mbx-build-cache/blob/main/install/unix.sh). Plain text with a comment on every step, nothing hidden or packed.
- **What it downloads:** only mbx itself, from its [official release page](https://github.com/jdx/mr-boxington/releases/latest), and it checks the file against the release's `SHA256SUMS` before using it.
- **What it never does:** delete files, touch your projects, or send anything anywhere.
- **Preview first:** preview mode prints every step and changes nothing (the command is in each system's block below).
- **Tested on fresh machines:** GitHub runs both scripts on clean Windows, Linux and macOS machines after every change and once a week, and builds a project through mbx: [latest results](https://github.com/SmurfCat1234/aurora-mbx-build-cache/actions/workflows/install-test.yml).
- **These scripts are ours, not part of mbx.** If you prefer, install mbx the official way and run each step yourself (the commands are in the blocks below), or wait for an official one-click installer.

#### 🧩 Why one option uses our fork of mbx

The one command above installs the **official** mbx release. Two Windows bugs we found, [#1306](https://github.com/jdx/mr-boxington/issues/1306) and [#1307](https://github.com/jdx/mr-boxington/issues/1307), are not fixed in an official release yet. So the extra option `-WithFixes` (Windows) or `--with-fixes` (Linux, macOS) builds mbx from **our fork** instead, [SmurfCat1234/mr-boxington](https://github.com/SmurfCat1234/mr-boxington):

- **What is in it:** the fork's `main` follows official mbx `main`. Our fixes reach it once [fork PR #6](https://github.com/SmurfCat1234/mr-boxington/pull/6) (#1306) and [fork PR #7](https://github.com/SmurfCat1234/mr-boxington/pull/7) (#1307) are merged; until then it is the same code as official mbx.
- **Check it yourself:** every line we changed is in those two pull requests, and the fork's [commit list](https://github.com/SmurfCat1234/mr-boxington/commits/main) shows exactly what you would build.
- **When the official release has the fixes,** we will point this option and these links back to official mbx and stop using the fork.

<details>
<summary><b>🪟 Windows 11 (what we use): what the script does, in 5 steps</b> · click to expand</summary>

**All 5 steps in one go:** the Windows command at the top of this section, in PowerShell as Administrator. To see what it would do first, without changing anything:

```powershell
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/SmurfCat1234/aurora-mbx-build-cache/main/install/windows.ps1))) -DryRun
```

**More options** (put them where `-DryRun` is): `-WithFixes` (build [our fork](#-why-one-option-uses-our-fork-of-mbx); needs Rust, about 6 minutes) · `-SizeGB 150` (choose the Dev Drive size) · `-NoDevDrive` (skip steps 2 and 3).

#### Step 1 · Install mbx

Downloads the official build for your PC from the [mbx release page](https://github.com/jdx/mr-boxington/releases/latest), checks it against the release's `SHA256SUMS`, unpacks it to `%LOCALAPPDATA%\Programs\mbx` and adds that folder to your `PATH`. Skipped if mbx is already installed.

<details>
<summary>⌨️ Command for step 1, to run it yourself</summary>

```powershell
# 1. Install mbx. Either with Scoop ...
scoop install mr-boxington
# ... or the official release, checked against its SHA256SUMS, unpacked to %LOCALAPPDATA%\Programs\mbx
$zip = "mbx-x86_64-pc-windows-msvc.zip"; $rel = "https://github.com/jdx/mr-boxington/releases/latest/download"
Invoke-WebRequest "$rel/$zip" -OutFile $zip; Invoke-WebRequest "$rel/SHA256SUMS" -OutFile SHA256SUMS
if ((Get-FileHash $zip).Hash -ne ((Select-String SHA256SUMS -Pattern $zip).Line -split '\s+')[0].ToUpper()) { throw "checksum mismatch" }
Expand-Archive $zip "$env:LOCALAPPDATA\Programs\mbx" -Force
[Environment]::SetEnvironmentVariable("Path", [Environment]::GetEnvironmentVariable("Path", "User") + ";$env:LOCALAPPDATA\Programs\mbx", "User")
```

</details>

#### Step 2 · Turn on Developer Mode <sub>(needs Administrator)</sub>

The same switch as Settings › System › For developers. mbx needs it to link each project's `target` folder to the cache.

<details>
<summary>⌨️ Command for step 2, to run it yourself</summary>

```powershell
# 2. Turn on Developer Mode (same as Settings > System > For developers): lets mbx link each project's target folder to the Dev Drive
reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\AppModelUnlock" /v AllowDevelopmentWithoutDevLicense /t REG_DWORD /d 1 /f
```

</details>

#### Step 3 · Create a Dev Drive <sub>(needs Administrator)</sub>

A Dev Drive is a fast ReFS drive inside one file, where Windows can share identical blocks between files. The script picks the drive with the most free space, makes the file there, mounts it as a new drive letter (e.g. `R:`) and adds a task that re-attaches it after a restart.

- **Size is automatic:** at most half of that drive's free space (64–400 GB). The file only grows as the cache fills.
- **Already have a Dev Drive?** It is used instead.
- **Can't make one** (older Windows, too little space)? The script says so and carries on; mbx still works, just without the disk saving.

<details>
<summary>⌨️ Command for step 3, to run it yourself</summary>

```powershell
# 3. Create a Dev Drive: a 200 GB dynamically expanding file on F:, formatted ReFS, mounted as R: (change F:, R: and 204800 MB to suit)
#    With the mouse instead: Settings > System > Storage > Advanced storage settings > Disks & volumes > Create Dev Drive
$vhd = "F:\DevDrive\mbx-devdrive.vhdx"; New-Item -ItemType Directory (Split-Path $vhd) -Force | Out-Null
"create vdisk file=`"$vhd`" maximum=204800 type=expandable" | Set-Content "$env:TEMP\devdrive.txt" -Encoding ASCII; diskpart /s "$env:TEMP\devdrive.txt"
$disk = Mount-DiskImage -ImagePath $vhd -PassThru | Get-DiskImage | Get-Disk
Initialize-Disk -Number $disk.Number -PartitionStyle GPT
New-Partition -DiskNumber $disk.Number -UseMaximumSize -DriveLetter R | Format-Volume -DevDrive -NewFileSystemLabel mbx -Confirm:$false
# re-attach the file at every boot
Register-ScheduledTask -TaskName "Mount mbx Dev Drive" -Force -Trigger (New-ScheduledTaskTrigger -AtStartup) -Principal (New-ScheduledTaskPrincipal -UserId SYSTEM -RunLevel Highest) -Action (New-ScheduledTaskAction -Execute powershell.exe -Argument "-NoProfile -WindowStyle Hidden -Command Mount-DiskImage -ImagePath '$vhd'")
```

</details>

#### Step 4 · Settings

Puts the cache on the Dev Drive, lets mbx cache inside Aurora's build gate, sets a size budget (80 % of the Dev Drive), and turns on the Windows workaround for [#1306](https://github.com/jdx/mr-boxington/issues/1306) until its fix is released.

<details>
<summary>⌨️ Command for step 4, to run it yourself</summary>

```powershell
# 4. Settings (written to %APPDATA%\mbx\config.toml)
mbx settings set cache_dir R:\mbx                   # cache and build output on the Dev Drive
mbx settings set wrap_existing_wrapper true         # cache inside Aurora's build gate (its rustc-wrapper)
mbx settings set build_script_execution false       # Windows only, until the #1306 fix is released
mbx settings set gc.max_total_size 160GiB           # budget for cache + build output, about 80 % of the Dev Drive
mbx settings set target.max_age 14d                 # drop a clone's build output after 14 days without a build
```

</details>

#### Step 5 · Hook it into Cargo

Runs `mbx setup`, so plain `cargo` goes through mbx, then `mbx doctor` to check everything. After that, open a new terminal and build as usual.

<details>
<summary>⌨️ Command for step 5, to run it yourself</summary>

```powershell
# 5. Make plain `cargo` go through mbx: install the Cargo shim and put it first on your user PATH, then check
mbx setup --yes
[Environment]::SetEnvironmentVariable("Path", "$env:LOCALAPPDATA\mbx\bin;" + [Environment]::GetEnvironmentVariable("Path", "User"), "User")
mbx doctor    # in a NEW terminal; should say the cache can clone (reflink)
```

</details>

</details>

<details>
<summary><b>🐧 Linux: what the script does, in 4 steps</b> · click to expand</summary>

**All 4 steps in one go:** the Linux and macOS command at the top of this section. To see what it would do first, without changing anything:

```sh
curl -fsSL https://raw.githubusercontent.com/SmurfCat1234/aurora-mbx-build-cache/main/install/unix.sh | sh -s -- --dry-run
```

**More options:** `--with-fixes` (build [our fork](#-why-one-option-uses-our-fork-of-mbx); needs Rust).

#### Step 1 · Install mbx

Downloads the official build for your PC (x86_64 or ARM64) from the [mbx release page](https://github.com/jdx/mr-boxington/releases/latest), checks it and puts it in `~/.local/bin`. Skipped if mbx is already installed.

<details>
<summary>⌨️ Command for step 1, to run it yourself</summary>

```sh
# 1. Install mbx: the official static build (use aarch64-unknown-linux-musl on ARM64), checked against SHA256SUMS
a=mbx-x86_64-unknown-linux-musl.tar.gz; r=https://github.com/jdx/mr-boxington/releases/latest/download
curl -fsSLO "$r/$a" && curl -fsSLO "$r/SHA256SUMS" && grep " $a\$" SHA256SUMS | sha256sum -c - &&
  mkdir -p ~/.local/bin && tar -xzf "$a" -C ~/.local/bin
#    or: cargo install mbx --locked   (Rust 1.91+)
```

</details>

#### Step 2 · Hook it into Cargo

Runs `mbx setup` and adds one line to your shell startup file (`~/.bashrc`, `~/.zshenv` or `~/.profile`), so plain `cargo` goes through mbx.

<details>
<summary>⌨️ Command for step 2, to run it yourself</summary>

```sh
# 2. Make plain `cargo` go through mbx: install the Cargo shim, put it first on PATH (zsh: use ~/.zshenv)
~/.local/bin/mbx setup --yes
echo 'export PATH="$HOME/.local/share/mbx/bin:$HOME/.local/bin:$PATH"  # mbx build cache' >> ~/.bashrc
```

</details>

#### Step 3 · Settings

Lets mbx cache inside Aurora's build gate and sets a size budget: half the free space where the cache lives (20–200 GiB).

<details>
<summary>⌨️ Command for step 3, to run it yourself</summary>

```sh
# 3. Settings (written to ~/.config/mbx/config.toml)
mbx settings set wrap_existing_wrapper true     # cache inside Aurora's build gate
mbx settings set gc.max_total_size 100GiB       # budget: about half the free space of ~/.cache
mbx settings set target.max_age 14d             # drop a clone's build output after 14 days without a build
```

</details>

#### Step 4 · Check

Tells you whether your filesystem can share blocks: btrfs, XFS or ZFS can (best case); on ext4 mbx hard links libraries instead, which still saves most of the space ([details](docs/setup-linux.md)). Then runs `mbx doctor`.

<details>
<summary>⌨️ Command for step 4, to run it yourself</summary>

```sh
# 4. Check: btrfs / XFS / ZFS clone files (best); ext4 cannot, so mbx hard links libraries instead (still most of the saving)
stat -f -c %T ~/.cache
mbx doctor
```

</details>

**Measured on Linux** (21 Dec, WSL2 Ubuntu 24.04, GCC 13.3): Aurora's C++ part ([V-HACD](https://github.com/kmammou/v-hacd) in `aurora-assets`) is reused across clones, 4 hits / 0 misses in each of three more clones, 1–4 s. No extra fix is needed. The whole Aurora build was not timed on Linux.

</details>

<details>
<summary><b>🍎 macOS: what the script does, in 4 steps</b> · click to expand</summary>

**All 4 steps in one go:** the same command as Linux, at the top of this section. Same options (`--dry-run`, `--with-fixes`).

#### Step 1 · Install mbx

On Apple Silicon it downloads the official build and checks it; on Intel Macs (no official build) it builds mbx with `cargo install`.

<details>
<summary>⌨️ Command for step 1, to run it yourself</summary>

```sh
# 1. Install mbx: on Apple Silicon the official build, checked against SHA256SUMS (Intel Macs: cargo install mbx --locked)
a=mbx-aarch64-apple-darwin.tar.gz; r=https://github.com/jdx/mr-boxington/releases/latest/download
curl -fsSLO "$r/$a" && curl -fsSLO "$r/SHA256SUMS" && grep " $a\$" SHA256SUMS | shasum -a 256 -c - &&
  mkdir -p ~/.local/bin && tar -xzf "$a" -C ~/.local/bin
```

</details>

#### Step 2 · Hook it into Cargo

Runs `mbx setup` and adds one line to `~/.zshenv`, so plain `cargo` goes through mbx.

<details>
<summary>⌨️ Command for step 2, to run it yourself</summary>

```sh
# 2. Make plain `cargo` go through mbx: install the Cargo shim, put it first on PATH
~/.local/bin/mbx setup --yes
echo 'export PATH="$HOME/Library/Application Support/mbx/bin:$HOME/.local/bin:$PATH"  # mbx build cache' >> ~/.zshenv
```

</details>

#### Step 3 · Settings

Lets mbx cache inside Aurora's build gate and sets a size budget: half your free disk space (20–200 GiB).

<details>
<summary>⌨️ Command for step 3, to run it yourself</summary>

```sh
# 3. Settings (written to ~/Library/Application Support/mbx/config.toml)
mbx settings set wrap_existing_wrapper true     # cache inside Aurora's build gate
mbx settings set gc.max_total_size 100GiB       # budget: about half the free space of your disk
mbx settings set target.max_age 14d
```

</details>

#### Step 4 · Check

APFS shares blocks by itself, so there is nothing to set up for the disk saving. Then runs `mbx doctor`.

<details>
<summary>⌨️ Command for step 4, to run it yourself</summary>

```sh
# 4. Check: APFS clones files, so there is nothing to set up for the disk saving
mbx doctor
```

</details>

We have not built Aurora on a Mac; Clang is expected to behave like GCC on Linux.

</details>

<details>
<summary><b>💾 How the disk saving works on each system</b> · click to expand</summary>

mbx keeps one copy of each build output in its cache and puts it into every clone's `target` folder as a *block clone*: the file appears in both places but its data is stored once. This needs a filesystem that can clone files:

- **Windows:** NTFS (your normal C: drive) cannot clone files and Windows does not hard link them, so without a Dev Drive every clone gets full copies. A Dev Drive is formatted with ReFS, which can. **Developer Mode** lets mbx turn each project's `target` into a link to its folder on the Dev Drive, so your source can stay on C: while the build output lives on the Dev Drive. Both are one-time steps (2 and 3 below).
- **Linux:** btrfs, XFS and ZFS 2.2+ clone files, so it works out of the box. ext4 cannot; mbx then hard links libraries, build scripts and test binaries from the cache (most of the space) and copies only final executables. `df -T ~` shows which filesystem you have.
- **macOS:** APFS clones files, so it works out of the box.

`mbx doctor` tells you which one you got: *reflink* (best), *hard link* or *copy*.

</details>

<details>
<summary><b>⚙️ How mbx speeds up a build (diagram)</b> · click to expand</summary>

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#7-install-and-use" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="images/light/how-mbx-works.svg"><img src="images/how-mbx-works.svg" alt="cargo build goes through the mbx Cargo shim and Aurora's build gate to the mbx compile step; if the same inputs were seen before, the result is cloned in from the cache, otherwise it is compiled, stored and then cloned in" width="860"></picture></a></p>

mbx sits between Cargo and the compiler. For every compile step it fingerprints the inputs; if it has seen that fingerprint before (in any clone), it puts the stored result in place instead of compiling. On a disk that can clone files, that "copy" shares the same disk blocks, so it is fast and costs almost no space. A step whose inputs differ between clones, for example because the clone's folder path ends up inside the output, is a **miss** and compiles again; most of our work ([chapter 3](#chapter-3-removing-the-misses-between-clones)) removed such differences. More: [how it works](https://github.com/jdx/mr-boxington/blob/v2.5.1/docs/how-it-works.md), [managed targets](https://github.com/jdx/mr-boxington/blob/v2.5.1/docs/managed-targets.md), [limits](https://github.com/jdx/mr-boxington/blob/v2.5.1/docs/limits.md).

</details>

All downloads: [mbx releases](https://github.com/jdx/mr-boxington/releases) (check `SHA256SUMS`). Other installers: [mise](https://mise.jdx.dev/), Nix. Step-by-step pages: [Windows](docs/setup-windows.md) · [Linux](docs/setup-linux.md) · [macOS](docs/setup-macos.md) · [what differs between them](docs/platform-support.md).

### Everyday commands

| You want to | Run |
|---|---|
| See if the last build used the cache | `mbx stats`, `mbx explain --last` |
| Check the setup | `mbx doctor`, `mbx setup --status` |
| Remove one project's build output | `mbx clean` (in that project; not by deleting the `target` link) |
| See what a cleanup would remove | `mbx gc --dry-run` |
| Change a setting | `mbx settings set <key> <value>` |

Optional settings we use: `[gc] max_total_size = "200GiB"` (one Aurora build is about 30 GB) and `[target] max_age = "14d"`; see [mbx configuration](https://github.com/jdx/mr-boxington/blob/v2.5.1/docs/configuration.md). Leave `share_workspace_root` off for now ([why](#63-known-problems)). Aurora [#6879](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6879) (merged 21 Dec) made the old `CARGO_PROFILE_DEV_LTO=off` variable unnecessary.

## 8. Reference

### 8.1 Our eight fixes

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#81-our-eight-fixes" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="images/light/misses-by-run.svg"><img src="images/misses-by-run.svg" alt="Second clone, cached versus rebuilt steps: run 4 14/10, run 5 16/44, run 6 51/10, run 7 59/1, 20 Dec 60/1" width="860"></picture></a></p>

| # | What went wrong | Why | Fix | Where | Status | Linux / macOS |
|---|---|---|---|---|---|---|
| 1 | C libraries rebuilt in every clone, and every Rust crate on top | MSVC writes the folder path and timestamps into objects and archives | Map clone paths to a placeholder, drop timestamps | [#1260](https://github.com/jdx/mr-boxington/pull/1260), [#1266](https://github.com/jdx/mr-boxington/pull/1266), [#1289](https://github.com/jdx/mr-boxington/pull/1289) | ✅ v2.5.0 | not needed (MSVC only) |
| 2 | Fix 1 did nothing from a normal terminal | mbx looked for `cl.exe` only on `PATH` | Find `cl.exe` like Visual Studio's tools do | [#1262](https://github.com/jdx/mr-boxington/pull/1262) | ✅ v2.5.0 | not needed |
| 3 | The app crate (8–11 min) was never cached | Its icon/version resource is a linker input mbx did not know | Recognise a compiled `.res` file and hash it | [#1259](https://github.com/jdx/mr-boxington/pull/1259) | ✅ v2.5.0 | not needed |
| 4 | `aurora-version` and 5 crates on it missed | Its build script watches git's log file, different per clone | Skip watched-file content for crates that cannot run code at compile time | [#1270](https://github.com/jdx/mr-boxington/pull/1270) | ✅ v2.5.0 | applies too |
| 5 | `aurora_assets` (C++) missed | The compiler embeds the clone path | Map the workspace root for C/C++ too (with `share_workspace_root`) | [#1261](https://github.com/jdx/mr-boxington/pull/1261) | ✅ v2.5.0 | not needed for Aurora (measured, GCC) |
| 6 | `aurora_render` missed | Shader hot-reload bakes the source folder in | Find the shader folder at run time | Aurora [#6898](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6898) | ✅ merged 21 Dec | applies too |
| 7 | One-line edits took 8–9 min | mbx turned incremental off at opt-level 1 | Allow it on Rust 1.100+ | [#1253](https://github.com/jdx/mr-boxington/pull/1253) | ✅ v2.5.0 | applies too |
| 8 | The app crate still missed | Skin and add-on lookups bake the source folder in | Find those folders at run time | Aurora [#6940](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6940) | ✅ merged 21 Dec | applies too |

### 8.2 Other issues and ideas

| Item | What | Status on 21 Dec |
|---|---|---|
| [#1306](https://github.com/jdx/mr-boxington/issues/1306) + [fork PR #6](https://github.com/SmurfCat1234/mr-boxington/pull/6) | Build-script output restored into other clones (Windows) | ❗ open · ⏳ fix waiting for review (tested locally, fork CI did not run) |
| [#1307](https://github.com/jdx/mr-boxington/issues/1307) | aws-lc-sys C files never hit on Windows (8.3 paths) | ❗ open · 🔬 fix on a [fork PR #7](https://github.com/SmurfCat1234/mr-boxington/pull/7) (waiting for review), [Aurora check passed](https://github.com/jdx/mr-boxington/issues/1307#issuecomment-7920770154) |
| [#1305](https://github.com/jdx/mr-boxington/issues/1305) | `mbx explain` should suggest `share_workspace_root` for C misses | 💬 no reply |
| [#1304](https://github.com/jdx/mr-boxington/discussions/1304) | Carry incremental state to a clone at another path: viewer 334 s → 39 s at the same commit, no gain from older commits | 💬 no reply |
| [#1303](https://github.com/jdx/mr-boxington/discussions/1303) | Two clones of one commit built at once: 818 s for both, 650 s of duplicate compiler time | 💬 no reply |
| [#1299](https://github.com/jdx/mr-boxington/discussions/1299), [#1300](https://github.com/jdx/mr-boxington/discussions/1300) | mbx records no peak memory on Windows; its memory gate is inactive there | 💬 no reply |
| [cargo#17453](https://github.com/rust-lang/cargo/issues/17453) | Windows data for `-Zshared-object-storage`: −9 % disk, −16 % with trim-paths | prepared, not posted |
| [winget-pkgs#510776](https://github.com/microsoft/winget-pkgs/pull/510776) | WinGet package for mbx | ⏳ waiting for review since 18 Dec, still at 2.2.0 |

### 8.3 Earlier numbers (outdated)

Before the final benchmark, with pre-release mbx builds, other Aurora commits and often a busy PC; minutes are not comparable, the miss counts show the progression.

| Run (18–20 Dec) | mbx setup | Second clone: hits / misses | Note |
|---|---|---|---|
| Tool benchmark, 18 Dec | 2.2.0, gate not wrapped | 0 hits | Older Aurora before [#6766](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6766)/[#6779](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6779); no cache 49 min, sccache 52, kache 26, mbx 40 |
| Run 4 | with #1240 + #1241 | 14 / 10 | One-line edit 8–9.5 min (incremental off) |
| Run 5 | + fix 1 (inactive), incremental on | 16 / 44 | Edits 44–51 s |
| Run 6 | + fixes 1, 2 | 51 / 10 | |
| Run 7 | + fixes 4, 5, Aurora fix 6 | 59 / 1 | App crate still uncached |
| 20 Dec | official main with fixes 1–5, 7 + fix 6 | 59 / 2 | 6 min 31 s on a busy PC |

### 8.4 How this was measured

- **Machine:** one Windows 11 PC (Ryzen 5 5600X, 64 GB RAM), MSVC 14.44, Rust 1.100.0 (pinned by Aurora), cache and build output on a ReFS Dev Drive. CPU at BIOS defaults since 20 Dec, after a manual all-core clock caused random compiler crashes; every long build ran through a wrapper that reruns once on a compiler crash (no rerun in the final benchmark).
- **Build:** `cargo build -p aurora-viewer --locked`, dev profile. Plain Cargo runs called rustup's Cargo directly with no wrapper.
- **Counts** from mbx's own summary and `mbx explain --last`; times are wall clock.
- **Linux check:** WSL2 Ubuntu 24.04 on ext4, GCC 13.3, Rust 1.100, mbx 2.5.1, `share_workspace_root` on, `cargo build -p aurora-assets` in four clones.
- **Not verified:** the whole Aurora build on Linux or macOS; repeat runs of the 21 Dec re-check and of the final benchmark; the #1306/#1307 fixes in upstream CI; whether the maintainer accepts them.
- **`share_workspace_root` side effects** (20 Dec): the app exe was byte-identical between clones and panic messages keep relative paths, but debugger source paths read `${workspace}\…` and one V-HACD assert text shows the placeholder.
- **Charts** are drawn by [tools/make_charts.py](tools/make_charts.py) from the numbers typed in it.

### 8.5 Sources

mbx: [repository](https://github.com/jdx/mr-boxington) · docs: [installation](https://github.com/jdx/mr-boxington/blob/v2.5.1/docs/installation.md), [setup](https://github.com/jdx/mr-boxington/blob/v2.5.1/docs/setup.md), [configuration](https://github.com/jdx/mr-boxington/blob/v2.5.1/docs/configuration.md), [managed targets](https://github.com/jdx/mr-boxington/blob/v2.5.1/docs/managed-targets.md), [how it works](https://github.com/jdx/mr-boxington/blob/v2.5.1/docs/how-it-works.md), [limits](https://github.com/jdx/mr-boxington/blob/v2.5.1/docs/limits.md) · releases [v2.3.0](https://github.com/jdx/mr-boxington/releases/tag/v2.3.0), [v2.4.0](https://github.com/jdx/mr-boxington/releases/tag/v2.4.0), [v2.5.0](https://github.com/jdx/mr-boxington/releases/tag/v2.5.0), [v2.5.1](https://github.com/jdx/mr-boxington/releases/tag/v2.5.1).
Aurora: [repository](https://github.com/Aurora-Viewer/Aurora-Viewer) · [#6898](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6898), [#6940](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6940), [#6879](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6879).
Other tools: [sccache](https://github.com/mozilla/sccache), [kache](https://github.com/kunobi-ninja/kache), [Forge](https://github.com/0xtlt/forge), [Relax](https://github.com/makepad/relax), [Blaze](https://github.com/indexable-inc/blaze), [Flint](https://github.com/Ataraxy-Labs/flint), [Cargo build cache](https://doc.rust-lang.org/cargo/reference/build-cache.html).
Windows: [Dev Drive](https://learn.microsoft.com/en-us/windows/dev-drive/), [Developer Mode](https://learn.microsoft.com/en-us/windows/apps/get-started/enable-your-device-for-development), [Scoop](https://scoop.sh/). Other installers: [mise](https://mise.jdx.dev/).

---

Text and figures: [CC BY 4.0](LICENSE). Written with AI assistance (Claude Code) from our own measurement notes.
