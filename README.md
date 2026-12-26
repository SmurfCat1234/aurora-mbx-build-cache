# Faster new clones of Aurora Viewer

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/" title="Open the website version"><img src="images/social-card.png" alt="Faster new clones of Aurora Viewer. Building a second clone: 16 s in testing, 10 min 20 s with plain Cargo. A clone 11 commits newer: 6 min 41 s in testing, 11 min with plain Cargo." width="820"></a></p> <!-- site:skip -->

**mbx is a build cache for Cargo: code compiled in one clone is reused in the next one.** This report compares it with plain Cargo on [Aurora Viewer](https://github.com/Aurora-Viewer/Aurora-Viewer), a large Rust app. With mbx's main branch of 24 Dec, two optional settings and a small patch to Aurora, a second clone builds in **14 to 16 s instead of 10 min 20 s**. On a Dev Drive, where clones can share disk blocks, a second clone took 0.1 to 0.3 GB more disk space instead of 6.6 GB (another PC, main branch of 22 Dec); the first edit in it adds about 4 GB, and by plain file size mbx is not smaller. It does not make everything faster: the very first build and later edits take somewhat longer than with plain Cargo. [All steps side by side](#mbx-main-of-24-dec-against-plain-cargo).

*As of the evening of 25 Dec 2026 (Pacific time). **Newest mbx release: [2.6.0](https://github.com/jdx/mr-boxington/releases/tag/v2.6.0), out since that day.** It contains the fixes for every bug we reported up to 24 Dec. All timings here were measured before it, mostly with main builds from shortly before; we have not timed 2.6.0 itself yet. The newest comparison was measured on a Windows 11 laptop (PC 2), the older numbers on a Windows 11 desktop (PC 1); a Mac has [its own section](#on-a-mac). Never compare seconds of two computers.*

**Correction, 22 Dec:** an earlier version of this page promised a second clone in 22 seconds once mbx bug [#1306](https://github.com/jdx/mr-boxington/issues/1306) was fixed. That is withdrawn: the clone was that fast only because the bug let it reuse files generated for another clone. Without the bug the same PC took **38 to 43 seconds** on 22 Dec, and 15 and 24 seconds in a later run that waited for an idle disk, with an mbx build from before 2.6.0 and our Aurora patch. [How we get back towards 22 seconds](#the-road-back-to-22-seconds).

**Clickable version:** [smurfcat1234.github.io/aurora-mbx-build-cache](https://smurfcat1234.github.io/aurora-mbx-build-cache/), the same report with live diagrams (every box and label links to its pull request, issue or release) and a dark/light switch. On GitHub the diagrams are plain pictures: click one to open its clickable version there. <!-- site:skip -->

**Just want to set it up?** One command does it on Windows, Linux and macOS: see [Install and use](#7-install-and-use). <!-- site:skip -->

**Contents**

1. [Background](#1-background-why-we-did-this)
2. [Summary](#2-summary-what-mbx-changes)
3. [Compared with other tools](#3-compared-with-other-tools)
   - [How mbx works](#how-mbx-works)
   - [The other tools in detail](#the-other-tools-in-detail)
4. [Results](#4-results)
   - [mbx main of 24 Dec against plain Cargo](#mbx-main-of-24-dec-against-plain-cargo)
   - [Compiling the tests and clippy](#compiling-the-tests-and-clippy)
   - [When a build is killed midway](#when-a-build-is-killed-midway)
   - [On a Mac](#on-a-mac)
   - [Second clone](#41-second-clone)
   - [The road back to 22 seconds](#the-road-back-to-22-seconds)
   - [Benchmark, 20 Dec](#42-benchmark-20-dec)
   - [The first build](#the-first-build)
   - [Disk space](#43-disk-space)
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
   - [Which mbx you get](#which-mbx-you-get)
   - [Everyday commands](#everyday-commands)
8. [Reference](#8-reference)
   - [The eight fixes](#81-the-eight-fixes)
   - [Reports and ideas](#82-reports-and-ideas)
   - [How this was measured](#84-how-this-was-measured)

## 1. Background: why we did this

[Aurora Viewer](https://github.com/Aurora-Viewer/Aurora-Viewer) is a large Rust app: about 1,060 build steps, with C and C++ parts. We work on many tasks at once, each in its own fresh clone, and plain Cargo shares nothing between clones:

- **Every new clone built everything from zero: about 12 minutes each** (11 min 30 s to 12 min 26 s on our PC), even for a commit another clone had already built. A branch switch or `cargo clean` cost the same again.
- **Every clone kept its own 6.6–7.2 GB `target` folder.** Our build folders grew to **about 1.13 TB on three drives** (102 folders).
- **We had to clean up by hand** to get space back, and then paid the full rebuild again.
- **The usual answers did not help:** sccache gave no gain on Aurora (second clone 52 vs 49 min in our tool test), and Cargo's shared `build-dir` reused a stale crate across clones.

### Our goal: build each commit once, reuse it in every clone, store it once

mbx is the closest we have found. It is not all the way there for Aurora yet: the summary shows what it saves today, and the rest of the report shows what we fixed, what is still in the way, and how to set it up.

## 2. Summary: what mbx changes

[mbx (Mr Boxington)](https://github.com/jdx/mr-boxington) is a build cache that sits under Cargo: anything compiled once, in any clone, can be reused instead of compiled again. Measured on Aurora Viewer on Windows 11, against plain Cargo. "In testing" means mbx's main branch of 22 to 24 Dec, shortly before release 2.6.0, the settings `share_workspace_root` and `shared_incremental_any_path`, and a small patch to Aurora ([#7093](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/7093), open).

- **A new clone of a commit you have already built, in testing: 14 to 16 seconds instead of 10 min 20 s** (97 % less; three runs, one of plain Cargo). This is where mbx helps most. A clone 11 commits newer took 6 min 41 s instead of 11 minutes (39 % less).
- **The first edit in that clone takes about as long as with plain Cargo** (69 and 68 s), but only with `shared_incremental_any_path`; without it that edit took almost 6 minutes, about 5 times as long. Clone and first edit together: about 1.5 minutes instead of more than 11.
- **Later edits are slower: 45 to 55 s instead of 38 to 43 s** (4 to 29 % more, three different files, one run each). It would take about 80 such edits in one clone to use up what the fast clone saved.
- **The very first build, with an empty cache, is a little slower:** 11 min 33 s and 11 min 46 s instead of 10 min 21 s in our main test, because everything is compiled and stored. How much slower is still open: on another commit mbx was as fast as plain Cargo.
- **Compiling the tests and running clippy: 44 % less in a second clone, 13 % more in the first one.** The gain is smaller than for a normal build, because the app compiled for its tests is not reused ([numbers](#compiling-the-tests-and-clippy)).
- **If the very first build is killed, new clones can stay slow:** about 7 minutes instead of 14 to 16 s in our two tests ([details and likely cause](#when-a-build-is-killed-midway)).
- **Undoing:** back to the state you started from takes about 4 s. Undoing only the last of several edits is a normal edit (42–45 s, plain Cargo 42 s).
- **The first build after a commit is no longer slow:** 47 s with the settings above and 67 s without `shared_incremental_any_path`, where plain Cargo needs 77 s. Before the fixes it took 371 s. The maintainer merged two fixes on 24 Dec ([#1352](https://github.com/jdx/mr-boxington/pull/1352), [#1360](https://github.com/jdx/mr-boxington/pull/1360)). [Details](#the-first-build-after-a-commit).
- **Storage, in testing (PC 1, mbx main of 22 Dec): a second clone took 0.1–0.3 GB more, instead of 6.6 GB,** before any edit. This needs a Dev Drive, where files share disk space. By plain file size mbx's cache is not smaller. [Disk space](#43-disk-space).
- **With the older release 2.5.1 and the safe Windows setting the gain is small** (PC 1): a second clone took 11 min 27 s instead of 12 min 26 s; a test version of mbx with the same setting took 9 to 9.5 minutes. With that test version two clones took 12.5–13 GB instead of 13.2 GB; the disk use of 2.5.1 itself was not measured.
- **Nothing changes in how you build:** after a one-time setup you keep typing `cargo build`.
- **On a Mac it is the same picture:** a new clone in 4 to 5 seconds instead of 5 to 7 minutes, but a slower first edit after that ([numbers](#on-a-mac)).
- **Most of these numbers are single runs,** so differences of a few seconds are not certain.

**Words used below.** *Build script:* a crate's `build.rs`, which can generate files. *Safe Windows setting:* `build_script_execution = false`, so build scripts run again in each clone instead of being reused. *`share_workspace_root`:* an mbx option, off by default, that writes a placeholder instead of the clone's folder into compiled files, so that more of them can be shared between clones in different folders. *Hit / miss:* a step taken from the cache / compiled again. *Build gate:* Aurora's own `rustc-wrapper`, which limits heavy compiles. *Dev Drive:* a Windows drive type where identical files can share disk space.

**Why is that not what you get today?** On Windows, 2.5.1 can hand one clone the generated files of another ([#1306](https://github.com/jdx/mr-boxington/issues/1306)), so with that release build scripts have to run again in every clone. That is fixed in [2.6.0](https://github.com/jdx/mr-boxington/releases/tag/v2.6.0), together with the other bugs we reported, and our install script installs that release. **The fixes alone do not make a second clone much faster:** with them it took 520 s, about 9 minutes (on PC 1, with mbx main of 22 Dec; plain Cargo took 12 min 26 s there on 20 Dec). The other half is in Aurora: two of its build scripts write the clone's folder into their output, so three crates, including the app itself, still compile in every clone. Our patch, [#7093](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/7093), removes that; it is open and waits for a review slot.

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#2-summary-what-mbx-changes" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="images/light/at-a-glance.svg"><img src="images/at-a-glance.svg" alt="mbx main of 24 Dec against plain Cargo on one laptop. Build a new clone: 14.1 to 15.7 s, plain 10 min 20 s. First edit in it: 1 min 9 s, plain 1 min 8 s. Later edits, average of three files: 48.5 s, plain 41.4 s. Undo the last edit: 42 to 44.9 s, plain 42.5 s. First build with an empty cache, a little slower: 11 min 33 s to 11 min 46 s, plain 10 min 21 s." width="900"></picture></a></p>

## 3. Compared with other tools

- **We chose mbx because it covers all four things we need:** it runs on stable Rust on Windows, Linux and macOS, works inside Aurora's build gate, reuses C/C++ objects across clones, and keeps incremental compilation. kache's documentation lists much of the same; we tested it only once, on Windows.
- **The others:** sccache gave no gain on Aurora (second clone 52 vs 49 min); kache had the faster second clone in that test (26 min; mbx 2.2.0 took 40), but its first build timed out and a rebuild with no changes took 2 min (mbx: 24 s); Cargo's shared `build-dir` reused a stale crate across clones; Cargo's nightly shared storage only saves disk (−9 %); Forge, Relax, Blaze and Flint do not work on Windows or with Aurora's build gate.
- **An active maintainer:** 6 releases from 16 to 25 Dec. Every bug we reported up to 24 Dec is fixed in the newest one, 2.6.0; five of those fixes were made on 24 Dec alone. Ten changes in earlier releases also come from our reports (fixes 1–5 and 7, two small ones in v2.3.0, plus [#1240](https://github.com/jdx/mr-boxington/pull/1240) and [#1241](https://github.com/jdx/mr-boxington/pull/1241)).

### How mbx works

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#how-mbx-works" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="images/light/how-mbx-works.svg"><img src="images/how-mbx-works.svg" alt="How mbx works. Clone 1 and code changes are compiled once and stored in one cache; clone 2 and an undone change reuse the stored files. A step is reused when source files, compiler, flags and build-script inputs are the same. On a Dev Drive, APFS, btrfs or XFS the copies share disk blocks." width="860"></picture></a></p>

- **Before every step mbx asks: did I compile exactly this before?** If the source files, the compiler, the flags, the relevant environment variables and the inputs of build scripts are the same, it puts the finished files in place. If anything differs, the step is compiled, and stored if it can be reused.
- **One cache serves all clones,** also of other projects on the PC.
- **The limit:** a step that writes the clone's own folder into its output is kept per clone. In Aurora today that includes the app itself, so a second clone still takes 9 to 11.5 minutes. Our Aurora patch removes that.
- **Nothing changes in how you work.** You keep typing `cargo build`.

### The other tools in detail

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#3-compared-with-other-tools" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="images/light/tools-compared.svg"><img src="images/tools-compared.svg" alt="Build time as percent of no-cache: sccache 80 and 106 percent, kache timed out and 53 percent, mbx 2.2.0 86 and 82 percent, mbx 2.5.1 126 and 73 to 92 percent; no-change rebuild 1, 188, 122, 24 and 3 to 12 seconds" width="900"></picture></a></p>

The upper rows come from our 18 Dec tool benchmark (older Aurora commit, busy PC); the mbx 2.5.1 row comes from 20–22 Dec, with the setting that is safe on Windows for the second clone (64 % with the default settings). "Build gate" = works with Aurora's own `rustc-wrapper`. mbx 2.2.0 had no compiler cache hits in the 18 Dec test, so its 82 % is not a caching gain: it shows how much times vary on a busy PC. Treat differences below about 20 % in those rows as noise, sccache's included.

| Tool | Windows | Linux | macOS | Stable Rust | Build gate | Reuse across clones | C/C++ | Incremental |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| **[mbx](https://github.com/jdx/mr-boxington)** | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ | ✅ | ✅ |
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
| **mbx** | **Chosen.** Works inside the build gate since 2.4.0. Reuses most Rust dependencies: with 2.5.1 and the safe Windows setting 13–34 crates still compile per clone, with the fixes that are now in 2.6.0 three Aurora crates, and none of them with our Aurora patch (measured with builds from before 2.6.0). The largest C part, aws-lc-sys, is reused only since 2.6.0. Very active: 6 releases 16–25 Dec. |
| sccache | **Uninstalled.** Little gain: nothing reused across Aurora clones (second clone 52 min, 49 without a cache). |
| kache | **Not chosen.** Fast second clone (26 min, 49 without a cache), but the first build timed out and a rebuild without changes took 2 min. Not retested since. Linux, macOS, C/C++ and incremental are from its docs. |
| Cargo `build-dir` | **Not safe across clones.** One shared build folder: builds take turns, and a clone reused a stale crate (error E0432). |
| Cargo shared objects | **Watching.** The `-Zshared-object-storage` option. Saves disk only (−9 %), and needs nightly Rust. |
| Forge | **Rejected.** Replaces the build gate instead of working with it. Windows support is experimental; reuse worked in a small test. |
| Relax | **Rejected.** Runs the program directly (JIT) and makes no binaries. Reuse is per package; Windows is untested by its authors. |
| Blaze | **Rejected.** No Windows support. |
| Flint | **Rejected.** Does not build on Windows, and needs nightly Rust. |

## 4. Results

### mbx main of 24 Dec against plain Cargo

Measured on 24 Dec on PC 2, a laptop (Intel i7-10870H, 40 GB RAM, ReFS Dev Drive). mbx is the unchanged main branch at `476479e`, from the day before release 2.6.0, in both columns with `share_workspace_root` on. All three build the same Aurora commit, `fdc789d87`, which has our patch ([#7093](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/7093)); the clone 11 commits newer uses two other commits, also with the patch.

<!-- table:main-vs-cargo -->
| Aurora Viewer, second PC | Plain Cargo | mbx main | mbx main with `shared_incremental_any_path` |
|---|---|---|---|
| **Build a new clone of a built commit** | 620 s (10 min 20 s) | **14.1–14.2 s** (2 runs) | **14.1–15.7 s** (3 runs) |
| First edit in that clone | 68 s | 351 s | **69 s** |
| Later edits, three different files | 43 s, 38 s, 43 s | 50 s, 41 s, 41 s | 55 s, 45 s, 45 s |
| Undo the last of these edits | 42 s | 41 s (2 runs) | 42–45 s (2 runs) |
| Undo all edits | no valid time | 3.5 s | 3.5 s |
| First edit after a commit | 77 s | 67 s | **47 s** |
| **Build a new clone, 11 commits newer** | 660 s (11 min) | **394 s** (6 min 34 s) | **401 s** (6 min 41 s) |
| Very first build, empty cache | 621 s (10 min 21 s) | 688 s (11 min 28 s) | 693–706 s (2 runs, up to 11 min 46 s) |
<!-- /table -->

- **The gain is in new clones.** Clone and first edit together took about 84 s with `shared_incremental_any_path`, 365 s without it and 688 s with plain Cargo.
- **Where mbx is slower:** the first edit in a new clone without the extra setting (about 5 times), most later edits (2 to 12 s), and the very first build (a little).
- **How much slower the very first build is, is still open.** In the table mbx took 67 s more without the extra setting, and 72 and 85 s more with it. On another commit it took 671 and 687 s, and plain Cargo itself took 656 and 690 s in two runs.
- **Later edits in the newer clone** were a few seconds slower too: two edits took 42 to 50 s instead of 38 and 46 s.
- **One run per number** unless the table says more, all on the same day with the same script, so differences of a few seconds are not certain. Plain Cargo had also been measured the night before: 613 s for the clone, 629 s for the first build, 38 to 43 s for later edits. "No valid time" means another program was busy during that step.

**Why the extra setting?** Without it the app comes from the cache without the state that makes small edits fast, so the first edit in a new clone compiles it from scratch. `shared_incremental_any_path` ([#1353](https://github.com/jdx/mr-boxington/pull/1353)) brings that state along: 69 s instead of 351 s.

- **Turn it on together with `share_workspace_root`, once your Aurora has our patch.** Without the patch the app is compiled in every clone anyway, and the first edit is a normal one.
- **It costs little:** the first build took 5 and 18 s more, later edits up to 5 s more, and the cache with two clones grew by 1.3 GB. One run each, two for the first build.

### Compiling the tests and clippy

These are the two slow commands of Aurora's own check (`check.ps1`): `cargo test --workspace --locked --no-run`, then `cargo clippy --workspace --all-targets --locked`. Same laptop, same day and same Aurora commit as above.

<!-- table:tests-clippy -->
| Aurora Viewer, PC 2, one run each | Plain Cargo | mbx main with `shared_incremental_any_path` | |
|---|---|---|---|
| First clone: compile the tests | 712 s | 794 s | +11 % |
| First clone: clippy after that | 357 s | 411 s | +15 % |
| **First clone, both** | 17 min 49 s | 20 min 4 s | **+13 %** |
| Second clone: compile the tests | 710 s | 392 s | −45 % |
| Second clone: clippy after that | 355 s | 205 s | −42 % |
| **Second clone, both** | 17 min 46 s | 9 min 58 s | **−44 %** |
| Compile the tests after an edit | 113–115 s (2 edits) | 117 s | about the same |
<!-- /table -->

- **A second clone needs about 10 minutes instead of 18.** That is less gain than with `cargo build` (14 to 16 s), because the app compiled as tests is not taken from the cache: mbx ties it to its clone.
- **The first clone pays for it:** about 2 minutes more.
- **After an edit** compiling the tests takes about as long as with plain Cargo (not exactly the same edit on both sides). Clippy after an edit is not measured with mbx (plain Cargo: 53 and 54 s).
- **Not measured:** the same without `shared_incremental_any_path`, and the disk space mbx needs for it.

### When a build is killed midway

We ended the whole build by force at three moments, once each, on the same laptop. Then we built that clone again, and new clones of the same commit.

<!-- table:killed-builds -->
| Killed while | Next build in that clone | New clones after that |
|---|---|---|
| the first build stored its state (`shared_incremental_any_path` on) | 371 s | **426 and 403 s** |
| the first build was compiling (option off) | 365 s | **423 and 401 s** |
| a new clone restored that state (option on) | 65 s | 14.6 s |
| *for comparison: nothing killed* | | *14–16 s* |
<!-- /table -->

- **After a killed first build, new clones were slow:** 401 to 426 s instead of 14 to 16 s, with and without the extra option. That is still less than with plain Cargo (620 s), but most of the gain is gone. It did not repair itself in the second new clone.
- **The likely cause, read in mbx's code but not proven by a test:** mbx writes down at the end of a build where to find the results of build scripts, and a kill loses that. Each new clone then runs the build script of `aws-lc-sys` again and gets a library that differs only in the folder names inside it. mbx keeps the first one, does not note where it is, and everything built on the library, the app included, is compiled again. In the case without the option, mbx's log fits this.
- **Slow, not shown to be wrong, and not proven correct either.** Every build after a kill finished without an error, and the viewer started where we tried it (`--version` only). We ran no tests on these builds.
- **A kill while a clone restored its state made nothing slow:** the next build took 65 s, and a new clone after it 15 s. Two of the killed builds left a temporary folder behind.
- **Not tested:** what repairs it, whether it goes away by itself later, and whether older versions of mbx do the same.

### On a Mac

Measured on 24 Dec on a Mac with an Apple M4 and 16 GB (macOS 27.2.1): the same Aurora commit and the same mbx main as above, set up by our script. Two rounds; in round 2 the owner's programs were open, and almost everything was slower.

<p align="center"><picture><source media="(prefers-color-scheme: light)" srcset="images/light/on-a-mac.svg"><img src="images/on-a-mac.svg" alt="Aurora Viewer on a Mac, plain Cargo against mbx: a new clone builds in 4 to 5 seconds instead of 4 min 44 s to 6 min 34 s. The numbers are in the table below." width="900"></picture></p>

<!-- table:mac -->
| Aurora Viewer on a Mac (M4), two rounds | Plain Cargo | mbx, as the script sets it up | mbx with `--fast-first-edit` |
|---|---|---|---|
| **Build a new clone of a built commit** | 284–394 s | **4.2 s** | **4.2–4.5 s** |
| First edit in that clone | 16–22.2 s | 148–165 s | 108–118 s |
| Later edit, file A | 19–22 s | 21.1–24.9 s | 22.4–25.5 s |
| Later edit, file B | 15.5–18.2 s | 16.1–22 s | 17.8–19.2 s |
| Undo the last edit | 14.9–19.4 s | 16–21.8 s | 16.1–18.2 s |
| Commit, then edit | 18.3–21.6 s | 85–105 s | 18.6–22 s |
| Very first build, empty cache | 273–377 s | 299–362 s | 320–327 s |
| **Disk space the new clone takes** | 6.5–6.8 GB | **30–40 MB** | **40 MB** |
<!-- /table -->

- **A new clone is ready in 4 to 5 seconds** instead of 5 to 7 minutes, and takes almost no extra disk space. Both hold with the normal setup, no option needed.
- **The first edit in it is slower than with plain Cargo:** 148 to 165 s, or 108 to 118 s with `--fast-first-edit`, instead of 16 to 22 s. We do not know yet why the option helps less here than on Windows. Clone and first edit together still take 2 to 3 minutes instead of 5 to 7.
- **After a commit the option pays off:** the next edit takes 19 to 22 s, like plain Cargo, instead of 85 to 105 s.
- **So on a Mac** mbx is worth it if you often make new clones or worktrees. If you stay in one clone, it brings little.
- **All Mac numbers here are with our Aurora patch** ([#7093](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/7093), still open). We have not timed a Mac without it; we expect a new clone to be much slower then, because the app has to be compiled again.

### Older results

**The rest of this chapter is older:** PC 1, a desktop (Ryzen 5 5600X), 20 to 24 Dec, except where another PC is named.

### 4.1 Second clone

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#41-second-clone" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="images/light/second-clone.svg"><img src="images/second-clone.svg" alt="Second fresh clone of a built commit: plain Cargo 12 min 26 s; mbx 2.5.1 with the safe Windows setting 11 min 27 s, a test build with the same setting 9 min 3 s to 9 min 33 s; a build with both fixes 8 min 58 s; the same plus a local Aurora change 1 to 2 min; mbx main with Aurora unchanged 8 min 40 s, and with that Aurora change 38 to 43 s, both in testing; the 22 s result is withdrawn" width="860"></picture></a></p>

<!-- table:second-clone -->
| Setup | Second clone | Cached / rebuilt | Can you use it? |
|---|---|---|---|
| Plain Cargo | 746 s (12 min 26 s) | – | yes |
| **mbx 2.5.1, safe Windows setting** (build scripts not cached) | 687 s | 120 / 270 | no longer needed with 2.6.0 |
| The same setting, test build of mbx ([#1319](https://github.com/jdx/mr-boxington/pull/1319)) | 543, 570 and 573 s | 99 / 291 | test build |
| mbx 2.5.1, default settings | 481 s | 56 / 6 | not on Windows ([#1306](https://github.com/jdx/mr-boxington/issues/1306)) |
| mbx with our own versions of both Windows fixes ([our fork](https://github.com/SmurfCat1234/mr-boxington), now retired), Dev Drive | 538 s | 310 / 6 | no, the official fixes replace it |
| The same, clone on a normal NTFS drive | 566 and 632 s | 293 / 23 | no, the same |
| The same on a Dev Drive, plus the first version of our Aurora patch ([#7093](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/7093), open) | 56 and 63 s; 115 and 121 s on a busy PC | 315 / 1 | not yet |
| **mbx's main branch of 22 Dec, Aurora unchanged**, Dev Drive, `share_workspace_root` on | **520 s** (484 s with incremental state shared) | 56 / 6 | **nearly: [our script](#7-install-and-use) installs 2.6.0,** which has these fixes, and turns that setting on with `-FastFirstEdit` |
| The same, clone on a normal NTFS drive | 506 s with incremental state shared; no valid time without | 56 / 6 | yes, the same |
| **mbx's main branch of 22 Dec, plus our Aurora patch**, Dev Drive | **38, 39, 40, 42, 43 and 43 s** | 61 / 1 | not yet, [in testing](#the-road-back-to-22-seconds) |
| The same, clones on a normal NTFS drive | 45, 45 and 48 s; 131 s once | 61 / 1 | not yet |
| ~~mbx 2.5.1 + `share_workspace_root`~~ | ~~21.6 s~~ | ~~60 / 1~~ | **withdrawn**, depended on the bug |
<!-- /table -->

- **Do not read this as a ranking.** The rows come from 20–22 Dec, different Aurora commits (plain Cargo was not run again on the newest one) and different mbx builds, mostly one run each. The step counts are counted differently by different mbx versions.
- **What the 291 rebuilt steps are:** 257 small C files, almost all from aws-lc-sys ([#1307](https://github.com/jdx/mr-boxington/issues/1307)), and 34 Rust crates. The app crate alone takes most of the time.
- **The two fixes alone do not make a visible difference in time.** 538 s is about the same as the fastest run with the safe setting (543 s). What they change is that build-script results can be cached without mixing up clones.
- **The official fixes of 22 Dec alone, without the Aurora change, took 520 s,** about the same as our fork build.

#### The road back to 22 seconds

On 20 Dec a second clone took 21.6 s. It reused 60 of 61 steps, the app included, but only because [#1306](https://github.com/jdx/mr-boxington/issues/1306) let it take files generated for another clone. With the bug fixed, three Aurora crates were compiled again and the time went back to about 9 minutes. We now get those three crates from the cache correctly:

<!-- table:road-back -->
| Step | Second clone | Why |
|---|---|---|
| With the bug, 20 Dec | 21.6 s | the clone used another clone's `locales.rs` and icon path |
| Bug fixed, our own build | 538 s | two build scripts write the clone's folder, so `aurora_i18n`, `aurora_net` and the app compile again |
| Plus our Aurora patch | 56–63 s (115–121 s on a busy PC) | those files are now the same in every clone, so they may be shared |
| The same patch with mbx's main branch | **38–43 s** | 61 of 62 steps come from the cache; only one tiny build script is compiled |
<!-- /table -->

- **Is everything compiled again? No.** Of 62 steps, one is compiled, and it takes 0.6 s. The rest of the time goes into looking up, checking and putting back 1.3 GB of finished files.
- **What is left between 40 and 22 seconds:** Cargo itself reports 22–25 s, against 12 s on 20 Dec, and 17–18 s pass outside Cargo's own clock, against about 10 s then. Nothing is being recompiled in either part, so this looks like overhead. We have not found the cause yet; the Aurora commit and the mbx version differ too. In a later run on 23 Dec, which waited until the disk was idle before each step, two clones with mbx's main branch took **15 and 24 s**. On PC 2 the main branch of 24 Dec took [14 to 16 s](#mbx-main-of-24-dec-against-plain-cargo).
- **The catch is the first edit in such a clone,** because the app came from the cache without the state that makes small edits fast. mbx can carry that state along (`shared_incremental` and `shared_incremental_any_path`), but it has a price:

<!-- table:state-sharing -->
| In a fresh clone (in testing) | State not shared (mbx's default) | State shared |
|---|---|---|
| Second clone (three runs each; the rest: one clone each) | 38–42 s | 39–43 s |
| First edit, in the app | 452 s | **164 s** |
| First edit, in a lower crate (`aurora-net`) | 498 s | **244 s** |
| First edit after reading the build output once (about 20 s more) | 365 s | **91 s** |
| Later edits | **46–53 s** | 56–59 s |
| Extra disk for each later edit | **up to 0.9 GB** (once 2.7 GB) | about 1.5 GB |
<!-- /table -->

- **When was that older way worth it? In Aurora clones that get fewer than about 25 to 30 edits.** The first edit is minutes faster, and each later edit is about 10 s slower. Clone and first edit together took about 3.5 min with it and 8 min without, against 13 min 22 s with plain Cargo on 20 Dec.
- **A second comparison on 23 Dec agrees** (one run each, disk idle before each step): first edit 69 s with sharing and 327 s without, later edits 69 s and 60 s on average, even after about 27 edits. Compare only numbers from the same run.
- **New on 24 Dec: a cheaper way** ([#1353](https://github.com/jdx/mr-boxington/pull/1353), in 2.6.0). `shared_incremental_any_path` now works alone: mbx stores the state once, with the unedited build, and later edits store nothing. In the maintainer's test on Linux with one large generated crate, the first edit in a second clone took 4.0 s instead of 32.3 s, and later edits 3.1 s instead of 2.8 s (one run each). On Aurora, on PC 2, it brought the first edit from 351 to 69 s ([numbers](#mbx-main-of-24-dec-against-plain-cargo)). The table above shows the older way, with both settings on.
- **In smaller projects the older way made edits slower.** These numbers are from before the fixes of 24 Dec, and the ripgrep one came from a bug that is fixed since ([#1345](https://github.com/jdx/mr-boxington/issues/1345)). We have not timed these projects again, nor with `shared_incremental_any_path` alone. In mbx itself and in ruff, sharing made both the first edit (20 against 12 s, 50 against 15 s) and later edits (18 against 9 s, 24 against 14 s) slower, and in ripgrep edits took 3 s instead of 2 s. Two runs each.
- **Settings in this test:** `share_workspace_root` on, build scripts cached, clones on a Dev Drive.
- **On a normal NTFS drive** (cache still on the Dev Drive), state not shared: two clones took 45 s each, the first edit 468 s and later edits 46–47 s. With the state shared it was slower: 131 and 48 s for the clones, 222 s for the first edit and 103–123 s for later ones. One run each.
- **Without our Aurora patch** the same mbx took 520 s for a second clone (8 min 40 s; six steps are compiled again, the app is one of them). Because the app is compiled there, the first edit after it is a normal one: 50 s. So the patch saves about 8 minutes on a clone that is only built or run, but only a little over a minute on a clone that is edited next (clone plus first edit: 493 s against 570 s), unless the incremental state is shared too (3.5 min).
- **What has to happen:** mbx 2.6.0 is out, so that part is done. Now Aurora has to accept the patch ([#7093](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/7093)), and `share_workspace_root` has to be turned on. Do not turn it on with 2.5.1.

### 4.2 Benchmark, 20 Dec

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#42-benchmark-20-dec" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="images/light/final-benchmark.svg"><img src="images/final-benchmark.svg" alt="Benchmark of 20 Dec in five panels: second clone, first build, one-line edit, undo and disk, for plain Cargo, mbx 2.5.1 and mbx 2.5.1 with current Aurora" width="960"></picture></a></p>

One clean run on a quiet PC, every mbx variant starting from an empty cache, Aurora main `9233d08` (for the last column with #6898 and #6940 already merged in), `cargo build -p aurora-viewer --locked` (dev profile). The mbx columns use mbx's default settings, with build scripts cached. We no longer recommend that on Windows with 2.5.1, so use these numbers for the edit loop and not for new clones.

<!-- table:benchmark-20-dec -->
| | Plain Cargo | mbx, Aurora before 21 Dec | mbx, current Aurora ([#6898](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6898), [#6940](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6940)) |
|---|---|---|---|
| First build, empty cache | 690 s | 875 s (+27 %) | 871 s (+26 %) |
| Second fresh clone, same commit | 746 s | 504 s (55 hits / 7 misses) | 481 s (56 / 6) |
| One-line edit, rebuild | 56 s | not measured | 62 s |
| Undo that edit, rebuild | 57 s | not measured | 6.4 s |
| Rebuild, nothing changed | 2.7 s | 11.5 s (one-off) | 3.3 s |
| Disk for two clones' build output, before any edit | 13.2 GB | 10.6 GB | 10.3 GB |
<!-- /table -->

- **A fourth column was removed.** It had `share_workspace_root` on and showed a 21.6 s second clone and 7.1 GB for two clones. Both depended on bug [#1306](https://github.com/jdx/mr-boxington/issues/1306).
- **When the app itself comes from the cache, the first edit after it is slow:** 396 s in that run, because the app arrives without its incremental state. Without our Aurora patch the app is compiled in each clone, so the first edit there is a normal one (50 s on this PC). With the patch the app comes from the cache, and the first edit is fast only with `shared_incremental_any_path` ([numbers](#mbx-main-of-24-dec-against-plain-cargo)).
- **One sample per cell.** Two fully cold plain builds of the same commit differed by 8 %.

### The first build

- **Slow only once:** with an empty cache a full build on PC 1 took between 755 and 875 s with mbx (different settings, mbx builds and Aurora commits), against 690 and 746 s with plain Cargo. The largest gap was one round on 23 Dec, with other programs open: 984 s against 766 s. It compiles everything and stores it as well.
- **In testing, new commits after that were faster than a full plain build.** Each was built in a fresh clone, with an older commit already in the cache:

<!-- table:new-commit -->
| New commit in a fresh clone (in testing) | Sharing of incremental state off | On |
|---|---|---|
| 10 commits newer, same `Cargo.lock` | **468 s (7 min 48 s)** | 565 s |
| 15 commits newer, changed `Cargo.lock` | **540 s (9 min)** | 584 s |
<!-- /table -->

- **What was compiled again:** 11 of the 61 steps mbx looked at in the 468 s run. The app itself is one of them and took 398 of the 468 s.
- **Limits:** one run each, with mbx's main branch and our Aurora patch. The baseline is a full plain build of another Aurora commit (690 s). In a clone that is already built, plain Cargo also compiles only what changed; we did not compare that. We have not measured a new commit with the released 2.5.1 either.
- **A newer mbx main, on PC 2:** the same step (10 Aurora commits newer; our PC 2 tables say 11, because they also count our patch) took 394 s, or 401 s with `shared_incremental_any_path`; plain Cargo took 660 s there. mbx found 50 of 61 steps in its cache ([all steps](#mbx-main-of-24-dec-against-plain-cargo)).
- **One cause we have found on Windows** ([#1344](https://github.com/jdx/mr-boxington/issues/1344), now fixed): when Microsoft's C compiler `cl.exe` is not on `PATH`, mbx looks up the folders in `PATH` about 2,000 times before each C file. Added up over all parallel compiles that was 109 s in one first Aurora build. The maintainer fixed it the same day ([#1347](https://github.com/jdx/mr-boxington/pull/1347), in 2.6.0). In a test there with 52 folders in `PATH`, that lookup took 1.85 ms instead of 56 ms. We timed it on one crate, aws-lc-sys (about 260 C files), with an empty cache on a second PC. These seconds cannot be compared with the rest of this page:

<!-- table:aws-lc-sys -->
| First build of aws-lc-sys (second PC, median of 3) | Plain Cargo | mbx main before the fix | With the fix |
|---|---|---|---|
| 30 folders in `PATH` | 25.3 s | 40.5 s | **36.9 s** |
| 52 folders in `PATH` | 25.8 s | 43.0 s | **37.4 s** |
<!-- /table -->

- **The fix removes about a quarter to a third of the extra time in that crate.** About 12 s are left. Most of that is many small steps for each C file: with mbx's C cache switched off the build took 30.5 s instead of 36.9 s (two runs). Leave the C cache on, because it is what saves these files in later clones. We found no small change that helps. The whole Aurora build has not been timed with and without the fix.
- **How to make the first build hurt less:** build Aurora's main branch once when you do not need the PC, for example overnight, so the slow build is out of the way. Keep the size limit large enough (we use 200 GB on our own PC), or old results are deleted and have to be compiled again.
- **Switching the C cache off (`MBX_CC=0`) is not worth it** (PC 2, mbx main `476479e`, Aurora `fdc789d87`, two runs each): the first build took 676 and 677 s instead of 682 s, but a second clone took 427 and 453 s instead of 14 s.
- **Where the rest of the time goes is only partly known.** In one traced pair of builds, Windows Defender used about 650 seconds of processor time with mbx and 350 without. That could explain a good part of it, but we have not proven it. Leave Defender on.
- **We have not found a setting that makes the empty-cache build as fast as plain Cargo.** Sharing one filled cache between several PCs might avoid it, but we have not tested that.

### The first build after a commit

With the mbx main builds up to 24 Dec, the first build after you commit compiled the whole app again, in a clone that was already built. We found this on 24 Dec and reported it as [#1349](https://github.com/jdx/mr-boxington/issues/1349). Both fixes are in 2.6.0.

<!-- table:commit-laptop -->
| Aurora, one clone (second PC) | mbx | mbx + our fix |
|---|---|---|
| Edit | 41–48 s | 44 s |
| **Commit, then edit** | **368–381 s** | **43–47 s** |
| Next edit | 41 s | 42 s |
| Switch to a version 11 commits newer | 375 s | 353–402 s |
<!-- /table -->

- **Why it happens:** Aurora's build script writes the version (from `git describe`) into a file, so that file changes with every commit. mbx puts the output of build scripts into a folder named after its contents and tells the compiler that name. When the name changes, the compiler throws away all the state it had saved for small edits.
- **Plain Cargo does not have this problem.** In a small test project the same step took 56.9 s with mbx, 5.1 s with our fix and 4.5 s with plain Cargo. In Aurora itself plain Cargo took 77 s for it on PC 2 (one run, measured later; see the end of this list).
- **The fix does not help when you pull many commits.** The last row is no faster with it, and we do not know why yet.
- **Repeated:** three runs of the step after a commit took 368 to 381 s without our fix and 43 to 47 s with it. The table shows the lowest and highest run where there was more than one.
- **Limits:** the table above was measured on PC 2, so do not compare its seconds with PC 1. Its runs used a test build of mbx main, our Aurora patch and `share_workspace_root` on. The small project used mbx's default for that setting. The released 2.5.1 was not tested.
- **The first merged fix did not help Aurora.** [#1352](https://github.com/jdx/mr-boxington/pull/1352) uses the same idea as our fix. To be safe, it kept the slow way for every program with inline assembly, and Aurora's app has two such lines. We reported that as [#1357](https://github.com/jdx/mr-boxington/issues/1357) and tested it on PC 1, while it was in use (one run each):

<!-- table:commit-busy -->
| Aurora, one clone (PC 1, busy) | mbx with only the first merged fix | mbx with our fix |
|---|---|---|
| Edit | 74.5 s | 85.7 s |
| **Commit, then edit** | **501.9 s** | **81.1 s** |
<!-- /table -->

- **In a small test project the first merged fix works** (11.3 s), until the program contains one harmless line of assembly (72.5 s).
- **The second fix is merged** (24 Dec 19:42 UTC): [#1360](https://github.com/jdx/mr-boxington/pull/1360) keeps the state when the assembly cannot read a file. In our test of an early version it worked for Aurora: the build after a commit took 150.7 s, no longer than a normal edit in the same run (175.0 s). The PC was much busier in that run than for the table above, so do not compare the seconds; what counts is that the app no longer compiles from scratch, which took 687 s in the same run. That was one run. The merged version is stricter; the two lines in Aurora's app still qualify.
- **Timed on 24 Dec, one run each (PC 2):** the first edit after a commit took 371 s with a test build of main from before the two fixes, 67 s with the main branch of 24 Dec, and 47 s with `shared_incremental_any_path` as well. Plain Cargo took 77 s.
- **What to do now:** use mbx 2.6.0, which our [install script](#one-command-does-all-the-steps) installs; it has both fixes. Our own version, used in the tables, was only for testing and has weaker safeguards.

### 4.3 Disk space

<!-- table:extra-disk -->
| Extra disk for a second clone, before any edit | Used | Against plain Cargo |
|---|---|---|
| Plain Cargo | 6.6 GB | |
| Safe Windows setting (measured with a test build) | 4.3–4.8 GB | −27 to −35 % |
| **mbx main + our Aurora patch (in testing)** | **0.1–0.3 GB** | **−95 % or more** |
<!-- /table -->

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#43-disk-space" title="Open the website version"><picture><source media="(prefers-color-scheme: light)" srcset="images/light/extra-disk-boxes.svg"><img src="images/extra-disk-boxes.svg" alt="Extra disk for a second clone, drawn to scale with boxes of 0.3 GB: plain Cargo needs 22 boxes (6.6 GB), mbx in testing at most one box (0.1 to 0.3 GB)" width="820"></picture></a></p>

- **Two clones together, in testing: about 8.4 GB instead of 13.2 GB (−36 %).** The first clone takes 8.2 GB, more than plain Cargo, because it also fills the cache.
- **What is not smaller: the sum of the file sizes.** On PC 2 mbx's cache with the build output of two clones came to 15.1 GB (16.4 GB with `shared_incremental_any_path`), two plain `target` folders to 14.8 GB. The saving comes only from files that share the same disk blocks, so it needs a Dev Drive.
- **How the 0.1–0.3 GB were measured (PC 1):** free space on the Dev Drive before and after building five clones (three on it, two on another drive with the cache on the Dev Drive). The source files of a clone, about 3.6 GB, are not included.
- **Editing uses space again:** the first edit in such a clone added 3.6–4 GB, so it then takes about 4 GB. Each later edit added about 1.5 GB with shared incremental state, or usually less than 1 GB without it.
- **With the safe Windows setting we saw little saving:** the first clone took 8.2 GB and each further one 4.3–4.8 GB, so 12.5–13 GB for two against 13.2 GB plain. These runs used a test build that also stores extra data, so the real figure may be a bit lower.
- **More clones may save more:** every clone after the first was 4.3–4.8 GB instead of about 6.6 GB. That is before any edit; the first edit in a clone added about 1.5 GB in the same test.
- **This needs a [Dev Drive](https://learn.microsoft.com/en-us/windows/dev-drive/) on Windows,** where files can share the same disk blocks. If the cache is on a normal NTFS drive, every clone gets full copies. Clones on NTFS still share when the cache is on a Dev Drive.
- **A Dev Drive file grows but does not shrink** when files inside are deleted; `diskpart` › `compact vdisk` gives space back ([details](docs/setup-windows.md)).

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#43-disk-space" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="images/light/disk-history.svg"><img src="images/disk-history.svg" alt="Our own PC: about 1,130 GB of build folders on three drives before; 234 GB on one Dev Drive after; cache 160.5 GiB if every project kept its own vs 16.4 GiB shared" width="860"></picture></a></p>

The chart is a snapshot of our own PC on 19 Dec, not a benchmark: the 1.13 TB built up over weeks of many projects. Most of the drop is our own clean-up: we deleted 102 old build folders on 17–18 Dec. The shared place has a size limit, which should keep it from growing back.

## 5. How we got here

- **Chapter 1, choosing a tool (18 Dec):** we benchmarked sccache, kache and mbx on Aurora and tried four newer tools on Windows; only mbx fit.
- **Chapter 2, the build gate (18–19 Dec):** mbx 2.2.0 cached nothing because Aurora builds through its own `rustc-wrapper`. We asked for two changes, and the maintainer wrote both: mbx [#1241](https://github.com/jdx/mr-boxington/pull/1241) and [#1240](https://github.com/jdx/mr-boxington/pull/1240), released within a day.
- **Chapter 3, the misses (19–20 Dec):** a second clone still rebuilt 10–44 steps. We traced each to one cause. The mbx maintainer fixed six of them from our reports, and we fixed two in Aurora.
- **Chapter 4, the benchmark and two Windows bugs (20–23 Dec):** daily use turned up [#1306](https://github.com/jdx/mr-boxington/issues/1306) and [#1307](https://github.com/jdx/mr-boxington/issues/1307). Both are fixed in mbx 2.6.0. Fixing the first one also showed that our best number, 22 seconds, depended on the bug; without it the same PC took 38 to 43 seconds in testing on 22 Dec.
- **Chapter 5, five ideas (21–23 Dec):** the maintainer built all five. Testing them on Aurora led to three more reports, and a fourth came up on the way; all four are fixed.
- **Chapter 6, five reports in one day (24 Dec):** we found five more things in daily use and testing. The maintainer merged fixes for all five the same day; the last one, for slow builds after a commit, took two tries.
- **Chapter 7, what is left:** mbx 2.6.0 is out. Still open are our patch to Aurora, which waits for review, and timing Aurora again with the released 2.6.0.

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#5-how-we-got-here" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="images/light/how-we-got-here.svg"><img src="images/how-we-got-here.svg" alt="Seven steps from top to bottom: choose a cache tool, get past the build gate, remove the misses, benchmark and two Windows bugs, five ideas for mbx, five reports in one day, what is left. On the left what changed in mbx, on the right Aurora and our tests" width="900"></picture></a></p>

Read it from top to bottom: each grey step led to changes in mbx (left) and to work in Aurora or in our own tests (right). Green is done, yellow is in progress, blue is next on our side, a dashed box was rejected or withdrawn. The chapters below show each step on its own.

### Chapter 1: Choosing a cache tool

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#chapter-1-choosing-a-cache-tool" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="images/light/chapter-1-tools.svg"><img src="images/chapter-1-tools.svg" alt="Eight candidates: sccache little gain, kache faster second clone but slow no-change rebuilds, mbx chosen, Forge Relax Blaze Flint rejected, Cargo shared storage watched; installing mbx led to doctor and Scoop fixes and a WinGet package" width="900"></picture></a></p>

Every task got its own fresh clone, and each one rebuilt Aurora's ~1,060 build steps; build folders had grown to about 1.13 TB. On 18 Dec we benchmarked [sccache](https://github.com/mozilla/sccache), [kache](https://github.com/kunobi-ninja/kache) and mbx 2.2.0 on Aurora, tried [Forge](https://github.com/0xtlt/forge), [Relax](https://github.com/makepad/relax), [Blaze](https://github.com/indexable-inc/blaze) and [Flint](https://github.com/Ataraxy-Labs/flint) on Windows, and measured Cargo's nightly shared object storage (Windows data prepared for [cargo#17453](https://github.com/rust-lang/cargo/issues/17453), not posted). mbx was the only option that looked right. Installing it turned up two small problems we reported with fixes: `mbx doctor` claimed hard links on NTFS ([discussion #1226](https://github.com/jdx/mr-boxington/discussions/1226) → [#1231](https://github.com/jdx/mr-boxington/pull/1231)) and the docs missed Scoop ([discussion #1227](https://github.com/jdx/mr-boxington/discussions/1227) → [#1228](https://github.com/jdx/mr-boxington/pull/1228)), both ✅ in [v2.3.0](https://github.com/jdx/mr-boxington/releases/tag/v2.3.0). A WinGet package ([winget-pkgs#510776](https://github.com/microsoft/winget-pkgs/pull/510776)) has passed its checks and waits for a moderator; it is still at the old version 2.2.0.

### Chapter 2: Making mbx cache inside Aurora's build gate

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#chapter-2-making-mbx-cache-inside-auroras-build-gate" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="images/light/chapter-2-gate.svg"><img src="images/chapter-2-gate.svg" alt="mbx 2.2.0 cached nothing because Aurora's gate is a rustc wrapper; discussion #1239 led to #1241 and #1240, both released in v2.4.0; run 4 gave the first hits" width="900"></picture></a></p>

mbx 2.2.0 cached nothing for Aurora: Aurora builds through its own `rustc-wrapper` (the "build gate"), and mbx stepped aside for any existing wrapper. We described it, with a local workaround and measurements, in [discussion #1239](https://github.com/jdx/mr-boxington/discussions/1239). The maintainer wrote two pull requests from it: [#1241](https://github.com/jdx/mr-boxington/pull/1241) (cache inside a project's own wrapper, setting `wrap_existing_wrapper`) and [#1240](https://github.com/jdx/mr-boxington/pull/1240) (accept `/EXPORT:` link flags, so the viewer exe can be cached), both ✅ in [v2.4.0](https://github.com/jdx/mr-boxington/releases/tag/v2.4.0) within a day. Our run 4 then got the first cache hits for Aurora: 14 cached, 10 rebuilt in a second clone.

### Chapter 3: Removing the misses between clones

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#chapter-3-removing-the-misses-between-clones" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="images/light/chapter-3-misses.svg"><img src="images/chapter-3-misses.svg" alt="A second clone still rebuilt 10 to 44 steps; six fixes in mbx released in v2.5.0 and two Aurora pull requests merged; the benchmark of 20 Dec followed" width="900"></picture></a></p>

A second clone still rebuilt 10–44 steps, because things that differ between clones (folder paths, timestamps, git files) got into the cache keys. We tracked each miss to one cause and sent each mbx cause as its own discussion, five of the six with a working fix; the maintainer merged versions of their own within a day:

- Fix 1, MSVC objects and archives: [discussion #1254](https://github.com/jdx/mr-boxington/discussions/1254) → [#1260](https://github.com/jdx/mr-boxington/pull/1260), [#1266](https://github.com/jdx/mr-boxington/pull/1266), edge cases [#1289](https://github.com/jdx/mr-boxington/pull/1289)
- Fix 2, find `cl.exe` from a plain terminal: [#1255](https://github.com/jdx/mr-boxington/discussions/1255) → [#1262](https://github.com/jdx/mr-boxington/pull/1262)
- Fix 3, the app icon resource: [#1256](https://github.com/jdx/mr-boxington/discussions/1256) → [#1259](https://github.com/jdx/mr-boxington/pull/1259)
- Fix 4, git's log file in `aurora-version`: [#1257](https://github.com/jdx/mr-boxington/discussions/1257) → [#1270](https://github.com/jdx/mr-boxington/pull/1270)
- Fix 5, the clone path in C++ objects: [#1258](https://github.com/jdx/mr-boxington/discussions/1258) → [#1261](https://github.com/jdx/mr-boxington/pull/1261)
- Fix 7, incremental builds at opt-level 1: [#1251](https://github.com/jdx/mr-boxington/discussions/1251) → [#1253](https://github.com/jdx/mr-boxington/pull/1253)

All six are released in [v2.5.0](https://github.com/jdx/mr-boxington/releases/tag/v2.5.0). The two remaining causes were in Aurora itself, which baked its source folder into the code; we opened [#6898](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6898) (shader folder, fix 6) and [#6940](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6940) (skin and Blender add-on folders, fix 8). An Aurora maintainer reviewed both ("ready to merge") and ✅ merged them into Aurora main on 21 Dec. With everything applied and `share_workspace_root` on, we measured a second clone at 22 s on 20 Dec. That number did not survive: see [chapter 4](#chapter-4-the-benchmark-and-two-windows-bugs). A follow-up for clones inside other clones, Aurora [#6988](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6988), is open and waits for a review slot; it does not change build times.

### Chapter 4: The benchmark, and two Windows bugs

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#chapter-4-the-benchmark-and-two-windows-bugs" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="images/light/chapter-4-after.svg"><img src="images/chapter-4-after.svg" alt="After the benchmark of 20 Dec: the 22 s result is withdrawn, 9 to 11.5 min today and 38 to 43 s in testing; wrong file restored (1306) fixed in 1320 and 1333 and checked; aws-lc-sys (1307) fixed in 1327 and checked; Linux needs no fix; all three fixes are released in mbx 2.6.0" width="900"></picture></a></p>

- **A clone compiled another clone's file ([#1306](https://github.com/jdx/mr-boxington/issues/1306)).** Aurora builds started to use a `locales.rs` generated for a different clone, and broke once that clone was deleted. We turned build-script caching and `share_workspace_root` off and removed 80 bad cache entries on our PC. The maintainer fixed it in [#1320](https://github.com/jdx/mr-boxington/pull/1320).
- **Short folder names were left over.** Testing [#1320](https://github.com/jdx/mr-boxington/pull/1320) showed that a second clone could still be given the first clone's aws-lc-sys folder on drives that keep Windows' old short names (`MYPROJ~1`). Fixed in [#1333](https://github.com/jdx/mr-boxington/pull/1333). We then built a small aws-lc-sys project with mbx's main branch on two drives, 19 builds, also after deleting the first clone: every path was right. A second clone took 5 to 8 seconds instead of 61 to 64.
- **aws-lc-sys never hit the cache ([#1307](https://github.com/jdx/mr-boxington/issues/1307)).** Its 256 C files were compiled again on every build, because its build script uses the short folder names and the compiler reports the long ones. Fixed in [#1327](https://github.com/jdx/mr-boxington/pull/1327): 258 misses became 2 in the maintainer's test. With our own earlier fix, an Aurora second clone went from 257 C misses to 0 ([results](https://github.com/jdx/mr-boxington/issues/1307#issuecomment-7920770154)).
- **The 22 seconds were the bug.** With [#1306](https://github.com/jdx/mr-boxington/issues/1306) fixed, two Aurora build scripts correctly run again in each clone, because they write the clone's folder into their output: `aurora-i18n` (the list of translation files) and `aurora-viewer` (the path of the app icon). So `aurora_i18n`, `aurora_net` and `aurora_viewer`, the biggest crate, compile again too, and a second clone took about 9 minutes with our own build of the fix. On 20 Dec it took 22 seconds because mbx had handed over the other clone's version of those files. We had not noticed, because both clones were of the same commit and the result ran fine. With the official fixes and a small change to Aurora, the honest number on that PC was 38 to 43 seconds on 22 Dec ([the road back to 22 seconds](#the-road-back-to-22-seconds)).
- **Aurora's C++ part needed no extra fix on Linux.** The whole Aurora build was not timed there, but this part is reused across clones with GCC in WSL ([Linux section](#7-install-and-use)). A Mac needed none either: a new clone builds there in [4 to 5 seconds](#on-a-mac).
- **Random compiler crashes** on PC 1 come from its hardware, not from mbx. Long builds run through a small wrapper that starts them once more after such a crash.

We had also written fixes for both bugs in [our fork](https://github.com/SmurfCat1234/mr-boxington). The maintainer's versions now cover both, so ours are retired. All of it is in [2.6.0](https://github.com/jdx/mr-boxington/releases/tag/v2.6.0).

Aurora [#6879](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6879) (dev profile `lto = "off"`, by another contributor; we posted a Windows test: one-line edit 139–152 s → 42 s) was merged on 21 Dec. It makes the dev build of the viewer itself 5–7 % slower to run, according to measurements in that pull request.

### Chapter 5: Five ideas for mbx, and what testing them found

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#chapter-5-five-ideas-for-mbx-and-what-testing-them-found" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="images/light/chapter-5-fixes.svg"><img src="images/chapter-5-fixes.svg" alt="One row per report. 1305 to 1316 merged; 1303 to 1321 merged, no gain on Aurora yet; 1299 to 1312 merged and works; 1300 to 1314 merged, then 1339 fixed in 1340, with the follow-up 1341 merged; 1304 to 1319 merged, then 1330 fixed in 1331, then 1334 fixed in 1337; 1335 to 1336 merged" width="900"></picture></a></p>

The mbx maintainer (jdx) built all five within two days, from our descriptions and tests: everyone can send reports to mbx, but only its collaborators can open pull requests. We then tried each one on Aurora:

- **A hint in `mbx explain`** ([#1305](https://github.com/jdx/mr-boxington/issues/1305) → [#1316](https://github.com/jdx/mr-boxington/pull/1316)): it now says when `share_workspace_root` would turn C++ misses into hits.
- **Two clones built at once** ([#1303](https://github.com/jdx/mr-boxington/discussions/1303) → [#1321](https://github.com/jdx/mr-boxington/pull/1321)): with mbx's default settings nothing changed on Aurora (773 and 799 s; 14 of 15 steps still compiled in both clones). With a non-default setting, six library crates were compiled once instead of twice, but the total time barely changed (748 to 805 s), because the app is still compiled in both.
- **Measuring compiler memory** ([#1299](https://github.com/jdx/mr-boxington/discussions/1299) → [#1312](https://github.com/jdx/mr-boxington/pull/1312)): works. Once mbx had measured the app's release build (about 15 GB), it started three at a time and held the fourth back until there was room.
- **Noticing low memory** ([#1300](https://github.com/jdx/mr-boxington/discussions/1300) → [#1314](https://github.com/jdx/mr-boxington/pull/1314)): not enough for the very first builds. Four first release builds were all let in, and free memory fell to 0.14 GB ([#1339](https://github.com/jdx/mr-boxington/issues/1339)). Fixed in [#1340](https://github.com/jdx/mr-boxington/pull/1340), merged 23 Dec 04:55 UTC: it raises the first guess and lets one build link a new program first while the others wait. A follow-up, [#1341](https://github.com/jdx/mr-boxington/pull/1341), merged 23 Dec 13:31 UTC, closes gaps found in review: a failed compile no longer counts as the first measurement, and libraries get their own history. We have not tested either on Windows yet.
- **Carrying incremental state to the next clone** ([#1304](https://github.com/jdx/mr-boxington/discussions/1304) → [#1319](https://github.com/jdx/mr-boxington/pull/1319)), so that the first edit there is fast: no gain on Aurora at first, still 430–452 s. We found two causes, [#1330](https://github.com/jdx/mr-boxington/issues/1330) (fixed in [#1331](https://github.com/jdx/mr-boxington/pull/1331)) and [#1334](https://github.com/jdx/mr-boxington/issues/1334) (fixed in [#1337](https://github.com/jdx/mr-boxington/pull/1337), merged 23 Dec 04:13 UTC). With both fixed in our own test build, the first edit took 140 and 179 s (two runs) instead of 457 s ([details](#63-what-we-are-testing)).
- **Found on the way:** running mbx's own Windows tests with a release build replaced our real `cargo` command ([#1335](https://github.com/jdx/mr-boxington/issues/1335), fixed in [#1336](https://github.com/jdx/mr-boxington/pull/1336)). This only affects people who develop mbx.

### Chapter 6: Five reports in one day

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#chapter-6-five-reports-in-one-day" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="images/light/chapter-6-reports.svg"><img src="images/chapter-6-reports.svg" alt="One row per report of 24 Dec. 1344 to 1347 merged and tested; 1345 to 1346 merged; 1348 to 1350 merged; 1349 to 1352 merged, tested: no help for Aurora, 1357, second fix 1360 merged; 1351 to 1353 merged and tested" width="900"></picture></a></p>

All of this happened on 24 Dec (UTC). The fixes are in [2.6.0](https://github.com/jdx/mr-boxington/releases/tag/v2.6.0), released on 26 Dec at 00:38 UTC (still 25 Dec in Pacific time).

- **Extra work before every C file** ([#1344](https://github.com/jdx/mr-boxington/issues/1344) → [#1347](https://github.com/jdx/mr-boxington/pull/1347)): merged. In our test the first build of one C-heavy crate went from 40.5 to 36.9 s; plain Cargo took 25.3 s ([numbers](#the-first-build)).
- **Slower edits with `shared_incremental`** ([#1345](https://github.com/jdx/mr-boxington/issues/1345) → [#1346](https://github.com/jdx/mr-boxington/pull/1346)): merged. It only matters with that optional setting on. We found it while timing ripgrep.
- **Builds that stood still during the clean-up** ([#1348](https://github.com/jdx/mr-boxington/issues/1348) → [#1350](https://github.com/jdx/mr-boxington/pull/1350)): merged. One of our large builds on Windows had waited about 10 minutes.
- **The first build after a commit** ([#1349](https://github.com/jdx/mr-boxington/issues/1349) → [#1352](https://github.com/jdx/mr-boxington/pull/1352)): merged, but it did not help Aurora: 501.9 s in our test. We reported why in [#1357](https://github.com/jdx/mr-boxington/issues/1357). The second fix, [#1360](https://github.com/jdx/mr-boxington/pull/1360), was merged at 19:42 and works on Aurora: on PC 2 the first edit after a commit took 67 s instead of 371 s. The 501.9 s above are from PC 1, so do not compare them with these ([numbers](#the-first-build-after-a-commit)).
- **Faster first edits in a new clone** ([#1351](https://github.com/jdx/mr-boxington/discussions/1351) → [#1353](https://github.com/jdx/mr-boxington/pull/1353)): merged, as the optional setting `shared_incremental_any_path`. In the maintainer's Linux test the first edit took 4.0 s instead of 32.3 s; in ours on Aurora 69 s instead of 351 s.

### Chapter 7: What is left

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#chapter-7-what-is-left" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="images/light/chapter-7-left.svg"><img src="images/chapter-7-left.svg" alt="In mbx: release 2.6.0 is out, with 1360 and 1353. On our side: the installer takes the release again, time Aurora again with 2.6.0, our patch that removes clone paths from two Aurora build scripts is open as 7093. Elsewhere: WinGet package, Aurora 6988; a Mac is timed, Linux is not planned for now" width="900"></picture></a></p>

| What | Who | State |
|---|---|---|
| Release mbx 2.6.0 ([#1310](https://github.com/jdx/mr-boxington/pull/1310)) | mbx maintainer | ✅ released on 25 Dec ([notes](https://github.com/jdx/mr-boxington/releases/tag/v2.6.0)) |
| Faster first edit in a fresh clone, with `shared_incremental` turned on ([#1337](https://github.com/jdx/mr-boxington/pull/1337)) | mbx maintainer | ✅ released in v2.6.0 |
| Faster first edit in a fresh clone with little cost for later edits ([#1351](https://github.com/jdx/mr-boxington/discussions/1351), [#1353](https://github.com/jdx/mr-boxington/pull/1353)) | mbx maintainer | ✅ released in v2.6.0; optional setting `shared_incremental_any_path`; on Aurora [69 s instead of 351 s](#mbx-main-of-24-dec-against-plain-cargo) |
| Fast first edit in a fresh clone with only `share_workspace_root` on, without `shared_incremental_any_path` | open | ⏳ still slow (351 s): the app comes from the cache without its incremental state |
| Memory of first-time release builds ([#1340](https://github.com/jdx/mr-boxington/pull/1340), for [#1339](https://github.com/jdx/mr-boxington/issues/1339)) | mbx maintainer | ✅ released in v2.6.0, with the follow-up [#1341](https://github.com/jdx/mr-boxington/pull/1341) |
| Installer: from mbx main to the release 2.6.0 | nobody, the script does it by itself | ✅ the same command now installs the release |
| Time Aurora with the official fixes | us | ✅ second clone [14 to 16 s](#mbx-main-of-24-dec-against-plain-cargo) with our Aurora patch (PC 2, main of 24 Dec); next: the released 2.6.0 |
| Aurora build scripts without clone paths, the patch behind the fast second clone | Aurora review | ⏳ open as [#7093](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/7093) since 23 Dec, waits for a review slot |
| Clones inside other clones (Aurora [#6988](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6988)) | us, then Aurora review | ⏳ open, waits for a review slot; does not change build times |
| WinGet package ([#510776](https://github.com/microsoft/winget-pkgs/pull/510776)) | WinGet moderators | ⏳ validation passed, waiting for a moderator |
| Repeated `PATH` lookups before every C file on Windows ([#1344](https://github.com/jdx/mr-boxington/issues/1344)) | mbx maintainer | ✅ released in v2.6.0 ([#1347](https://github.com/jdx/mr-boxington/pull/1347)); in our test 4 to 6 s faster on a C-heavy crate |
| Edits got slower with `shared_incremental` on, in a crate that mbx cannot cache ([#1345](https://github.com/jdx/mr-boxington/issues/1345)) | mbx maintainer | ✅ released in v2.6.0 ([#1346](https://github.com/jdx/mr-boxington/pull/1346)); ripgrep took 3.1 s instead of 1.6 s before it, not timed again yet |
| Builds on Windows wait for mbx's automatic clean-up ([#1348](https://github.com/jdx/mr-boxington/issues/1348)) | mbx maintainer | ✅ released in v2.6.0 ([#1350](https://github.com/jdx/mr-boxington/pull/1350)) |
| First build after a commit compiles the app from scratch ([#1349](https://github.com/jdx/mr-boxington/issues/1349), [#1357](https://github.com/jdx/mr-boxington/issues/1357)) | mbx maintainer | ✅ released in v2.6.0 ([#1352](https://github.com/jdx/mr-boxington/pull/1352), and [#1360](https://github.com/jdx/mr-boxington/pull/1360) for programs like Aurora's); [works on Aurora](#the-first-build-after-a-commit): 67 s with the main of 24 Dec and 47 s with `shared_incremental_any_path` as well, instead of 371 s (PC 2, `share_workspace_root` on) |
| Time a full Aurora build on macOS and Linux | us | macOS: ✅ [timed](#on-a-mac); Linux: not timed and not planned for now, only Aurora's C++ part was checked (in WSL2) |

Every item with its cause and follow-up: [docs/timeline.md](docs/timeline.md).

## 6. Status today

**Following along?** The [live tracker](https://smurfcat1234.github.io/aurora-mbx-build-cache/docs/tracker.html) on the website shows the open issues, pull requests and newest discussions of mbx, read from GitHub when you open it.

- **Works today** with the official release [2.6.0](https://github.com/jdx/mr-boxington/releases/tag/v2.6.0): caching inside Aurora's build gate, dependencies reused in new clones, build scripts cached on Windows without mixing up clones, undo in seconds when you go back to a state that was already built and stored, incremental builds.
- **Our install script installs that release.** If it built mbx's main branch for you before, run it once more and it changes to the release. [Which mbx you get](#which-mbx-you-get).
- **If you stay on 2.5.1 on Windows, set `build_script_execution = false`** and leave `share_workspace_root` off. Better: update to 2.6.0, where neither is needed.
- **Every bug we reported up to 24 Dec is fixed in 2.6.0.** One we reported on 25 Dec is fixed too, but only after that release ([below](#62-known-problems)). The last of those fixes, [#1360](https://github.com/jdx/mr-boxington/pull/1360), was merged on 24 Dec: it is for slow first builds after a commit, and it works on Aurora ([numbers](#the-first-build-after-a-commit)).
- **In testing:** with those fixes, two optional settings and a small patch to Aurora ([#7093](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/7093), open), a second clone takes [14 to 16 seconds instead of 10 min 20 s](#mbx-main-of-24-dec-against-plain-cargo). Without the patch it took 520 seconds with the main branch of 22 Dec, on another PC.
- **On 24 Dec** we reported five more things, and the maintainer merged fixes for all of them the same day. [What they were](#chapter-6-five-reports-in-one-day).
- **Next on our side:** get that patch through Aurora's review, test the likely cause of slow clones [after a killed first build](#when-a-build-is-killed-midway), repeat single runs, and measure everything again with the released 2.6.0. Until then no number here is from 2.6.0 itself.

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

**After you update from 2.5.1 to 2.6.0,** the first build in each clone takes longer: every build script runs once more, and some other steps miss the cache once too. That is expected. If you had set `MBX_GC_AUTO=0`, you can remove it. The [release notes](https://github.com/jdx/mr-boxington/releases/tag/v2.6.0) list everything, including what to know when several mbx versions share one cache.

### 6.2 Known problems

**On Windows, Microsoft Defender may block mbx, a build of your own or a release.** On 24 Dec it blocked two of our own builds on PC 1, one of them the unchanged official main at `476479e`, shortly after they were installed. It named them `Trojan:Win32/Bearfoos.A!ml`; the ending `!ml` means that a machine-learning model flagged it. Two later builds of the same commit, installed on the same PC that afternoon, were not blocked; the last one had been installed for 18 hours without an alert when we looked on 25 Dec. So builds of one commit can be judged differently, and an alert can still come later.

- **It is not new, and not only for self-built files.** In October another user got the same alert with release 1.27.0; 1.28.0 was quiet for them ([#850](https://github.com/jdx/mr-boxington/issues/850)). The maintainer saw it early in December with 3 of 18 unsigned builds of their own ([#1095](https://github.com/jdx/mr-boxington/pull/1095)).
- **The cause is not known.** The files are new and not signed, releases included. Two manual scans of the `476479e` build, made before it was installed, had found nothing. Not every self-built mbx is blocked: several other builds of ours were never flagged on the same PC, and one of the two blocked builds ran on PC 2 for about 20 hours without an alert. None of this proves that the alert is wrong.
- **If it happens to you:** leave the files blocked. If you built it yourself, take the ready-made release instead: run our command ([here](#one-command-does-all-the-steps)). If the blocked mbx came from `cargo install`, first run `cargo uninstall mbx`, because the script does not replace a broken one there.
- **A release** is a ready-made download. Taking it probably lowers the risk, but does not remove it. Defender never flagged 2.5.1 on PC 1; 2.6.0 is new, and we have no experience with it yet.

**Older mbx, up to 2.5.1, can restore another clone's generated files on Windows ([#1306](https://github.com/jdx/mr-boxington/issues/1306)).**

- **What happens:** Aurora's `aurora-i18n` build script writes file paths with doubled backslashes. mbx 2.5.1 only looks for the normal spelling, does not notice that the file belongs to one clone, and gives it to others. Those then compile the first clone's translation files: silently while it exists, with 17 errors once it is deleted. It can happen with `share_workspace_root` on or off.
- **What to do:** update to 2.6.0, which has the fix; our [install script](#one-command-does-all-the-steps) does that. Or, if you stay on 2.5.1: `mbx settings set build_script_execution false`, and leave `share_workspace_root` off. Either way, run `mbx clean` once in every clone you built with an older mbx, because a clone that already has wrong files keeps them. `mbx clean` removes that clone's build output and keeps the shared cache.
- **Linux and macOS** should not be affected, because their paths have no backslashes (by reasoning, not tested).

**aws-lc-sys's 256 C files never hit the cache on Windows with 2.5.1 ([#1307](https://github.com/jdx/mr-boxington/issues/1307)).** This costs time but never gives a wrong result. Fixed in 2.6.0.

**Up to 2.5.1, on Windows a build can stand still while mbx cleans up its cache.** When the clean-up (`mbx gc`) starts by itself during a build, Cargo waits until it has finished; in one of our large builds that took about 10 minutes. The build then goes on normally. Reported as [#1348](https://github.com/jdx/mr-boxington/issues/1348) and fixed in 2.6.0 ([#1350](https://github.com/jdx/mr-boxington/pull/1350)). If you stay on 2.5.1, you can avoid it: set the environment variable `MBX_GC_AUTO=0`, and then run `mbx gc` yourself now and then, because the cache is no longer cleaned up by itself.

**With 2.5.1 or an older main build, the first build after a commit can be slow in Aurora:** about 6 minutes instead of 41 s in our test of main (2.5.1 itself was not tested). Fixed in 2.6.0 ([#1349](https://github.com/jdx/mr-boxington/issues/1349) → [#1352](https://github.com/jdx/mr-boxington/pull/1352), [#1357](https://github.com/jdx/mr-boxington/issues/1357) → [#1360](https://github.com/jdx/mr-boxington/pull/1360)). To get the fix, run our [install script](#one-command-does-all-the-steps) again. [Numbers and cause](#the-first-build-after-a-commit).

**After a very first build that was killed, new clones can be slow:** about 7 minutes instead of 14 to 16 s in two tests with the main branch of 24 Dec. We have not tested this with 2.6.0. We found no wrong result, but we did not run tests on those builds. We have a likely cause, but no tested remedy yet ([details](#when-a-build-is-killed-midway)). So let the first build of a commit finish.

**Up to 2.5.1, `mbx gc` may keep build output of deleted clones** when the cache is on another drive than the clone, which is the normal case with a Dev Drive. Run `mbx clean` before you delete a clone. Fixed in 2.6.0 ([#1326](https://github.com/jdx/mr-boxington/pull/1326), reported by someone else), but only for clones that were built at least once with 2.6.0.

**On Windows, `mbx run` reports success for some failed programs:** when the program ends with an exit code like 256, it returns 0 ([#1386](https://github.com/jdx/mr-boxington/issues/1386)). We saw it with `mbx run`; `cargo build` errors and normal test failures are reported correctly. We reported it on 25 Dec, and the maintainer fixed it within the hour ([#1387](https://github.com/jdx/mr-boxington/pull/1387)). The fix is not in 2.6.0; it should come with 2.6.1 ([#1388](https://github.com/jdx/mr-boxington/pull/1388)).

### 6.3 What we are testing

These are experiments with mbx builds from before 2.6.0 and with our Aurora patch, one to three runs each. They show where the time goes; do not plan with them.

- **A second clone in seconds:** mbx (main of 22 to 24 Dec) plus a small change to `aurora-i18n` and `aurora-viewer` that makes their output the same in every clone. Numbers, limits and what is left: [the road back to 22 seconds](#the-road-back-to-22-seconds). The newest comparison is [here](#mbx-main-of-24-dec-against-plain-cargo).
- **Carrying the incremental state along, the older way,** makes the first edit in such a clone faster: 452 to 562 s without it, 140–179 s in earlier test builds, 164 s with the official fixes (69 against 327 s in a later comparison). In return every later edit is slower (about 10 s in the PC 1 tests of 22 and 23 Dec, 14–18 s in an earlier test) and stores about 1.5 GB, so it only pays off in clones with few edits, and not in smaller projects ([numbers](#the-road-back-to-22-seconds)).
- **Reading the restored files first** cut that first edit from 179 to 65 s in one run and from 164 to 91 s in another, so much of the wait is the disk or the virus scanner.
- **Next:** everything again with the released mbx 2.6.0.

## 7. Install and use

**In one sentence:** run the command below once, open a new terminal, and keep building exactly as before. Nothing in Aurora has to change.

| | Windows 11 | Linux | macOS |
|---|---|---|---|
| Official installers (they give you a release; packages can lag behind a new one) | `scoop install mr-boxington` | `cargo install mbx --locked` | `cargo install mbx --locked` |
| Prebuilt download | x86_64 + ARM64 `.zip` | x86_64 + ARM64, glibc or static musl | Apple Silicon only (Intel: use cargo) |
| Disk saving | one-time setup: a [Dev Drive](https://learn.microsoft.com/en-us/windows/dev-drive/) (step 3 below) | built in on btrfs, XFS and ZFS; little on ext4 ([what helps](docs/setup-linux.md)) | built in (APFS) |
| Settings Aurora needs | 1, plus where the cache goes (2 with 2.5.1) | 1 | 1 |
| Tested by us with Aurora | yes, almost every number in this report | one check (C++ part, in WSL) | yes, [timed on an M4](#on-a-mac) |

### One command does all the steps

The command downloads the newest official mbx release and sets it up. You need [Rust](https://rustup.rs) to build anything with it (if you build Aurora, you have it). [Which mbx you get](#which-mbx-you-get).

**Already using an older mbx? Update it:** 2.6.0 also fixes security problems, see the [release notes](https://github.com/jdx/mr-boxington/releases/tag/v2.6.0).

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

#### Which case are you?

| Your computer | What the command does |
|---|---|
| No mbx yet | Downloads the newest official release and sets everything up |
| Installed by this script, also mbx main | Changes it to the newest release. If that does not start, you keep the one you had |
| From `cargo install` | Updates it with `cargo install`, which takes several minutes |
| From Scoop, mise, WinGet, Nix or elsewhere | Does not replace it, and tells you how to update it. An older one from Scoop is updated to the newest release with Scoop |
| A newer version, or one you built yourself | Leaves the program alone and only checks the setup |
| mbx with your own settings | Copies your settings file first. **Changes only what Aurora cannot do without,** and tells you what it was. Everything else you set stays |

- **What it always sets:** `wrap_existing_wrapper = true`, because without it Aurora builds are not cached at all. On Windows, with a release before 2.6.0, also `build_script_execution = false` and `share_workspace_root` off, because otherwise a clone can get files that belong to another clone ([#1306](https://github.com/jdx/mr-boxington/issues/1306)).
- **What it leaves as you set it:** the cache folder, the size budget, how long old builds are kept, and every other setting, unless you choose an option that changes them (the [btrfs volume](#linux-on-ext4-a-btrfs-volume), the [fast first edit](#fast-first-edits-in-new-clones), or all of our settings, below). It lists where yours differ, and warns if the budget is too small for Aurora.
- **Want your old settings back?** Add `-RestoreSettings` (Windows) or `--restore-settings` (Linux, macOS). It puts back the copy from before the last change and does nothing else.
- **Want all of our settings?** Add `-UseOurSettings` or `--use-our-settings`.
- **Want to stay on your version?** Add `-KeepVersion` or `--keep-version`. That also turns automatic updates off.
- **When the script moves you from 2.5.1 to 2.6.0,** it removes `build_script_execution = false` again, because the fix is in there.

#### Fast first edits in new clones

**Optional: `-FastFirstEdit` (Windows) or `--fast-first-edit` (Linux, macOS).** It turns on `share_workspace_root` and `shared_incremental_any_path`. With our [Aurora patch](#the-road-back-to-22-seconds), the first edit in a new clone then takes 69 s instead of 351 s on Windows ([numbers](#mbx-main-of-24-dec-against-plain-cargo)). On a Mac it helps less with that edit (108 to 118 s instead of 148 to 165 s; plain Cargo 16 to 22 s), but it makes the first edit after a commit as fast as with plain Cargo ([numbers](#on-a-mac)). It stays optional, because it brings little without the patch and takes more cache space.

- **Without the patch it brings nothing yet.** Today's Aurora compiles the app in each new clone, and the first edit after that took 50 s without this setting (measured on PC 1, so do not compare it with the seconds above, which are from other computers). So the script leaves it off unless you ask.
- **What it costs:** more cache space for each commit you build (1.3 GB in our test), a slightly slower first build (5 to 18 s more), and slightly slower later edits (up to 5 s more). Some smaller projects got slower edits with an older form of this sharing.
- **What it needs:** mbx 2.6.0, and Rust 1.100 or later. The script checks both.

#### Linux on ext4: a btrfs volume

On ext4 files cannot share blocks, so each clone takes nearly the full space. **`--btrfs-volume`** (or `--btrfs-volume=100G`) puts mbx's cache on a btrfs volume inside one file, the Linux counterpart of the Dev Drive.

- It needs systemd, your `sudo` password and `btrfs-progs`. It adds one systemd unit of its own (`/etc/fstab` is not touched) and undoes its steps if one fails. Without a size it needs 40 GiB free.
- On an ext4 computer with 40 GiB free and no mbx cache, the script asks by itself (Enter means no; `--no-btrfs-volume` never asks).
- Builds start from an empty cache there. The file reserves no space: a full disk makes builds fail, and can turn the volume read-only until it is mounted again.
- To remove it, first run `mbx clean --under <folder with your clones>`; otherwise their `target` links point to nothing and builds fail. Then `--remove-btrfs-volume` deletes the volume with everything in it and unsets the two settings made for it (`cache_dir` and the size budget); earlier values are not put back. [Everything it does](docs/setup-linux.md).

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

**They only install releases.** If you still have an mbx main that this script built, the daily check changes it to 2.6.0 once that release is 3 days old. Run the command again if you want it now.

mbx has no update function of its own, so the script offers one. It asks **"Keep mbx up to date automatically?"** each time you run it, until you say yes. If you say no, it sets up no updates.

- **What it does:** once a day it looks for a new official mbx release and installs it, checked against `SHA256SUMS`.
- **It waits 3 days after a release,** so that a bad one can be noticed first. You can always get the newest one at once by running the command above.
- **It never gets in the way:** nothing is swapped while a build runs, and if the new version does not start or cannot read your settings, the old one comes back.
- **It never jumps to a new major version** (2.x to 3.x) by itself. That may change how mbx behaves, so it is your decision.
- **It runs a small script stored on your computer,** not code from this website. What it did is in `update.log` next to it (`%LOCALAPPDATA%\mbx-setup` on Windows, `~/.local/share/mbx-setup` on Linux and macOS).
- **Change your mind:** `-AutoUpdate` turns it on, `-NoAutoUpdate` turns it off and does nothing else (`--auto-update` and `--no-auto-update` on Linux and macOS).
- **Only for mbx installed by this script.** With Scoop, Cargo or mise, update it there or run the command again. Linux needs systemd for the daily check; without it, run the command again now and then.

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

**The newest official release, now [2.6.0](https://github.com/jdx/mr-boxington/releases/tag/v2.6.0).** It is a ready-made download, checked before use. Before 25 Dec the same command built mbx's main branch, because 2.5.1 is older than these fixes, which are all in 2.6.0:

- **On Windows, clones no longer mix up generated files,** and more is cached ([#1320](https://github.com/jdx/mr-boxington/pull/1320), [#1327](https://github.com/jdx/mr-boxington/pull/1327), [#1333](https://github.com/jdx/mr-boxington/pull/1333)). So build scripts can come from the cache again.
- **Several links at once no longer use up all memory** ([#1340](https://github.com/jdx/mr-boxington/pull/1340), [#1341](https://github.com/jdx/mr-boxington/pull/1341)).
- **The first edit in a new clone can be faster,** if you turn on [`shared_incremental_any_path`](#fast-first-edits-in-new-clones) ([#1337](https://github.com/jdx/mr-boxington/pull/1337), [#1353](https://github.com/jdx/mr-boxington/pull/1353)). It is off by default; on Aurora with our [patch](#the-road-back-to-22-seconds), which is not merged yet, it brought the first edit in a new clone from 351 to 69 s on Windows (on a Mac [much less](#fast-first-edits-in-new-clones)). Measured with the main branch of 24 Dec.

**With today's Aurora, do not expect much time from it:** two of Aurora's build scripts and three crates, including the app, still run or compile in each clone ([second clone: 520 s](#41-second-clone), with the main branch of 22 Dec).

**Did our script build mbx main for you before?** Run the same command again, or turn on [automatic updates](#automatic-updates), and you move to the release.

**Want mbx's main branch, with changes that are not released yet?** Add `-WithFixes` (Windows) or `--with-fixes` (Linux, macOS).

- **It is not a release,** and nobody may have tried the newest commit yet. The script tells you which commit it installed. It needs Rust and takes several minutes to build. It also turns automatic updates off, because they only install releases. If the build fails, or the new mbx does not start or is blocked by a virus scanner within the first 3 minutes (Windows), you keep the mbx you had.
- **It always comes from the official repository.** Our own fork is no longer used.
- **On Windows, Microsoft Defender may block it:** it did on our own PC on 24 Dec ([what we know](#62-known-problems)). The release probably lowers that risk, but does not remove it.
- **We test both once a week and after every change to the script:** our [test machines](https://github.com/SmurfCat1234/aurora-mbx-build-cache/actions/workflows/install-test.yml) install the release and build main on Windows, Linux and macOS, and build small projects with them.

<details>
<summary><b>Windows 11 (what we use): what the script does, in 7 steps</b> · click to expand</summary>

**All 7 steps in one go:** the Windows command at the top of this section, in PowerShell as Administrator. To see what it would do first, without changing anything:

```powershell
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/SmurfCat1234/aurora-mbx-build-cache/main/install/windows.ps1))) -DryRun
```

**More options** (put them where `-DryRun` is): `-WithFixes` (mbx's main branch instead of the release, [why](#which-mbx-you-get)) · `-SizeGB 150` (choose the Dev Drive size) · `-NoDevDrive` (skip steps 2 and 3) · `-KeepVersion`, `-UseOurSettings`, `-RestoreSettings`, `-AutoUpdate`, `-NoAutoUpdate` ([explained above](#which-case-are-you)) · `-FastFirstEdit` ([what it does](#fast-first-edits-in-new-clones)) · `-OldBuilds`, `-OldBuildsIn`, `-SwitchOffOtherCache` ([old caches](#old-build-folders-and-other-caches)).

#### Step 1 · Install mbx

Downloads the official build from the [mbx release page](https://github.com/jdx/mr-boxington/releases/latest), checks it against the release's `SHA256SUMS` and puts it in `%LOCALAPPDATA%\Programs\mbx`. If mbx is already there, see [the table above](#which-case-are-you).

<details>
<summary>Command for step 1, to run it yourself</summary>

```powershell
# 1. Install mbx, with Scoop (right after a new release its package can still be the one before)
scoop install mr-boxington
# ... or, as the script does, the newest release, checked against its SHA256SUMS, unpacked to %LOCALAPPDATA%\Programs\mbx
$zip = "mbx-x86_64-pc-windows-msvc.zip"; $rel = "https://github.com/jdx/mr-boxington/releases/latest/download"
Invoke-WebRequest "$rel/$zip" -OutFile $zip; Invoke-WebRequest "$rel/SHA256SUMS" -OutFile SHA256SUMS
if ((Get-FileHash $zip).Hash -ne ((Select-String SHA256SUMS -Pattern $zip).Line -split '\s+')[0].ToUpper()) { throw "checksum mismatch" }
Expand-Archive $zip "$env:LOCALAPPDATA\Programs\mbx" -Force
[Environment]::SetEnvironmentVariable("Path", [Environment]::GetEnvironmentVariable("Path", "User") + ";$env:LOCALAPPDATA\Programs\mbx", "User")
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

Puts the cache on the Dev Drive, lets mbx cache inside Aurora's build gate, and sets a size budget (80 % of the Dev Drive). Only with a release before 2.6.0 it also turns build-script caching off, which that version needs on Windows ([#1306](https://github.com/jdx/mr-boxington/issues/1306)). Your own values stay, except the ones [Aurora cannot do without](#which-case-are-you).

<details>
<summary>Command for step 4, to run it yourself</summary>

```powershell
# 4. Settings (written to %APPDATA%\mbx\config.toml). Open a NEW terminal first, so that mbx is found
mbx settings set cache_dir R:\mbx                   # cache and build output on the Dev Drive
mbx settings set wrap_existing_wrapper true         # cache inside Aurora's build gate (its rustc-wrapper)
# only with 2.5.1 or older (#1306), not with 2.6.0:  mbx settings set build_script_execution false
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

**More options:** `--keep-version`, `--use-our-settings`, `--restore-settings`, `--auto-update`, `--no-auto-update` ([explained above](#which-case-are-you)) · `--fast-first-edit` ([what it does](#fast-first-edits-in-new-clones)) · `--btrfs-volume[=100G]`, `--no-btrfs-volume`, `--remove-btrfs-volume` (Linux, [btrfs volume](#linux-on-ext4-a-btrfs-volume)) · `--old-builds`, `--old-builds-in`, `--switch-off-other-cache` ([old caches](#old-build-folders-and-other-caches)) · `--with-fixes` (mbx's main branch instead of the release, [why](#which-mbx-you-get)).

#### Step 1 · Install mbx

Downloads the official build (x86_64 or ARM64) from the [mbx release page](https://github.com/jdx/mr-boxington/releases/latest), checks it and puts it in `~/.local/bin`. If mbx is already there, see [the table above](#which-case-are-you).

<details>
<summary>Command for step 1, to run it yourself</summary>

```sh
# 1. Install mbx: the newest official static build (use aarch64-unknown-linux-musl on ARM64), checked against SHA256SUMS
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

Lets mbx cache inside Aurora's build gate and sets a size budget: half the free space where the cache lives (20–200 GiB; in WSL at most 50 GiB and at most half of what is free on C:, because its disk is a file on a Windows drive).

<details>
<summary>Command for step 3, to run it yourself</summary>

```sh
# 3. Settings (written to ~/.config/mbx/config.toml). Open a NEW terminal first, so that mbx is found
mbx settings set wrap_existing_wrapper true     # cache inside Aurora's build gate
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

Lets mbx cache inside Aurora's build gate and sets a size budget: half your free disk space (20–200 GiB).

<details>
<summary>Command for step 3, to run it yourself</summary>

```sh
# 3. Settings (written to ~/Library/Application Support/mbx/config.toml). Open a NEW terminal first, so that mbx is found
mbx settings set wrap_existing_wrapper true     # cache inside Aurora's build gate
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

On our Mac (M4), with our Aurora patch ([#7093](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/7093), not merged yet), a second clone of Aurora took 37 of the 38 steps it asked the cache for from there, and was built in 4 to 5 seconds ([numbers](#on-a-mac)).

</details>

<details>
<summary><b>How the disk saving works on each system</b> · click to expand</summary>

mbx keeps one copy of each build output in its cache and puts it into every clone's `target` folder as a *block clone*: the file appears in both places but its data is stored once. This needs a filesystem that can clone files:

- **Windows:** NTFS (your normal C: drive) cannot clone files, and mbx does not use hard links on Windows, so without a Dev Drive every clone gets full copies. A Dev Drive is formatted with ReFS, which can. **Developer Mode** lets mbx turn each project's `target` into a link to its folder on the Dev Drive, so your source can stay on C: while the build output lives on the Dev Drive. Both are one-time steps (2 and 3 above).
- **Linux:** btrfs, XFS and ZFS 2.2+ clone files, so it works out of the box. ext4 cannot. mbx hard links some files from the cache there, but a new clone of a project you already built gets its dependencies as real copies. In our small test (a project with tokio and serde in WSL, one run each), a second clone took 221 MiB on ext4 and 4 MiB on btrfs. [What to do about it](docs/setup-linux.md). `df -T ~` shows which filesystem you have.
- **macOS:** APFS clones files, so it works out of the box.

`mbx doctor` tells you which one you got: *reflink* (best), *hard link* or *copy*.

</details>

<details>
<summary><b>How mbx speeds up a build</b> · click to expand</summary>

mbx sits between Cargo and the compiler. For every compile step it fingerprints the inputs; if it has seen that fingerprint before (in any clone), it puts the stored result in place instead of compiling. On a disk that can clone files, that "copy" shares the same disk blocks, so it is fast and costs almost no space. A step whose inputs differ between clones, for example because the clone's folder path ends up inside the output, is a **miss** and compiles again; most of our work (picture: [how mbx works](#how-mbx-works); [chapter 3](#chapter-3-removing-the-misses-between-clones)) removed such differences. More: [how it works](https://github.com/jdx/mr-boxington/blob/v2.6.0/docs/how-it-works.md), [managed targets](https://github.com/jdx/mr-boxington/blob/v2.6.0/docs/managed-targets.md), [limits](https://github.com/jdx/mr-boxington/blob/v2.6.0/docs/limits.md).

</details>

All downloads: [mbx releases](https://github.com/jdx/mr-boxington/releases) (check `SHA256SUMS`). Other installers: [mise](https://mise.jdx.dev/), Nix. Step-by-step pages: [Windows](docs/setup-windows.md) · [Linux](docs/setup-linux.md) · [macOS](docs/setup-macos.md) · [what differs between them](docs/platform-support.md).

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

Optional settings we use: `[gc] max_total_size = "200GiB"` (the cache, every clone's build output and incremental data share this one limit) and `[target] max_age = "14d"`; see [mbx configuration](https://github.com/jdx/mr-boxington/blob/v2.6.0/docs/configuration.md). Leave `share_workspace_root` off with mbx 2.5.1 ([why](#62-known-problems)). Our tests with the main branch of 24 Dec ran with it on; it only saves much time together with our [Aurora patch](#the-road-back-to-22-seconds). Aurora [#6879](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6879) (merged 21 Dec) made the old `CARGO_PROFILE_DEV_LTO=off` variable unnecessary.

## 8. Reference

### 8.1 The eight fixes

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/#81-the-eight-fixes" title="Open the clickable version"><picture><source media="(prefers-color-scheme: light)" srcset="images/light/misses-by-run.svg"><img src="images/misses-by-run.svg" alt="Second clone, cached versus rebuilt steps: run 4 14/10, run 5 16/44, run 6 51/10, run 7 59/1, 20 Dec 60/1 (withdrawn, depended on bug #1306)" width="860"></picture></a></p>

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

| Item | What | Status, 26 Dec 01:00 UTC |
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
| [#1386](https://github.com/jdx/mr-boxington/issues/1386) → [#1387](https://github.com/jdx/mr-boxington/pull/1387) | On Windows `mbx run` returns 0 when the program exits with 256 | ✅ merged 26 Dec, not in 2.6.0; should come with 2.6.1 |
| Aurora [#6988](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6988) | Edge cases of the two folder lookups from fixes 6 and 8 | ⏳ open, waits for a review slot; no effect on build time |
| [cargo#17453](https://github.com/rust-lang/cargo/issues/17453) | Windows data for `-Zshared-object-storage`: −9 % disk, −16 % with trim-paths | prepared, not posted |
| [winget-pkgs#510776](https://github.com/microsoft/winget-pkgs/pull/510776) | WinGet package for mbx | ⏳ checks passed, waiting for a moderator; still at 2.2.0 |

### 8.3 Earlier numbers (outdated)

Before the final benchmark, with pre-release mbx builds, other Aurora commits and often a busy PC; minutes are not comparable, the miss counts show the progression. The last two runs had `share_workspace_root` on, so part of their hits probably came from bug [#1306](https://github.com/jdx/mr-boxington/issues/1306).

| Run (18–20 Dec) | mbx setup | Second clone: hits / misses | Note |
|---|---|---|---|
| Tool benchmark, 18 Dec | 2.2.0, gate not wrapped | 0 hits | Older Aurora before [#6766](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6766)/[#6779](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6779); no cache 49 min, sccache 52, kache 26, mbx 40 |
| Run 4 | with #1240 + #1241 | 14 / 10 | One-line edit 8–9.5 min (incremental off) |
| Run 5 | + fix 1 (inactive), incremental on | 16 / 44 | Edits 44–51 s |
| Run 6 | + fixes 1, 2 | 51 / 10 | |
| Run 7 | + fixes 4, 5, Aurora fix 6 | 59 / 1 | App crate still uncached |
| 20 Dec | official main with fixes 1–5, 7 + fix 6 | 59 / 2 | 6 min 31 s |

### 8.4 How this was measured

- **Newest comparison:** PC 2, a Windows 11 laptop (Intel i7-10870H, 40 GB RAM, ReFS Dev Drive, Rust 1.100.0), 24 Dec, `cargo build --locked -p aurora-viewer`, Aurora `fdc789d87`. An empty cache before each first build with mbx (the new clones then used that filled cache), automatic `mbx gc` off, link-time optimisation off on both sides (`CARGO_PROFILE_DEV_LTO=off`, the same as Aurora's own profile). A run was repeated when other programs disturbed it. Order: first build, second clone, edit, three more edits, undo the last one, undo all, commit and edit; then a first build of another commit (`cf2f706f9` plus our patch) and a new clone 11 commits newer (`ef19df2de` plus our patch: 10 Aurora commits and our patch commit; the same two Aurora commits as in the "10 commits newer" test on PC 1). mbx ran first, plain Cargo last. The second first build with `shared_incremental_any_path` (693 s) and its third new clone (14.2 s) were added that evening with a script made from the same one, and so were the tests, clippy and the killed builds. Background CPU was 0.1 to 2 % for mbx and 0.1 to 3.7 % for plain Cargo. "Edit after a commit" commits one unbuilt edit and changes another file.
- **Mac:** Apple M4 (10 cores), 16 GB RAM, macOS 27.2.1, APFS, Rust 1.100.0, on mains power, 24 Dec. Aurora `fdc789d87` (with our patch), mbx main `476479e`, `cargo build --locked -p aurora-viewer`, dependencies downloaded before, an empty cache for each way of building, automatic `mbx gc` off. One run per step and round, order reversed in round 2. Round 1: Spotlight indexed the work folder. Round 2: Spotlight off for that folder, but the owner's programs were open and 4 to 5 GB of memory was swapped out. So compare within a round, not between them. Disk space is the drop in free space during the build.
- **PC 1, all other numbers unless another PC is named:** one Windows 11 PC (Ryzen 5 5600X, 64 GB RAM), MSVC 14.44, Rust 1.100.0 (pinned by Aurora), cache and build output on a ReFS Dev Drive. This PC sometimes crashes a compiler at random (hardware; the CPU went back to BIOS defaults on 20 Dec, but it still happened on 22, 23 and 24 Dec), so long builds run through a wrapper that reruns once after such a crash. There was no rerun in the 20 Dec benchmark.
- **Build:** `cargo build -p aurora-viewer --locked`, dev profile. Plain Cargo runs called rustup's Cargo directly with no wrapper.
- **Counts** from mbx's own summary and `mbx explain --last`; times are wall clock.
- **Linux check:** WSL2 Ubuntu 24.04 on ext4, GCC 13.3, Rust 1.100, mbx 2.5.1, `share_workspace_root` on, `cargo build -p aurora-assets` in four clones.
- **Safe setting, second clone:** 687 s is stock mbx 2.5.1 on Aurora `3ff368e9`, with our large everyday cache. 573, 570 and 543 s used a separate cache, Aurora `7e46faad` and a test build of [#1319](https://github.com/jdx/mr-boxington/pull/1319).
- **Fork build:** `f6b2e83` (2.5.1 plus our two fixes), Aurora `b23ec0e9`, `share_workspace_root` and build-script caching on: first build 835 s, second clone 538 s, edits 50 and 44 s.
- **In testing, 38–43 s** (22 Dec): mbx main `31e8372` with [#1337](https://github.com/jdx/mr-boxington/pull/1337) (then still open) at `28e995b`, Aurora `d6a486fc8` plus our patch, a separate cache on the Dev Drive, one build each. With incremental state shared: three clones on the Dev Drive (39.3, 43.1, 42.6 s) and two on NTFS; with those settings unset: three more on the Dev Drive (41.5, 37.9, 40.0 s) and two on NTFS (45.3, 45.4 s). New commits in a fresh clone: `cf2f706f9` → `ef19df2de` (10 commits, same `Cargo.lock`) 468 s with incremental sharing unset, 565 s with it on; `f0fccea62` → `d6a486fc8` (15 commits, changed `Cargo.lock`) 540 s and 584 s. During the 39 s run another Cargo build was active.
- **aws-lc-sys, first build** (23–24 Dec): from our second PC, a laptop (Intel i7-10870H, 40 GB RAM, Windows 11 25H2, ReFS Dev Drive, Rust 1.100.0). `cargo build --locked -p aws-lc-sys`, `cl.exe` not on `PATH`, empty cache and target every time, mbx main `a23f49f` against [#1347](https://github.com/jdx/mr-boxington/pull/1347) at `6c355e4`, order varied. Three runs with more than 3 % background load were repeated. The fix was faster in all six pairs.
- **First build after a commit** (24 Dec): the same laptop, three runs of the step after a commit, two of the first edit, two of the switch to the newer version with the fix, and one of the others, `cargo build -p aurora-viewer --locked`, Aurora main `cf2f706f9` plus our patch, `share_workspace_root` on, `shared_incremental` not set. mbx main `a23f49f` with [#1346](https://github.com/jdx/mr-boxington/pull/1346), [#1347](https://github.com/jdx/mr-boxington/pull/1347) and our change for [#1348](https://github.com/jdx/mr-boxington/issues/1348), without and with the fix. The first build and the second clone with the fix were disturbed or not repeated, so we give no numbers for them.
- **The merged fix on Aurora** (24 Dec): the Ryzen 5 5600X, in use, one run each. Aurora main `90aaeb047` without our patch, `share_workspace_root` on. mbx main `15a68e2` with [#1352](https://github.com/jdx/mr-boxington/pull/1352) shortly before it was merged, against the same main with our fix. Compare only within the table. [#1360](https://github.com/jdx/mr-boxington/pull/1360) was tested later at `9390040`, in the same clone; it was merged as `1178cd3`, 17 commits later, and that version is in the newest comparison.
- **Second comparison** (23 Dec): mbx main `bcd124c`, which includes [#1340](https://github.com/jdx/mr-boxington/pull/1340), Aurora `d6a486fc8` plus our patch, Dev Drive, one run. State not shared: first build 756 s, second clone 14.9 s, first edit 327 s, later edits 49.6, 42.7, 82.0 and 65.4 s. State shared: 755 s, 23.6 s, 69 s, then 64.3, 48.3, 90.8 and 74.0 s. The four later edits differ in size, so compare them one by one. ripgrep `3e85c6c`, mbx `2397554` and ruff 0.17.8 ran twice each. The planned second Aurora round did not run: the Rust compiler crashed twice in the next test, which this PC does at random.
- **Without our patch** (22–23 Dec): mbx main `31e8372` with #1337 at `28e995b` and Aurora `d6a486fc8`, as in the 38–43 s test above, `share_workspace_root` on, one run each. State not shared: first build 814 s, second clone 520 s, first edit 50 s, later edits 45–47 s (Dev Drive). A clone on NTFS took 609 s, but another Cargo build ran at the time, so we do not use that number. State shared: 805 s, then 484 s (Dev Drive) and 506 s (NTFS), edits 55–67 s.
- **Not verified:** every timing with the released 2.6.0; the whole Aurora build on Linux; Aurora on a Mac without our patch, or on an Intel Mac; on PC 1, plain Cargo on the newer Aurora commits, so the percentages for a second clone there compare two different commits; on PC 2, plain Cargo for "undo all edits" and "nothing changed" on a quiet PC, and the real disk space of a clone with a main of 24 Dec; disk use with stock 2.5.1 and the safe setting; repeat runs for most numbers.
- **`share_workspace_root` side effects** (20 Dec): panic messages keep relative paths, but debugger source paths read `${workspace}\…` and one V-HACD assert text shows the placeholder.
- **Charts and result tables** are drawn from one file, [data/measurements.json](https://github.com/SmurfCat1234/aurora-mbx-build-cache/blob/main/data/measurements.json), with the PC, the mbx build and the Aurora commit. Where a table says median, the file holds the median.

### 8.5 Sources

mbx: [repository](https://github.com/jdx/mr-boxington) · docs: [installation](https://github.com/jdx/mr-boxington/blob/v2.6.0/docs/installation.md), [setup](https://github.com/jdx/mr-boxington/blob/v2.6.0/docs/setup.md), [configuration](https://github.com/jdx/mr-boxington/blob/v2.6.0/docs/configuration.md), [managed targets](https://github.com/jdx/mr-boxington/blob/v2.6.0/docs/managed-targets.md), [how it works](https://github.com/jdx/mr-boxington/blob/v2.6.0/docs/how-it-works.md), [limits](https://github.com/jdx/mr-boxington/blob/v2.6.0/docs/limits.md) · releases [v2.3.0](https://github.com/jdx/mr-boxington/releases/tag/v2.3.0), [v2.4.0](https://github.com/jdx/mr-boxington/releases/tag/v2.4.0), [v2.5.0](https://github.com/jdx/mr-boxington/releases/tag/v2.5.0), [v2.5.1](https://github.com/jdx/mr-boxington/releases/tag/v2.5.1), [v2.6.0](https://github.com/jdx/mr-boxington/releases/tag/v2.6.0).
Aurora: [repository](https://github.com/Aurora-Viewer/Aurora-Viewer) · [#6898](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6898), [#6940](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6940), [#6879](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6879).
Other tools: [sccache](https://github.com/mozilla/sccache), [kache](https://github.com/kunobi-ninja/kache), [Forge](https://github.com/0xtlt/forge), [Relax](https://github.com/makepad/relax), [Blaze](https://github.com/indexable-inc/blaze), [Flint](https://github.com/Ataraxy-Labs/flint), [Cargo build cache](https://doc.rust-lang.org/cargo/reference/build-cache.html).
Windows: [Dev Drive](https://learn.microsoft.com/en-us/windows/dev-drive/), [Developer Mode](https://learn.microsoft.com/en-us/windows/apps/get-started/enable-your-device-for-development), [Scoop](https://scoop.sh/). Other installers: [mise](https://mise.jdx.dev/).

---

Text and figures: [CC BY 4.0](https://github.com/SmurfCat1234/aurora-mbx-build-cache/blob/main/LICENSE). Written with AI assistance (Claude Code) from our own measurement notes. Mr Boxington (`images/mbx-logo.svg`, also resized inside our drawings) is from [jdx/mr-boxington](https://github.com/jdx/mr-boxington), MIT License, see [LICENSE](https://github.com/SmurfCat1234/aurora-mbx-build-cache/blob/main/LICENSE).
