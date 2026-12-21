# Faster Rust builds for Aurora Viewer with mbx

*As of 21 Dec 2026. Measured on one Windows 11 PC, plus one Linux check in WSL. Linux and macOS install steps follow [mbx's documentation](https://github.com/jdx/mr-boxington/blob/v2.5.1/docs/installation.md).*

**Clickable version:** [smurfcat1234.github.io/aurora-mbx-build-cache](https://smurfcat1234.github.io/aurora-mbx-build-cache/), the same report with live diagrams (every box and label links to its pull request, issue or release) and a dark/light switch. On GitHub the diagrams are plain pictures: click one to open its clickable version there. <!-- site:skip -->

**Just want to set it up?** One command does it on Windows, Linux and macOS: see [Install and use](#7-install-and-use).

**Contents**

1. [Background](#1-background-why-we-did-this): why we did this
2. [Summary](#2-summary-what-mbx-changed): the numbers at a glance
3. [Compared with other tools](#3-compared-with-other-tools): why mbx
4. [Results](#4-results): [final benchmark](#41-final-benchmark-20-dec) · [disk space](#42-disk-space)
5. [How we got here](#5-how-we-got-here): [1 tools](#chapter-1-choosing-a-cache-tool) · [2 build gate](#chapter-2-making-mbx-cache-inside-auroras-build-gate) · [3 misses](#chapter-3-removing-the-misses-between-clones) · [4 after the benchmark](#chapter-4-what-we-found-after-the-benchmark)
6. [Status today](#6-status-today): [works today](#61-works-today) · [in progress](#62-in-progress) · [known problems](#63-known-problems) · [try our fixes now](#64-try-our-fixes-now-unofficial)
7. [Install and use](#7-install-and-use): Windows · Linux · macOS · [everyday commands](#everyday-commands)
8. [Reference](#8-reference): [our eight fixes](#81-our-eight-fixes) · [all issues](#82-other-issues-and-ideas) · [earlier numbers](#83-earlier-numbers-outdated) · [method](#84-how-this-was-measured) · [sources](#85-sources)

Status icons, used only in status columns and headings: ✅ released, merged or done · 🔬 our own test, check or workaround · ⏳ waiting for review · 💬 posted, no reply yet · ❗ problem we found · ❌ rejected or does not work · – not checked. In the [tool comparison](#3-compared-with-other-tools): ✅ yes · ⚠️ partly · ❌ no.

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
- 🔬 **Want the fixes before the release?** One command installs mbx from [our fork](https://github.com/SmurfCat1234/mr-boxington): the official mbx `main` plus our two unreleased Windows fixes ([#1306](https://github.com/jdx/mr-boxington/issues/1306), [#1307](https://github.com/jdx/mr-boxington/issues/1307)). Unofficial; [details](#64-try-our-fixes-now-unofficial).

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
- **A closer look at the remaining misses** found aws-lc-sys's 256 C files missing on every build ([#1307](https://github.com/jdx/mr-boxington/issues/1307)). The fix is on a fork branch; its [Aurora check passed](https://github.com/jdx/mr-boxington/issues/1307#issuecomment-7920770154) (0 C-object misses in a second clone, was 257). The PR is not opened yet.
- **Other systems:** a Linux check (GCC in WSL) showed Aurora's C++ reused across clones with no extra fix ([Linux section](#7-install-and-use)). macOS is untested.
- **Ideas** posted to mbx, 💬 no reply yet: Windows memory accounting ([#1299](https://github.com/jdx/mr-boxington/discussions/1299), [#1300](https://github.com/jdx/mr-boxington/discussions/1300)), two clones of one commit built at once ([#1303](https://github.com/jdx/mr-boxington/discussions/1303)), carrying incremental state between clones ([#1304](https://github.com/jdx/mr-boxington/discussions/1304)), and an `mbx explain` hint ([#1305](https://github.com/jdx/mr-boxington/issues/1305)).

Aurora [#6879](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6879) (dev profile `lto = "off"`, by another contributor; we posted a Windows test) was merged the same day. Every item with its cause and follow-up: [docs/timeline.md](docs/timeline.md).

## 6. Status today

- ✅ **Works today** with the official mbx 2.5.1: caching inside Aurora's gate, dependencies and C/C++ reused in every new clone, fast undo, incremental builds, smaller build folders.
- ⏳ **Waiting:** the [#1306](https://github.com/jdx/mr-boxington/issues/1306) fix ([fork PR #6](https://github.com/SmurfCat1234/mr-boxington/pull/6)), which unlocks the 22-second clone ([try it now](#64-try-our-fixes-now-unofficial), unofficial); the [#1307](https://github.com/jdx/mr-boxington/issues/1307) fix (Aurora check passed, PR not opened yet).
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
| Fix for mbx [#1307](https://github.com/jdx/mr-boxington/issues/1307) | aws-lc-sys's 256 C files reused on Windows | 🔬 Aurora check passed: 2nd clone 0 C misses, was 257 ([results](https://github.com/jdx/mr-boxington/issues/1307#issuecomment-7920770154)); PR not opened yet |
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

[Our fork's `main`](https://github.com/SmurfCat1234/mr-boxington) is the official mbx `main` plus our two Windows fixes that are not released yet: [#1306](https://github.com/jdx/mr-boxington/issues/1306) (build-script output restored into other clones; [fork PR #6](https://github.com/SmurfCat1234/mr-boxington/pull/6)) and [#1307](https://github.com/jdx/mr-boxington/issues/1307) (aws-lc-sys's 256 C files never cached). One command builds and installs it (Rust 1.91 or newer, about 6 minutes):

```
cargo install --git https://github.com/SmurfCat1234/mr-boxington mbx --locked
```

- **Unofficial:** the mbx maintainer has not reviewed these fixes yet, and we update the fork by hand (last on 21 Dec: official `main` at `4978ba4` plus 4 commits). If you would rather wait, watch [#1306](https://github.com/jdx/mr-boxington/issues/1306) and [#1307](https://github.com/jdx/mr-boxington/issues/1307); the official release will have its own fixes, and nothing below is needed then.
- **Make it the one that runs:** `cargo install` puts `mbx` in `~/.cargo/bin` (Windows: `%USERPROFILE%\.cargo\bin`). Make sure that folder comes before any Scoop or other copy on your `PATH`, then run `mbx setup` again and open a new terminal. `mbx --version` shows the official version number; `cargo install --list` shows the fork as its source.
- **What it lets you do:** drop `build_script_execution = false` and turn `share_workspace_root` back on, which is what gave the 22-second second clone, and aws-lc-sys's C files are reused too.
- **What we tested:** on 21 Dec we ran mbx's own tests on the combined build: 1,795 of 1,796 unit tests passed (the other is timing-dependent and passed on rerun), and 135 of 142 build tests; the same 7 also fail on official `main` on our PC, so they come from our machine, not from the fixes. Each fix on its own: #1306 on a two-clone probe (Windows end-to-end tests 13/13), #1307 on an Aurora second clone (0 C-object misses, was 257). A full Aurora second clone with the combined build is not measured yet.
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

**🐧 Linux and 🍎 macOS:** paste this into a terminal (no `sudo`; it only writes inside your home folder):

```sh
curl -fsSL https://raw.githubusercontent.com/SmurfCat1234/aurora-mbx-build-cache/main/install/unix.sh | sh
```

Then open a **new** terminal and build as usual. What the scripts do:

- **Every step checks first** and skips what is already done; nothing is deleted, nothing in your projects is touched. Read them before you run them: [install/windows.ps1](install/windows.ps1), [install/unix.sh](install/unix.sh), or the full text in the step-by-step blocks below.
- **Sizes are picked for you.** Windows: the Dev Drive goes on the drive with the most free space, with a ceiling of half that free space (64–400 GB; the file only grows as the cache fills), and the cache budget is 80 % of it. Linux and macOS: the budget is half the free space where the cache lives (20–200 GiB). An existing Dev Drive is reused.
- **Preview first, or pick options** (Windows: `-DryRun`, `-WithFixes`, `-SizeGB 150`, `-NoDevDrive`; Linux and macOS: `--dry-run`, `--with-fixes`):

   ```powershell
   & ([scriptblock]::Create((irm https://raw.githubusercontent.com/SmurfCat1234/aurora-mbx-build-cache/main/install/windows.ps1))) -DryRun
   ```

   ```sh
   curl -fsSL https://raw.githubusercontent.com/SmurfCat1234/aurora-mbx-build-cache/main/install/unix.sh | sh -s -- --dry-run
   ```
- **`-WithFixes` / `--with-fixes`** installs [our fork](#64-try-our-fixes-now-unofficial) with the unreleased #1306 and #1307 fixes instead of the official release (needs Rust; about 6 minutes).
- **Running it again** writes the same settings again, so a budget you changed by hand goes back to the computed one.
- **Tested on 21 Dec:** Windows: a preview on our PC (it found our Dev Drive and planned no changes), a preview with the Dev Drive hidden (planned a 200 GB Dev Drive on our fullest-free drive), and a real run of download, checksum check and settings. Linux: a full real run in WSL2 Ubuntu with an empty home folder, and a second run that skipped every step. **Not run by us:** creating a new Dev Drive (needs a PC without one), and macOS.

**Or step by step.** Each block below shows every command the script runs, one step at a time, with a comment saying what it does:

<details>
<summary><b>🪟 Windows 11: the 5 steps as commands</b> · click to expand</summary>

Steps 2 and 3 need PowerShell **as Administrator**.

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

```powershell
# 2. Turn on Developer Mode (same as Settings > System > For developers): lets mbx link each project's target folder to the Dev Drive
reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\AppModelUnlock" /v AllowDevelopmentWithoutDevLicense /t REG_DWORD /d 1 /f
```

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

```powershell
# 4. Settings (written to %APPDATA%\mbx\config.toml)
mbx settings set cache_dir R:\mbx                   # cache and build output on the Dev Drive
mbx settings set wrap_existing_wrapper true         # cache inside Aurora's build gate (its rustc-wrapper)
mbx settings set build_script_execution false       # Windows only, until the #1306 fix is released
mbx settings set gc.max_total_size 160GiB           # budget for cache + build output, about 80 % of the Dev Drive
mbx settings set target.max_age 14d                 # drop a clone's build output after 14 days without a build
```

```powershell
# 5. Make plain `cargo` go through mbx: install the Cargo shim and put it first on your user PATH, then check
mbx setup --yes
[Environment]::SetEnvironmentVariable("Path", "$env:LOCALAPPDATA\mbx\bin;" + [Environment]::GetEnvironmentVariable("Path", "User"), "User")
mbx doctor    # in a NEW terminal; should say the cache can clone (reflink)
```

Then build as usual (`cargo build -p aurora-viewer`, or Aurora's `scripts\check.ps1`). The first build fills the cache; later clones, branch switches and `cargo clean` reuse it.

<details>
<summary><b>📜 The whole script: install/windows.ps1</b> · click to expand</summary>

<!-- script:install/windows.ps1 -->
```powershell
<#
Set up the mbx (Mr Boxington) Rust build cache on Windows 11, as described in the report
"Faster Rust builds for Aurora Viewer with mbx":
https://smurfcat1234.github.io/aurora-mbx-build-cache/#7-install-and-use

Run it in PowerShell opened AS ADMINISTRATOR (Developer Mode and the Dev Drive need it):

    irm https://raw.githubusercontent.com/SmurfCat1234/aurora-mbx-build-cache/main/install/windows.ps1 | iex

With options (see the param block below), for example a preview that changes nothing:

    & ([scriptblock]::Create((irm https://raw.githubusercontent.com/SmurfCat1234/aurora-mbx-build-cache/main/install/windows.ps1))) -DryRun

What it does. Every step checks first and is skipped when it is already done:
  1. Installs mbx: the official release from GitHub (SHA-256 checked against the release's
     SHA256SUMS) into %LOCALAPPDATA%\Programs\mbx, or with -WithFixes our fork (official main
     plus the unreleased fixes for mbx #1306 and #1307), built with cargo.
  2. Turns on Developer Mode, so mbx can link each project's `target` folder to the Dev Drive.
  3. Creates a Dev Drive: a dynamically expanding VHDX (it takes space only as it fills),
     formatted ReFS, on the drive with the most free space, sized from that free space
     (half of it, 64 to 400 GB), plus a scheduled task that re-attaches it at every boot.
     An existing ReFS volume (Dev Drive) is used instead when there is one.
  4. Writes mbx settings with `mbx settings set`: cache on the Dev Drive, cache inside a
     project's own rustc wrapper (Aurora's build gate), a size budget (80 % of the Dev Drive),
     and on the official release the Windows workaround for mbx #1306.
  5. Runs `mbx setup` and puts its Cargo shim first on your user PATH, so plain `cargo` goes
     through mbx, then `mbx doctor`.

It deletes nothing and touches nothing in your projects. Undo: remove the Dev Drive in
Settings > System > Storage > Disks & volumes, delete the task "Mount mbx Dev Drive",
run `mbx setup --uninstall`, remove %LOCALAPPDATA%\mbx\bin and the mbx folder from your user
PATH, and delete %APPDATA%\mbx\config.toml.
#>
[CmdletBinding()]
param(
    # Install our fork (official main + the #1306 and #1307 fixes) with cargo instead of the release.
    [switch]$WithFixes,
    # Only print what would be done.
    [switch]$DryRun,
    # Maximum size of a new Dev Drive in GB. 0 = automatic (half the free space, 64 to 400 GB).
    [int]$SizeGB = 0,
    # Folder for a new Dev Drive file. Default: <drive with the most free space>:\DevDrive
    [string]$VhdFolder = "",
    # Drive letter for a new Dev Drive. Default: the first free one of R M X Y Z Q P O.
    [string]$DriveLetter = "",
    # Skip Developer Mode and the Dev Drive: the cache stays on C: (works, but every clone gets full copies).
    [switch]$NoDevDrive,
    # Where the release build of mbx goes.
    [string]$InstallDir = "$env:LOCALAPPDATA\Programs\mbx",
    # Test mode: install mbx to -InstallDir and write settings, but leave PATH, Developer Mode,
    # the Dev Drive and `mbx setup` alone.
    [switch]$NoSystemChanges
)

$script:oldPreference = $ErrorActionPreference
$ErrorActionPreference = "Stop"
try {

function Say($text) { Write-Host "==> $text" -ForegroundColor Cyan }
function Note($text) { Write-Host "    $text" }
function Act($text, [scriptblock]$action) {
    if ($DryRun) { Write-Host "    [dry run] $text" -ForegroundColor Yellow; return }
    Write-Host "    $text"
    & $action
}
function Test-Admin {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    (New-Object Security.Principal.WindowsPrincipal $id).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}
function Update-SessionPath {
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "User") + ";" + [Environment]::GetEnvironmentVariable("Path", "Machine")
}

$fork = "https://github.com/SmurfCat1234/mr-boxington"
$release = "https://github.com/jdx/mr-boxington/releases/latest/download"
$needAdmin = -not ($NoDevDrive -or $NoSystemChanges)
if ($needAdmin -and -not $DryRun -and -not (Test-Admin)) {
    throw "Please run PowerShell as Administrator (right-click > Run as administrator) for Developer Mode and the Dev Drive, or add -NoDevDrive."
}
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

# ---------------------------------------------------------------- 1. mbx itself
Say "Step 1 of 5: install mbx"
$mbx = $null
if ($WithFixes) {
    $cargo = Get-Command cargo -ErrorAction SilentlyContinue
    if (-not $cargo) { throw "-WithFixes builds mbx with cargo, and cargo was not found. Install Rust from https://rustup.rs first." }
    Note "Our fork: official mbx main plus the #1306 and #1307 fixes (unofficial, not reviewed by the mbx maintainer yet)."
    Act "cargo install --git $fork mbx --locked   (about 6 minutes)" {
        & $cargo.Source install --git $fork mbx --locked
        if ($LASTEXITCODE -ne 0) { throw "cargo install failed (exit $LASTEXITCODE)" }
    }
    $cargoHome = if ($env:CARGO_HOME) { $env:CARGO_HOME } else { Join-Path $env:USERPROFILE ".cargo" }
    $mbx = Join-Path $cargoHome "bin\mbx.exe"
} else {
    $existing = Get-Command mbx -ErrorAction SilentlyContinue
    if ($existing -and -not $NoSystemChanges) {
        $mbx = $existing.Source
        Note "Already installed: $mbx ($(& $mbx --version)). Skipping the download."
    } else {
        $arch = if ($env:PROCESSOR_ARCHITECTURE -eq "ARM64") { "aarch64" } else { "x86_64" }
        $archive = "mbx-$arch-pc-windows-msvc.zip"
        $mbx = Join-Path $InstallDir "mbx.exe"
        Act "Download $archive from the latest official release, check its SHA-256, unpack to $InstallDir" {
            $tmp = Join-Path ([IO.Path]::GetTempPath()) ("mbx-setup-" + [guid]::NewGuid())
            New-Item -ItemType Directory $tmp | Out-Null
            try {
                Invoke-WebRequest "$release/$archive" -OutFile "$tmp\$archive" -UseBasicParsing
                Invoke-WebRequest "$release/SHA256SUMS" -OutFile "$tmp\SHA256SUMS" -UseBasicParsing
                $line = Get-Content "$tmp\SHA256SUMS" | Where-Object { $_ -match ("\s\*?" + [regex]::Escape($archive) + "$") }
                if (-not $line) { throw "$archive is not listed in SHA256SUMS" }
                $expected = ($line -split "\s+")[0]
                $actual = (Get-FileHash "$tmp\$archive" -Algorithm SHA256).Hash
                if ($actual -ne $expected.ToUpper()) { throw "Checksum mismatch for $archive" }
                Write-Host "    checksum OK ($actual)"
                New-Item -ItemType Directory $InstallDir -Force | Out-Null
                Expand-Archive "$tmp\$archive" -DestinationPath $InstallDir -Force
            } finally { Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue }
        }
        if (-not $DryRun -and -not (Test-Path $mbx)) {
            $found = Get-ChildItem $InstallDir -Recurse -Filter mbx.exe | Select-Object -First 1
            if (-not $found) { throw "mbx.exe not found in $archive" }
            $mbx = $found.FullName
        }
        $dir = Split-Path $mbx
        $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
        if ($NoSystemChanges) {
            Note "Test mode: not adding $dir to PATH."
        } elseif (($userPath -split ";") -notcontains $dir) {
            Act "Add $dir to your user PATH" {
                [Environment]::SetEnvironmentVariable("Path", ($userPath.TrimEnd(";") + ";" + $dir), "User")
                Update-SessionPath
            }
        }
    }
}

# ---------------------------------------------------------------- 2. Developer Mode
Say "Step 2 of 5: Developer Mode"
if ($NoDevDrive -or $NoSystemChanges) {
    Note "Skipped (-NoDevDrive or test mode)."
} else {
    $key = "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\AppModelUnlock"
    $on = (Get-ItemProperty $key -Name AllowDevelopmentWithoutDevLicense -ErrorAction SilentlyContinue).AllowDevelopmentWithoutDevLicense -eq 1
    if ($on) { Note "Already on." } else {
        Act "Turn on Developer Mode (same as Settings > System > For developers)" {
            New-Item $key -Force | Out-Null
            Set-ItemProperty $key -Name AllowDevelopmentWithoutDevLicense -Value 1 -Type DWord
        }
    }
}

# ---------------------------------------------------------------- 3. Dev Drive
Say "Step 3 of 5: Dev Drive"
$cacheDir = $null
$devDriveGB = 0
if ($NoDevDrive -or $NoSystemChanges) {
    Note "Skipped: the cache stays in mbx's default folder on C:."
} else {
    $refs = Get-Volume | Where-Object { $_.FileSystem -eq "ReFS" -and $_.DriveLetter } | Sort-Object SizeRemaining -Descending | Select-Object -First 1
    if ($refs) {
        $cacheDir = "$($refs.DriveLetter):\mbx"
        $devDriveGB = [math]::Floor($refs.Size / 1GB)
        Note "Using the existing ReFS volume $($refs.DriveLetter): ($devDriveGB GB, $([math]::Floor($refs.SizeRemaining / 1GB)) GB free)."
    } else {
        $hostVol = Get-Volume | Where-Object { $_.DriveType -eq "Fixed" -and $_.FileSystem -eq "NTFS" -and $_.DriveLetter } |
            Sort-Object SizeRemaining -Descending | Select-Object -First 1
        if (-not $hostVol) { throw "No fixed NTFS drive found for the Dev Drive file. Use -NoDevDrive." }
        $freeGB = [math]::Floor($hostVol.SizeRemaining / 1GB)
        if ($SizeGB -le 0) {
            $SizeGB = [math]::Max(64, [math]::Min(400, [math]::Floor($freeGB / 2 / 10) * 10))
        }
        if ($SizeGB -gt $freeGB - 20) {
            throw "Drive $($hostVol.DriveLetter): has only $freeGB GB free; a $SizeGB GB Dev Drive would not fit. Free some space, pass -SizeGB, or use -NoDevDrive."
        }
        if (-not $VhdFolder) { $VhdFolder = "$($hostVol.DriveLetter):\DevDrive" }
        if (-not $DriveLetter) {
            $used = (Get-PSDrive -PSProvider FileSystem).Name
            $DriveLetter = @("R", "M", "X", "Y", "Z", "Q", "P", "O") | Where-Object { $used -notcontains $_ } | Select-Object -First 1
            if (-not $DriveLetter) { throw "No free drive letter; pass -DriveLetter." }
        }
        $DriveLetter = $DriveLetter.TrimEnd(":")
        $vhd = Join-Path $VhdFolder "mbx-devdrive.vhdx"
        $devDriveGB = $SizeGB
        $cacheDir = "${DriveLetter}:\mbx"
        Note "Drive $($hostVol.DriveLetter): has the most free space ($freeGB GB): a $SizeGB GB Dev Drive file there, as ${DriveLetter}:."
        Note "The file grows only as the cache fills; $SizeGB GB is its ceiling."
        Act "Create $vhd ($SizeGB GB, dynamically expanding), format it as a ReFS Dev Drive, mount it as ${DriveLetter}:" {
            New-Item -ItemType Directory $VhdFolder -Force | Out-Null
            if (-not (Test-Path $vhd)) {
                $dp = Join-Path ([IO.Path]::GetTempPath()) "mbx-devdrive-diskpart.txt"
                Set-Content $dp "create vdisk file=`"$vhd`" maximum=$($SizeGB * 1024) type=expandable" -Encoding ASCII
                diskpart /s $dp | Out-Null
                Remove-Item $dp -Force
                if (-not (Test-Path $vhd)) { throw "diskpart could not create $vhd" }
            }
            $disk = Mount-DiskImage -ImagePath $vhd -PassThru | Get-DiskImage | Get-Disk
            if ($disk.PartitionStyle -eq "RAW") { Initialize-Disk -Number $disk.Number -PartitionStyle GPT }
            $part = Get-Partition -DiskNumber $disk.Number -ErrorAction SilentlyContinue | Where-Object { $_.Type -eq "Basic" } | Select-Object -First 1
            if (-not $part) { $part = New-Partition -DiskNumber $disk.Number -UseMaximumSize -DriveLetter $DriveLetter }
            if ((Get-Volume -Partition $part).FileSystem -ne "ReFS") {   # never reformat an existing Dev Drive
                Format-Volume -Partition $part -DevDrive -NewFileSystemLabel "mbx" -Confirm:$false | Out-Null
            }
            fsutil devdrv trust "${DriveLetter}:" | Out-Null
        }
        Act "Register the scheduled task 'Mount mbx Dev Drive' (re-attaches the file at every boot)" {
            $action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -WindowStyle Hidden -Command `"Mount-DiskImage -ImagePath '$vhd' -ErrorAction SilentlyContinue`""
            $trigger = New-ScheduledTaskTrigger -AtStartup
            $principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
            Register-ScheduledTask -TaskName "Mount mbx Dev Drive" -Action $action -Trigger $trigger -Principal $principal -Force | Out-Null
        }
    }
}

# ---------------------------------------------------------------- 4. settings
Say "Step 4 of 5: mbx settings ($env:APPDATA\mbx\config.toml)"
if ($devDriveGB -gt 0) { $budget = [math]::Max(20, [math]::Floor($devDriveGB * 0.8)) }
else {
    $cFree = [math]::Floor((Get-Volume -DriveLetter ($env:LOCALAPPDATA.Substring(0, 1))).SizeRemaining / 1GB)
    $budget = [math]::Max(20, [math]::Min(200, [math]::Floor($cFree * 0.3)))
}
$settings = [ordered]@{}
if ($cacheDir) { $settings["cache_dir"] = $cacheDir }
$settings["wrap_existing_wrapper"] = "true"                          # cache inside Aurora's build gate
if (-not $WithFixes) { $settings["build_script_execution"] = "false" } # Windows workaround until #1306 ships
$settings["gc.max_total_size"] = "${budget}GiB"                      # cache + build output budget
$settings["target.max_age"] = "14d"                                  # drop a clone's build output after 14 idle days
foreach ($k in $settings.Keys) {
    $v = $settings[$k]
    Act "mbx settings set $k $v" {
        & $mbx settings set $k $v | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "mbx settings set $k failed" }
    }
}
if ($WithFixes) {
    Note "With the fixes, build-script caching can stay on. For the 22-second second clone also run:"
    Note "  mbx settings set share_workspace_root true"
}

# ---------------------------------------------------------------- 5. hook into cargo
Say "Step 5 of 5: make plain 'cargo' use mbx"
if ($NoSystemChanges) {
    Note "Test mode: not running 'mbx setup'."
} else {
    Act "mbx setup --yes   (installs the Cargo shim)" {
        & $mbx setup --yes
        if ($LASTEXITCODE -ne 0) { throw "mbx setup failed" }
    }
    $shim = Join-Path $env:LOCALAPPDATA "mbx\bin"
    $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
    if (($userPath -split ";")[0] -ne $shim) {
        Act "Put $shim first on your user PATH (mbx never edits PATH itself)" {
            $rest = ($userPath -split ";" | Where-Object { $_ -and $_ -ne $shim }) -join ";"
            [Environment]::SetEnvironmentVariable("Path", "$shim;$rest", "User")
            Update-SessionPath
        }
    } else { Note "$shim is already first on your user PATH." }
}
if (-not (Get-Command rustc -ErrorAction SilentlyContinue)) { Note "Rust was not found: install it from https://rustup.rs (mbx caches Cargo builds, it does not install Rust)." }
Act "mbx doctor" { & $mbx doctor }

Say "Done. Open a NEW terminal and build as usual (cargo build, or Aurora's scripts)."
Note "After a build: 'mbx stats' and 'mbx explain --last' show what came from the cache."

} finally {
    $ErrorActionPreference = $script:oldPreference
}
```
<!-- /script -->

</details>

</details>

<details>
<summary><b>🐧 Linux: the 4 steps as commands, plus our Linux check</b> · click to expand</summary>

```sh
# 1. Install mbx: the official static build (use aarch64-unknown-linux-musl on ARM64), checked against SHA256SUMS
a=mbx-x86_64-unknown-linux-musl.tar.gz; r=https://github.com/jdx/mr-boxington/releases/latest/download
curl -fsSLO "$r/$a" && curl -fsSLO "$r/SHA256SUMS" && grep " $a\$" SHA256SUMS | sha256sum -c - &&
  mkdir -p ~/.local/bin && tar -xzf "$a" -C ~/.local/bin
#    or: cargo install mbx --locked   (Rust 1.91+)
```

```sh
# 2. Make plain `cargo` go through mbx: install the Cargo shim, put it first on PATH (zsh: use ~/.zshenv)
~/.local/bin/mbx setup --yes
echo 'export PATH="$HOME/.local/share/mbx/bin:$HOME/.local/bin:$PATH"  # mbx build cache' >> ~/.bashrc
```

```sh
# 3. Settings (written to ~/.config/mbx/config.toml)
mbx settings set wrap_existing_wrapper true     # cache inside Aurora's build gate
mbx settings set gc.max_total_size 100GiB       # budget: about half the free space of ~/.cache
mbx settings set target.max_age 14d             # drop a clone's build output after 14 days without a build
```

```sh
# 4. Check: btrfs / XFS / ZFS clone files (best); ext4 cannot, so mbx hard links libraries instead (still most of the saving)
stat -f -c %T ~/.cache
mbx doctor
```

Not needed on Linux: `build_script_execution = false` (a Windows-only workaround). For a clone-capable volume on an ext4 machine see [docs/setup-linux.md](docs/setup-linux.md).

**Measured on Linux** (21 Dec, WSL2 Ubuntu 24.04, GCC 13.3): Aurora's C++ part ([V-HACD](https://github.com/kmammou/v-hacd) in `aurora-assets`) is reused across clones, 4 hits / 0 misses in each of three more clones, 1–4 s. No extra fix is needed. The whole Aurora build was not timed on Linux.

<details>
<summary><b>📜 The whole script: install/unix.sh</b> · click to expand</summary>

<!-- script:install/unix.sh -->
```sh
#!/bin/sh
# Set up the mbx (Mr Boxington) Rust build cache on Linux or macOS, as described in the report
# "Faster Rust builds for Aurora Viewer with mbx":
# https://smurfcat1234.github.io/aurora-mbx-build-cache/#7-install-and-use
#
# Run it in a terminal (no sudo needed; it only writes inside your home folder):
#
#   curl -fsSL https://raw.githubusercontent.com/SmurfCat1234/aurora-mbx-build-cache/main/install/unix.sh | sh
#
# Options go after `sh -s --`, for example:
#   ... | sh -s -- --dry-run        print what would be done, change nothing
#   ... | sh -s -- --with-fixes     our fork: official main + the unreleased #1306 / #1307 fixes (needs cargo)
#
# What it does. Every step checks first and is skipped when it is already done:
#   1. Installs mbx: the official prebuilt release (SHA-256 checked against SHA256SUMS) into
#      ~/.local/bin, or `cargo install` where there is no prebuilt build (Intel Macs) or with --with-fixes.
#   2. Runs `mbx setup` and adds its Cargo shim folder (and ~/.local/bin) to the front of PATH in
#      your shell's startup file, so plain `cargo` goes through mbx.
#   3. Writes mbx settings with `mbx settings set`: cache inside a project's own rustc wrapper
#      (Aurora's build gate), and a size budget from the free space where the cache lives
#      (half of it, 20 to 200 GiB).
#   4. Checks the filesystem (clone-capable or not) and runs `mbx doctor`.
# It deletes nothing and touches nothing in your projects.
set -eu

FORK=https://github.com/SmurfCat1234/mr-boxington
RELEASE=https://github.com/jdx/mr-boxington/releases/latest/download
WITH_FIXES=0
DRY=0
for arg in "$@"; do
  case $arg in
    --with-fixes) WITH_FIXES=1 ;;
    --dry-run) DRY=1 ;;
    -h|--help) sed -n '2,24p' "$0" 2>/dev/null || true; exit 0 ;;
    *) echo "unknown option: $arg (use --with-fixes or --dry-run)" >&2; exit 2 ;;
  esac
done

say() { printf '\033[36m==> %s\033[0m\n' "$*"; }
note() { printf '    %s\n' "$*"; }
act() {  # act "description" command args...
  desc=$1; shift
  if [ "$DRY" = 1 ]; then printf '\033[33m    [dry run] %s\033[0m\n' "$desc"; return 0; fi
  printf '    %s\n' "$desc"
  "$@"
}

OS=$(uname -s)
ARCH=$(uname -m)
case $OS in
  Linux)
    SHIM_DIR=${XDG_DATA_HOME:-$HOME/.local/share}/mbx/bin
    CACHE_PARENT=${XDG_CACHE_HOME:-$HOME/.cache}
    case $ARCH in
      x86_64|amd64) TRIPLE=x86_64-unknown-linux-musl ;;
      aarch64|arm64) TRIPLE=aarch64-unknown-linux-musl ;;
      *) TRIPLE= ;;
    esac ;;
  Darwin)
    SHIM_DIR="$HOME/Library/Application Support/mbx/bin"
    CACHE_PARENT="$HOME/Library/Caches"
    case $ARCH in
      arm64) TRIPLE=aarch64-apple-darwin ;;
      *) TRIPLE= ;;   # no prebuilt build for Intel Macs
    esac ;;
  *) echo "This script is for Linux and macOS. On Windows use install/windows.ps1." >&2; exit 1 ;;
esac
BIN_DIR=$HOME/.local/bin

sha256() { if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1"; else shasum -a 256 "$1"; fi | cut -d' ' -f1; }

# ---------------------------------------------------------------- 1. mbx itself
say "Step 1 of 4: install mbx"
install_release() {
  tmp=$(mktemp -d)
  archive=mbx-$TRIPLE.tar.gz
  curl -fsSL "$RELEASE/$archive" -o "$tmp/$archive"
  curl -fsSL "$RELEASE/SHA256SUMS" -o "$tmp/SHA256SUMS"
  expected=$(grep " \*\{0,1\}$archive\$" "$tmp/SHA256SUMS" | cut -d' ' -f1)
  [ -n "$expected" ] || { echo "$archive is not listed in SHA256SUMS" >&2; exit 1; }
  actual=$(sha256 "$tmp/$archive")
  [ "$actual" = "$expected" ] || { echo "checksum mismatch for $archive" >&2; exit 1; }
  note "checksum OK ($actual)"
  mkdir -p "$tmp/x" "$BIN_DIR"
  tar -xzf "$tmp/$archive" -C "$tmp/x"
  found=$(find "$tmp/x" -type f -name mbx | head -n 1)
  [ -n "$found" ] || { echo "mbx not found in $archive" >&2; exit 1; }
  install -m 755 "$found" "$BIN_DIR/mbx"
  rm -rf "$tmp"
}
cargo_install() {
  command -v cargo >/dev/null 2>&1 || { echo "cargo not found: install Rust from https://rustup.rs first." >&2; exit 1; }
  cargo install "$@" mbx --locked
}
if [ "$WITH_FIXES" = 1 ]; then
  note "Our fork: official mbx main plus the #1306 and #1307 fixes (unofficial, not reviewed by the mbx maintainer yet)."
  act "cargo install --git $FORK mbx --locked   (about 6 minutes)" cargo_install --git "$FORK"
  MBX=${CARGO_HOME:-$HOME/.cargo}/bin/mbx
elif command -v mbx >/dev/null 2>&1; then
  MBX=$(command -v mbx)
  note "Already installed: $MBX ($("$MBX" --version)). Skipping the download."
elif [ -n "$TRIPLE" ]; then
  act "download mbx-$TRIPLE.tar.gz from the latest official release, check its SHA-256, install to $BIN_DIR" install_release
  MBX=$BIN_DIR/mbx
else
  note "No prebuilt mbx for $OS $ARCH: building it with cargo."
  act "cargo install mbx --locked" cargo_install
  MBX=${CARGO_HOME:-$HOME/.cargo}/bin/mbx
fi

# ---------------------------------------------------------------- 2. hook into cargo
say "Step 2 of 4: make plain 'cargo' use mbx"
act "mbx setup --yes   (installs the Cargo shim in $SHIM_DIR)" "$MBX" setup --yes
case ${SHELL:-} in
  */zsh) RC=$HOME/.zshenv ;;
  */bash) RC=$HOME/.bashrc ;;
  */fish) RC= ; note "fish: add this yourself: fish_add_path --prepend '$SHIM_DIR' '$BIN_DIR'" ;;
  *) RC=$HOME/.profile ;;
