# Older results

*Part of [Faster new clones of Aurora Viewer](../README.md). Measured from 18 to 24 Dec 2026 with older versions of mbx, older Aurora commits and mostly on another PC.*

**Use the [newest comparison](../README.md#mbx-against-plain-cargo) for decisions, not this page.** It is kept because it shows how we found the bugs, and because some details were measured only here. Unless another PC is named, the numbers are from PC 1, a desktop (Ryzen 5 5600X). PC 2, also called the second PC, is the laptop of the newest comparison (Intel i7-10870H). Never compare seconds of two computers.

**Contents:** [Second clone](#second-clone-20-to-22-dec) · [The road back to 22 seconds](#the-road-back-to-22-seconds) · [Benchmark of 20 Dec](#benchmark-of-20-dec) · [The first build](#the-first-build) · [The first build after a commit](#the-first-build-after-a-commit) · [The laptop on 24 Dec](#the-laptop-on-24-dec) · [The Mac on 24 Dec](#the-mac-on-24-dec) · [Tool test of 18 Dec](#tool-test-of-18-dec) · [Runs of 18 to 20 Dec](#runs-of-18-to-20-dec) · [How these were measured](#how-these-were-measured)

## Second clone, 20 to 22 Dec

<p align="center"><picture><source media="(prefers-color-scheme: light)" srcset="../images/light/second-clone.svg"><img src="../images/second-clone.svg" alt="Second fresh clone of a built commit: plain Cargo 12 min 26 s; mbx 2.5.1 with the safe Windows setting 11 min 27 s, a test build with the same setting 9 min 3 s to 9 min 33 s; a build with both fixes 8 min 58 s; the same plus a local Aurora change 1 to 2 min; mbx main with Aurora unchanged 8 min 40 s, and with that Aurora change 38 to 43 s, both in testing at the time; the 22 s result is withdrawn" width="860"></picture></p>

<!-- table:second-clone -->
| Setup | Second clone | Cached / rebuilt | Can you use it? |
|---|---|---|---|
| Plain Cargo | 746 s (12 min 26 s) | – | yes |
| **mbx 2.5.1, safe Windows setting** (build scripts not cached) | 687 s | 120 / 270 | no longer needed with 2.6.0 |
| The same setting, test build of mbx ([#1319](https://github.com/jdx/mr-boxington/pull/1319)) | 543, 570 and 573 s | 99 / 291 | test build |
| mbx 2.5.1, default settings | 481 s | 56 / 6 | not on Windows ([#1306](https://github.com/jdx/mr-boxington/issues/1306)) |
| mbx with our own versions of both Windows fixes ([our fork](https://github.com/SmurfCat1234/mr-boxington), now retired), Dev Drive | 538 s | 310 / 6 | no, the official fixes replace it |
| The same, clone on a normal NTFS drive | 566 and 632 s | 293 / 23 | no, the same |
| The same on a Dev Drive, plus the first version of our Aurora patch ([#7093](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/7093), merged on 29 Dec) | 56 and 63 s; 115 and 121 s on a busy PC | 315 / 1 | now: patch merged 29 Dec, fixes in mbx 2.6.0 |
| **mbx's main branch of 22 Dec, Aurora unchanged**, Dev Drive, `share_workspace_root` on | **520 s** (484 s with incremental state shared) | 56 / 6 | yes: [our script](../README.md#7-install-and-use) installs an mbx with these fixes and turns that setting on |
| The same, clone on a normal NTFS drive | 506 s with incremental state shared; no valid time without | 56 / 6 | yes, the same |
| **mbx's main branch of 22 Dec, plus our Aurora patch**, Dev Drive | **38, 39, 40, 42, 43 and 43 s** | 61 / 1 | now: patch merged 29 Dec, fixes in mbx 2.6.0 ([measured in testing](#the-road-back-to-22-seconds)) |
| The same, clones on a normal NTFS drive | 45, 45 and 48 s; 131 s once | 61 / 1 | now, as above |
| ~~mbx 2.5.1 + `share_workspace_root`~~ | ~~21.6 s~~ | ~~60 / 1~~ | **withdrawn**, depended on the bug |
<!-- /table -->

- **Do not read this as a ranking.** The rows come from 20–22 Dec, different Aurora commits (plain Cargo was not run again on the newest one) and different mbx builds, mostly one run each. The step counts are counted differently by different mbx versions.
- **What the 291 rebuilt steps are:** 257 small C files, almost all from aws-lc-sys ([#1307](https://github.com/jdx/mr-boxington/issues/1307)), and 34 Rust crates. The app crate alone takes most of the time.
- **The two fixes alone do not make a visible difference in time.** 538 s is about the same as the fastest run with the safe setting (543 s). What they change is that build-script results can be cached without mixing up clones.
- **The official fixes of 22 Dec alone, without the Aurora change, took 520 s,** about the same as our fork build.

## The road back to 22 seconds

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
- **What is left between 40 and 22 seconds:** Cargo itself reports 22–25 s, against 12 s on 20 Dec, and 17–18 s pass outside Cargo's own clock, against about 10 s then. Nothing is being recompiled in either part, so this looks like overhead. We have not found the cause yet; the Aurora commit and the mbx version differ too. In a later run on 23 Dec, which waited until the disk was idle before each step, two clones with mbx's main branch took **15 and 24 s**. On PC 2 the main branch of 24 Dec took [14 to 16 s](#the-laptop-on-24-dec).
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

- **When was sharing the state in this older way (`shared_incremental` on) worth it? In Aurora clones that get fewer than about 25 to 30 edits.** The first edit is minutes faster, and each later edit is about 10 s slower. Clone and first edit together took about 3.5 min with it and 8 min without, against 13 min 22 s with plain Cargo on 20 Dec.
- **A second comparison on 23 Dec agrees** (one run each, disk idle before each step): first edit 69 s with sharing and 327 s without, later edits 69 s and 60 s on average, even after about 27 edits. Compare only numbers from the same run.
- **New on 24 Dec: a cheaper way** ([#1353](https://github.com/jdx/mr-boxington/pull/1353), in 2.6.0). `shared_incremental_any_path` now works alone: mbx stores the state once, with the unedited build, and later edits store nothing. In the maintainer's test on Linux with one large generated crate, the first edit in a second clone took 4.0 s instead of 32.3 s, and later edits 3.1 s instead of 2.8 s (one run each). On Aurora, on PC 2, it brought the first edit from 351 to 69 s ([numbers](#the-laptop-on-24-dec)). The table above shows the older way, with both settings on.
- **In smaller projects the older way made edits slower.** These numbers are from before the fixes of 24 Dec, and the ripgrep one came from a bug that is fixed since ([#1345](https://github.com/jdx/mr-boxington/issues/1345)). We have not timed these projects again, nor with `shared_incremental_any_path` alone. In mbx itself and in ruff, sharing made both the first edit (20 against 12 s, 50 against 15 s) and later edits (18 against 9 s, 24 against 14 s) slower, and in ripgrep edits took 3 s instead of 2 s. Two runs each.
- **Settings in this test:** `share_workspace_root` on, build scripts cached, clones on a Dev Drive.
- **On a normal NTFS drive** (cache still on the Dev Drive), state not shared: two clones took 45 s each, the first edit 468 s and later edits 46–47 s. With the state shared it was slower: 131 and 48 s for the clones, 222 s for the first edit and 103–123 s for later ones. One run each.
- **Without our Aurora patch** the same mbx took 520 s for a second clone (8 min 40 s; six steps are compiled again, the app is one of them). Because the app is compiled there, the first edit after it is a normal one: 50 s. So the patch saves about 8 minutes on a clone that is only built or run, but only a little over a minute on a clone that is edited next (clone plus first edit: 493 s against 570 s), unless the incremental state is shared too (3.5 min).
- **What has to happen:** mbx 2.6.0 is out, so that part is done. Aurora merged the patch ([#7093](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/7093)) on 29 Dec, and `share_workspace_root` has to be on, which our script does by default. Do not turn it on with 2.5.1.

## Benchmark of 20 Dec

<p align="center"><picture><source media="(prefers-color-scheme: light)" srcset="../images/light/final-benchmark.svg"><img src="../images/final-benchmark.svg" alt="Benchmark of 20 Dec in five panels: second clone, first build, one-line edit, undo and disk, for plain Cargo, mbx 2.5.1 and mbx 2.5.1 with current Aurora" width="960"></picture></p>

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
- **When the app itself comes from the cache, the first edit after it is slow:** 396 s in that run, because the app arrives without its incremental state. Without our Aurora patch the app is compiled in each clone, so the first edit there is a normal one (50 s on this PC). With the patch the app comes from the cache, and the first edit is fast only with `shared_incremental_any_path` ([numbers](../README.md#mbx-against-plain-cargo)).
- **One sample per cell.** Two fully cold plain builds of the same commit differed by 8 %.

## The first build

- **Slow only once:** with an empty cache a full build on PC 1 mostly took between 755 and 875 s with mbx (different settings, mbx builds and Aurora commits), against 690 and 746 s with plain Cargo. One round on 23 Dec, with other programs open, was slower on both sides and had the largest gap: 984 s against 766 s. It compiles everything and stores it as well.
- **In testing, new commits after that were faster than a full plain build.** Each was built in a fresh clone, with an older commit already in the cache:

<!-- table:new-commit -->
| New commit in a fresh clone (in testing) | Sharing of incremental state off | On |
|---|---|---|
| 10 commits newer, same `Cargo.lock` | **468 s (7 min 48 s)** | 565 s |
| 15 commits newer, changed `Cargo.lock` | **540 s (9 min)** | 584 s |
<!-- /table -->

- **What was compiled again:** 11 of the 61 steps mbx looked at in the 468 s run. The app itself is one of them and took 398 of the 468 s.
- **Limits:** one run each, with mbx's main branch and our Aurora patch. The baseline is a full plain build of another Aurora commit (690 s). In a clone that is already built, plain Cargo also compiles only what changed; we did not compare that.
- **A newer mbx main, on PC 2:** the same step (10 Aurora commits newer; our PC 2 tables say 11, because they also count our patch) took 394 s, or 401 s with `shared_incremental_any_path`; plain Cargo took 660 s there. mbx found 50 of 61 steps in its cache ([all steps](#the-laptop-on-24-dec)).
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

## The first build after a commit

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
- **What to do now:** use mbx 2.6.0 or newer ([install](../README.md#one-command-does-all-the-steps)); it has both fixes. Our own version, used in the tables, was only for testing and has weaker safeguards.

## The laptop on 24 Dec

PC 2, with mbx's main branch at `476479e`, 22 commits before release 2.6.0. In both mbx columns `share_workspace_root` is on. Aurora is `fdc789d87` with our patch. **Newer numbers, with 2.6.0 and also without the patch, are [in the report](../README.md#mbx-against-plain-cargo).**

<!-- table:laptop-24-dec -->
| Aurora Viewer, laptop, 24 Dec | Plain Cargo | mbx, `shared_incremental_any_path` off | mbx, as our script sets it up |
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

- **What this showed:** without `shared_incremental_any_path` the app came from the cache without the state that makes small edits fast, so the first edit in a new clone compiled it from scratch (351 s). With the setting it took 69 s.
- **Later edits looked 7 and 17 % slower than plain Cargo.** These were single runs. Three rounds with 2.6.0 showed about 3 s.
- **A nearly identical mbx build** gave 52, 42 and 43 s for the three later edits with the same settings.
- **The very first build varied:** on another commit mbx took 671 and 687 s, and plain Cargo itself 656 and 690 s.

## The Mac on 24 Dec

The Mac is an Apple M4 with 16 GB. mbx is the main branch at `476479e`, 22 commits before release 2.6.0, and Aurora `fdc789d87` has our patch. Two rounds; in round 2 the owner's programs were open, and almost everything was slower. **Newer numbers, with 2.6.0 and also without the patch, are [in the report](../README.md#on-a-mac).** Do not mix the two: the machine was in a different state.

<!-- table:mac-24-dec -->
| Aurora Viewer on a Mac (M4), 24 Dec, two rounds | Plain Cargo | mbx, `shared_incremental_any_path` off | mbx, as our script sets it up |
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

- **A new clone was ready in 4 to 5 seconds** instead of 5 to 7 minutes, and took almost no extra disk space, with the setting on or off.
- **The first edit in it was slower than with plain Cargo:** 108 to 118 s with the setting on, 148 to 165 s with it off, instead of 16 to 22 s.
- **After a commit** the next edit took 19 to 22 s with the setting on, like plain Cargo, and 85 to 105 s with it off.

## Tool test of 18 Dec

A busy PC and an older Aurora commit, so treat differences below about 20 % as noise. mbx was at 2.2.0 then and did not cache anything inside Aurora's build gate, so its times were not a caching gain.

| Tool | First build | Second clone | Rebuild, nothing changed |
|---|---|---|---|
| No cache | 100 % | 100 % (49 min) | 1 s |
| sccache | 80 % | 106 % (52 min) | 188 s |
| kache | timed out | 53 % (26 min) | 122 s |
| mbx 2.2.0, no cache hits | 86 % | 82 % (40 min) | 24 s |

**Was mbx 2.2.0 faster than the later 2.5.1?** No. In the [benchmark of 20 Dec](#benchmark-of-20-dec) the first build with 2.5.1 took 126 % of plain Cargo's time, against 86 % for 2.2.0 here. But 2.2.0 stepped aside and stored nothing, so its 86 % is only the spread of a busy PC. 2.5.1 really stored every result, and that costs time in the first build. The two percentages also come from different days, Aurora commits and plain builds.

## Runs of 18 to 20 Dec

Before the final benchmark, with pre-release mbx builds, other Aurora commits and often a busy PC; minutes are not comparable, the miss counts show the progression. The last two runs had `share_workspace_root` on, so part of their hits probably came from bug [#1306](https://github.com/jdx/mr-boxington/issues/1306).

| Run (18–20 Dec) | mbx setup | Second clone: hits / misses | Note |
|---|---|---|---|
| Tool benchmark, 18 Dec | 2.2.0, gate not wrapped | 0 hits | Older Aurora before [#6766](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6766)/[#6779](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6779); no cache 49 min, sccache 52, kache 26, mbx 40 |
| Run 4 | with #1240 + #1241 | 14 / 10 | One-line edit 8–9.5 min (incremental off) |
| Run 5 | + fix 1 (inactive), incremental on | 16 / 44 | Edits 44–51 s |
| Run 6 | + fixes 1, 2 | 51 / 10 | |
| Run 7 | + fixes 4, 5, Aurora fix 6 | 59 / 1 | App crate still uncached |
| 20 Dec | official main with fixes 1–5, 7 + fix 6 | 59 / 2 | 6 min 31 s |

## How these were measured

- **Linux check:** WSL2 Ubuntu 24.04 on ext4, GCC 13.3, Rust 1.100, mbx 2.5.1, `share_workspace_root` on, `cargo build -p aurora-assets` in four clones.
- **Safe setting, second clone:** 687 s is stock mbx 2.5.1 on Aurora `3ff368e9`, with our large everyday cache. 573, 570 and 543 s used a separate cache, Aurora `7e46faad` and a test build of [#1319](https://github.com/jdx/mr-boxington/pull/1319).
- **Fork build:** `f6b2e83` (2.5.1 plus our two fixes), Aurora `b23ec0e9`, `share_workspace_root` and build-script caching on: first build 835 s, second clone 538 s, edits 50 and 44 s.
- **In testing, 38–43 s** (22 Dec): mbx main `31e8372` with [#1337](https://github.com/jdx/mr-boxington/pull/1337) (then still open) at `28e995b`, Aurora `d6a486fc8` plus our patch, a separate cache on the Dev Drive, one build each. With incremental state shared: three clones on the Dev Drive (39.3, 43.1, 42.6 s) and two on NTFS; with those settings unset: three more on the Dev Drive (41.5, 37.9, 40.0 s) and two on NTFS (45.3, 45.4 s). New commits in a fresh clone: `cf2f706f9` → `ef19df2de` (10 commits, same `Cargo.lock`) 468 s with incremental sharing unset, 565 s with it on; `f0fccea62` → `d6a486fc8` (15 commits, changed `Cargo.lock`) 540 s and 584 s. During the 39 s run another Cargo build was active.
- **aws-lc-sys, first build** (23–24 Dec): from our second PC, a laptop (Intel i7-10870H, 40 GB RAM, Windows 11 25H2, ReFS Dev Drive, Rust 1.100.0). `cargo build --locked -p aws-lc-sys`, `cl.exe` not on `PATH`, empty cache and target every time, mbx main `a23f49f` against [#1347](https://github.com/jdx/mr-boxington/pull/1347) at `6c355e4`, order varied. Three runs with more than 3 % background load were repeated. The fix was faster in all six pairs.
- **First build after a commit** (24 Dec): the same laptop, three runs of the step after a commit, two of the first edit, two of the switch to the newer version with the fix, and one of the others, `cargo build -p aurora-viewer --locked`, Aurora main `cf2f706f9` plus our patch, `share_workspace_root` on, `shared_incremental` not set. mbx main `a23f49f` with [#1346](https://github.com/jdx/mr-boxington/pull/1346), [#1347](https://github.com/jdx/mr-boxington/pull/1347) and our change for [#1348](https://github.com/jdx/mr-boxington/issues/1348), without and with the fix. The first build and the second clone with the fix were disturbed or not repeated, so we give no numbers for them.
- **The merged fix on Aurora** (24 Dec): the Ryzen 5 5600X, in use, one run each. Aurora main `90aaeb047` without our patch, `share_workspace_root` on. mbx main `15a68e2` with [#1352](https://github.com/jdx/mr-boxington/pull/1352) shortly before it was merged, against the same main with our fix. Compare only within the table. [#1360](https://github.com/jdx/mr-boxington/pull/1360) was tested later at `9390040`, in the same clone; it was merged as `1178cd3`, 17 commits later, and that version is in the newest comparison.
- **Second comparison** (23 Dec): mbx main `bcd124c`, which includes [#1340](https://github.com/jdx/mr-boxington/pull/1340), Aurora `d6a486fc8` plus our patch, Dev Drive, one run. State not shared: first build 756 s, second clone 14.9 s, first edit 327 s, later edits 49.6, 42.7, 82.0 and 65.4 s. State shared: 755 s, 23.6 s, 69 s, then 64.3, 48.3, 90.8 and 74.0 s. The four later edits differ in size, so compare them one by one. ripgrep `3e85c6c`, mbx `2397554` and ruff 0.17.8 ran twice each. The planned second Aurora round did not run: the Rust compiler crashed twice in the next test, which this PC does at random.
- **Without our patch** (22–23 Dec): mbx main `31e8372` with #1337 at `28e995b` and Aurora `d6a486fc8`, as in the 38–43 s test above, `share_workspace_root` on, one run each. State not shared: first build 814 s, second clone 520 s, first edit 50 s, later edits 45–47 s (Dev Drive). A clone on NTFS took 609 s, but another Cargo build ran at the time, so we do not use that number. State shared: 805 s, then 484 s (Dev Drive) and 506 s (NTFS), edits 55–67 s.
- **`share_workspace_root` side effects** (20 Dec): panic messages keep relative paths, but debugger source paths read `${workspace}\…` and one V-HACD assert text shows the placeholder.
- **The Mac on 24 Dec:** Apple M4 (10 cores), 16 GB RAM, macOS 27.2.1, APFS, Rust 1.100.0, on mains power, 24 Dec. Aurora `fdc789d87` (with our patch), mbx main `476479e`, `cargo build --locked -p aurora-viewer`, dependencies downloaded before, an empty cache for each way of building, automatic `mbx gc` off. One run per step and round, order reversed in round 2. Round 1: Spotlight indexed the work folder. Round 2: Spotlight off for that folder, but the owner's programs were open and 4 to 5 GB of memory was swapped out. So compare within a round, not between them. Disk space is the drop in free space during the build.
- **The laptop on 24 Dec** (PC 2): Windows 11 (Intel i7-10870H, 40 GB RAM, ReFS Dev Drive, Rust 1.100.0), 24 Dec, `cargo build --locked -p aurora-viewer`, Aurora `fdc789d87`. An empty cache before each first build with mbx (the new clones then used that filled cache), automatic `mbx gc` off, link-time optimisation off on both sides (`CARGO_PROFILE_DEV_LTO=off`, the same as Aurora's own profile). A run was repeated when other programs disturbed it. Order: first build, second clone, edit, three more edits, undo the last one, undo all, commit and edit; then a first build of another commit (`cf2f706f9` plus our patch) and a new clone 11 commits newer (`ef19df2de` plus our patch: 10 Aurora commits and our patch commit; the same two Aurora commits as in the "10 commits newer" test on the desktop). mbx ran first, plain Cargo last. The second first build with `shared_incremental_any_path` (693 s) and its third new clone (14.2 s) were added that evening with a script made from the same one, and so were the tests, clippy and the killed builds. Background CPU was 0.1 to 2 % for mbx and 0.1 to 3.7 % for plain Cargo. "Edit after a commit" commits one unbuilt edit and changes another file.
