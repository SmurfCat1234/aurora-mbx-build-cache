# Faster Rust builds for Aurora Viewer with mbx

*As of 21 Dec 2026. All measurements are from one Windows 11 PC, except one Linux check in WSL. Linux and macOS steps follow [mbx's documentation](https://github.com/jdx/mr-boxington/blob/v2.5.1/docs/installation.md) and were not tested with the whole Aurora build.*

**Status key used everywhere in this report:**
🔴 problem or bug we found · 🔵 our own test, research or workaround · 🟢 released (in an official release or merged) · 🟡 open, waiting for review · ⚪ posted, no reply yet.
In tables: ✅ yes · ⚠️ partly or with caveats · ❌ no · – not checked.

**Contents:**
[Short answer](#short-answer) ·
[Correction](#correction-share_workspace_root-is-off-again) ·
[Install and use](#install-and-use) ·
[How mbx works](#how-mbx-speeds-up-a-build) ·
[Final benchmark](#final-benchmark-20-dec-2026) ·
[Disk space](#disk-space) ·
[Today vs in progress](#what-you-get-today-and-what-is-still-in-progress) ·
[Tool comparison](#choosing-a-cache-every-tool-we-considered) ·
[How we got here](#how-we-got-here) ·
[Our eight fixes](#our-eight-fixes) ·
[Other issues](#other-issues-found-along-the-way) ·
[Earlier numbers](#earlier-numbers-outdated) ·
[Method](#how-this-was-measured-and-what-is-not-verified) ·
[Sources](#sources)

## Short answer

With the official [mbx](https://github.com/jdx/mr-boxington) 2.5.1 build cache, a second fresh clone of an [Aurora Viewer](https://github.com/Aurora-Viewer/Aurora-Viewer) commit that was already built once took **8 min 24 s instead of 12 min 26 s** with plain Cargo (−32 %). With Aurora [#6898](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6898) and [#6940](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6940) merged and mbx's `share_workspace_root` setting on, the same build took **22 seconds** (60 of 61 build steps from the cache). That 22-second setup is **not safe to use yet**: it depends on an mbx bug fix ([#1306](https://github.com/jdx/mr-boxington/issues/1306)) that is written but not released. See the [correction](#correction-share_workspace_root-is-off-again).

<p align="center"><img src="images/second-clone.svg" alt="Second fresh clone of the same commit: plain Cargo 12 min 26 s, mbx 8 min 24 s, mbx with Aurora #6898 and #6940 8 min 1 s, plus share_workspace_root 21.6 s (needs the #1306 fix)" width="860"></p>

| Measured 20 Dec 2026 | Plain Cargo | mbx 2.5.1, default settings | mbx + #6898 + #6940 + `share_workspace_root` (needs #1306 fix) |
|---|---|---|---|
| Second fresh clone, same commit | 12 min 26 s | 8 min 24 s | **22 s** |
| Undo a one-line edit, rebuild | 57 s | 6 s | 4 s |
| One-line edit, rebuild | 56 s | 62 s | 45 s (from the second edit) |
| First build, empty cache | 11 min 30 s | 14 min 35 s (+27 %) | 13 min 27 s (+17 %) |
| Disk for two clones' build output | 13.2 GB | 10.6 GB | 7.1 GB |

The edit and undo rows of the middle column were measured with #6898/#6940 applied; same-clone edits do not depend on them.

- **What mbx gives today:** dependencies and C libraries come from the cache in every new clone, branch switch or `cargo clean`; undoing an edit is a cache hit (seconds instead of a minute); less disk. One-line edits cost about the same as plain Cargo. The first build of a new commit is 2–3 minutes slower while the cache fills.
- **Why [#6898](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6898) and [#6940](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6940) matter:** without them `aurora_render` and `aurora_viewer` read `CARGO_MANIFEST_DIR`, so mbx must rebuild them in every clone. They are most of the 8 minutes that remain. Both PRs are open, CI green, labelled `waiting-for-slot`.
- **The safe Windows setting we use now** (build-script caching off, see the correction) is slower than the 8 min 24 s above. A clean measurement of it is running; until it finishes, treat 8 min 24 s as the upper end of today's gain on Windows.
- **Do you have to change how you build?** No. After a one-time setup you keep typing `cargo build` (or running Aurora's scripts); mbx works behind Cargo. See [Install and use](#install-and-use).

## Correction: `share_workspace_root` is off again

⚠️ **On 21 Dec we turned `share_workspace_root` back off and also set `build_script_execution = false`.** An earlier version of this report recommended `share_workspace_root`; that advice is withdrawn until mbx releases the fix for 🔴 [#1306](https://github.com/jdx/mr-boxington/issues/1306).

- **The bug (Windows):** Aurora's `aurora-i18n` build script writes `include_str!("…")` lines into its `OUT_DIR` with `{:?}`, which doubles every backslash in the path. mbx 2.5.1 searches build-script output for the checkout path only in its literal spelling, so it missed the escaped one, treated the result as portable, and **restored one clone's generated `locales.rs` into other clones**. Those clones then compiled the *first* clone's locale files.
- **Impact we saw:** two new clones failed with 17 errors after the first clone was deleted; one older checkout had pointed at a different PR's clone. If the first clone still exists, the build succeeds but can silently use another clone's (possibly edited) strings. The 22-second benchmark build was byte-identical only because both clones held the same commit.
- **Not only with `share_workspace_root`:** after turning that setting off, a rebuild still restored a foreign `locales.rs`. The build-script result is keyed the same way in every clone either way; `share_workspace_root` only adds a second set of keys.
- 🔵 **What we did:** removed `share_workspace_root`; set `build_script_execution = false` (build scripts always run locally, nothing is stored or restored); moved the 16 bad cache entries to a quarantine folder; ran `cargo clean -p aurora-i18n` in the one affected checkout; added a local scheduled scanner that looks for cached build-script results naming another checkout (it found 64 more: 43 [winresource](https://crates.io/crates/winresource) `.rc` files, 14 [aws-lc-sys](https://crates.io/crates/aws-lc-sys) results written with 8.3 short paths, 7 from our own test probes) and quarantines them.
- 🟡 **The fix:** search every spelling of the checkout path (escaped `\\`, `/`, JSON, Windows 8.3 short names) and bump the cache-key version so old entries are never replayed. Unit tests, a two-checkout probe and mbx's Windows end-to-end suite (13/13, run locally) pass. It is in a fork pull request, [SmurfCat1234/mr-boxington#6](https://github.com/SmurfCat1234/mr-boxington/pull/6), linked on #1306, because the mbx repository only accepts pull requests from collaborators. As of 21 Dec 16:35 UTC the maintainer has not replied.
- **What the 22 s means now:** it is what a second clone costs once #1306 is fixed in a release *and* #6898/#6940 are merged. Until then, keep `share_workspace_root` off and, on Windows, `build_script_execution = false`.
- **If you already used `share_workspace_root` on Windows:** in each Aurora checkout run `cargo clean -p aurora-i18n`, then build once with `MBX_BUILD_SCRIPT_EXECUTION=0`.

Linux and macOS are most likely not affected: their paths have no backslashes for `{:?}` to escape, so mbx's literal search finds them (inferred from the root cause, not tested).

## Install and use

**In one sentence:** install mbx, run `mbx setup` once, open a new terminal, and keep building exactly as before. Nothing in Aurora has to change.

| | 🪟 Windows 11 | 🐧 Linux | 🍎 macOS |
|---|---|---|---|
| One-line install | `scoop install mr-boxington` | `cargo install mbx --locked` | `cargo install mbx --locked` |
| Prebuilt download | x86_64 + ARM64 `.zip` | x86_64 + ARM64, glibc or static musl | Apple Silicon only (Intel: use cargo) |
| Space saving needs | a [Dev Drive](https://learn.microsoft.com/en-us/windows/dev-drive/) + [Developer Mode](https://learn.microsoft.com/en-us/windows/apps/get-started/enable-your-device-for-development) | nothing on btrfs / XFS / ZFS; ext4 still saves most | nothing (APFS) |
| Settings you need | 3 lines (below) | `wrap_existing_wrapper = true` | `wrap_existing_wrapper = true` |
| Tested by us with Aurora | ✅ every number in this report | ⚠️ one check only (C++ part, in WSL) | – |

All downloads: [mbx releases](https://github.com/jdx/mr-boxington/releases) (check `SHA256SUMS`). Other installers: [mise](https://mise.jdx.dev/), Nix, cargo. Full step-by-step pages: [Windows](docs/setup-windows.md) · [Linux](docs/setup-linux.md) · [macOS](docs/setup-macos.md) · [what works where](docs/platform-support.md).

### 🪟 Windows (what we use)

1. **Install mbx.** With [Scoop](https://scoop.sh/):
   ```powershell
   scoop install mr-boxington
   ```
   Or download `mbx-x86_64-pc-windows-msvc.zip` from the [latest release](https://github.com/jdx/mr-boxington/releases/latest), check it against `SHA256SUMS`, unpack it to `%LOCALAPPDATA%\Programs\mbx` and add that folder to your `PATH` (a script for this is in [docs/setup-windows.md](docs/setup-windows.md)).
2. **Turn on Developer Mode:** Settings › System › For developers › Developer Mode. mbx needs it to create the `target` link.
3. **Create a Dev Drive:** Settings › System › Storage › Advanced storage settings › Disks & volumes › Create Dev Drive › new VHD, dynamically expanding, e.g. 300 GB, with a drive letter such as `R:`. Without it every cached file is a full copy, because Windows never hard links.
4. **Tell mbx to use it.** Put this in `%APPDATA%\mbx\config.toml`:
   ```toml
   cache_dir = 'R:\mbx'              # on the Dev Drive
   wrap_existing_wrapper = true      # cache inside Aurora's build gate
   build_script_execution = false    # Windows only, until the #1306 fix is released
   ```
5. **Hook it into Cargo:** run `mbx setup`, open a **new** terminal, then `mbx doctor`. It should report *reflink*.
6. **Use it:** build as usual (`cargo build -p aurora-viewer`, or Aurora's `scripts\check.ps1`). The first build fills the cache; later clones, branch switches and `cargo clean` reuse it.

### 🐧 Linux

1. **Install mbx:** `cargo install mbx --locked` (Rust 1.91+), or the prebuilt archive from the [latest release](https://github.com/jdx/mr-boxington/releases/latest) (a checked download script is in [docs/setup-linux.md](docs/setup-linux.md)), or [mise](https://mise.jdx.dev/).
2. **Hook it into Cargo:** run `mbx setup`, add the line it prints to your shell startup (usually `export PATH="$HOME/.local/share/mbx/bin:$PATH"`), open a new shell.
3. **Check your filesystem:** `mbx doctor`. On btrfs, XFS (`reflink=1`) or ZFS 2.2+ there is nothing to do. On ext4 mbx hard links libraries instead, which still saves most of the space; for full cloning you can put `cache_dir` on a small btrfs volume (see the [Linux page](docs/setup-linux.md)).
4. **Settings:** `wrap_existing_wrapper = true` in `~/.config/mbx/config.toml`. Do **not** set `build_script_execution = false`: that is a Windows-only workaround.
5. **Use it:** build as usual.

🔵 **Measured on Linux (21 Dec, WSL2 Ubuntu 24.04, GCC 13.3, mbx 2.5.1, `share_workspace_root` on):** Aurora's C++ part ([V-HACD](https://github.com/kmammou/v-hacd) in `aurora-assets`) is shared across clones: three more clones built it in 1–4 s with 4 hits / 0 misses each. No extra fix is needed, because its build script passes relative source paths, so GCC's `__FILE__` holds no checkout path. (mbx gives GCC and Clang only `-fdebug-prefix-map`, so a workspace build script that passes *absolute* paths would still miss; Aurora's does not.) The whole Aurora build was not timed on Linux.

### 🍎 macOS

1. **Install mbx:** on Apple Silicon the prebuilt archive from the [latest release](https://github.com/jdx/mr-boxington/releases/latest) (script in [docs/setup-macos.md](docs/setup-macos.md)); on Intel `cargo install mbx --locked`; or [mise](https://mise.jdx.dev/).
2. **Hook it into Cargo:** `mbx setup`, then add `export PATH="$HOME/Library/Application Support/mbx/bin:$PATH"` to `~/.zshenv`, open a new terminal.
3. **Space saving needs no setup:** APFS clones files and the default cache is on the same volume. `mbx doctor` should say *reflink*.
4. **Settings:** `wrap_existing_wrapper = true` in `~/Library/Application Support/mbx/config.toml`. Not `build_script_execution = false` (Windows only).
5. **Use it:** build as usual. Not tested by us; Clang is expected to behave like GCC above.

### Everyday commands (all systems)

| You want to | Run |
|---|---|
| See if the last build used the cache | `mbx stats`, `mbx explain --last` |
| Check the setup (cloning, shim, paths) | `mbx doctor`, `mbx setup --status` |
| Remove one project's build output | `mbx clean` (in that project; not by deleting the `target` link) |
| See what a cleanup would remove | `mbx gc --dry-run` |
| Change a setting without editing the file | `mbx settings set <key> <value>` |

Optional settings we also use: a disk budget `[gc] max_total_size = "200GiB"` (cache + build output + incremental state; one Aurora build is about 30 GB) and `[target] max_age = "14d"` (drop a checkout's build output after 14 days without a build). See [mbx configuration](https://github.com/jdx/mr-boxington/blob/v2.5.1/docs/configuration.md). Do **not** set `share_workspace_root = true` until #1306 is fixed in a release. Aurora [#6879](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6879) (merged 21 Dec) made the old `CARGO_PROFILE_DEV_LTO=off` variable unnecessary.

## How mbx speeds up a build

<p align="center"><img src="images/how-mbx-works.svg" alt="cargo build goes through the mbx Cargo shim and Aurora's build gate to the mbx compile step; if the same inputs were seen before, the result is cloned in from the cache, otherwise it is compiled, stored and then cloned in" width="860"></p>

mbx sits between Cargo and the compiler. For every compile step it computes a fingerprint of the inputs; if it has seen that exact fingerprint before (in any clone), it puts the stored result in place instead of compiling. On a disk that can clone files, that "copy" shares the same disk blocks, so it is fast and costs almost no space. A step whose inputs differ between clones (for example because the clone's folder path ends up inside the output) is a **miss** and is compiled again; most of our work below was removing such differences. More: [how it works](https://github.com/jdx/mr-boxington/blob/v2.5.1/docs/how-it-works.md), [managed targets](https://github.com/jdx/mr-boxington/blob/v2.5.1/docs/managed-targets.md), [limits](https://github.com/jdx/mr-boxington/blob/v2.5.1/docs/limits.md).

## Final benchmark (20 Dec 2026)

One clean run on a quiet PC: no other builds, CPU at BIOS defaults, every mbx variant starting from a fresh empty cache, Aurora main `9233d08`, `cargo build -p aurora-viewer --locked` (dev profile). **mbx** = 2.5.1 as released; **+ PRs** = Aurora [#6898](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6898) and [#6940](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6940) merged locally; **+ share** = also `share_workspace_root` on. Build-script caching was on (the mbx default) in all mbx variants.

<p align="center"><img src="images/final-benchmark.svg" alt="Final benchmark in five panels: second clone, first build, one-line edit, undo, disk, for plain Cargo, mbx, mbx with PRs and mbx with PRs and share" width="960"></p>

| | Plain Cargo | mbx | mbx + PRs | mbx + PRs + share |
|---|---|---|---|---|
| First build, empty cache | 690 s | 875 s (+27 %) | 871 s (+26 %) | 807 s (+17 %) |
| Second fresh clone, same commit | 746 s | 504 s (55 hits / 7 misses) | 481 s (56 / 6) | **21.6 s (60 / 1)** |
| One-line edit, rebuild | 56 s | not measured | 62 s | 396 s first edit, then 47 s and 45 s |
| Undo that edit, rebuild | 57 s | not measured | 6.4 s | 4.0 s |
| Rebuild, nothing changed | 2.7 s | 11.5 s* | 3.3 s | 2.3 s |
| Disk for two clones' build output | 13.2 GB | 10.6 GB | 10.3 GB | 7.1 GB |

\* One-off, not investigated.

- **Where it costs:** the first build of a commit nothing has seen is 2–3 minutes slower with mbx, because it stores every result as it goes. That happens once per fresh cache, Rust upgrade or large dependency change.
- **Why the PRs need the setting:** without `share_workspace_root`, #6898 and #6940 save only about 23 s. The C++ object of `aurora_assets` still holds the clone's absolute path on Windows, so it and everything built on it (`aurora_net`, `aurora_viewer`) recompile. With the setting, mbx maps that path to a placeholder (fix 5). In a separate run (21 Dec, a slightly different setup) with the setting on but *without* the two PRs, a second clone still rebuilt `aurora_render` and `aurora_viewer` and took 532 s.
- **First edit in a cache-restored clone:** the app crate arrives from the cache without incremental state, so the first edit compiles it fully (396 s). Later edits take 45 s. Second clone plus first edit: 802 s plain, 543 s with mbx + PRs, 418 s with share.
- **Caveats:** one sample per cell (the share edit loop: three). Two fully cold plain builds differed by 8 % (690 vs 746 s). No compiler crash or retry during the run.

## Disk space

<p align="center"><img src="images/disk-projection.svg" alt="Projected new disk space for 1 to 10 clones: plain Cargo 6.6 GB per clone, 66 GB for ten; mbx 7.2 GB for the first and 3.4 GB per extra clone, 38 GB for ten" width="860"></p>

- **Per clone:** a plain `target` folder was 6.6–7.2 GB; an mbx managed target was 3.4 GiB, because its files are block-cloned from the cache on a [Dev Drive](https://learn.microsoft.com/en-us/windows/dev-drive/) (ReFS). Measured for two clones; the line beyond that is a straight projection.
- **With `share_workspace_root`** (not safe yet) the second clone added almost nothing (7.1 GB for both), until its first edit added 2.8 GB of incremental state.
- **The clones themselves** (source + `.git`, about 3.6 GB each) are not counted above.
- **A Dev Drive VHD grows but does not shrink** when files inside it are deleted; give space back with `diskpart` › `compact vdisk` (details in [docs/setup-windows.md](docs/setup-windows.md)).

<p align="center"><img src="images/disk-history.svg" alt="Our own PC: about 1,130 GB of build folders on three drives before; 234 GB on one Dev Drive after; cache 160.5 GiB if every project kept its own vs 16.4 GiB shared" width="860"></p>

This second chart is a snapshot of our own PC on 19 Dec, not a benchmark: the 1.13 TB built up over weeks of many projects and tools, and the two sides cover different work. What carries over: with one shared store and a size budget, build data cannot pile up per clone again.

## What you get today, and what is still in progress

**Works today with mbx 2.5.1 (official release):**

- 🟢 Caching inside Aurora's own build gate (`wrap_existing_wrapper = true`, mbx [#1241](https://github.com/jdx/mr-boxington/pull/1241)).
- 🟢 Dependency crates restored in every new clone, after branch switches and after `cargo clean`.
- 🟢 C and C++ built by build scripts (ring, mimalloc, ogg, hidapi, V-HACD…) reused across clones on Windows, also from a plain terminal (fixes 1 and 2). Exception: aws-lc-sys, see 🔴 [#1307](https://github.com/jdx/mr-boxington/issues/1307) below.
- 🟢 The app crate itself can be cached (fix 3), so undoing an edit or returning to a built state takes seconds.
- 🟢 Incremental compilation at Aurora's opt-level 1 (fix 7); with Aurora [#6879](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6879) (merged 21 Dec) no extra environment variable is needed.
- 🟢 Smaller build folders: one shared cache, block-cloned into each clone on a Dev Drive (Windows), APFS (macOS) or btrfs/XFS (Linux).

**Still in progress or experimental:**

| | Item | What it would add | State on 21 Dec |
|---|---|---|---|
| 🟡 | Aurora [#6898](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6898), [#6940](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6940) (fixes 6, 8) | `aurora_render` and `aurora_viewer` reusable across clones | Open, CI green, `waiting-for-slot`, no maintainer review yet |
| 🟡 | Fix for mbx [#1306](https://github.com/jdx/mr-boxington/issues/1306): [fork PR #6](https://github.com/SmurfCat1234/mr-boxington/pull/6) | Safe build-script caching on Windows; makes `share_workspace_root` usable again | Open, no reply yet |
| 🔵 | Fix for mbx [#1307](https://github.com/jdx/mr-boxington/issues/1307) | aws-lc-sys's 256 C files hit the cache on Windows (today they miss on every build) | Fix on a fork branch, PR not opened yet; Aurora check running |
| 🔵 | `share_workspace_root` | 22 s second clone | Off; waits for #1306 in a release |
| 🔵 | Re-measurement with today's safe Windows setting | A clean "today" number for the second clone | Running |
| ⚪ | mbx [#1305](https://github.com/jdx/mr-boxington/issues/1305) | `mbx explain` suggests the setting for C misses on `${workspace}` paths | Issue open, no reply |
| ⚪ | Carry incremental state between clones ([#1304](https://github.com/jdx/mr-boxington/discussions/1304)) | First edit in a new clone ~39 s instead of ~5–6 min (same commit only) | Idea posted, no reply |
| ⚪ | Concurrent clones wait for each other ([#1303](https://github.com/jdx/mr-boxington/discussions/1303)) | Two clones of one commit built at once share work (today +11 min CPU) | Idea posted, no reply |
| ⚪ | Windows memory accounting ([#1299](https://github.com/jdx/mr-boxington/discussions/1299), [#1300](https://github.com/jdx/mr-boxington/discussions/1300)) | mbx's memory-pressure scheduler working on Windows | Ideas posted, no reply |

## Choosing a cache: every tool we considered

<p align="center"><img src="images/tools-compared.svg" alt="Build time as percent of no-cache: sccache 80 and 106 percent, kache timed out and 53 percent, mbx 2.2.0 86 and 82 percent, mbx 2.5.1 127 and 68 percent; no-change rebuild 1, 188, 122, 24 and 3 to 12 seconds" width="900"></p>

The four upper rows come from our 18 Dec tool benchmark on an older Aurora commit and a busy PC, before mbx could cache inside Aurora's build gate; the mbx 2.5.1 row is the final benchmark. They show the shape, not exact minutes.

"Gate" = works with Aurora's build gate (a `rustc-wrapper`). Usable tools first, rejected ones below.

| Tool | Windows | Linux | macOS | Stable Rust | Gate | Hits across clones | C/C++ | Incremental | Maintenance (Dec 2026) | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| **[mbx](https://github.com/jdx/mr-boxington)** | ✅ | ✅ | ✅ Apple Silicon; Intel via cargo | ✅ | ✅ since 2.4.0 | ✅ deps today; workspace crates after #6898/#6940/#1306 | ✅ (⚠️ aws-lc-sys, #1307) | ✅ | Very active: 5 releases 16–21 Dec; our fixes merged within a day of each report | **Chosen** |
| [sccache](https://github.com/mozilla/sccache) | ✅ | ✅ | ✅ | ✅ | ✅ as the gate's next step | ⚠️ deps on a small project; none on Aurora (2nd clone 52 vs 49 min no-cache) | ✅ | ❌ skips incremental crates | Active | Little gain for clones; uninstalled |
| [kache](https://github.com/kunobi-ninja/kache) | ✅ | – | – | ✅ | ⚠️ as the gate's next step | ⚠️ 2nd clone 26 vs 49 min, but a no-change rebuild took 2 min | – | – | Not assessed | Slower and less complete than mbx |
| Cargo, one shared [`target` / `build-dir`](https://doc.rust-lang.org/cargo/reference/build-cache.html) | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ builds take turns (lock); a stale crate from another commit was reused (E0432) | ✅ (no caching) | ✅ | Built in | Not safe across clones |
| Cargo `-Zshared-object-storage` ([cargo#17453](https://github.com/rust-lang/cargo/issues/17453)) | ✅ | ✅ | ✅ | ❌ nightly | ✅ | ❌ disk only: −9 % (−16 % with trim-paths), no speed change | ❌ | ❌ workspace crates excluded | In development | Watch |
| [Forge](https://github.com/0xtlt/forge) | ⚠️ experimental opt-in | ✅ | ✅ | ⚠️ own backend only for 1.100.1/1.99.1/nightly; Aurora's 1.100.0 falls back to LLVM | ❌ replaces the wrapper | ✅ small test: 12 of 20 units | – | – | Active (v0.2.3, 18 Dec) | Rejected: bypasses the gate; its codegen is not rustc+LLVM output |
| [Relax](https://github.com/makepad/relax) | ⚠️ builds and runs; "Windows isn't tested" upstream | ✅ | ✅ | ✅ | ❌ not a rustc tool | ⚠️ per package, small test 6.8 vs 24 s | ❌ | – | Active | Rejected: JIT runner, produces no binaries, cannot build Aurora |
| [Blaze](https://github.com/indexable-inc/blaze) | ❌ no Windows release; MSVC builds broken (12 Dec) | ✅ | ✅ Apple Silicon | ❌ replaces rustc and Cargo | ❌ | – | – | – | Active | Rejected: no Windows; build scripts sandboxed with Linux features |
| [Flint](https://github.com/Ataraxy-Labs/flint) | ❌ does not compile on Windows | ✅ | ✅ Apple Silicon | ❌ nightly only | – | – | ❌ no COFF objects | – | Active | Rejected |

**Why mbx:** it is the only tool that runs on stable Rust on all three systems, caches *inside* Aurora's build gate, reuses C/C++ objects across clones, keeps incremental compilation, and has a maintainer who reviewed and shipped eight of our fixes in under two days. Its costs: a 17–27 % slower first build, and the Windows-only #1306/#1307 problems above.

## How we got here

<p align="center"><img src="images/journey.svg" alt="Time line from 17 to 21 Dec: problems found, our tests, released fixes, PRs in review and ideas without reply" width="860"></p>

The same story step by step, with every link. Colours as in the status key at the top.

| When | | What happened | Links |
|---|---|---|---|
| 17–18 Dec | 🔴 | Every task clone rebuilt Aurora from scratch (~1,060 build units); build folders had grown to about 1.13 TB | — |
| 18 Dec | 🔵 | Benchmarked [sccache](https://github.com/mozilla/sccache), [kache](https://github.com/kunobi-ninja/kache) and mbx 2.2.0 on Aurora; tried [Forge](https://github.com/0xtlt/forge), [Relax](https://github.com/makepad/relax), [Blaze](https://github.com/indexable-inc/blaze), [Flint](https://github.com/Ataraxy-Labs/flint) on Windows; tested Cargo's shared object storage | [cargo#17453](https://github.com/rust-lang/cargo/issues/17453) |
| 18 Dec | 🟢 | First-install fixes: doctor warning on NTFS, Scoop in the docs → released in v2.3.0 | [#1231](https://github.com/jdx/mr-boxington/pull/1231), [#1228](https://github.com/jdx/mr-boxington/pull/1228) |
| 18 Dec | 🟡 | WinGet package for mbx 2.2.0 (now out of date) | [winget-pkgs#510776](https://github.com/microsoft/winget-pkgs/pull/510776) |
| 18 Dec | 🔴 | mbx stepped aside for Aurora's build gate (a `rustc-wrapper`), so it cached nothing | [discussion #1239](https://github.com/jdx/mr-boxington/discussions/1239) |
| 18–19 Dec | 🟢 | mbx learns to cache inside a project's own wrapper and to handle `/EXPORT:` link flags → released in v2.4.0 | [#1241](https://github.com/jdx/mr-boxington/pull/1241), [#1240](https://github.com/jdx/mr-boxington/pull/1240), [v2.4.0](https://github.com/jdx/mr-boxington/releases/tag/v2.4.0) |
| 19 Dec | 🔴 | A second clone still rebuilt 10–44 steps: clone paths, timestamps and git files leaked into the cache keys | [misses by run](#our-eight-fixes) |
| 19–20 Dec | 🟢 | Six fixes, each reported as a discussion with a working fix → released in v2.5.0 | [#1251](https://github.com/jdx/mr-boxington/discussions/1251) → [#1253](https://github.com/jdx/mr-boxington/pull/1253); [#1254](https://github.com/jdx/mr-boxington/discussions/1254) → [#1260](https://github.com/jdx/mr-boxington/pull/1260), [#1266](https://github.com/jdx/mr-boxington/pull/1266), [#1289](https://github.com/jdx/mr-boxington/pull/1289); [#1255](https://github.com/jdx/mr-boxington/discussions/1255) → [#1262](https://github.com/jdx/mr-boxington/pull/1262); [#1256](https://github.com/jdx/mr-boxington/discussions/1256) → [#1259](https://github.com/jdx/mr-boxington/pull/1259); [#1257](https://github.com/jdx/mr-boxington/discussions/1257) → [#1270](https://github.com/jdx/mr-boxington/pull/1270); [#1258](https://github.com/jdx/mr-boxington/discussions/1258) → [#1261](https://github.com/jdx/mr-boxington/pull/1261); [v2.5.0](https://github.com/jdx/mr-boxington/releases/tag/v2.5.0) |
| 20 Dec | 🟡 | Two Aurora PRs: find the shader and skin folders at run time | [#6898](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6898), [#6940](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6940) |
| 20 Dec | 🔵 | Final benchmark: second clone 746 s plain, 504 s with mbx 2.5.1, 22 s with every fix and the share setting | [results](#final-benchmark-20-dec-2026) |
| 21 Dec | 🟢 | Aurora's dev profile gets `lto = "off"` (by another contributor; we posted a Windows test) | [#6879](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6879) |
| 21 Dec | 🔴 | A clone compiled another clone's generated file (found after turning `share_workspace_root` on) | [#1306](https://github.com/jdx/mr-boxington/issues/1306) |
| 21 Dec | 🔵 | Workaround: setting off, build-script caching off, 80 bad cache entries quarantined by a local scanner | [correction](#correction-share_workspace_root-is-off-again) |
| 21 Dec | 🟡 | Fix for #1306: every path spelling, incl. 8.3 short names; tests pass locally | [fork PR #6](https://github.com/SmurfCat1234/mr-boxington/pull/6) |
| 21 Dec | 🔴 | aws-lc-sys's 256 C files miss on every Windows build (8.3 short include paths) | [#1307](https://github.com/jdx/mr-boxington/issues/1307) |
| 21 Dec | 🔵 | Fix for #1307 on a fork branch: probe 256 of 256 hit; Aurora check running | — |
| 21 Dec | 🔵 | Linux check (GCC, WSL): Aurora's C++ is shared across clones, no extra fix needed | [Linux section](#-linux) |
| 21 Dec | 🔴 | `mbx explain` gives no hint for C misses on `${workspace}` paths | [#1305](https://github.com/jdx/mr-boxington/issues/1305) |
| 20–21 Dec | ⚪ | Ideas posted: Windows memory accounting, concurrent clones, carrying incremental state between clones | [#1299](https://github.com/jdx/mr-boxington/discussions/1299), [#1300](https://github.com/jdx/mr-boxington/discussions/1300), [#1303](https://github.com/jdx/mr-boxington/discussions/1303), [#1304](https://github.com/jdx/mr-boxington/discussions/1304) |

A per-item list with causes and follow-ups is in [docs/timeline.md](docs/timeline.md).

## Our eight fixes

<p align="center"><img src="images/misses-by-run.svg" alt="Second clone, cached versus rebuilt steps: run 4 14/10, run 5 16/44, run 6 51/10, run 7 59/1, 20 Dec 60/1" width="860"></p>

Each remaining miss had one concrete cause: something that differs between two clones got into the cache key, or mbx refused a build step it did not understand. Each mbx problem went to the maintainer as its own Discussion with a working fix; he merged his own versions on 19–20 Dec and they shipped in **mbx [v2.5.0](https://github.com/jdx/mr-boxington/releases/tag/v2.5.0) and [v2.5.1](https://github.com/jdx/mr-boxington/releases/tag/v2.5.1)** (21 Dec). Fixes 6 and 8 are Aurora changes.

| # | | What went wrong | Why | Fix | Where | Linux / macOS |
|---|---|---|---|---|---|---|
| 1 | 🟢 | C libraries (ring, mimalloc, ogg, hidapi, aws-lc…) rebuilt in every clone, and every Rust crate on top missed too | MSVC writes the folder path and timestamps into objects and archives | Map clone paths to a placeholder, drop timestamps | [disc #1254](https://github.com/jdx/mr-boxington/discussions/1254) → [#1260](https://github.com/jdx/mr-boxington/pull/1260), [#1266](https://github.com/jdx/mr-boxington/pull/1266); edge cases [#1289](https://github.com/jdx/mr-boxington/pull/1289) | not needed (MSVC only) |
| 2 | 🟢 | Fix 1 did nothing from a normal terminal | mbx looked for `cl.exe` only on `PATH` | Find `cl.exe` the way Visual Studio's tools do | [disc #1255](https://github.com/jdx/mr-boxington/discussions/1255) → [#1262](https://github.com/jdx/mr-boxington/pull/1262) | not needed |
| 3 | 🟢 | The app crate (8–11 min) was never cached | Its build script links the app icon/version resource; mbx treated the unknown linker input as unsafe | Recognise a compiled `.res` file and hash its content | [disc #1256](https://github.com/jdx/mr-boxington/discussions/1256) → [#1259](https://github.com/jdx/mr-boxington/pull/1259) | not needed (no `.res`) |
| 4 | 🟢 | `aurora-version` and 5 crates on it missed in every clone | Its build script watches git's log file, whose content differs per clone | Skip watched-file content for crates that cannot run code at compile time | [disc #1257](https://github.com/jdx/mr-boxington/discussions/1257) → [#1270](https://github.com/jdx/mr-boxington/pull/1270) | applies too |
| 5 | 🟢 | `aurora_assets` (C++) missed in every clone | The C++ compiler embeds the clone path in debug info, asserts and lambda names | Map the workspace root for C/C++ too, under `share_workspace_root` | [disc #1258](https://github.com/jdx/mr-boxington/discussions/1258) → [#1261](https://github.com/jdx/mr-boxington/pull/1261) | not needed for Aurora (measured, GCC) |
| 6 | 🟡 | `aurora_render` missed in every clone | Shader hot-reload bakes the source folder path into the code | Find the shader folder at run time | Aurora [#6898](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6898) | applies too |
| 7 | 🟢 | One-line edits took 8–9 min under mbx | mbx turned incremental off at opt-level 1 to dodge an old compiler bug | Allow it on Rust 1.100+, where the bug is fixed | [disc #1251](https://github.com/jdx/mr-boxington/discussions/1251) → [#1253](https://github.com/jdx/mr-boxington/pull/1253) | applies too |
| 8 | 🟡 | The app crate still missed in every clone | Skin and Blender add-on lookups bake the source folder path into the code | Find those folders at run time | Aurora [#6940](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6940) | applies too |

Before these, [discussion #1239](https://github.com/jdx/mr-boxington/discussions/1239) led to [#1241](https://github.com/jdx/mr-boxington/pull/1241) (cache inside a project's own `rustc-wrapper`) and [#1240](https://github.com/jdx/mr-boxington/pull/1240) (`/EXPORT:` link flags), both in [v2.4.0](https://github.com/jdx/mr-boxington/releases/tag/v2.4.0). Two install fixes shipped in [v2.3.0](https://github.com/jdx/mr-boxington/releases/tag/v2.3.0): [#1231](https://github.com/jdx/mr-boxington/pull/1231) (doctor warning on NTFS) and [#1228](https://github.com/jdx/mr-boxington/pull/1228) (Scoop in the docs).

## Other issues found along the way

| | Item | What | State on 21 Dec |
|---|---|---|---|
| 🔴🟡 | [#1306](https://github.com/jdx/mr-boxington/issues/1306) + [fork PR #6](https://github.com/SmurfCat1234/mr-boxington/pull/6) | Build-script output naming the checkout with escaped backslashes or 8.3 short names restored into other clones (Windows) | Issue open; fix tested locally (unit, probe, Windows e2e 13/13); fork CI did not run; no maintainer reply |
| 🔴🔵 | [#1307](https://github.com/jdx/mr-boxington/issues/1307) | aws-lc-sys passes 8.3 short `/I` paths while `cl /sourceDependencies` reports long ones, so the lookup key never equals the stored key: 256/256 C files miss on every build, even in the same clone, and nothing is stored | Issue open, no reply. Fix (2 files, +96/−4) on a fork branch: probe 256/256 hits, wall 55–65 s → 33 s. **In progress:** Aurora check with the fix; its second clone had **0 C-object misses** (was 256), but its wall time overlapped another benchmark and is not usable |
| ⚪ | [#1305](https://github.com/jdx/mr-boxington/issues/1305) | `mbx explain` should suggest `share_workspace_root` for C objects that miss on `${workspace}` paths | Open, no reply |
| ⚪ | [#1304](https://github.com/jdx/mr-boxington/discussions/1304) | Carry a crate's incremental state to a clone at another path (`-Zremap-cwd-prefix=.`): viewer 334 s → 39 s at the same commit; from 2–16 commits back 281–395 s, so it pays only at the same commit | Idea, no reply |
| ⚪ | [#1303](https://github.com/jdx/mr-boxington/discussions/1303) | Two clones of one commit built at the same time: 818 s for both, vs 800 s one after the other, and 650 s of duplicate compiler time | Idea, no reply |
| ⚪ | [#1299](https://github.com/jdx/mr-boxington/discussions/1299), [#1300](https://github.com/jdx/mr-boxington/discussions/1300) | mbx records no peak memory on Windows and its memory-pressure gate is inactive there | Ideas, no reply |
| 🔵 | Re-measurement | Second clone with build-script caching off (today's safe Windows setting), with and without `share_workspace_root` | **In progress** |
| 🔵 | Cargo [#17453](https://github.com/rust-lang/cargo/issues/17453) | Windows data for `-Zshared-object-storage`: −9 % disk, −16 % with trim-paths; PDBs never identical | Data prepared, not posted |
| 🟡 | [winget-pkgs#510776](https://github.com/microsoft/winget-pkgs/pull/510776) | WinGet package for mbx | Open since 18 Dec; still at version 2.2.0 |

## Earlier numbers (outdated)

These runs came before the final benchmark and are kept only as history. They used pre-release mbx builds, other Aurora commits, and often a busy PC (other builds running), so their minutes are **not comparable** with the final benchmark; the miss counts show the progression (see the [chart above](#our-eight-fixes)).

| Run (18–20 Dec) | mbx setup | Second clone: hits / misses | Note |
|---|---|---|---|
| Tool benchmark, 18 Dec | 2.2.0, gate not wrapped | 0 hits (mbx deferred to the gate) | Old Aurora commit before [#6766](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6766)/[#6779](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6779); no cache 49 min, sccache 52 min, kache 26 min, mbx 40 min |
| Run 4 | main with #1240 + #1241 | 14 / 10 | One-line edit 8–9.5 min (incremental off) |
| Run 5 | + fix 1 (inactive: plain terminal), incremental on | 16 / 44 | Edits 44–51 s |
| Run 6 | + fixes 1, 2 | 51 / 10 | |
| Run 7 | + fixes 4, 5, Aurora fix 6 | 59 / 1 | App crate still uncached (no fix 3) |
| 20 Dec | official main with fixes 1–5, 7 + Aurora fix 6 | 59 / 2 | 6 min 31 s on a busy PC |

## How this was measured, and what is not verified

- **Machine:** one Windows 11 PC (Ryzen 5 5600X, 64 GB RAM at 2133 MHz), MSVC 14.44, Rust 1.100.0 (pinned by Aurora). Cache and build output on a ReFS Dev Drive. CPU at BIOS defaults since 20 Dec; earlier runs used a manual all-core clock that later proved unstable. Every long build ran through a wrapper that reruns once if the compiler itself crashes; no rerun happened in the final benchmark.
- **Build:** `cargo build -p aurora-viewer --locked`, dev profile (opt-level 1, dependencies opt-level 3, `lto = "off"`). Plain Cargo runs called the rustup Cargo directly with no wrapper.
- **Counts:** hits and misses from mbx's own summary and `mbx explain --last`. Times are wall clock around the whole build.
- **Linux check:** WSL2 Ubuntu 24.04 on ext4, GCC 13.3, Rust 1.100, mbx 2.5.1 from the release archive, `share_workspace_root` on, `cargo build -p aurora-assets` in four clones.
- **Not verified:** the whole Aurora build on Linux or macOS (only the C++ check above ran on Linux; nothing on macOS); a clean second-clone time with today's safe Windows setting (running); repeat runs of the final benchmark (one sample per cell); the #1306 and #1307 fixes in upstream CI (fork CI did not start; tests ran locally); whether the maintainer accepts either fix.
- **`share_workspace_root` side effects (checked 20 Dec):** the app exe was byte-identical between two clones; panic messages keep relative paths. Debugger source paths in the PDB read `${workspace}\…`, one C++ assert text in V-HACD shows the placeholder, and paths into generated code can name the first clone's build folder.
- **Charts** are drawn by [tools/make_charts.py](tools/make_charts.py) from the numbers typed in it.

## Sources

mbx: [repository](https://github.com/jdx/mr-boxington) · docs: [installation](https://github.com/jdx/mr-boxington/blob/v2.5.1/docs/installation.md), [setup](https://github.com/jdx/mr-boxington/blob/v2.5.1/docs/setup.md), [configuration](https://github.com/jdx/mr-boxington/blob/v2.5.1/docs/configuration.md), [managed targets](https://github.com/jdx/mr-boxington/blob/v2.5.1/docs/managed-targets.md), [how it works](https://github.com/jdx/mr-boxington/blob/v2.5.1/docs/how-it-works.md), [limits](https://github.com/jdx/mr-boxington/blob/v2.5.1/docs/limits.md) · releases [v2.3.0](https://github.com/jdx/mr-boxington/releases/tag/v2.3.0), [v2.4.0](https://github.com/jdx/mr-boxington/releases/tag/v2.4.0), [v2.5.0](https://github.com/jdx/mr-boxington/releases/tag/v2.5.0), [v2.5.1](https://github.com/jdx/mr-boxington/releases/tag/v2.5.1) · issues [#1305](https://github.com/jdx/mr-boxington/issues/1305), [#1306](https://github.com/jdx/mr-boxington/issues/1306), [#1307](https://github.com/jdx/mr-boxington/issues/1307) · discussions [#1239](https://github.com/jdx/mr-boxington/discussions/1239), [#1251](https://github.com/jdx/mr-boxington/discussions/1251), [#1254](https://github.com/jdx/mr-boxington/discussions/1254)–[#1258](https://github.com/jdx/mr-boxington/discussions/1258), [#1287](https://github.com/jdx/mr-boxington/discussions/1287), [#1299](https://github.com/jdx/mr-boxington/discussions/1299), [#1300](https://github.com/jdx/mr-boxington/discussions/1300), [#1303](https://github.com/jdx/mr-boxington/discussions/1303), [#1304](https://github.com/jdx/mr-boxington/discussions/1304).
Aurora: [repository](https://github.com/Aurora-Viewer/Aurora-Viewer) · [#6898](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6898), [#6940](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6940), [#6879](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6879), [#6766](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6766), [#6779](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6779).
Other tools: [sccache](https://github.com/mozilla/sccache), [kache](https://github.com/kunobi-ninja/kache), [Forge](https://github.com/0xtlt/forge), [Relax](https://github.com/makepad/relax), [Blaze](https://github.com/indexable-inc/blaze), [Flint](https://github.com/Ataraxy-Labs/flint), [Cargo build cache](https://doc.rust-lang.org/cargo/reference/build-cache.html), [cargo#17453](https://github.com/rust-lang/cargo/issues/17453).
Windows: [Dev Drive](https://learn.microsoft.com/en-us/windows/dev-drive/), [Developer Mode](https://learn.microsoft.com/en-us/windows/apps/get-started/enable-your-device-for-development), [Scoop](https://scoop.sh/). Other installers: [mise](https://mise.jdx.dev/).

---

Text and figures: [CC BY 4.0](LICENSE). AI-assisted: written with Claude Code from our own measurement notes.
