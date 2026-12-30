# Full report: faster new clones of Aurora Viewer

**mbx is a build cache for Cargo: code compiled in one clone is reused in the next one.** This report compares it with plain Cargo on [Aurora Viewer](https://github.com/Aurora-Viewer/Aurora-Viewer), a large Rust app. With mbx 2.6.0 and our small patch to Aurora ([merged on 29 Dec](#our-aurora-patch)), a new clone of a commit you have built before takes **14 s instead of 10 min 49 s with plain Cargo**. **It does not make everything faster:** small edits take about 2 to 4 seconds longer than with plain Cargo. [All steps side by side](#mbx-against-plain-cargo).

*As of 30 Dec 2026. **Newest mbx release: [2.7.1](https://github.com/jdx/mr-boxington/releases/tag/v2.7.1),** out since 29 Dec. [Build times and disk space with 2.7.1](#mbx-271-30-dec) were measured on 30 Dec. The rest of this report (tests and clippy, killed builds, the other tools, [the Mac](#on-a-mac)) was measured with 2.6.0, on 25 and 26 Dec. Never compare seconds of two computers.*

> **New on 29 Dec: [our Aurora patch](#our-aurora-patch) is merged.** A new clone of a commit you have built before can now take seconds. It does not help with a newer commit (about 7 minutes).
>
> **Do you have mbx 2.6.1? Update it:** it does not cache Aurora's app. 2.7.0 and newer have the fix, by its release notes. [Run our command again](#one-command-does-all-the-steps).

**Earlier results,** with older versions of mbx, are on [their own page](older-results.md). An early version of this report promised a new clone in 22 seconds; that number came from a bug and is [withdrawn](older-results.md#the-road-back-to-22-seconds).

**Clickable version:** [smurfcat1234.github.io/aurora-mbx-build-cache](https://smurfcat1234.github.io/aurora-mbx-build-cache/), the same report with live diagrams (every box and label links to its pull request, issue or release) and a dark/light switch. On GitHub the diagrams are plain pictures: click one to open its clickable version there. <!-- site:skip -->

**Just want to set it up?** One command does it on Windows, Linux and macOS: see [Install and use](#7-install-and-use). <!-- site:skip -->

**Contents**

1. [Background](#1-background-why-we-did-this)
2. [Summary](#2-summary-what-mbx-changes)
3. [Compared with other tools](#3-compared-with-other-tools)
   - [How mbx works](#how-mbx-works)
   - [The other tools in detail](#the-other-tools-in-detail)
4. [Results](#4-results)
   - [mbx against plain Cargo](#mbx-against-plain-cargo)
   - [Does it make small edits faster?](#does-it-make-small-edits-faster)
   - [The very first build](#the-very-first-build)
   - [Commit, then edit](#commit-then-edit)
   - [Our Aurora patch](#our-aurora-patch)
   - [Compiling the tests and clippy](#compiling-the-tests-and-clippy)
   - [When a build is killed midway](#when-a-build-is-killed-midway)
   - [On a Mac](#on-a-mac)
   - [Disk space](#disk-space)
   - [Older results](older-results.md)
5. [How we got here](#5-how-we-got-here)
   - [Choosing a cache tool](#chapter-1-choosing-a-cache-tool)
   - [Caching inside Aurora's build gate](#chapter-2-making-mbx-cache-inside-auroras-build-gate)
   - [Removing the misses](#chapter-3-removing-the-misses-between-clones)
   - [Two Windows bugs](#chapter-4-the-benchmark-and-two-windows-bugs)
   - [Five ideas for mbx](#chapter-5-five-ideas-for-mbx-and-what-testing-them-found)
   - [Five reports in one day](#chapter-6-five-reports-in-one-day)
   - [What is left](#chapter-7-what-is-left)
6. [Status today](#6-status-today)
   - [Fixed in mbx 2.6.0](#61-fixed-in-mbx-260)
   - [Known problems](#62-known-problems)
   - [What we are testing](#63-what-we-are-testing)
7. [Install and use](#7-install-and-use)
   - [One command](#one-command-does-all-the-steps)
   - [Faster small edits](#faster-small-edits)
   - [Which mbx you get](#which-mbx-you-get)
   - [Everyday commands](#everyday-commands)
8. [Reference](#8-reference)
   - [The eight fixes](#81-the-eight-fixes)
   - [Reports and ideas](#82-reports-and-ideas)
   - [How this was measured](#83-how-this-was-measured)
   - [Sources](#84-sources)

## 1. Background: why we did this

[Aurora Viewer](https://github.com/Aurora-Viewer/Aurora-Viewer) is a large Rust app: about 1,060 build steps, with C and C++ parts. We work on many tasks at once, each in its own fresh clone, and plain Cargo shares nothing between clones:

- **Every new clone built everything from zero: about 12 minutes each** (11 min 30 s to 12 min 26 s on our PC), even for a commit another clone had already built. A branch switch or `cargo clean` cost the same again.
- **Every clone kept its own 6.6–7.2 GB `target` folder.** Our build folders grew to **about 1.13 TB on three drives** (102 folders).
- **We had to clean up by hand** to get space back, and then paid the full rebuild again.
- **The usual answers did not help:** sccache gave no gain on Aurora, and Cargo's shared `build-dir` reused a stale crate across clones.

### Our goal: build each commit once, reuse it in every clone, store it once

mbx is the closest we have found. It is not all the way there for Aurora yet: the summary shows what it saves today, and the rest of the report shows what we fixed, what is still in the way, and how to set it up.

## 2. Summary: what mbx changes

[mbx (Mr Boxington)](https://github.com/jdx/mr-boxington) is a build cache that sits under Cargo: anything compiled once, in any clone, can be reused instead of compiled again. Measured on Aurora Viewer on a Windows 11 laptop against plain Cargo, with the released mbx 2.6.0 as our script sets it up. Aurora as it is since 29 Dec, with [our small patch](#our-aurora-patch) in its main branch (we measured it just before the merge).

| You do this | Plain Cargo | mbx |
|---|---|---|
| **Build a new clone** of a commit you have built before | 10 min 49 s | **14 s** |
| Build a clone 10 commits newer | 10 min 31 s | 6 min 55 s |
| First edit in a new clone | 39 to 42 s | 50 to 51 s |
| **Later small edits** | 41 to 77 s | 43 to 81 s, about 3 s more ([why](#does-it-make-small-edits-faster)) |
| First edit after a commit | 45 to 48 s | 48 to 52 s |
| Undo all edits in a clone | 47 s | 4 s |
| Very first build, empty cache | 10 min 32 s (quiet PC) to 12 min 11 s | 11 min 27 s to 11 min 44 s ([a little slower](#the-very-first-build)) |

Also with 2.6.0, the patch and our script's settings, one run each: tests and clippy in a second clone took 10 min 9 s instead of 18 min 18 s, while the first clone took about 2 minutes longer ([details](#compiling-the-tests-and-clippy)), and a second clone took 0.6 GB of extra disk space on a Dev Drive instead of 7.0 GB ([limits](#disk-space)).

- **It pays off if you often make new clones or worktrees of the same commit.** With the patch and mbx 2.6.0, one new clone with its first edit takes about 1 minute instead of 11.
- **If you stay in one clone and only make small edits, mbx does not make them faster.** [What helps instead](#faster-small-edits): use a current Aurora, and one optional build setting.
- **Nothing changes in how you build:** after a one-time setup you keep typing `cargo build`.
- **On a Mac, with 2.6.0,** a new clone took 5 s, but the first edit in it took 4 minutes ([numbers](#on-a-mac)). Newer releases have a fix for that first edit; we have not timed Aurora with them.
- **If the very first build is killed, new clones can stay slow:** about 7 minutes instead of 14 seconds in our test ([details](#when-a-build-is-killed-midway)).
- **Many of these numbers are single runs,** so differences of a few seconds are not certain.

**Words used below.** *Build script:* a crate's `build.rs`, which can generate files. *`share_workspace_root`:* an mbx setting, which our script turns on, that writes a placeholder instead of the clone's folder into compiled files, so that more of them can be shared between clones. *`shared_incremental_any_path`:* an mbx setting, which our script turns on too, that also brings along the saved state that makes small edits fast. *Hit / miss:* a step taken from the cache / compiled again. *Build gate:* Aurora's own `rustc-wrapper`, which limits heavy compiles. *Dev Drive:* a Windows drive type where identical files can share disk space.

**What you need for these times:** an Aurora commit from 29 Dec or later (it has [the patch](#our-aurora-patch)), our script's settings, a commit that was built once before, and mbx 2.6.0 or newer, but not 2.6.1 ([why](#62-known-problems)). The times above were measured with 2.6.0; [the 2.7.1 times are in chapter 4](#mbx-271-30-dec).

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#2-summary-what-mbx-changes" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="../images/light/at-a-glance.svg"><img src="../images/at-a-glance.svg" alt="mbx 2.6.0 against plain Cargo on one laptop, current Aurora. Build a new clone: 14 s against 10 min 49 s. First edit in it: 51 s against 40 s. Later small edits take about 2 to 4 seconds longer. The very first build is a little slower." width="900"></picture></a></p>

## 3. Compared with other tools

- **We chose mbx because it covers all four things we need:** it runs on stable Rust on Windows, Linux and macOS, works inside Aurora's build gate, reuses C/C++ objects across clones, and keeps incremental compilation. kache's documentation lists much of the same; we tested it only once, on Windows.
- **The others:** sccache and kache were timed again on 26 Dec, next to mbx. A second clone took 90 % of plain Cargo's time with sccache, 61 % with kache (as much as mbx with its two extra settings off) and 2 % with mbx as our script sets it up and our Aurora patch (now merged). Cargo's shared `build-dir` reused a stale crate across clones; Cargo's nightly shared storage only saves disk (−9 %); Forge, Relax, Blaze and Flint do not work on Windows or with Aurora's build gate (tried on 18 Dec).
- **An active maintainer:** 9 releases from 16 to 29 Dec. Every bug we reported in mbx's public issues is fixed in the newest one, 2.7.1; five of those fixes were made on 24 Dec alone. Ten changes in releases before 2.6.0 also come from our reports (fixes 1–5 and 7, two small ones in v2.3.0, plus [#1240](https://github.com/jdx/mr-boxington/pull/1240) and [#1241](https://github.com/jdx/mr-boxington/pull/1241)).

### How mbx works

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#how-mbx-works" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="../images/light/how-mbx-works.svg"><img src="../images/how-mbx-works.svg" alt="How mbx works: what the first clone compiles, and what you change, is compiled and stored in the mbx cache; a second clone, or an undone change, gets the files back from the cache. Same input, same result." width="860"></picture></a></p>

On a Dev Drive (Windows), APFS (macOS), btrfs or XFS (Linux) the copied files share disk blocks with the originals. On ext4 and NTFS they are real copies, so little or no space is saved.

- **Before every step mbx asks: did I compile exactly this before?** If the source files, the compiler, the flags, the relevant environment variables and the inputs of build scripts are the same, it puts the finished files in place. If anything differs, the step is compiled, and stored if it can be reused.
- **One cache serves all clones,** also of other projects on the PC.
- **The limit:** a step that writes the clone's own folder into its output is kept per clone. In Aurora that included the app itself until [our patch](#our-aurora-patch), merged on 29 Dec.
- **Nothing changes in how you work.** You keep typing `cargo build`.

### The other tools in detail

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#3-compared-with-other-tools" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="../images/light/tools-compared.svg"><img src="../images/tools-compared.svg" alt="Build time as percent of a build without a cache. First build: sccache 112, kache 105, mbx 110. Second clone: sccache 90, kache 61, mbx 2. Rebuild with nothing changed: sccache 1.2 s, kache 1.2 s, mbx 1.6 s" width="900"></picture></a></p>

**One laptop, one day or two, the same Aurora commit with our patch.** Each percentage compares a tool with plain Cargo: 25 and 26 Dec, mbx 2.6.0 (two or three runs), sccache 0.23.0 and kache 2.6.0 (two runs each), all with their default settings except mbx, which has the two settings our script adds. Without the patch mbx's second clone took 62 %; the other two were not timed without it. "Build gate" in the table means: works with Aurora's own `rustc-wrapper`.

| Tool | Windows | Linux | macOS | Stable Rust | Build gate | Reuse across clones | C/C++ | Incremental |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| **[mbx](https://github.com/jdx/mr-boxington)** | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| [sccache](https://github.com/mozilla/sccache) | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ | ✅ | ❌ |
| [kache](https://github.com/kunobi-ninja/kache) | ✅ | ✅ | ✅ | ✅ | ⚠️ | ⚠️ | ✅ | ✅ |
| Cargo [`build-dir`](https://doc.rust-lang.org/cargo/reference/build-cache.html) | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ | ✅ | ✅ |
| Cargo [shared objects](https://github.com/rust-lang/cargo/issues/17453) | ✅ | ✅ | ✅ | ❌ | ✅ | ❌ | ❌ | ❌ |
| [Forge](https://github.com/0xtlt/forge) | ⚠️ | ✅ | ✅ | ⚠️ | ❌ | ✅ | – | – |
| [Relax](https://github.com/makepad/relax) | ⚠️ | ✅ | ✅ | ✅ | ❌ | ⚠️ | ❌ | – |
| [Blaze](https://github.com/indexable-inc/blaze) | ❌ | ✅ | ✅ | ❌ | ❌ | – | – | – |
| [Flint](https://github.com/Ataraxy-Labs/flint) | ❌ | ✅ | ✅ | ❌ | – | – | ❌ | – |

✅ yes · ⚠️ partly or with limits · ❌ no · a dash means not checked

**Tool by tool:**

| Tool | What we found |
|---|---|
| **mbx** | **Chosen.** Works inside the build gate. Reuses Rust crates, C and C++ code and, since 2.6.0, build scripts on Windows across clones. With [our Aurora patch](#our-aurora-patch) a new clone compiled nothing big again (61 of 62 steps came from the cache). Before our patch (merged 29 Dec) three crates still compiled in each clone, because Aurora's own build scripts wrote the clone's folder. Not reused yet: the app compiled for its tests (Aurora [#7615](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/7615), open). Very active: 9 releases 16–29 Dec. |
| sccache | **Not chosen.** A second clone was only about 10 % faster than plain Cargo (583 s against 649 s). sccache's own counters were empty afterwards, so we cannot say how many steps it reused. Small edits took as long as with plain Cargo. |
| kache | **Not chosen.** A second clone took 399 s, as much as mbx without its extra settings. Its first build and a rebuild without changes were about as fast as plain Cargo's (on 18 Dec, on a busy PC, the first build had timed out). But an edit in `bars.rs` took 75 s; plain Cargo took 45 to 54 s. Its own report: 25 % of crates came from its cache. |
| Cargo `build-dir` | **Not safe across clones.** One shared build folder: builds take turns, and a clone reused a stale crate (error E0432). |
| Cargo shared objects | **Watching.** The `-Zshared-object-storage` option. Saves disk only (−9 %), and needs nightly Rust. |
| Forge | **Rejected.** Replaces the build gate instead of working with it. Windows support is experimental; reuse worked in a small test. |
| Relax | **Rejected.** Runs the program directly (JIT) and makes no binaries. Reuse is per package; Windows is untested by its authors. |
| Blaze | **Rejected.** No Windows support. |
| Flint | **Rejected.** Does not build on Windows, and needs nightly Rust. |

## 4. Results

### mbx 2.7.1 (30 Dec)

The official 2.7.1 release with our script's settings against plain Cargo, on the same laptop, Aurora main `f589ef2d1` (with [#7093](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/7093)), `cargo build -p aurora-viewer`. Do not compare these seconds with the 2.6.0 ones below: the Aurora commit is newer.

| Step | Plain Cargo | mbx 2.7.1 |
|---|---|---|
| Very first build, empty cache (one run) | 11 min 9 s | 12 min 58 s |
| New clone of a built commit (two runs) | 690 and 685 s | **17.5 and 19.2 s** |
| First edit in that clone (two runs) | 43 and 45 s | 56 and 62 s |
| Later edit, `bars.rs` (three runs) | 88, 80, 80 s | 84, 82, 61 s |
| Later edit, `places.rs` (three runs) | 45, 46, 52 s | 52, 51, 63 s |
| Later edit, `people.rs` (three runs) | 86, 84, 43 s | 90, 91, 50 s |
| Extra disk for one more clone, before any edit (two runs) | 7.15 and 7.17 GB | **0.12 and 0.13 GB** |

**Limits:** one very first build on each side, and Windows' component installer ran beside the plain one, so mbx may look better there than it is. Later edits vary a lot between runs on both sides; do not read small differences. The times are of mbx.exe called directly, not through the `cargo` shim.

### mbx against plain Cargo

Measured on 25 and 26 Dec with the released mbx 2.6.0 on a laptop (Intel i7-10870H, 40 GB RAM, Windows 11, ReFS Dev Drive). mbx has the settings our script makes. **The middle column is Aurora before [our patch](#our-aurora-patch), the last one with it** (Aurora [#7093](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/7093), merged on 29 Dec). Plain Cargo built the patched Aurora too; the patch does not give it a cache.

<p align="center"><picture><source media="(prefers-color-scheme: light)" srcset="../images/light/laptop-steps.svg"><img src="../images/laptop-steps.svg" alt="Aurora Viewer on a Windows laptop with mbx 2.6.0: plain Cargo and mbx on current Aurora (with our patch). The numbers are in the table below." width="900"></picture></p>

<!-- table:main-vs-cargo -->
| Aurora Viewer on the laptop, mbx 2.6.0 | Plain Cargo | mbx, Aurora before #7093 | mbx, Aurora with #7093 (now in main) |
|---|---|---|---|
| **Build a new clone of a built commit** | 623–666 s | **387–407 s** | **14.2–14.6 s** |
| First edit in that clone | 39–42 s | 43–48 s | 50–51 s |
| **Build a new clone, 10 commits newer** | 623–640 s | not run | **412–417 s** |
| Later edit, file A (`bars.rs`) | 45–54 s | 48–50 s | 44–50 s |
| Later edit, file B (`places.rs`) | 41 s | 43 s | 43–44 s |
| Later edit, file C (`people.rs`) | 77 s | 78–79 s | 79–81 s |
| Undo the last of these edits | 75 s | not run | 78 s |
| Undo all edits | 47 s | not run | **3.6–3.8 s** |
| Build again, nothing changed | 1.2 s | not run | 1.6 s |
| First edit after a commit | 45–48 s | not run | 48–52 s |
| Edit in a lower crate, `aurora-net` | 42–43 s | not run | 44–59 s |
| Edit in a lower crate, `aurora-render` | 42–43 s | not run | 46–47 s |
| Very first build, empty cache | 632–731 s | 682–701 s | 687–704 s |
<!-- /table -->

- **The gain is in new clones.** Clone and first edit together took about 7 min 18 s before the patch and 1 min 5 s with it. Plain Cargo needed 11 min 12 s to 11 min 29 s.
- **Where mbx is slower:** most small edits, by about 2 to 4 s (one edit in `aurora-net` took 16 s longer, and we do not know why), the first edit in a new clone, by 9 and 12 s with the patch and about 5 s without it, and the very first build, by about 9 % on a quiet PC.
- **The very first build** varied a lot with plain Cargo: 731 s while other programs were busy, 632 s on the quiet PC ([details](#the-very-first-build)).
- **One to three runs per number;** a range shows the fastest and the slowest. "Not run" means that we did not time it before the patch. Plain Cargo before the patch gave nearly the same: 629 to 636 s for a second clone and 39 to 40 s for its first edit.
- **The numbers of 24 Dec,** with an mbx from before 2.6.0, are on [the page with older results](older-results.md#the-laptop-on-24-dec).

### Does it make small edits faster?

**No. Changing a line and building again takes about 2 to 4 seconds longer than with plain Cargo.** Three files of the app, one small edit in each, three rounds, plain Cargo and mbx in turn (with our patch; before the patch mbx took 48 to 50, 43 and 78 to 79 s, and plain Cargo 45 to 46, 40 and 74 to 75 s):

<!-- table:small-edits -->
| Laptop, mbx 2.6.0, three rounds in turn | Plain Cargo | mbx, both settings off | mbx, as our script sets it up |
|---|---|---|---|
| File A (`bars.rs`) | 54, 45 and 47 s | 60, 44 and 44 s | 50, 45 and 44 s |
| File B (`places.rs`) | 41, 41 and 41 s | 44, 43 and 43 s | 44, 44 and 43 s |
| File C (`people.rs`) | 77, 77 and 77 s | 80, 80 and 80 s | 81, 80 and 79 s |
<!-- /table -->

- **How sure is that?** Files B and C gave nearly the same time in every round: mbx took about 3 s longer each time (4 to 7 %). File A varied too much to tell. Our earlier figure of +17 % came from single runs with an older mbx and is replaced by these.
- **Our settings do not cost extra here:** with them on or off, mbx took the same time.
- **Why a cache cannot help here:** a small edit is new code, so there is no finished result to reuse. Aurora's app is one very large crate (about 1.35 million lines, 81 % of all its Rust code), and after each edit the compiler has to look through all of it and link the program again. Plain Cargo and mbx do the same work there, and mbx adds its own bookkeeping. We are looking into where the 3 seconds go.
- **What mbx does speed up while you edit:** undoing all your edits, back to the state the clone was first built in: 4 s instead of 47 s. Undoing only the last one takes as long as an edit.
- **What can make small edits faster** is in Aurora and in the compiler, with or without mbx: Aurora's lighter build settings, which it has had since 21 Dec, and one more that you can switch on yourself ([how](#faster-small-edits)). A faster linker and splitting the big app crate are further ideas. We tried a faster linker (`rust-lld`) and a lighter setting for the app on the laptop: in one round neither was clearly faster ([below](#faster-small-edits)).

### The very first build

**With an empty cache mbx is a little slower: 11 min 27 s instead of 10 min 32 s on a quiet PC (+9 %),** with our script's settings. In the other round plain Cargo took 12 min 11 s and mbx 11 min 44 s, but other programs were busy during that plain run, so do not read a gain into it.

- **Extra work is there:** mbx compiles everything and stores it as well. That happens once for each PC, and again after a new Rust version.
- **Where the time goes is only partly known.** Many small steps for each C file are one part ([details](older-results.md#the-first-build)). We found no setting that removes it. Switching mbx's C cache off (`MBX_CC=0`) saved only about 5 s and made new clones slow (24 Dec).
- **To make it hurt less,** build Aurora's main branch once when you do not need the PC. Keep the size limit large enough (we use 200 GB), or old results are deleted and have to be compiled again.
- **After that, new commits are faster:** a clone 10 commits newer took 412 to 417 s instead of 623 to 640 s, with the patch. 50 of its 62 steps came from the cache.

### Commit, then edit

**The first edit after a commit takes about as long as any other:** 52 and 48 s with our script's settings, 48 and 45 s with plain Cargo. With both settings off it took 137 s the first time in a clone, then 48 s.

- **Why the first time is slow without them:** every commit changes Aurora's version text, so some lower crates are compiled in that clone for the first time, and then most of the app as well. The same happened after the first edit in `aurora-render`: 159 s, then 50 s. With the settings on, mbx fetched the saved state from another clone, and it took 47 s. This explanation is read from mbx's own reports, one run each.
- **With mbx builds from before 24 Dec it took 371 s,** because mbx threw the saved state away after every commit. We reported it, and the fixes ([#1352](https://github.com/jdx/mr-boxington/pull/1352), [#1360](https://github.com/jdx/mr-boxington/pull/1360)) are in 2.6.0. [How we found it](older-results.md#the-first-build-after-a-commit).

### Our Aurora patch

Before the patch, two of Aurora's build scripts wrote the clone's own folder into their output: `aurora-i18n` (the list of translation files) and `aurora-viewer` (the path of the app icon). So their output differed in every clone, and `aurora_i18n`, `aurora_net` and `aurora_viewer`, the biggest crate, had to be compiled again in each one.

- **The patch makes that output the same in every clone,** so mbx may share the result. It is Aurora [#7093](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/7093), **merged into main on 29 Dec** (commit `448f36dd3`). Branches without it keep the old behaviour until they take in main.
- **With it** a new clone took 61 of 62 steps from the cache and was ready in 14 s. **Without it** 56 of 62 steps came from the cache, but the app was compiled again: 6 min 34 s (laptop, mbx 2.6.0); the first edit after that is a normal one. **On Windows the gain needs the settings of our script as well:** with both off, a new clone took 395 to 400 s even with the patch. **It is for the same commit:** a clone of a newer commit compiles the app again (412 to 417 s).
- **Results on this page are with the patch,** for plain Cargo as well, unless the column or the text says "before #7093" or "before the patch". They were measured before the merge.

### Compiling the tests and clippy

These are the two slow commands of Aurora's own check (`check.ps1`): `cargo test --workspace --locked --no-run`, then `cargo clippy --workspace --all-targets --locked`. Same laptop, 26 Dec, mbx 2.6.0, Aurora `4ee3f799e` with our patch.

<!-- table:tests-clippy -->
| Laptop, mbx 2.6.0, one run each | Plain Cargo | mbx, both settings off | mbx, as our script sets it up |
|---|---|---|---|
| First clone: compile the tests | 714 s | 804 s | 791 s |
| First clone: clippy after that | 359 s | 396 s | 396 s |
| **First clone, both** | 17 min 53 s | 20 min | 19 min 47 s |
| Second clone: compile the tests | 739 s | 450 s | 401 s |
| Second clone: clippy after that | 359 s | 222 s | 208 s |
| **Second clone, both** | 18 min 18 s | 11 min 12 s | 10 min 9 s |
<!-- /table -->

- **A second clone needs about 10 minutes instead of 18** (−45 % with our script's settings, −39 % with both off). That is less gain than with `cargo build` (14 s), because the app compiled as tests is not taken from the cache: mbx ties it to its clone.
- **The first clone pays for it:** about 2 minutes more (+11 % and +12 %).
- **Not measured with 2.6.0:** compiling the tests or clippy again after an edit.

### When a build is killed midway

On the same laptop, on 26 Dec, we ended the first build by force after 5 minutes, built that clone again, and then made two new clones of the same commit.

<!-- table:killed-builds -->
| Laptop, mbx 2.6.0 with our Aurora patch, one run each | mbx, both settings off | mbx, as our script sets it up |
|---|---|---|
| New clones after the first build was killed | 447 and 408 s | **451 and 419 s** |
| *for comparison: nothing killed* | *395–400 s* | *14.2–14.6 s* |
<!-- /table -->

- **With our script's settings, new clones were slow:** 451 and 419 s instead of 14 s. That is still less than with plain Cargo (623 to 666 s), but most of the gain is gone, and it did not repair itself in the second new clone.
- **With both settings off, little changed:** 447 and 408 s against about 397 s, one run each.
- **The clone with the killed build recovered:** building it again took 404 s with our settings.
- **The likely cause, read in mbx's code on 24 Dec and not proven by a test:** mbx writes down at the end of a build where to find the results of build scripts, and a kill loses that. Each new clone then runs the build script of `aws-lc-sys` again and gets a library that differs only in the folder names inside it, so everything built on the library, the app included, is compiled again.
- **Slow, not shown to be wrong, and not proven correct either.** Every build after a kill finished without an error. We ran no tests on these builds.
- **A kill while a clone restored its state made nothing slow** in a test of 24 Dec with an older mbx; not repeated with 2.6.0. Not tested: what repairs the slow new clones.

### On a Mac

Measured on 26 Dec with the released mbx 2.6.0 on a Mac with an Apple M4 and 16 GB: one Aurora commit, once as it was on Aurora's main branch then, once with [our patch](#our-aurora-patch). **One run per number unless two are given, on a fanless machine that was warm from hours of building,** so read them as a rough picture and compare only within this table. "Setting off" means here that both `share_workspace_root` and `shared_incremental_any_path` are off; it means the same in the laptop tables.

<p align="center"><picture><source media="(prefers-color-scheme: light)" srcset="../images/light/on-a-mac.svg"><img src="../images/on-a-mac.svg" alt="Aurora Viewer on a Mac with mbx 2.6.0: a new clone builds in 5 s and the first edit in it takes 4 min (plain Cargo not run for these two). Later edits, commit then edit and the very first build are close to plain Cargo, which was measured on the older Aurora. The numbers are in the table below." width="900"></picture></p>

<!-- table:mac -->
| Aurora Viewer on a Mac (M4), mbx 2.6.0 | Plain Cargo, before #7093 | **mbx, before #7093** | the same, setting off | mbx, with #7093 (now in main) | the same, setting off |
|---|---|---|---|---|---|
| **Build a new clone of a built commit** | not run | **270 s** (4 min 30 s) | 305 s | **5.4–5.5 s** | 6.2–6.8 s |
| First edit in that clone | not run | **19.9 s** | 23.9 s | 240 s | 260 s |
| Later edit | 21.5–24.2 s | 21.5–24.7 s | 22.7–24.4 s | 25.6 s | 26.2 s |
| Commit, then edit | 25.3–26.2 s | 24.2–25.3 s | 24.8–25.6 s | **24.9 s** | 173 s |
| Very first build, empty cache | 656 s (10 min 56 s) | 449–652 s | 645–668 s | 655 s | 613 s |
<!-- /table -->

- **Before the patch, a new clone took 4 min 30 s.** We did not run plain Cargo for a new clone here; it compiles everything there, and its first build took 10 min 56 s. The first edit in the new clone was then a normal one, 20 s.
- **With our patch, a new clone took 5 to 7 s,** with the setting on or off. **But the first edit in it took 4 minutes,** also with the setting on. On Windows the setting cures that, on the Mac not with 2.6.0; newer releases have a fix that we have not timed: see below.
- **Clone and first edit together** took about 4 min 50 s before the patch and 4 min 5 s with it. So on a Mac the patch helps most with clones that you only build or run.
- **Commit, then edit:** with the patch, the setting brought it from 173 s to 25 s, in a clone that came from the cache. Before the patch it made no difference, but there we edited the clone that was built first, so the two are not the same test.
- **Later edits** took about as long as with plain Cargo.
- **The very first build** varied a lot: 449 s on the cool machine and 652 s on the warm one, probably because of the heat. No clear difference to plain Cargo can be read from it.
- **Earlier numbers** (24 Dec, an mbx from before 2.6.0, with plain Cargo for every step and the disk space of a new clone) are on [the page with older results](older-results.md#the-mac-on-24-dec).

#### The first edit on a Mac

**Why it was slow is known, and [2.6.1](https://github.com/jdx/mr-boxington/releases/tag/v2.6.1) has the fix** ([#1389](https://github.com/jdx/mr-boxington/issues/1389) → [#1390](https://github.com/jdx/mr-boxington/pull/1390), released 27 Dec). With 2.6.1 itself, [another problem](#62-known-problems) hid the gain on Aurora; 2.7.0 fixes that. The cause: mbx keeps the build folder outside the clone by default. With 2.6.0 on macOS, that folder's path, which differs for each clone, got into the saved state, so the compiler made all 256 parts of the app again. With the build folder inside the clone it reused 255 of them: the first edit took 28 to 30 s instead of 198 s, and a new clone still 5 to 6 s (26 Dec, mbx 2.6.0, Aurora with our patch, one or two runs).

**For Aurora, use 2.7.0 or newer,** not 2.6.1 ([why](#62-known-problems)). The numbers above are from 2.6.0.

### Disk space

**With 2.7.1 (30 Dec):** one more clone took 0.12 GB against 7.2 GB with plain Cargo ([all 2.7.1 numbers](#mbx-271-30-dec)). The numbers below are from 2.6.0.

Measured on the laptop on 26 Dec with mbx 2.6.0, on a Dev Drive: the free space of the drive before and after a second clone was built. Plain Cargo and mbx, two or three runs; the runs of one setup differ by less than 0.05 GB.

<!-- table:extra-disk -->
| Extra disk for a second clone, before any edit | Used | Against plain Cargo |
|---|---|---|
| Plain Cargo | 7.0 GB | |
| mbx, both settings off, with our Aurora patch | 3.7 GB | −47 % |
| mbx, both settings off, before #7093 | 3.8 GB | −46 % |
| mbx as our script sets it, before #7093 | 4.7 GB | −32 % |
| **mbx as our script sets it, with our Aurora patch** | **0.6 GB** | **−92 %** |
<!-- /table -->

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/docs/details.html#disk-space" title="Open the website version"><picture><source media="(prefers-color-scheme: light)" srcset="../images/light/extra-disk-boxes.svg"><img src="../images/extra-disk-boxes.svg" alt="Extra disk for a second clone, drawn to scale with boxes of 0.3 GB: plain Cargo needs 23 boxes (7.0 GB), mbx with our Aurora patch 2 boxes (0.6 GB)" width="820"></picture></a></p>

- **No total for two clones:** the readings of the whole amount were not stable enough to quote; the differences in the table were the same in every run.
- **What is not smaller: the sum of the file sizes.** mbx's cache with the build output of two clones came to 16.5 GB (18.5 GB with both settings off), two plain `target` folders to 14.9 GB. The saving comes only from files that share the same disk blocks, so it needs a Dev Drive.
- **Editing uses space again:** the first edit in such a clone added about 2.7 GB with our patch, about 0.5 GB without it.
- **This needs a [Dev Drive](https://learn.microsoft.com/en-us/windows/dev-drive/) on Windows,** where files can share the same disk blocks. If the cache is on a normal NTFS drive, every clone gets full copies. Clones on NTFS still share when the cache is on a Dev Drive.
- **A Dev Drive file grows but does not shrink** when files inside are deleted; `diskpart` › `compact vdisk` gives space back ([details](setup-windows.md)).

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/docs/details.html#disk-space" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="../images/light/disk-history.svg"><img src="../images/disk-history.svg" alt="Our own PC: about 1,130 GB of build folders on three drives before; 234 GB on one Dev Drive after; cache 160.5 GiB if every project kept its own vs 16.4 GiB shared" width="860"></picture></a></p>

The chart is a snapshot of our own PC on 19 Dec, not a benchmark: the 1.13 TB built up over weeks of many projects. Most of the drop is our own clean-up: we deleted 102 old build folders on 17–18 Dec. The shared place has a size limit, which should keep it from growing back.

## 5. How we got here

- **Chapter 1, choosing a tool (18 Dec):** we benchmarked sccache, kache and mbx on Aurora and tried four newer tools on Windows; only mbx fit.
- **Chapter 2, the build gate (18–19 Dec):** at first mbx cached nothing, because Aurora builds through its own `rustc-wrapper`. We asked for two changes, and the maintainer wrote both: mbx [#1241](https://github.com/jdx/mr-boxington/pull/1241) and [#1240](https://github.com/jdx/mr-boxington/pull/1240), released within a day.
- **Chapter 3, the misses (19–20 Dec):** a second clone still rebuilt 10–44 steps. We traced each to one cause. The mbx maintainer fixed six of them from our reports, and we fixed two in Aurora.
- **Chapter 4, the benchmark and two Windows bugs (20–23 Dec):** daily use turned up [#1306](https://github.com/jdx/mr-boxington/issues/1306) and [#1307](https://github.com/jdx/mr-boxington/issues/1307). Both are fixed in mbx 2.6.0. Fixing the first one also showed that our best number, 22 seconds, depended on the bug; the honest number on that PC was about 40 seconds.
- **Chapter 5, five ideas (21–23 Dec):** the maintainer built all five. Testing them on Aurora led to three more reports, and a fourth came up on the way; all four are fixed.
- **Chapter 6, five reports in one day (24 Dec):** we found five more things in daily use and testing. The maintainer merged fixes for all five the same day; the last one, for slow builds after a commit, took two tries.
- **Chapter 7, what is left:** mbx 2.6.0 to 2.7.1 are out, and our patch to Aurora is merged (29 Dec). Still open in Aurora: [#7615](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/7615), so that a second clone can reuse compiled tests, and the small follow-up [#6988](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6988).

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#5-how-we-got-here" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="../images/light/how-we-got-here.svg"><img src="../images/how-we-got-here.svg" alt="Seven steps from top to bottom: choose a cache tool, get past the build gate, remove the misses, benchmark and two Windows bugs, five ideas for mbx, five reports in one day, what is left. On the left what changed in mbx, on the right Aurora and our tests" width="900"></picture></a></p>

Read it from top to bottom: each grey step led to changes in mbx (left) and to work in Aurora or in our own tests (right). Green is done, yellow is in progress, blue is next on our side, a dashed box was rejected or withdrawn. The chapters below show each step on its own.

### Chapter 1: Choosing a cache tool

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#chapter-1-choosing-a-cache-tool" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="../images/light/chapter-1-tools.svg"><img src="../images/chapter-1-tools.svg" alt="Eight candidates: sccache little gain, kache faster second clone but slow no-change rebuilds, mbx chosen, Forge Relax Blaze Flint rejected, Cargo shared storage watched; installing mbx led to doctor and Scoop fixes and a WinGet package" width="900"></picture></a></p>

On 18 Dec we benchmarked [sccache](https://github.com/mozilla/sccache), [kache](https://github.com/kunobi-ninja/kache) and mbx on Aurora ([results](older-results.md#tool-test-of-18-dec)), tried [Forge](https://github.com/0xtlt/forge), [Relax](https://github.com/makepad/relax), [Blaze](https://github.com/indexable-inc/blaze) and [Flint](https://github.com/Ataraxy-Labs/flint) on Windows, and measured Cargo's nightly shared object storage (Windows data prepared for [cargo#17453](https://github.com/rust-lang/cargo/issues/17453), not posted). mbx was the only option that looked right. Installing it turned up two small problems we reported with fixes: `mbx doctor` claimed hard links on NTFS ([discussion #1226](https://github.com/jdx/mr-boxington/discussions/1226) → [#1231](https://github.com/jdx/mr-boxington/pull/1231)) and the docs missed Scoop ([discussion #1227](https://github.com/jdx/mr-boxington/discussions/1227) → [#1228](https://github.com/jdx/mr-boxington/pull/1228)), both ✅ in [v2.3.0](https://github.com/jdx/mr-boxington/releases/tag/v2.3.0). A WinGet package ([winget-pkgs#510776](https://github.com/microsoft/winget-pkgs/pull/510776)) has passed its checks and waits for a moderator; it still holds an old version of mbx.

### Chapter 2: Making mbx cache inside Aurora's build gate

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#chapter-2-making-mbx-cache-inside-auroras-build-gate" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="../images/light/chapter-2-gate.svg"><img src="../images/chapter-2-gate.svg" alt="mbx 2.2.0 cached nothing because Aurora's gate is a rustc wrapper; discussion #1239 led to #1241 and #1240, both released in v2.4.0; run 4 gave the first hits" width="900"></picture></a></p>

At first mbx cached nothing for Aurora: Aurora builds through its own `rustc-wrapper` (the "build gate"), and mbx stepped aside for any existing wrapper. We described it, with a local workaround and measurements, in [discussion #1239](https://github.com/jdx/mr-boxington/discussions/1239). The maintainer wrote two pull requests from it: [#1241](https://github.com/jdx/mr-boxington/pull/1241) (cache inside a project's own wrapper, setting `wrap_existing_wrapper`) and [#1240](https://github.com/jdx/mr-boxington/pull/1240) (accept `/EXPORT:` link flags, so the viewer exe can be cached), both ✅ in [v2.4.0](https://github.com/jdx/mr-boxington/releases/tag/v2.4.0) within a day. Our run 4 then got the first cache hits for Aurora: 14 cached, 10 rebuilt in a second clone.

### Chapter 3: Removing the misses between clones

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#chapter-3-removing-the-misses-between-clones" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="../images/light/chapter-3-misses.svg"><img src="../images/chapter-3-misses.svg" alt="A second clone still rebuilt 10 to 44 steps; six fixes in mbx released in v2.5.0 and two Aurora pull requests merged; the benchmark of 20 Dec followed" width="900"></picture></a></p>

A second clone still rebuilt 10–44 steps, because things that differ between clones (folder paths, timestamps, git files) got into the cache keys. We tracked each miss to one cause and sent each mbx cause as its own discussion, five of the six with a working fix; the maintainer merged versions of their own within a day:

- Fix 1, MSVC objects and archives: [discussion #1254](https://github.com/jdx/mr-boxington/discussions/1254) → [#1260](https://github.com/jdx/mr-boxington/pull/1260), [#1266](https://github.com/jdx/mr-boxington/pull/1266), edge cases [#1289](https://github.com/jdx/mr-boxington/pull/1289)
- Fix 2, find `cl.exe` from a plain terminal: [#1255](https://github.com/jdx/mr-boxington/discussions/1255) → [#1262](https://github.com/jdx/mr-boxington/pull/1262)
- Fix 3, the app icon resource: [#1256](https://github.com/jdx/mr-boxington/discussions/1256) → [#1259](https://github.com/jdx/mr-boxington/pull/1259)
- Fix 4, git's log file in `aurora-version`: [#1257](https://github.com/jdx/mr-boxington/discussions/1257) → [#1270](https://github.com/jdx/mr-boxington/pull/1270)
- Fix 5, the clone path in C++ objects: [#1258](https://github.com/jdx/mr-boxington/discussions/1258) → [#1261](https://github.com/jdx/mr-boxington/pull/1261)
- Fix 7, incremental builds at opt-level 1: [#1251](https://github.com/jdx/mr-boxington/discussions/1251) → [#1253](https://github.com/jdx/mr-boxington/pull/1253)

All six are released in [v2.5.0](https://github.com/jdx/mr-boxington/releases/tag/v2.5.0). The two remaining causes were in Aurora itself, which baked its source folder into the code; we opened [#6898](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6898) (shader folder, fix 6) and [#6940](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6940) (skin and Blender add-on folders, fix 8). An Aurora maintainer reviewed both ("ready to merge") and ✅ merged them into Aurora main on 21 Dec. With everything applied and `share_workspace_root` on, we measured a second clone at 22 s on 20 Dec. That number did not survive: see [chapter 4](#chapter-4-the-benchmark-and-two-windows-bugs). A follow-up for clones inside other clones, Aurora [#6988](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6988), is open and waits for a review slot; it does not change build times.

### Chapter 4: The benchmark, and two Windows bugs

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#chapter-4-the-benchmark-and-two-windows-bugs" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="../images/light/chapter-4-after.svg"><img src="../images/chapter-4-after.svg" alt="After the benchmark of 20 Dec: the 22 s result is withdrawn: about 9 min without the bug, and 14 s on the laptop with our Aurora patch, merged on 29 Dec (plain Cargo 10 min 49 s); wrong file restored (1306) fixed in 1320 and 1333 and checked; aws-lc-sys (1307) fixed in 1327 and checked; Linux needs no fix; all three fixes are released in mbx 2.6.0" width="900"></picture></a></p>

- **A clone compiled another clone's file ([#1306](https://github.com/jdx/mr-boxington/issues/1306)).** Aurora builds started to use a `locales.rs` generated for a different clone, and broke once that clone was deleted. We turned build-script caching and `share_workspace_root` off and removed 80 bad cache entries on our PC. The maintainer fixed it in [#1320](https://github.com/jdx/mr-boxington/pull/1320).
- **Short folder names were left over.** Testing [#1320](https://github.com/jdx/mr-boxington/pull/1320) showed that a second clone could still be given the first clone's aws-lc-sys folder on drives that keep Windows' old short names (`MYPROJ~1`). Fixed in [#1333](https://github.com/jdx/mr-boxington/pull/1333). We then built a small aws-lc-sys project with mbx's main branch on two drives, 19 builds, also after deleting the first clone: every path was right. A second clone took 5 to 8 seconds instead of 61 to 64.
- **aws-lc-sys never hit the cache ([#1307](https://github.com/jdx/mr-boxington/issues/1307)).** Its 256 C files were compiled again on every build, because its build script uses the short folder names and the compiler reports the long ones. Fixed in [#1327](https://github.com/jdx/mr-boxington/pull/1327): 258 misses became 2 in the maintainer's test. With our own earlier fix, an Aurora second clone went from 257 C misses to 0 ([results](https://github.com/jdx/mr-boxington/issues/1307#issuecomment-7920770154)).
- **The 22 seconds were the bug.** On 20 Dec a second clone took 22 seconds only because mbx had handed over files made for another clone. With [#1306](https://github.com/jdx/mr-boxington/issues/1306) fixed, three Aurora crates, the app included, compiled again in each clone, because two of Aurora's build scripts wrote the clone's folder into their output. [Our Aurora patch](#our-aurora-patch), merged on 29 Dec, removes that: with it and the official fixes the same PC took about 40 seconds on 22 Dec, and the laptop 14 to 16 seconds on 24 Dec. [The whole story](older-results.md#the-road-back-to-22-seconds).
- **Aurora's C++ part needed no extra fix on Linux.** The whole Aurora build was not timed there, but this part is reused across clones with GCC in WSL ([Linux section](#7-install-and-use)). A Mac needed none either: with our Aurora patch a new clone builds there in [5 to 7 seconds](#on-a-mac).
- **Random compiler crashes** on our desktop PC come from its hardware, not from mbx. Long builds run through a small wrapper that starts them once more after such a crash.

We had also written fixes for both bugs in [our fork](https://github.com/SmurfCat1234/mr-boxington). The maintainer's versions now cover both, so ours are retired. All of it is in [2.6.0](https://github.com/jdx/mr-boxington/releases/tag/v2.6.0).

Aurora [#6879](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6879) (dev profile `lto = "off"`, by another contributor; we posted a Windows test: one-line edit 139–152 s → 42 s) was merged on 21 Dec. It makes the dev build of the viewer itself 5–7 % slower to run, according to measurements in that pull request.

### Chapter 5: Five ideas for mbx, and what testing them found

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#chapter-5-five-ideas-for-mbx-and-what-testing-them-found" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="../images/light/chapter-5-fixes.svg"><img src="../images/chapter-5-fixes.svg" alt="One row per report. 1305 to 1316 merged; 1303 to 1321 merged, no gain on Aurora yet; 1299 to 1312 merged and works; 1300 to 1314 merged, then 1339 fixed in 1340, with the follow-up 1341 merged; 1304 to 1319 merged, then 1330 fixed in 1331, then 1334 fixed in 1337; 1335 to 1336 merged" width="900"></picture></a></p>

The mbx maintainer (jdx) built all five within two days, from our descriptions and tests: everyone can send reports to mbx, but only its collaborators can open pull requests. We then tried each one on Aurora:

- **A hint in `mbx explain`** ([#1305](https://github.com/jdx/mr-boxington/issues/1305) → [#1316](https://github.com/jdx/mr-boxington/pull/1316)): it now says when `share_workspace_root` would turn C++ misses into hits.
- **Two clones built at once** ([#1303](https://github.com/jdx/mr-boxington/discussions/1303) → [#1321](https://github.com/jdx/mr-boxington/pull/1321)): with mbx's default settings nothing changed on Aurora (773 and 799 s; 14 of 15 steps still compiled in both clones). With a non-default setting, six library crates were compiled once instead of twice, but the total time barely changed (748 to 805 s), because the app is still compiled in both.
- **Measuring compiler memory** ([#1299](https://github.com/jdx/mr-boxington/discussions/1299) → [#1312](https://github.com/jdx/mr-boxington/pull/1312)): works. Once mbx had measured the app's release build (about 15 GB), it started three at a time and held the fourth back until there was room.
- **Noticing low memory** ([#1300](https://github.com/jdx/mr-boxington/discussions/1300) → [#1314](https://github.com/jdx/mr-boxington/pull/1314)): not enough for the very first builds. Four first release builds were all let in, and free memory fell to 0.14 GB ([#1339](https://github.com/jdx/mr-boxington/issues/1339)). Fixed in [#1340](https://github.com/jdx/mr-boxington/pull/1340), merged 23 Dec 04:55 UTC: it raises the first guess and lets one build link a new program first while the others wait. A follow-up, [#1341](https://github.com/jdx/mr-boxington/pull/1341), merged 23 Dec 13:31 UTC, closes gaps found in review: a failed compile no longer counts as the first measurement, and libraries get their own history. We have not tested either on Windows yet.
- **Carrying incremental state to the next clone** ([#1304](https://github.com/jdx/mr-boxington/discussions/1304) → [#1319](https://github.com/jdx/mr-boxington/pull/1319)), so that the first edit there is fast: no gain on Aurora at first, still 430–452 s. We found two causes, [#1330](https://github.com/jdx/mr-boxington/issues/1330) (fixed in [#1331](https://github.com/jdx/mr-boxington/pull/1331)) and [#1334](https://github.com/jdx/mr-boxington/issues/1334) (fixed in [#1337](https://github.com/jdx/mr-boxington/pull/1337), merged 23 Dec 04:13 UTC). With both fixed in our own test build, the first edit took 140 and 179 s (two runs) instead of 457 s ([details](older-results.md#the-road-back-to-22-seconds)).
- **Found on the way:** running mbx's own Windows tests with a release build replaced our real `cargo` command ([#1335](https://github.com/jdx/mr-boxington/issues/1335), fixed in [#1336](https://github.com/jdx/mr-boxington/pull/1336)). This only affects people who develop mbx.

### Chapter 6: Five reports in one day

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#chapter-6-five-reports-in-one-day" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="../images/light/chapter-6-reports.svg"><img src="../images/chapter-6-reports.svg" alt="One row per report of 24 Dec. 1344 to 1347 merged and tested; 1345 to 1346 merged; 1348 to 1350 merged; 1349 to 1352 merged, tested: no help for Aurora, 1357, second fix 1360 merged; 1351 to 1353 merged and tested" width="900"></picture></a></p>

All of this happened on 24 Dec (UTC). The fixes are in [2.6.0](https://github.com/jdx/mr-boxington/releases/tag/v2.6.0), released on 26 Dec at 00:38 UTC (still 25 Dec in Pacific time).

- **Extra work before every C file** ([#1344](https://github.com/jdx/mr-boxington/issues/1344) → [#1347](https://github.com/jdx/mr-boxington/pull/1347)): merged. In our test the first build of one C-heavy crate went from 40.5 to 36.9 s; plain Cargo took 25.3 s ([numbers](older-results.md#the-first-build)).
- **Slower edits with `shared_incremental`** ([#1345](https://github.com/jdx/mr-boxington/issues/1345) → [#1346](https://github.com/jdx/mr-boxington/pull/1346)): merged. It only matters with that optional setting on. We found it while timing ripgrep.
- **Builds that stood still during the clean-up** ([#1348](https://github.com/jdx/mr-boxington/issues/1348) → [#1350](https://github.com/jdx/mr-boxington/pull/1350)): merged. One of our large builds on Windows had waited about 10 minutes.
- **The first build after a commit** ([#1349](https://github.com/jdx/mr-boxington/issues/1349) → [#1352](https://github.com/jdx/mr-boxington/pull/1352)): merged, but it did not help Aurora: 501.9 s in our test. We reported why in [#1357](https://github.com/jdx/mr-boxington/issues/1357). The second fix, [#1360](https://github.com/jdx/mr-boxington/pull/1360), was merged at 19:42 and works on Aurora: on the laptop the first edit after a commit took 67 s instead of 371 s. The 501.9 s above are from the desktop PC, so do not compare them with these ([numbers](older-results.md#the-first-build-after-a-commit)).
- **Faster first edits in a new clone** ([#1351](https://github.com/jdx/mr-boxington/discussions/1351) → [#1353](https://github.com/jdx/mr-boxington/pull/1353)): merged, as the optional setting `shared_incremental_any_path`. In the maintainer's Linux test the first edit took 4.0 s instead of 32.3 s; in ours on Aurora 69 s instead of 351 s.

### Chapter 7: What is left

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#chapter-7-what-is-left" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="../images/light/chapter-7-left.svg"><img src="../images/chapter-7-left.svg" alt="In mbx: releases 2.6.0 to 2.7.1 are out, with 1360 and 1353. On our side: the install command downloads the newest release; Aurora timed again with the released 2.6.0, next to sccache and kache; our patch that removes clone paths from two Aurora build scripts was merged on 29 Dec as 7093. Elsewhere: WinGet package, Aurora 6988; a Mac is timed, Linux is not planned for now" width="900"></picture></a></p>

**Still open**

| What | Who | State |
|---|---|---|
| Fast first edit in a fresh clone with only `share_workspace_root` on, without `shared_incremental_any_path` | open | ⏳ 351 s on 24 Dec, with an mbx from before 2.6.0; not timed again with 2.6.0: the app came from the cache without its incremental state |
| Small edits as fast as plain Cargo, or faster | us | ⏳ [a few seconds slower today](#does-it-make-small-edits-faster); next we measure where they go; a lighter debug setting and a faster linker showed no clear gain in one round |
| Clones inside other clones (Aurora [#6988](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6988)) | us, then Aurora review | ⏳ open, waits for a review slot; does not change build times |
| Tests that do not contain the clone's folder, so that a second clone can reuse them (Aurora [#7615](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/7615)) | us, then Aurora review | ⏳ open, waits for a review slot; in its own test (a build of mbx main after 2.6.1, which has the fix #1412; one run each) compiling the tests in a second clone took 37 s instead of 469 s |
| WinGet package ([#510776](https://github.com/microsoft/winget-pkgs/pull/510776)) | WinGet moderators | ⏳ validation passed, waiting for a moderator |

**Done, newest first**

| What | Who | State |
|---|---|---|
| Release mbx 2.7.0 and 2.7.1 | mbx maintainer | ✅ released on 29 Dec ([notes](https://github.com/jdx/mr-boxington/releases/tag/v2.7.0)); 2.7.0 came without ready-made files, 2.7.1 has them |
| Aurora build scripts without clone paths, the patch behind the fast second clone | Aurora review | ✅ merged on 29 Dec ([#7093](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/7093)) |
| Release mbx 2.6.1 ([#1388](https://github.com/jdx/mr-boxington/pull/1388)) | mbx maintainer | ✅ released on 27 Dec ([notes](https://github.com/jdx/mr-boxington/releases/tag/v2.6.1)) |
| Release mbx 2.6.0 ([#1310](https://github.com/jdx/mr-boxington/pull/1310)) | mbx maintainer | ✅ released on 25 Dec ([notes](https://github.com/jdx/mr-boxington/releases/tag/v2.6.0)) |
| Installer | us | ✅ the command always downloads the newest official release ([why](#which-mbx-you-get)) |
| Time a full Aurora build on macOS and Linux | us | macOS: ✅ [timed](#on-a-mac); Linux: not timed and not planned for now, only Aurora's C++ part was checked (in WSL2) |
| Faster first edit in a fresh clone, with `shared_incremental` turned on ([#1337](https://github.com/jdx/mr-boxington/pull/1337)) | mbx maintainer | ✅ released in v2.6.0 |
| Faster first edit in a fresh clone with little cost for later edits ([#1351](https://github.com/jdx/mr-boxington/discussions/1351), [#1353](https://github.com/jdx/mr-boxington/pull/1353)) | mbx maintainer | ✅ released in v2.6.0; setting `shared_incremental_any_path`, off in mbx, on with our script; on Aurora [69 s instead of 351 s](older-results.md#the-laptop-on-24-dec) (24 Dec) |
| Memory of first-time release builds ([#1340](https://github.com/jdx/mr-boxington/pull/1340), for [#1339](https://github.com/jdx/mr-boxington/issues/1339)) | mbx maintainer | ✅ released in v2.6.0, with the follow-up [#1341](https://github.com/jdx/mr-boxington/pull/1341) |
| Time Aurora with the official fixes | us | ✅ 2.6.0 on the laptop: a new clone in [6 min 34 s, and in 14 s with our Aurora patch](#mbx-against-plain-cargo), with tests, disk space, sccache and kache; ✅ 2.6.0 [on a Mac](#on-a-mac) |
| Repeated `PATH` lookups before every C file on Windows ([#1344](https://github.com/jdx/mr-boxington/issues/1344)) | mbx maintainer | ✅ released in v2.6.0 ([#1347](https://github.com/jdx/mr-boxington/pull/1347)); in our test 4 to 6 s faster on a C-heavy crate |
| Edits got slower with `shared_incremental` on, in a crate that mbx cannot cache ([#1345](https://github.com/jdx/mr-boxington/issues/1345)) | mbx maintainer | ✅ released in v2.6.0 ([#1346](https://github.com/jdx/mr-boxington/pull/1346)); ripgrep took 3.1 s instead of 1.6 s before it, not timed again yet |
| Builds on Windows wait for mbx's automatic clean-up ([#1348](https://github.com/jdx/mr-boxington/issues/1348)) | mbx maintainer | ✅ released in v2.6.0 ([#1350](https://github.com/jdx/mr-boxington/pull/1350)) |
| First build after a commit compiles the app from scratch ([#1349](https://github.com/jdx/mr-boxington/issues/1349), [#1357](https://github.com/jdx/mr-boxington/issues/1357)) | mbx maintainer | ✅ released in v2.6.0 ([#1352](https://github.com/jdx/mr-boxington/pull/1352), and [#1360](https://github.com/jdx/mr-boxington/pull/1360) for programs like Aurora's); [works on Aurora](#commit-then-edit): 67 s with the main of 24 Dec and 47 s with `shared_incremental_any_path` as well, instead of 371 s (laptop, `share_workspace_root` on) |

Every item with its cause and follow-up: [docs/timeline.md](timeline.md).

## 6. Status today

**Following along?** The [live tracker](https://smurfcat1234.github.io/aurora-mbx-build-cache/docs/tracker.html) on the website shows the open issues, pull requests and newest discussions of mbx, read from GitHub when you open it.

- **Works with** [2.7.1](https://github.com/jdx/mr-boxington/releases/tag/v2.7.1) (build times and disk space measured on 30 Dec) and [2.6.0](https://github.com/jdx/mr-boxington/releases/tag/v2.6.0) (the other tests): caching inside Aurora's build gate, dependencies, C and C++ code reused in new clones, build scripts cached on Windows without mixing up clones, and incremental builds. 2.6.1 is the exception: it does not cache Aurora's app ([why](#62-known-problems)).
- **Our install command downloads that official release** and sets it up; nothing has to be compiled. If the command built mbx's main branch for you before, run it once more and it changes to the release. [Which mbx you get](#which-mbx-you-get).
- **Every bug we reported in mbx's public issues is fixed in [2.7.1](https://github.com/jdx/mr-boxington/releases/tag/v2.7.1).** What we have not solved is under [known problems](#62-known-problems).
- **In Aurora:** [our small patch](#our-aurora-patch) is merged (29 Dec). With it, a new clone of an already built commit can take seconds; the settings for it are already on with our script.
- **Waiting for Aurora:** [#7615](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/7615), for compiled tests in a second clone. It waits for a review slot.
- **Next on our side:** find out where the few extra seconds of small edits go, and test the likely cause of slow new clones after a killed first build.

### 6.1 Fixed in mbx 2.6.0

Released on 25 Dec 2026 ([release notes](https://github.com/jdx/mr-boxington/releases/tag/v2.6.0)).

| Our report | Fix | What it changes for you |
|---|---|---|
| [#1306](https://github.com/jdx/mr-boxington/issues/1306) generated files from another clone | ✅ [#1320](https://github.com/jdx/mr-boxington/pull/1320) | Build scripts can be cached on Windows without mixing up clones |
| Follow-up: short folder names | ✅ [#1333](https://github.com/jdx/mr-boxington/pull/1333) | The same for aws-lc-sys on drives with 8.3 short names |
| [#1307](https://github.com/jdx/mr-boxington/issues/1307) aws-lc-sys never cached | ✅ [#1327](https://github.com/jdx/mr-boxington/pull/1327) | Its 256 C files are reused (maintainer's test: 258 misses → 2) |
| [#1299](https://github.com/jdx/mr-boxington/discussions/1299), [#1300](https://github.com/jdx/mr-boxington/discussions/1300) memory on Windows | ✅ [#1312](https://github.com/jdx/mr-boxington/pull/1312), [#1314](https://github.com/jdx/mr-boxington/pull/1314) | mbx sees how much memory compilers use, and can hold builds back |
| [#1303](https://github.com/jdx/mr-boxington/discussions/1303) two clones at once | ✅ [#1321](https://github.com/jdx/mr-boxington/pull/1321) | Shared crates compiled once; not with the default dev settings |
| [#1305](https://github.com/jdx/mr-boxington/issues/1305) hint in `mbx explain` | ✅ [#1316](https://github.com/jdx/mr-boxington/pull/1316) | Tells you when `share_workspace_root` would help |
| [#1304](https://github.com/jdx/mr-boxington/discussions/1304), [#1330](https://github.com/jdx/mr-boxington/issues/1330) incremental state between clones | ✅ [#1319](https://github.com/jdx/mr-boxington/pull/1319), [#1331](https://github.com/jdx/mr-boxington/pull/1331) | Optional, off by default; needs the next one to help Aurora |
| [#1334](https://github.com/jdx/mr-boxington/issues/1334) the same, second cause | ✅ [#1337](https://github.com/jdx/mr-boxington/pull/1337) | The first edit in a fresh clone |
| [#1339](https://github.com/jdx/mr-boxington/issues/1339) memory of first-time links | ✅ [#1340](https://github.com/jdx/mr-boxington/pull/1340), ✅ [#1341](https://github.com/jdx/mr-boxington/pull/1341) | Several big release builds at once |
| [#1344](https://github.com/jdx/mr-boxington/issues/1344) repeated `PATH` lookups | ✅ [#1347](https://github.com/jdx/mr-boxington/pull/1347) | First builds on Windows, mostly C code |
| [#1345](https://github.com/jdx/mr-boxington/issues/1345) lost state with `shared_incremental` | ✅ [#1346](https://github.com/jdx/mr-boxington/pull/1346) | Edits, only with that option on |
| [#1348](https://github.com/jdx/mr-boxington/issues/1348) builds waiting for the clean-up | ✅ [#1350](https://github.com/jdx/mr-boxington/pull/1350) | Any larger build on Windows |
| [#1349](https://github.com/jdx/mr-boxington/issues/1349) lost state when a build script writes something new | ✅ [#1352](https://github.com/jdx/mr-boxington/pull/1352) | First builds after a commit |
| [#1357](https://github.com/jdx/mr-boxington/issues/1357) the same with inline assembly | ✅ [#1360](https://github.com/jdx/mr-boxington/pull/1360) | First builds after a commit in Aurora |
| [#1351](https://github.com/jdx/mr-boxington/discussions/1351) state stored once, with the unedited build | ✅ [#1353](https://github.com/jdx/mr-boxington/pull/1353) | The first edit in a fresh clone, only with `shared_incremental_any_path` on |

Also in 2.6.0, not from our reports: builds that run at the same time no longer refuse each other's uploads to a shared remote cache ([#1355](https://github.com/jdx/mr-boxington/pull/1355)), and a public S3 cache can be read without an AWS login ([#1359](https://github.com/jdx/mr-boxington/pull/1359)). Results compiled for one processor (`target-cpu=native`) are no longer given to a computer with another one ([#1370](https://github.com/jdx/mr-boxington/pull/1370)).

**After you update from a version before 2.6.0,** the first build in each clone takes longer: every build script runs once more, and some other steps miss the cache once too. That is expected. The [release notes](https://github.com/jdx/mr-boxington/releases/tag/v2.6.0) list everything, including what to know when several mbx versions share one cache.

**Then fixed in 2.6.1,** released on 27 Dec ([release notes](https://github.com/jdx/mr-boxington/releases/tag/v2.6.1)): on a Mac and on Linux the slow first edit in a new clone ([#1390](https://github.com/jdx/mr-boxington/pull/1390), [#1391](https://github.com/jdx/mr-boxington/pull/1391); on Linux the build folder and the mbx cache must be on the same filesystem; it concerns builds with `shared_incremental_any_path`, which our script turns on), and on Windows `mbx run` reporting success for a program that ends with an exit code like 256 ([#1387](https://github.com/jdx/mr-boxington/pull/1387)). It also fixes several ways to get a stale result, and security problems. After the update each cached build script runs once more, and on Windows each input file is read again once. We have not measured anything with 2.6.1.

**Then fixed in 2.7.0 and 2.7.1,** released on 29 Dec ([release notes](https://github.com/jdx/mr-boxington/releases/tag/v2.7.0)): the problem of 2.6.1 with Aurora's app ([#1412](https://github.com/jdx/mr-boxington/pull/1412)), worktrees that failed because generated files were missing ([#1419](https://github.com/jdx/mr-boxington/pull/1419)), more ways to get a stale result, and security problems. After the update each cached build script runs once more. We measured build times and disk space with 2.7.1 on Windows on 30 Dec ([chapter 4](#mbx-271-30-dec)).

### 6.2 Known problems

**Only 2.6.1: it does not cache Aurora's app** ([#1411](https://github.com/jdx/mr-boxington/issues/1411)). The app has inline assembly in one file and fields named `include` in others, and 2.6.1 takes such a field for the assembler's `.include` directive, so every edit and every new clone compiles the app from scratch. On our Mac (M4, one run each) the first edit in a second clone took 344 s and a later edit 301 s; in a copy with the field renamed, both took 24 s. The maintainer's fix ([#1412](https://github.com/jdx/mr-boxington/pull/1412)) is in [2.7.0](https://github.com/jdx/mr-boxington/releases/tag/v2.7.0) and newer, by its release notes; we have not measured it. **If you have 2.6.1, [run our command again](#one-command-does-all-the-steps).** **If you turned on automatic updates before 30 Dec,** run the command once more too: the old updater waits 3 days and could move you from 2.6.0 to 2.6.1.


**On Windows, Microsoft Defender may block mbx, a build of your own or a release.** On 24 Dec it blocked two of our own builds on our desktop PC, one of them the unchanged official main at `476479e`, shortly after they were installed. It named them `Trojan:Win32/Bearfoos.A!ml`; the ending `!ml` means that a machine-learning model flagged it. Two later builds of the same commit, installed on the same PC that afternoon, were not blocked; the last one had been installed for 18 hours without an alert when we looked on 25 Dec. So builds of one commit can be judged differently, and an alert can still come later.

- **It is not new, and not only for self-built files.** In October another user got the same alert with release 1.27.0; 1.28.0 was quiet for them ([#850](https://github.com/jdx/mr-boxington/issues/850)). The maintainer saw it early in December with 3 of 18 unsigned builds of their own ([#1095](https://github.com/jdx/mr-boxington/pull/1095)).
- **The cause is not known.** The files are new and not signed, releases included. Two manual scans of the `476479e` build, made before it was installed, had found nothing. Not every self-built mbx is blocked: several other builds of ours were never flagged on the same PC, and one of the two blocked builds ran on the laptop for about 20 hours without an alert. None of this proves that the alert is wrong.
- **If it happens to you:** leave the files blocked. If you built it yourself, take the ready-made release instead: run our command ([here](#one-command-does-all-the-steps)). If the blocked mbx came from `cargo install`, first run `cargo uninstall mbx`, because the script does not replace a broken one there.
- **A ready-made release** probably has a lower risk than a build of your own, but not none.

**Still on a version before 2.6.0? Update it.** On Windows those versions can give a clone the generated files of another clone ([#1306](https://github.com/jdx/mr-boxington/issues/1306)), never reuse the 256 C files of aws-lc-sys ([#1307](https://github.com/jdx/mr-boxington/issues/1307)), can stand still while the cache is cleaned up ([#1348](https://github.com/jdx/mr-boxington/issues/1348)), and probably compile Aurora's app from scratch after each commit ([#1349](https://github.com/jdx/mr-boxington/issues/1349); we saw that with main builds, not with a release). After the update run `mbx clean` once in every clone you built before, because a clone that already has wrong files keeps them. It removes that clone's build output and keeps the shared cache. The [install command](#one-command-does-all-the-steps) also removes the old workaround `build_script_execution = false`.

**After a very first build that was killed, new clones can be slow:** about 7 minutes instead of 14 s in our test with 2.6.0, with the settings our script makes. We found no wrong result, but we did not run tests on those builds. We have a likely cause, but no tested remedy yet ([details](#when-a-build-is-killed-midway)). So let the first build of a commit finish.

**Build output of clones you deleted before 2.6.0 can stay on the disk** when the cache is on another drive than the clone, which is the normal case with a Dev Drive. 2.6.0 cleans up only after clones that were built at least once with it ([#1326](https://github.com/jdx/mr-boxington/pull/1326), reported by someone else). To be sure, run `mbx clean` before you delete a clone.

### 6.3 What we are testing

- **Small edits:** where mbx's extra seconds go.
- **On a Mac and on Linux with 2.7.1:** the first edit and Aurora's new clones.
- **Slow new clones after a killed first build:** whether our likely cause is right, and what repairs it.

Experiments from before 24 Dec, for example the older way of carrying the incremental state along, are on the page with [older results](older-results.md#the-road-back-to-22-seconds).

## 7. Install and use

**In one sentence:** run the command below once, open a new terminal, and keep building exactly as before. You do not have to change Aurora for that; new clones in seconds come with [our patch](#our-aurora-patch), which is in Aurora's main branch since 29 Dec.

| | Windows 11 | Linux | macOS |
|---|---|---|---|
| Official installers (packages can lag behind a new release) | `scoop install mr-boxington` | `cargo install mbx --locked` | `cargo install mbx --locked` |
| Prebuilt download | x86_64 + ARM64 `.zip` | x86_64 + ARM64, glibc or static musl | Apple Silicon only (Intel: use cargo) |
| Disk saving | one-time setup: a [Dev Drive](https://learn.microsoft.com/en-us/windows/dev-drive/) (step 3 below) | built in on btrfs, XFS and ZFS; little on ext4 ([what helps](setup-linux.md)) | built in (APFS) |
| Settings Aurora needs | 1, plus where the cache goes | 1 | 1 |
| Tested by us with Aurora | yes, almost every number in this report | one check (C++ part, in WSL) | yes, [timed on an M4](#on-a-mac) |

### One command does all the steps

The command downloads the newest official mbx release, a ready-made file of about 8 MB, checks it and sets it up. Nothing has to be compiled. You need [Rust](https://rustup.rs) only to build your projects, as before. [Which mbx you get](#which-mbx-you-get).

**Already using an older mbx? Update it:** 2.6.0, 2.6.1 and 2.7.0 also fix security problems, see the release notes of [2.6.0](https://github.com/jdx/mr-boxington/releases/tag/v2.6.0), [2.6.1](https://github.com/jdx/mr-boxington/releases/tag/v2.6.1) and [2.7.0](https://github.com/jdx/mr-boxington/releases/tag/v2.7.0). After an update to 2.7 some steps miss the cache once; that is expected.


**Windows 11:** open PowerShell **as Administrator** (Start › type `PowerShell` › right-click › *Run as administrator*), paste this line and press Enter:

```powershell
irm https://raw.githubusercontent.com/SmurfCat1234/aurora-mbx-build-cache/main/install/windows.ps1 | iex
```

⚠️ **Microsoft Defender may block mbx** (seen on our own PC on 24 Dec with self-built files, and by another user with an older release, [details](#62-known-problems)). The ready-made release probably has a lower risk, not none.

**Linux and macOS:** paste this into a terminal (no `sudo` needed, unless you say yes to the [btrfs volume](#linux-on-ext4-a-btrfs-volume)). On an Intel Mac there is no ready-made mbx, so there the script builds it:

```sh
curl -fsSL https://raw.githubusercontent.com/SmurfCat1234/aurora-mbx-build-cache/main/install/unix.sh | sh
```

Then open a **new** terminal and build as usual. **The same command installs, updates and repairs:** it first looks at what is on your computer and only does what is missing. If you have used mbx before, also run `mbx clean` once in each existing clone.

#### Faster small edits

**mbx does not make small edits faster. These two things are about Aurora's own build, and work with or without mbx:**

1. **Use a current Aurora: nothing to set up.** Its normal `cargo build` now skips a slow optimisation step (link-time optimisation, `lto = "off"`).
   - **Where it comes from:** Aurora pull request [#6879](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6879), opened on 20 Dec by another Aurora contributor and merged on 21 Dec. It is not our change; we tested it on Windows before the merge.
   - **What it brought for a one-line edit:** 70 s → 25 s on an Apple M2 (measured by its author), and 139–152 s → 42 s on our 6-core Ryzen desktop. The viewer from such a build runs 5 to 7 % slower; releases are not affected.
   - **Is your branch from before 21 Dec?** Merge Aurora's `main` into it.
2. **Optional: switch off the optimisation of the app itself.** Aurora does not do this by default, and no pull request we know of proposes it: at least since 27 Nov it builds its own code lightly optimised (`opt-level = 1`). This command changes that for your build only, without editing any file:

```sh
cargo build -p aurora-viewer --config "profile.dev.package.aurora-viewer.opt-level=0"
```

- **The price:** the viewer runs slower, so do not judge its speed (FPS) with such a build. The libraries it uses stay optimised.
- **Use the same command every time.** The first time, and again if you go back to plain `cargo build`, the app is compiled once more.
- **How much it saves is not clear.** We tried it on the laptop (26 Dec, one round, three edits, two passes), with `opt-level = 0` for the app and with the `rust-lld` linker: the results were mixed, some edits faster and some slower. Measure it on your own PC before you rely on it.

**Give mbx enough space.** When its size limit (`gc.max_total_size`) is reached, mbx deletes old build output, also Aurora's. On our Mac, with a limit of 40 GiB, even a small build started that and removed a 20 GiB Aurora build folder last used 12 hours before. We suggest 100 GiB or more if your disk has the room: `mbx settings set gc.max_total_size 100GiB`. The script picks a limit from your free space, at most about 200 GiB, and keeps a value you set yourself.

#### Which case are you?

| Your computer | What the command does |
|---|---|
| No mbx yet | Downloads the newest official release and sets everything up |
| Installed by this script, also mbx main | Changes it to the newest release. If that does not start, you keep the one you had |
| From `cargo install` | Updates it with `cargo install`, which takes several minutes |
| From Scoop, mise, WinGet, Nix or elsewhere | Does not replace it, and tells you how to update it. An older one from Scoop is updated to the newest release with Scoop |
| A newer version, or one you built yourself | Leaves the program alone and only checks the setup |
| mbx with your own settings | Copies your settings file first. **Changes only what Aurora cannot do without,** and tells you what it was. Everything else you set stays |

- **What it always sets:** `wrap_existing_wrapper = true`, because without it Aurora builds are not cached at all.
- **What it leaves as you set it:** the cache folder, the size budget, how long old builds are kept, and every other setting, unless you choose an option that changes them (the [btrfs volume](#linux-on-ext4-a-btrfs-volume), [fast first edits](#fast-first-edits-in-new-clones), or all of our settings, below). It lists where yours differ, and warns if the budget is too small for Aurora.
- **Want your old settings back?** Add `-RestoreSettings` (Windows) or `--restore-settings` (Linux, macOS). It puts back the copy from before the last change and does nothing else.
- **Want all of our settings?** Add `-UseOurSettings` or `--use-our-settings`.
- **Want to stay on your version?** Add `-KeepVersion` or `--keep-version`. That also turns automatic updates off.
- **When the script moves you from an old version to 2.6.0 or newer,** it removes the workaround `build_script_execution = false`, because the fix is in there.

#### Fast first edits in new clones

**On by default since 26 Dec: you have nothing to do.** The script turns on two mbx settings that belong together, `share_workspace_root` and `shared_incremental_any_path`.

**What it is for:** after a build, Rust keeps notes that make your next small edit fast. Normally each clone has only its own notes. With these settings mbx saves the notes once with each commit you build, so that a new clone gets them too. With our Aurora patch (merged on 29 Dec), they also let mbx use the finished app in another clone on Windows (on our Mac it could without them). It does not make the very first build faster.

<!-- table:setting-on-off -->
| Aurora with #7093 (now in main) | Both settings off | Both on, as our script sets it up | Plain Cargo |
|---|---|---|---|
| **Build a new clone, Windows laptop** | 395–400 s | **14.2–14.6 s** | 623–666 s |
| First edit in that clone | 42–43 s | 50–51 s | 39–42 s |
| First edit after a commit: the first time in a clone, then again | 137 and 48 s | **52 and 48 s** | 48 and 45 s |
| Edit in the lower crate `aurora-render`: the first time, then again | 159 and 50 s | **47 and 46 s** | 43 and 42 s |
| **Build a new clone, Mac (M4)** | 6.2–6.8 s | **5.4–5.5 s** | not run |
| First edit in that clone, Mac | 260 s | 240 s | not run |
| First edit after a commit in that clone, Mac | 173 s | **24.9 s** | not run |
<!-- /table -->

- **What it costs:** about 1 GB more cache for each commit you build (measured on 24 Dec). In our tests with 2.6.0 later edits took as long as with the settings off, and the first build 2 and 10 s longer. The first edit in a new clone took 50 to 51 s instead of 42 to 43 s, but the clone itself was ready 6 minutes earlier.
- **On a Mac "fast first edits" was not true with 2.6.0:** the first edit in such a clone took about 4 minutes (240 and 260 s), with the settings on or off, because of [a problem in mbx](#the-first-edit-on-a-mac) that 2.6.1 fixes. On Aurora, 2.6.1 has [another problem](#62-known-problems). They do help there after a commit in that clone, and no other step got clearly slower ([numbers](#on-a-mac)).
- **On Linux** 2.6.0 had a similar problem: a program built with debug info was compiled in full at the first edit in another clone. 2.6.1 has the maintainer's fix ([#1391](https://github.com/jdx/mr-boxington/pull/1391)); the build folder and the mbx cache must be on the same filesystem. We have not timed Aurora on Linux.
- **In an Aurora branch from before 29 Dec, without our patch,** the app is compiled in each new clone anyway, so the settings bring little there: a new clone took 387 to 407 s with them on and 401 to 421 s with them off on the laptop, and the first edit about 45 s either way. The big gain comes with the patch, without changing anything.
- **What it needs:** mbx 2.6.0 or newer and Rust 1.100 or later. For Aurora's app, not the 2.6.1 release ([why](#62-known-problems)). With an older Rust the script leaves both settings alone and says so.
- **Do you use a debugger?** With `share_workspace_root`, source paths in the debug information begin with `${workspace}`, so the debugger may ask where your source folder is.
- **Turn it off:** add `-NoFastFirstEdit` (Windows) or `--no-fast-first-edit` (Linux, macOS). If you have set one of the two settings yourself, the script keeps your value; `-FastFirstEdit` or `--fast-first-edit` turns both on anyway.
- **Did you install before 26 Dec?** Run the same command once more.

#### Linux on ext4: a btrfs volume

On ext4 files cannot share blocks, so each clone takes nearly the full space. **`--btrfs-volume`** (or `--btrfs-volume=100G`) puts mbx's cache on a btrfs volume inside one file, the Linux counterpart of the Dev Drive.

- It needs systemd, your `sudo` password and `btrfs-progs`. It adds one systemd unit of its own (`/etc/fstab` is not touched) and undoes its steps if one fails. Without a size it needs 40 GiB free.
- On an ext4 computer with 40 GiB free and no mbx cache, the script asks by itself (Enter means no; `--no-btrfs-volume` never asks).
- Builds start from an empty cache there. The file reserves no space: a full disk makes builds fail, and can turn the volume read-only until it is mounted again.
- To remove it, first run `mbx clean --under <folder with your clones>`; otherwise their `target` links point to nothing and builds fail. Then `--remove-btrfs-volume` deletes the volume with everything in it and unsets the two settings made for it (`cache_dir` and the size budget); earlier values are not put back. [Everything it does](setup-linux.md).

#### Old build folders and other caches

**Have you built with plain Cargo before?** Then there are `target` folders all over your disk, often several GB each. mbx never searches your disk for them. So the script offers to look for them. It searches all disks of the computer to the end, hidden folders and tool folders too, and only reads names. On Windows, as administrator, it reads each NTFS drive's own list of files (the way the search program Everything does), which took from 17 seconds to about 2 minutes on our PC with four drives, depending on how busy they were; without those rights it has to look through every folder, which took 24 minutes on the same PC while other builds ran. It says so first and waits for Enter. On Linux and macOS it also looks through the folders, several at a time; that took 30 seconds on a Mac. You can stop it at any time and the setup goes on. It lists them all with their size and age, the biggest last, and asks:

| Your answer | What happens | Choose it when |
|---|---|---|
| **1 · Move into mbx** | They go to mbx's one managed place and keep their contents, so the next build there can go on from them: in our small test on Linux only the project's own crate compiled again. Moving frees no space. Later mbx deletes what has no build for 14 days (or what you set), or sooner when its space is full | You still work on these projects, or are not sure |
| **2 · Delete now** | Frees the space at once. You have to type `delete` first | You want the space back. The next build of each project starts from nothing |
| **3 · Leave them** | Nothing happens. You can run the search again at any time | You want to look at them first |

- **It never deletes without your answer.** Without anybody to ask, for example in a script, the setup does not even search, and the command below only prints the list.
- **What it counts as a build folder:** only a folder called `target` beside a `Cargo.toml`, with Cargo's own mark in it. It never offers links, folders with files that Git tracks, or mbx's own cache. A folder from which a program is running can be in the list, but it is skipped when it comes to moving or deleting, and the step stops while a build runs.
- **What it does not search, and says so:** the files of containers (Docker, Podman and so on), system snapshots, the trash, network drives, USB sticks with the usual FAT or exFAT format (but an external disk **can** be searched like an internal one), Windows' own folder and the folders of other users on Windows; on macOS also the private data of apps (Contacts, Photos and so on), cloud folders and Time Machine disks. It also tells you when folders could not be read.
- **Moving works only on the same drive** as mbx's cache. On Windows, with the cache on a Dev Drive, that is rarely the case; there, choose between deleting and leaving.
- **Look first:** a copy of a project on a backup disk looks like any other project, so read the list before you delete. And a `target` folder can hold a program that you built and still use. Copy it out before you delete.
- **Only this step, now or later:** `-OldBuilds ask` (Windows) or `--old-builds=ask` (Linux, macOS). Instead of `ask` you can write `move`, `delete` or `keep`. **`move` and `delete` then start right after the search, without another question;** `keep` only shows the list. With `-OldBuildsIn D:\code` or `--old-builds-in=~/code` it searches just that folder.

**Do you use sccache, kache, cachepot or ccache for Rust?** They do the same job, and mbx [cannot work together with them](https://github.com/jdx/mr-boxington/blob/main/docs/cookbook/migrate.md): in our test on Linux with sccache, only one of the two cached anything, and neither said so. The script finds them and asks whether to switch them off for Rust. It copies the Cargo settings file first and turns that one line into a comment. On Windows it also removes your own `RUSTC_WRAPPER` variable if that is where the tool is set, and shows how to put it back; on Linux and macOS it tells you which variable to remove. The program and its cache stay. If you say no, mbx is installed but caches nothing until you switch the other one off. Without a question: `-SwitchOffOtherCache` or `--switch-off-other-cache`.

#### Automatic updates

**They only install releases.** If you still have an mbx main that this script built, the daily check changes it to the newest release.

mbx has no update function of its own, so the script offers one. It asks **"Keep mbx up to date automatically?"** each time you run it, until you say yes. If you say no, it sets up no updates.

- **What it does:** once a day it looks for a new official mbx release and installs it, checked against `SHA256SUMS`.
- **It always takes the newest release,** as soon as the daily check sees it, and never a release that is already replaced by a newer one. A new release has had little use by then: if you would rather choose yourself, say no and run the command when you like.
- **Installed before 30 Dec?** Your computer has the older updater, which waited 3 days and could take an older release than the newest. Run the command once more to replace it.
- **It never gets in the way:** nothing is swapped while a build runs, and if the new version does not start or cannot read your settings, the old one comes back.
- **It never jumps to a new major version** (2.x to 3.x) by itself. That may change how mbx behaves, so it is your decision.
- **It runs a small script stored on your computer,** not code from this website. What it did is in `update.log` next to it (`%LOCALAPPDATA%\mbx-setup` on Windows, `~/.local/share/mbx-setup` on Linux and macOS).
- **Change your mind:** `-AutoUpdate` turns it on, `-NoAutoUpdate` turns it off and does nothing else (`--auto-update` and `--no-auto-update` on Linux and macOS).
- **A build of your own is left alone:** the daily check replaces only official releases, and builds of mbx main that this script made.
- **Only for mbx installed by this script.** With Scoop, Cargo or mise, update it there or run the command again. Linux needs systemd for the daily check; without it, and on Intel Macs, where there is no ready-made mbx, run the command again now and then.

Options go at the end of these commands:

```powershell
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/SmurfCat1234/aurora-mbx-build-cache/main/install/windows.ps1))) -AutoUpdate
```

```sh
curl -fsSL https://raw.githubusercontent.com/SmurfCat1234/aurora-mbx-build-cache/main/install/unix.sh | sh -s -- --auto-update
```

Click your system below to see what the script does, step by step.

#### Check it before you run it

- **Read the script yourself:** [install/windows.ps1](https://github.com/SmurfCat1234/aurora-mbx-build-cache/blob/main/install/windows.ps1) · [install/unix.sh](https://github.com/SmurfCat1234/aurora-mbx-build-cache/blob/main/install/unix.sh). Plain text with a comment on every step.
- **What it downloads:** only mbx, from the [official release page](https://github.com/jdx/mr-boxington/releases/latest), checked against the release's `SHA256SUMS` before use. With `-WithFixes`, and on Intel Macs, Cargo fetches the source and builds it instead.
- **What it leaves alone:** your files and your projects. Old build folders are moved or deleted only [if you say so](#old-build-folders-and-other-caches). It sends nothing anywhere; if you turn on automatic updates, it asks GitHub once a day for the list of mbx releases.
- **What it changes on Windows:** it turns on Developer Mode, creates a Dev Drive file (it starts small and can grow to the size you choose; the script suggests 64 to 200 GB), adds a startup task that attaches that drive, puts mbx first on your user `PATH`, and writes mbx's settings. From then on **every** Rust project on this PC builds through mbx, not only Aurora. `-NoDevDrive` skips the first three.
- **How to undo that:** run the script with `-NoAutoUpdate` (this only turns automatic updates off), then `mbx setup --uninstall`, remove the two mbx folders from your user `PATH`, and delete `%APPDATA%\mbx\config.toml`. **Only if the script created the Dev Drive:** delete the task `Mount mbx Dev Drive`, detach the drive in Settings › System › Storage › Disks & volumes, and delete the file `mbx-devdrive.vhdx`. If you already had a Dev Drive, keep it and delete only its `mbx` folder. Developer Mode stays on until you turn it off in Settings.
- **Preview first:** preview mode prints every step and changes nothing (the command is in each system's block below).
- **Tested on fresh machines:** GitHub runs both scripts on clean Windows, Linux and macOS machines after every change and once a week, and builds a project through mbx: [latest results](https://github.com/SmurfCat1234/aurora-mbx-build-cache/actions/workflows/install-test.yml).
- **Tried on our own computers, 24 Dec, when the script still built mbx main:** a Windows 11 PC, a Mac (M4, macOS 27) and Ubuntu 24.04 in WSL2; the installs worked, and we fixed the rough edges they showed. The Windows PC already had mbx and a Dev Drive; there it updated to mbx main in 9 min 16 s. With mbx removed first, the plain command took 18 min 12 s while other builds ran, 12 min 26 s of that compiling mbx. Turning on Developer Mode and creating the Dev Drive ran only on GitHub's machines.
- **These scripts are ours, not part of mbx.** If you prefer, install mbx the official way and run each step yourself; the commands are in the blocks below.

#### Which mbx you get

**Always the [newest official release](https://github.com/jdx/mr-boxington/releases/latest),** on Windows, Linux and macOS. It is the ready-made file from mbx's own release page (under *Assets* there), checked against the release's `SHA256SUMS` before use. That takes seconds, and it is the same file everybody else uses. When a newer release comes out, the same command installs that one.

**What 2.7 adds over 2.6:** Aurora's app is cached again (2.6.1 did not), fixes for several ways to get a stale result, security fixes, and an option to run tests and lints on a second Linux or macOS machine (off unless you set it up). See the [2.7.0 release notes](https://github.com/jdx/mr-boxington/releases/tag/v2.7.0). 2.7.1 only fixes the Linux build failure that had left 2.7.0 without any ready-made files. Building mbx from source now needs Rust 1.95 (`rustup update`); that matters where there is no ready-made file, such as Intel Macs, and if you installed mbx with `cargo install`.

**What 2.6.0 brought, compared with older versions:**

- **On Windows, clones no longer mix up generated files,** and more is cached ([#1320](https://github.com/jdx/mr-boxington/pull/1320), [#1327](https://github.com/jdx/mr-boxington/pull/1327), [#1333](https://github.com/jdx/mr-boxington/pull/1333)).
- **Several links at once no longer use up all memory** ([#1340](https://github.com/jdx/mr-boxington/pull/1340), [#1341](https://github.com/jdx/mr-boxington/pull/1341)).
- **The first edit after a commit is fast again** ([#1352](https://github.com/jdx/mr-boxington/pull/1352), [#1360](https://github.com/jdx/mr-boxington/pull/1360)).
- **The first edit in a new clone can be faster,** with [`shared_incremental_any_path`](#fast-first-edits-in-new-clones), which our script turns on ([#1353](https://github.com/jdx/mr-boxington/pull/1353)).

**For new clones in seconds** you need an Aurora commit with [our patch](#our-aurora-patch) (main since 29 Dec) and mbx 2.6.0 or newer, but not 2.6.1 (measured with 2.6.0 and 2.7.1). The settings for it are already on with our script.

**Did our script build mbx main for you before?** Run the same command again, or turn on [automatic updates](#automatic-updates), and you move to the release.

**Want mbx's main branch, with changes that are not released yet?** Add `-WithFixes` (Windows) or `--with-fixes` (Linux, macOS). You do not need it for Aurora now. We have not measured main.

- **It is not a release,** and nobody may have tried the newest commit yet. It needs Rust 1.95 or newer and takes several minutes to build. It also turns automatic updates off, because they only install releases. If the build fails, or the new mbx does not start or is blocked by a virus scanner within the first 3 minutes (Windows), you keep the mbx you had.
- **On Windows, Microsoft Defender may block a self-built mbx:** it did on our own PC on 24 Dec ([what we know](#62-known-problems)). A release probably has a lower risk, not none.

**We test both once a week and after every change to the script:** our [test machines](https://github.com/SmurfCat1234/aurora-mbx-build-cache/actions/workflows/install-test.yml) install the release and build main on Windows, Linux and macOS, and build small projects with them.

<details>
<summary><b>Windows 11 (what we use): what the script does, in 7 steps</b> · click to expand</summary>

**All 7 steps in one go:** the Windows command at the top of this section, in PowerShell as Administrator. To see what it would do first, without changing anything:

```powershell
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/SmurfCat1234/aurora-mbx-build-cache/main/install/windows.ps1))) -DryRun
```

**More options** (put them where `-DryRun` is): `-WithFixes` (mbx's main branch instead of the release, [why](#which-mbx-you-get)) · `-SizeGB 150` (choose the Dev Drive size) · `-NoDevDrive` (skip steps 2 and 3) · `-KeepVersion`, `-UseOurSettings`, `-RestoreSettings`, `-AutoUpdate`, `-NoAutoUpdate` ([explained above](#which-case-are-you)) · `-NoFastFirstEdit`, `-FastFirstEdit` ([fast first edits](#fast-first-edits-in-new-clones)) · `-OldBuilds`, `-OldBuildsIn`, `-SwitchOffOtherCache` ([old caches](#old-build-folders-and-other-caches)).

#### Step 1 · Install mbx

Downloads the official build from the [mbx release page](https://github.com/jdx/mr-boxington/releases/latest), checks it against the release's `SHA256SUMS` and puts it in `%LOCALAPPDATA%\Programs\mbx`. If mbx is already there, see [the table above](#which-case-are-you).

<details>
<summary>Command for step 1, to run it yourself</summary>

```powershell
# 1. Install mbx. As the script does it: the newest release, checked against its SHA256SUMS, unpacked to %LOCALAPPDATA%\Programs\mbx
$zip = "mbx-x86_64-pc-windows-msvc.zip"; $rel = "https://github.com/jdx/mr-boxington/releases/latest/download"
Invoke-WebRequest "$rel/$zip" -OutFile $zip; Invoke-WebRequest "$rel/SHA256SUMS" -OutFile SHA256SUMS
if ((Get-FileHash $zip).Hash -ne ((Select-String SHA256SUMS -Pattern $zip).Line -split '\s+')[0].ToUpper()) { throw "checksum mismatch" }
Expand-Archive $zip "$env:LOCALAPPDATA\Programs\mbx" -Force
[Environment]::SetEnvironmentVariable("Path", [Environment]::GetEnvironmentVariable("Path", "User") + ";$env:LOCALAPPDATA\Programs\mbx", "User")
# Instead of all of the above you can use Scoop: scoop install mr-boxington (right after a new release it can still be the one before)
```

</details>

#### Step 2 · Turn on Developer Mode <sub>(needs Administrator)</sub>

The same switch as Settings › System › For developers. It lets mbx link each project's `target` folder to the cache. Since 2.5.0 mbx can also do this without it ([#1295](https://github.com/jdx/mr-boxington/pull/1295)); we have only tested with it on.

<details>
<summary>Command for step 2, to run it yourself</summary>

```powershell
# 2. Turn on Developer Mode (same as Settings > System > For developers): lets mbx link each project's target folder to the Dev Drive
reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\AppModelUnlock" /v AllowDevelopmentWithoutDevLicense /t REG_DWORD /d 1 /f
```

</details>

#### Step 3 · Create a Dev Drive <sub>(needs Administrator)</sub>

A Dev Drive is a fast ReFS drive inside one file, where Windows can share identical blocks between files. The script picks the internal drive with the most free space (an SSD before a hard disk), makes the file there, mounts it as a new drive letter (e.g. `R:`) and adds a task that re-attaches it after a restart.

- **Size is suggested for you:** half of that drive's free space, 64 to 200 GB. Press Enter to take it, or type another size. The file only grows as the cache fills.
- **Already have a Dev Drive** with at least 40 GB free, or a cache folder set in mbx? That is used instead.
- **Can't make one** (older Windows, too little space)? The script says so and carries on; mbx still works, just without the disk saving.

<details>
<summary>Command for step 3, to run it yourself</summary>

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

Puts the cache on the Dev Drive, lets mbx cache inside Aurora's build gate, turns on [fast first edits](#fast-first-edits-in-new-clones), and sets a size budget (80 % of the Dev Drive). Your own values stay, except the ones [Aurora cannot do without](#which-case-are-you).

<details>
<summary>Command for step 4, to run it yourself</summary>

```powershell
# 4. Settings (written to %APPDATA%\mbx\config.toml). Open a NEW terminal first, so that mbx is found
mbx settings set cache_dir R:\mbx                   # cache and build output on the Dev Drive
mbx settings set wrap_existing_wrapper true         # cache inside Aurora's build gate (its rustc-wrapper)
mbx settings set share_workspace_root true          # fast first edits in new clones (Rust 1.100 or later)
mbx settings set shared_incremental_any_path true   # the second half of fast first edits
mbx settings set gc.max_total_size 160GiB           # budget for cache + build output, about 80 % of the Dev Drive
mbx settings set target.max_age 14d                 # drop a clone's build output after 14 days without a build
```

</details>

#### Step 5 · Hook it into Cargo

Runs `mbx setup`, so plain `cargo` goes through mbx, then `mbx doctor` to check everything. After that, open a new terminal and build as usual.

<details>
<summary>Command for step 5, to run it yourself</summary>

```powershell
# 5. Make plain `cargo` go through mbx: install the Cargo shim and put it first on your user PATH, then check
mbx setup --yes
[Environment]::SetEnvironmentVariable("Path", "$env:LOCALAPPDATA\mbx\bin;" + [Environment]::GetEnvironmentVariable("Path", "User"), "User")
mbx doctor    # in a NEW terminal; should say the cache can clone (reflink)
```

</details>

#### Step 6 · Old build folders

Lists the `target` folders that plain Cargo left on your disks and asks what to do with them: move them into mbx, delete them, or leave them ([how it decides](#old-build-folders-and-other-caches)). Enter leaves them.

<details>
<summary>Command for step 6, to run it yourself</summary>

```powershell
# 6. Move the old target folders below a folder into mbx (only on the drive of the cache). --dry-run lists them first
mbx adopt -r --dry-run R:\code
mbx adopt -r R:\code
```

</details>

#### Step 7 · Automatic updates, if you want them

Adds the task `Update mbx` to Windows' Task Scheduler. It runs once a day as you, without administrator rights ([how it behaves](#automatic-updates)).

</details>

<details>
<summary><b>Linux: what the script does, in 6 steps</b> · click to expand</summary>

**All 6 steps in one go:** the Linux and macOS command at the top of this section. To see what it would do first, without changing anything:

```sh
curl -fsSL https://raw.githubusercontent.com/SmurfCat1234/aurora-mbx-build-cache/main/install/unix.sh | sh -s -- --dry-run
```

**More options:** `--keep-version`, `--use-our-settings`, `--restore-settings`, `--auto-update`, `--no-auto-update` ([explained above](#which-case-are-you)) · `--no-fast-first-edit`, `--fast-first-edit` ([fast first edits](#fast-first-edits-in-new-clones)) · `--btrfs-volume[=100G]`, `--no-btrfs-volume`, `--remove-btrfs-volume` (Linux, [btrfs volume](#linux-on-ext4-a-btrfs-volume)) · `--old-builds`, `--old-builds-in`, `--switch-off-other-cache` ([old caches](#old-build-folders-and-other-caches)) · `--with-fixes` (mbx's main branch instead of the release, [why](#which-mbx-you-get)).

#### Step 1 · Install mbx

Downloads the official build (x86_64 or ARM64) from the [mbx release page](https://github.com/jdx/mr-boxington/releases/latest), checks it and puts it in `~/.local/bin`. If mbx is already there, see [the table above](#which-case-are-you).

<details>
<summary>Command for step 1, to run it yourself</summary>

```sh
# 1. Install mbx: the official static build (use aarch64-unknown-linux-musl on ARM64), checked against SHA256SUMS
a=mbx-x86_64-unknown-linux-musl.tar.gz; r=https://github.com/jdx/mr-boxington/releases/latest/download
curl -fsSLO "$r/$a" && curl -fsSLO "$r/SHA256SUMS" && grep " $a\$" SHA256SUMS | sha256sum -c - &&
  mkdir -p ~/.local/bin && tar -xzf "$a" -C ~/.local/bin
```

</details>

#### Step 2 · Hook it into Cargo

Runs `mbx setup` and adds one line to your shell startup files (for bash `~/.bashrc` and the login file it reads: `~/.bash_profile`, `~/.bash_login` or `~/.profile`; for zsh `~/.zshenv`), so plain `cargo` goes through mbx. If a new terminal already finds mbx first, it adds nothing.

<details>
<summary>Command for step 2, to run it yourself</summary>

```sh
# 2. Make plain `cargo` go through mbx: install the Cargo shim, put it first on PATH
# (zsh: use ~/.zshenv only; if you have a ~/.bash_profile or ~/.bash_login, use that instead of ~/.profile)
export PATH="$HOME/.local/bin:$PATH"   # so that this terminal finds mbx
mbx setup --yes
echo 'export PATH="$HOME/.local/share/mbx/bin:$HOME/.local/bin:$PATH"  # mbx build cache' | tee -a ~/.bashrc >> ~/.profile
```

</details>

#### Step 3 · Settings

Lets mbx cache inside Aurora's build gate, turns on [fast first edits](#fast-first-edits-in-new-clones), and sets a size budget: half the free space where the cache lives (20–200 GiB; in WSL at most 50 GiB and at most half of what is free on the Windows drive that holds its disk, because that disk is a file on a Windows drive).

<details>
<summary>Command for step 3, to run it yourself</summary>

```sh
# 3. Settings (written to ~/.config/mbx/config.toml). Open a NEW terminal first, so that mbx is found
mbx settings set wrap_existing_wrapper true     # cache inside Aurora's build gate
mbx settings set share_workspace_root true      # fast first edits in new clones (Rust 1.100 or later)
mbx settings set shared_incremental_any_path true
mbx settings set gc.max_total_size 100GiB       # budget: about half the free space of ~/.cache
mbx settings set target.max_age 14d             # drop a clone's build output after 14 days without a build
```

</details>

#### Step 4 · Check

Tells you whether your filesystem can share blocks: btrfs, XFS or ZFS can (best case); ext4 cannot, so there each clone still takes nearly the full space. A btrfs volume in a file solves that, much like the Dev Drive on Windows: on Linux, `--btrfs-volume` makes one before step 3, which then sets `cache_dir` and a budget of 80 % of its size ([what it does](#linux-on-ext4-a-btrfs-volume)). Then runs `mbx doctor`.

<details>
<summary>Command for step 4, to run it yourself</summary>

```sh
# 4. Check: btrfs / XFS / ZFS clone files (best); ext4 cannot: each clone takes nearly the full space
stat -f -c %T ~/.cache
mbx doctor
```

</details>

#### Step 5 · Old build folders

Lists the `target` folders that plain Cargo left on the disks of this computer and asks what to do with them: move them into mbx, delete them, or leave them ([how it decides](#old-build-folders-and-other-caches)). Enter leaves them.

<details>
<summary>Command for step 5, to run it yourself</summary>

```sh
# 5. Move the old target folders below a folder into mbx (only on the filesystem of the cache). --dry-run lists them first
mbx adopt -r --dry-run ~/code
mbx adopt -r ~/code
```

</details>

#### Step 6 · Automatic updates, if you want them

Adds a systemd timer for your user, `mbx-update.timer` ([how it behaves](#automatic-updates)).

**Measured on Linux** (21 Dec, WSL2 Ubuntu 24.04, GCC 13.3): Aurora's C++ part ([V-HACD](https://github.com/kmammou/v-hacd) in `aurora-assets`) is reused across clones, 4 hits / 0 misses in each of three more clones, 1–4 s. No extra fix is needed. The whole Aurora build was not timed on Linux.

</details>

<details>
<summary><b>macOS: what the script does, in 6 steps</b> · click to expand</summary>

**All 6 steps in one go:** the same command as Linux, at the top of this section. Same options.

#### Step 1 · Install mbx

Downloads the official build for Apple Silicon, checks it and puts it in `~/.local/bin`. For Intel Macs there is none, so there Cargo builds the release.

<details>
<summary>Command for step 1, to run it yourself</summary>

```sh
# 1. Install mbx: on Apple Silicon the official build, checked against SHA256SUMS (Intel Macs: cargo install mbx --locked)
a=mbx-aarch64-apple-darwin.tar.gz; r=https://github.com/jdx/mr-boxington/releases/latest/download
curl -fsSLO "$r/$a" && curl -fsSLO "$r/SHA256SUMS" && grep " $a\$" SHA256SUMS | shasum -a 256 -c - &&
  mkdir -p ~/.local/bin && tar -xzf "$a" -C ~/.local/bin
```

</details>

#### Step 2 · Hook it into Cargo

Runs `mbx setup` and adds one line to `~/.zshenv` and `~/.zprofile` (with bash: to its login file), so plain `cargo` goes through mbx. If a new terminal already finds mbx first, it adds nothing.

<details>
<summary>Command for step 2, to run it yourself</summary>

```sh
# 2. Make plain `cargo` go through mbx: install the Cargo shim, put it first on PATH
export PATH="$HOME/.local/bin:$PATH"   # so that this terminal finds mbx
mbx setup --yes
echo 'export PATH="$HOME/Library/Application Support/mbx/bin:$HOME/.local/bin:$PATH"  # mbx build cache' | tee -a ~/.zshenv >> ~/.zprofile
```

</details>

#### Step 3 · Settings

Lets mbx cache inside Aurora's build gate, turns on [fast first edits](#fast-first-edits-in-new-clones), and sets a size budget: half your free disk space (20–200 GiB).

<details>
<summary>Command for step 3, to run it yourself</summary>

```sh
# 3. Settings (written to ~/Library/Application Support/mbx/config.toml). Open a NEW terminal first, so that mbx is found
mbx settings set wrap_existing_wrapper true     # cache inside Aurora's build gate
mbx settings set share_workspace_root true      # fast first edits in new clones (Rust 1.100 or later)
mbx settings set shared_incremental_any_path true
mbx settings set gc.max_total_size 100GiB       # budget: about half the free space of your disk
mbx settings set target.max_age 14d
```

</details>

#### Step 4 · Check

APFS shares blocks by itself, so there is nothing to set up for the disk saving. Then runs `mbx doctor`.

<details>
<summary>Command for step 4, to run it yourself</summary>

```sh
# 4. Check: APFS clones files, so there is nothing to set up for the disk saving
mbx doctor
```

</details>

#### Step 5 · Old build folders

Lists the `target` folders that plain Cargo left on the disks of this computer and asks what to do with them: move them into mbx, delete them, or leave them ([how it decides](#old-build-folders-and-other-caches)). Enter leaves them.

<details>
<summary>Command for step 5, to run it yourself</summary>

```sh
# 5. Move the old target folders below a folder into mbx (only on the filesystem of the cache). --dry-run lists them first
mbx adopt -r --dry-run ~/code
mbx adopt -r ~/code
```

</details>

#### Step 6 · Automatic updates, if you want them

Adds a LaunchAgent for your user, `io.github.smurfcat1234.mbx-update` ([how it behaves](#automatic-updates)).

On our Mac (M4), with mbx 2.6.0, a new clone of Aurora before #7093 built in 4 min 30 s: the app is compiled again. With [our Aurora patch](#our-aurora-patch), merged on 29 Dec, 38 of 39 steps came from the cache, and it was ready in 5 to 7 seconds ([numbers](#on-a-mac)).

</details>

<details>
<summary><b>How the disk saving works on each system</b> · click to expand</summary>

mbx keeps one copy of each build output in its cache and puts it into every clone's `target` folder as a *block clone*: the file appears in both places but its data is stored once. This needs a filesystem that can clone files:

- **Windows:** NTFS (your normal C: drive) cannot clone files, and mbx does not use hard links on Windows, so without a Dev Drive every clone gets full copies. A Dev Drive is formatted with ReFS, which can. **Developer Mode** lets mbx turn each project's `target` into a link to its folder on the Dev Drive, so your source can stay on C: while the build output lives on the Dev Drive. Both are one-time steps (2 and 3 above).
- **Linux:** btrfs, XFS and ZFS 2.2+ clone files, so it works out of the box. ext4 cannot. mbx hard links some files from the cache there, but a new clone of a project you already built gets its dependencies as real copies. In our small test (a project with tokio and serde in WSL, one run each), a second clone took 221 MiB on ext4 and 4 MiB on btrfs. [What to do about it](setup-linux.md). `df -T ~` shows which filesystem you have.
- **macOS:** APFS clones files, so it works out of the box.

`mbx doctor` tells you which one you got: *reflink* (best), *hard link* or *copy*.

</details>

<details>
<summary><b>How mbx speeds up a build</b> · click to expand</summary>

mbx sits between Cargo and the compiler. For every compile step it fingerprints the inputs; if it has seen that fingerprint before (in any clone), it puts the stored result in place instead of compiling. On a disk that can clone files, that "copy" shares the same disk blocks, so it is fast and costs almost no space. A step whose inputs differ between clones, for example because the clone's folder path ends up inside the output, is a **miss** and compiles again; most of our work (picture: [how mbx works](#how-mbx-works); [chapter 3](#chapter-3-removing-the-misses-between-clones)) removed such differences. More: [how it works](https://github.com/jdx/mr-boxington/blob/v2.6.0/docs/how-it-works.md), [managed targets](https://github.com/jdx/mr-boxington/blob/v2.6.0/docs/managed-targets.md), [limits](https://github.com/jdx/mr-boxington/blob/v2.6.0/docs/limits.md).

</details>

All downloads: [mbx releases](https://github.com/jdx/mr-boxington/releases) (check `SHA256SUMS`). Other installers: [mise](https://mise.jdx.dev/), Nix. Step-by-step pages: [Windows](setup-windows.md) · [Linux](setup-linux.md) · [macOS](setup-macos.md) · [what differs between them](platform-support.md).

### Everyday commands

| You want to | Run |
|---|---|
| See if the last build used the cache | `mbx stats`, `mbx explain --last` |
| Check the setup | `mbx doctor`, `mbx setup --status` |
| Move old `target` folders into mbx | `mbx adopt -r <folder>` ([more](#old-build-folders-and-other-caches)) |
| Remove one project's build output | `mbx clean` (in that project; not by deleting the `target` link) |
| See what a cleanup would remove | `mbx gc --dry-run` |
| Change a setting | `mbx settings set <key> <value>` |
| Update mbx | run the [install command](#one-command-does-all-the-steps) again, or turn on [automatic updates](#automatic-updates) |

Optional settings we use: `[gc] max_total_size = "200GiB"` (the cache, every clone's build output and incremental data share this one limit) and `[target] max_age = "14d"`; see [mbx configuration](https://github.com/jdx/mr-boxington/blob/v2.6.0/docs/configuration.md). Our tests with 2.6.0 ran with `share_workspace_root` on and off; it only saves much time together with [our Aurora patch](#our-aurora-patch). Aurora [#6879](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6879) (merged 21 Dec) made the old `CARGO_PROFILE_DEV_LTO=off` variable unnecessary.

## 8. Reference

### 8.1 The eight fixes

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#81-the-eight-fixes" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="../images/light/misses-by-run.svg"><img src="../images/misses-by-run.svg" alt="Second clone, cached versus rebuilt steps: run 4 14/10, run 5 16/44, run 6 51/10, run 7 59/1, 20 Dec 60/1 (withdrawn, depended on bug #1306)" width="860"></picture></a></p>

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

### 8.2 Reports and ideas

| Item | What | Status, 29 Dec |
|---|---|---|
| [#1306](https://github.com/jdx/mr-boxington/issues/1306) → [#1320](https://github.com/jdx/mr-boxington/pull/1320) | Build-script output restored into other clones (Windows) | ✅ released in v2.6.0 |
| Comments on [#1320](https://github.com/jdx/mr-boxington/pull/1320) → [#1333](https://github.com/jdx/mr-boxington/pull/1333) | The same through 8.3 short names (aws-lc-sys) | ✅ released in v2.6.0 |
| [#1307](https://github.com/jdx/mr-boxington/issues/1307) → [#1327](https://github.com/jdx/mr-boxington/pull/1327) | aws-lc-sys C files never hit on Windows | ✅ released in v2.6.0 |
| [#1305](https://github.com/jdx/mr-boxington/issues/1305) → [#1316](https://github.com/jdx/mr-boxington/pull/1316) | `mbx explain` suggests `share_workspace_root` for C misses | ✅ released in v2.6.0 |
| [#1304](https://github.com/jdx/mr-boxington/discussions/1304) → [#1319](https://github.com/jdx/mr-boxington/pull/1319) | Incremental state for a clone at another path. Plain Cargo, same commit, shared target folder: app 334 s → 39 s. For older commits we have no reliable number | ✅ released in v2.6.0; an option, off by default |
| [#1330](https://github.com/jdx/mr-boxington/issues/1330) → [#1331](https://github.com/jdx/mr-boxington/pull/1331) | It had no effect together with `share_workspace_root` | ✅ released in v2.6.0 |
| [#1334](https://github.com/jdx/mr-boxington/issues/1334) → [#1337](https://github.com/jdx/mr-boxington/pull/1337) | An absolute `--out-dir` makes rustc rebuild everything in another clone | ✅ released in v2.6.0 |
| [#1303](https://github.com/jdx/mr-boxington/discussions/1303) → [#1321](https://github.com/jdx/mr-boxington/pull/1321) | Two clones of one commit built at once | ✅ released in v2.6.0; saves compiler work, not time, on Aurora ([our test](https://github.com/jdx/mr-boxington/pull/1321#issuecomment-7942293046)) |
| [#1299](https://github.com/jdx/mr-boxington/discussions/1299) → [#1312](https://github.com/jdx/mr-boxington/pull/1312), [#1300](https://github.com/jdx/mr-boxington/discussions/1300) → [#1314](https://github.com/jdx/mr-boxington/pull/1314) | Compiler memory on Windows, pause when memory is low | ✅ released in v2.6.0 ([test 1](https://github.com/jdx/mr-boxington/pull/1312#issuecomment-7937675535), [test 2](https://github.com/jdx/mr-boxington/discussions/1300#discussioncomment-20616080)) |
| [#1339](https://github.com/jdx/mr-boxington/issues/1339) → [#1340](https://github.com/jdx/mr-boxington/pull/1340) | Several first-time release links are let in at once and use up the memory | ✅ released in v2.6.0, with the follow-up [#1341](https://github.com/jdx/mr-boxington/pull/1341); not tested on Windows by us yet |
| [#1335](https://github.com/jdx/mr-boxington/issues/1335) → [#1336](https://github.com/jdx/mr-boxington/pull/1336) | mbx's Windows tests replaced the developer's Cargo shim | ✅ merged |
| [#1344](https://github.com/jdx/mr-boxington/issues/1344) → [#1347](https://github.com/jdx/mr-boxington/pull/1347) | mbx looks up the `PATH` folders about 2,000 times before each C file when `cl.exe` is not on `PATH` (Windows) | ✅ released in v2.6.0 |
| [#1345](https://github.com/jdx/mr-boxington/issues/1345) → [#1346](https://github.com/jdx/mr-boxington/pull/1346) | With `shared_incremental` on, a crate that mbx cannot cache compiles from scratch on every edit | ✅ released in v2.6.0 |
| [#1348](https://github.com/jdx/mr-boxington/issues/1348) → [#1350](https://github.com/jdx/mr-boxington/pull/1350) | On Windows a build waits until the automatic `mbx gc` has finished | ✅ released in v2.6.0 |
| [#1351](https://github.com/jdx/mr-boxington/discussions/1351) → [#1353](https://github.com/jdx/mr-boxington/pull/1353) | Carry incremental state to a new clone without storing it on every edit | ✅ released in v2.6.0 |
| [#1349](https://github.com/jdx/mr-boxington/issues/1349) → [#1352](https://github.com/jdx/mr-boxington/pull/1352) | When a build script writes something new, such as a version, the app loses its incremental state and compiles from scratch | ✅ released in v2.6.0 |
| [#1357](https://github.com/jdx/mr-boxington/issues/1357) → [#1360](https://github.com/jdx/mr-boxington/pull/1360) | The same in a program with inline assembly, such as Aurora's app: the first fix skips it | ✅ released in v2.6.0 |
| [#1389](https://github.com/jdx/mr-boxington/issues/1389) → [#1390](https://github.com/jdx/mr-boxington/pull/1390) | macOS: with `shared_incremental_any_path`, the first edit in a new clone makes every part of the app again: 198 s instead of 28 to 30 s ([details](#the-first-edit-on-a-mac)) | ✅ released in v2.6.1; not timed on Aurora yet |
| [#1386](https://github.com/jdx/mr-boxington/issues/1386) → [#1387](https://github.com/jdx/mr-boxington/pull/1387) | On Windows `mbx run` returns 0 when the program exits with 256 | ✅ released in v2.6.1 |
| [#1411](https://github.com/jdx/mr-boxington/issues/1411) → [#1412](https://github.com/jdx/mr-boxington/pull/1412) | 2.6.1: inline assembly and a field named `include` make a crate compile from scratch after every edit; Aurora's app is one | ✅ released in v2.7.0 |
| Aurora [#6988](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6988) | Edge cases of the two folder lookups from fixes 6 and 8 | ⏳ open, waits for a review slot; no effect on build time |
| Aurora [#7615](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/7615) | Test code finds its package folder when it runs, so a second clone can reuse compiled tests | ⏳ open, waits for a review slot |
| [cargo#17453](https://github.com/rust-lang/cargo/issues/17453) | Windows data for `-Zshared-object-storage`: −9 % disk, −16 % with trim-paths | prepared, not posted |
| [winget-pkgs#510776](https://github.com/microsoft/winget-pkgs/pull/510776) | WinGet package for mbx | ⏳ checks passed, waiting for a moderator; still holds an old version |

### 8.3 How this was measured

- **The laptop, the newest comparison** (PC 2 in the older results): Windows 11 (Intel i7-10870H, 40 GB RAM, ReFS Dev Drive, Rust 1.100.0), 25 and 26 Dec, `cargo build --locked -p aurora-viewer`, the official mbx 2.6.0 with `wrap_existing_wrapper` on, an empty cache before each first build, automatic `mbx gc` off. The 2.6.0 program was called directly with the settings of our script, not through the Cargo hook the script installs. Aurora `4ee3f799e`, with and without our patch; the newer clone is `126d76aed` (10 commits newer) with the patch. "Settings off" means `share_workspace_root` and `shared_incremental_any_path` both off. With the patch the edits ran in turn (plain Cargo, settings off, settings on), three rounds for the three files and two for the later steps; without it, each setup ran by itself. First builds, second clones and first edits have two to four rounds. Every number was compared with Cargo's own time in the build log. sccache 0.23.0 and kache 2.6.0 ran behind Aurora's build gate with their default settings. Tests, clippy and the killed builds have one run each. Background CPU was mostly about 1 %; for plain Cargo in round 1 it was 6.7 % during the first build, 2 to 3.4 % during the new clones and 5.3 % during the first edit. Left out because other programs were busy, and repeated: one new clone of today's Aurora (429 s), one new clone with plain Cargo (720 s) and one first build (627 s). In one edit in `aurora-net` mbx took 59 s; we do not know why.
- **Mac:** Apple M4 (10 cores), 16 GB RAM, APFS, 26 Dec, mbx 2.6.0, Aurora `fb41c9d61` with and without our patch ([#7093](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/7093)), `cargo build -p aurora-viewer`. The machine has no fan and was warm from hours of building; one first build ran on the cool machine (449 s) and one was disturbed (668 s). With the patch the later edit and the commit were made in the clone that came from the cache, without it in the clone that was built first.
- **The desktop and most [older results](older-results.md)** (PC 1): Windows 11 (Ryzen 5 5600X, 64 GB RAM), MSVC 14.44, Rust 1.100.0 (pinned by Aurora), cache and build output on a ReFS Dev Drive. This PC sometimes crashes a compiler at random (hardware; the CPU went back to BIOS defaults on 20 Dec, but it still happened on 22, 23 and 24 Dec), so long builds run through a wrapper that reruns once after such a crash. There was no rerun in the 20 Dec benchmark.
- **Build:** `cargo build -p aurora-viewer --locked`, dev profile. Plain Cargo runs called rustup's Cargo directly with no wrapper.
- **Counts** from mbx's own summary and `mbx explain --last`; times are wall clock.
- **Not verified:** with 2.6.0: a kill while a clone restores its state, tests and clippy after an edit, the whole Aurora build on Linux; plain Cargo for a new clone on the Mac; an Intel Mac; repeat runs for most numbers.
- **Charts and result tables** are drawn from one file, [data/measurements.json](https://github.com/SmurfCat1234/aurora-mbx-build-cache/blob/main/data/measurements.json), with the PC, the mbx build and the Aurora commit. Where a table says median, the file holds the median.

### 8.4 Sources

mbx: [repository](https://github.com/jdx/mr-boxington) · docs: [installation](https://github.com/jdx/mr-boxington/blob/v2.6.0/docs/installation.md), [setup](https://github.com/jdx/mr-boxington/blob/v2.6.0/docs/setup.md), [configuration](https://github.com/jdx/mr-boxington/blob/v2.6.0/docs/configuration.md), [managed targets](https://github.com/jdx/mr-boxington/blob/v2.6.0/docs/managed-targets.md), [how it works](https://github.com/jdx/mr-boxington/blob/v2.6.0/docs/how-it-works.md), [limits](https://github.com/jdx/mr-boxington/blob/v2.6.0/docs/limits.md) · releases [v2.3.0](https://github.com/jdx/mr-boxington/releases/tag/v2.3.0), [v2.4.0](https://github.com/jdx/mr-boxington/releases/tag/v2.4.0), [v2.5.0](https://github.com/jdx/mr-boxington/releases/tag/v2.5.0), [v2.5.1](https://github.com/jdx/mr-boxington/releases/tag/v2.5.1), [v2.6.0](https://github.com/jdx/mr-boxington/releases/tag/v2.6.0).
Aurora: [repository](https://github.com/Aurora-Viewer/Aurora-Viewer) · [#6898](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6898), [#6940](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6940), [#6879](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6879).
Other tools: [sccache](https://github.com/mozilla/sccache), [kache](https://github.com/kunobi-ninja/kache), [Forge](https://github.com/0xtlt/forge), [Relax](https://github.com/makepad/relax), [Blaze](https://github.com/indexable-inc/blaze), [Flint](https://github.com/Ataraxy-Labs/flint), [Cargo build cache](https://doc.rust-lang.org/cargo/reference/build-cache.html).
Windows: [Dev Drive](https://learn.microsoft.com/en-us/windows/dev-drive/), [Developer Mode](https://learn.microsoft.com/en-us/windows/apps/get-started/enable-your-device-for-development), [Scoop](https://scoop.sh/). Other installers: [mise](https://mise.jdx.dev/).

---

Text and figures: [CC BY 4.0](https://github.com/SmurfCat1234/aurora-mbx-build-cache/blob/main/LICENSE). Written with AI assistance (Claude Code) from our own measurement notes. Mr Boxington (`images/mbx-logo.svg`, also resized inside our drawings) is from [jdx/mr-boxington](https://github.com/jdx/mr-boxington), MIT License, see [LICENSE](https://github.com/SmurfCat1234/aurora-mbx-build-cache/blob/main/LICENSE).