esac
LINE="export PATH=\"$SHIM_DIR:$BIN_DIR:\$PATH\"  # mbx build cache"
if [ -n "${RC:-}" ]; then
  if [ -f "$RC" ] && grep -qF "# mbx build cache" "$RC"; then
    note "$RC already puts mbx first on PATH."
  else
    act "add to $RC: $LINE" sh -c 'printf "\n%s\n" "$1" >> "$2"' sh "$LINE" "$RC"
  fi
fi
PATH="$SHIM_DIR:$BIN_DIR:$PATH"

# ---------------------------------------------------------------- 3. settings
say "Step 3 of 4: mbx settings"
mkdir -p "$CACHE_PARENT"
free_gib=$(df -Pk "$CACHE_PARENT" | awk 'NR==2 { printf "%d", $4 / 1048576 }')
budget=$((free_gib / 2))
[ "$budget" -lt 20 ] && budget=20
[ "$budget" -gt 200 ] && budget=200
note "$free_gib GiB free where the cache lives ($CACHE_PARENT): budget ${budget} GiB for cache + build output."
act "mbx settings set wrap_existing_wrapper true   (cache inside Aurora's build gate)" "$MBX" settings set wrap_existing_wrapper true
act "mbx settings set gc.max_total_size ${budget}GiB" "$MBX" settings set gc.max_total_size "${budget}GiB"
act "mbx settings set target.max_age 14d   (drop a clone's build output after 14 idle days)" "$MBX" settings set target.max_age 14d

# ---------------------------------------------------------------- 4. filesystem check
say "Step 4 of 4: check"
if [ "$OS" = Linux ]; then
  fs=$(stat -f -c %T "$CACHE_PARENT" 2>/dev/null || echo unknown)
  case $fs in
    btrfs|xfs|zfs|bcachefs) note "$CACHE_PARENT is on $fs: build output is block-cloned from the cache (best case)." ;;
    ext2/ext3|ext4|ext*) note "$CACHE_PARENT is on ext4: no clones; mbx hard links libraries instead, which still saves most of the space." ;;
    *) note "$CACHE_PARENT is on $fs; 'mbx doctor' below says whether mbx can clone (reflink), hard link or only copy there." ;;
  esac
else
  note "macOS: APFS clones files, nothing to set up."
fi
command -v rustc >/dev/null 2>&1 || note "Rust was not found: install it from https://rustup.rs (mbx caches Cargo builds, it does not install Rust)."
act "mbx doctor" "$MBX" doctor || true

say "Done. Open a NEW terminal and build as usual (cargo build, or Aurora's scripts)."
note "After a build: 'mbx stats' and 'mbx explain --last' show what came from the cache."
```
<!-- /script -->

</details>

</details>

<details>
<summary><b>🍎 macOS: the 4 steps as commands (not tested by us)</b> · click to expand</summary>

The [same script](install/unix.sh) as Linux handles macOS. Step by step:

```sh
# 1. Install mbx: on Apple Silicon the official build, checked against SHA256SUMS (Intel Macs: cargo install mbx --locked)
a=mbx-aarch64-apple-darwin.tar.gz; r=https://github.com/jdx/mr-boxington/releases/latest/download
curl -fsSLO "$r/$a" && curl -fsSLO "$r/SHA256SUMS" && grep " $a\$" SHA256SUMS | shasum -a 256 -c - &&
  mkdir -p ~/.local/bin && tar -xzf "$a" -C ~/.local/bin
```

```sh
# 2. Make plain `cargo` go through mbx: install the Cargo shim, put it first on PATH
~/.local/bin/mbx setup --yes
echo 'export PATH="$HOME/Library/Application Support/mbx/bin:$HOME/.local/bin:$PATH"  # mbx build cache' >> ~/.zshenv
```

```sh
# 3. Settings (written to ~/Library/Application Support/mbx/config.toml)
mbx settings set wrap_existing_wrapper true     # cache inside Aurora's build gate
mbx settings set gc.max_total_size 100GiB       # budget: about half the free space of your disk
mbx settings set target.max_age 14d
```

```sh
# 4. Check: APFS clones files, so there is nothing to set up for the disk saving
mbx doctor
```

Not tested by us; Clang is expected to behave like GCC on Linux.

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
| [#1307](https://github.com/jdx/mr-boxington/issues/1307) | aws-lc-sys C files never hit on Windows (8.3 paths) | ❗ open · 🔬 fix on a fork branch (2 files, +96/−4), [Aurora check passed](https://github.com/jdx/mr-boxington/issues/1307#issuecomment-7920770154) |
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
