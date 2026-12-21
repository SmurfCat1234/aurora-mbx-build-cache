# Faster Rust builds for Aurora Viewer with mbx

*As of 2026-12-21. All measurements are from one Windows 11 PC. Linux and macOS steps follow mbx's documentation and were not tested with Aurora.*

## Short answer

With the official mbx 2.5.1 build cache, a second fresh clone of an Aurora commit that was already built once took **8 min 24 s instead of 12 min 26 s** with plain Cargo (−32 %). With Aurora [#6898](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6898) and [#6940](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6940) merged and mbx's `share_workspace_root` on, the same build took **22 seconds** (60 of 61 build steps from cache). That 22-second setup is **not safe to use yet**: it depends on an mbx bug fix ([jdx/mr-boxington#1306](https://github.com/jdx/mr-boxington/issues/1306)) that is written but not released. See [Correction](#correction-share_workspace_root-is-off-again).

| Measured 20 Dec 2026 | Plain Cargo | mbx 2.5.1, default settings | mbx + #6898 + #6940 + `share_workspace_root` (needs #1306 fix) |
|---|---|---|---|
| Second fresh clone, same commit | 12 min 26 s | 8 min 24 s | **22 s** |
| Undo a one-line edit, rebuild | 57 s | 6 s | 4 s |
| One-line edit, rebuild | 56 s | 62 s | 45 s (from the second edit) |
| First build, empty cache | 11 min 30 s | 14 min 35 s (+27 %) | 13 min 27 s (+17 %) |
| Disk for two clones' build output | 13.2 GB | 10.6 GB | 7.1 GB |

The edit and undo rows of the middle column were measured with #6898/#6940 applied; same-clone edits do not depend on them.

- **What mbx gives today:** dependencies and C libraries come from the cache in every new clone, branch switch or `cargo clean`; undoing an edit is a cache hit (seconds instead of a minute); less disk on a Dev Drive. One-line edits cost about the same as plain Cargo. The first build of a new commit is 2–3 minutes slower while the cache fills.
- **Why #6898 and #6940 matter:** without them `aurora_render` and `aurora_viewer` read `CARGO_MANIFEST_DIR`, so mbx must rebuild them in every clone. They are most of the 8 minutes that remain. With both PRs merged and the #1306 fix released, a second clone of a built commit comes almost entirely from the cache. Both PRs are open, CI green, labelled `waiting-for-slot`.
- **The safe Windows setting we use now** (build-script caching off, see below) is slower than the 8 min 24 s above. A clean measurement of it is running; until it finishes, treat 8 min 24 s as the upper end of today's gain on Windows.

<p align="center"><img src="images/second-clone.svg" alt="Second fresh clone of the same commit: plain Cargo 746 s, mbx 504 s, mbx with #6898 and #6940 481 s, plus share_workspace_root 21.6 s (needs #1306 fix)" width="760"></p>

## Correction: `share_workspace_root` is off again

**On 21 Dec we turned `share_workspace_root` back off and also set `build_script_execution = false`.** An earlier version of this report recommended `share_workspace_root`; that advice is withdrawn until mbx releases the fix for [#1306](https://github.com/jdx/mr-boxington/issues/1306).

- **The bug (Windows):** Aurora's `aurora-i18n` build script writes `include_str!("…")` lines into its `OUT_DIR` with `{:?}`, which doubles every backslash in the path. mbx 2.5.1 searches build-script output for the checkout path only in its literal spelling, so it missed the escaped one, treated the result as portable, and **restored one clone's generated `locales.rs` into other clones**. Those clones then compiled the *first* clone's locale files.
- **Impact we saw:** two new clones failed with 17 errors after the first clone was deleted; one older checkout had pointed at a different PR's clone. If the first clone still exists, the build succeeds but can silently use another clone's (possibly edited) strings. The 22-second benchmark build was byte-identical only because both clones held the same commit.
- **Not only with `share_workspace_root`:** after turning that setting off, a rebuild still restored a foreign `locales.rs`. The build-script result is keyed the same way in every clone either way; `share_workspace_root` only adds a second set of keys.
- **What we did:** removed `share_workspace_root`; set `build_script_execution = false` (build scripts always run locally, nothing is stored or restored); moved the 16 bad cache entries to a quarantine folder; ran `cargo clean -p aurora-i18n` in the one affected checkout; added a local scheduled scanner that looks for cached build-script results naming another checkout (it found 64 more: 43 winresource `.rc` files, 14 aws-lc-sys results written with 8.3 short paths, 7 from our own test probes) and quarantines them.
- **The fix:** search every spelling of the checkout path (escaped `\\`, `/`, JSON, Windows 8.3 short names) and bump the cache-key version so old entries are never replayed. Unit tests, a two-checkout probe and mbx's Windows end-to-end suite (13/13, run locally) pass. It is in a fork pull request, [SmurfCat1234/mr-boxington#6](https://github.com/SmurfCat1234/mr-boxington/pull/6), linked on #1306, because the mbx repository only accepts pull requests from collaborators. As of 21 Dec 16:35 UTC the maintainer has not replied.
- **What the 22 s means now:** it is what a second clone costs once #1306 is fixed in a release *and* #6898/#6940 are merged. Until then, keep `share_workspace_root` off and, on Windows, `build_script_execution = false`.
- **If you already used `share_workspace_root` on Windows:** in each Aurora checkout run `cargo clean -p aurora-i18n`, then build once with `MBX_BUILD_SCRIPT_EXECUTION=0`.

Linux and macOS are most likely not affected: their paths have no backslashes for `{:?}` to escape, so mbx's literal search finds them (inferred from the root cause, not tested).

## Final benchmark (20 Dec 2026)

One clean run on a quiet PC: no other builds, CPU at BIOS defaults, every mbx variant starting from a fresh empty cache, Aurora main `9233d08`, `cargo build -p aurora-viewer --locked` (dev profile). **mbx** = 2.5.1 as released; **+ PRs** = Aurora #6898 and #6940 merged locally; **+ share** = also `share_workspace_root` on. Build-script caching was on (the mbx default) in all mbx variants.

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
- **Why the PRs need the setting:** without `share_workspace_root`, #6898 and #6940 save only about 23 s. The C++ object of `aurora_assets` still holds the clone's absolute path, so it and everything built on it (`aurora_net`, `aurora_viewer`) recompile. With the setting, mbx maps that path to a placeholder (fix 5). In a separate run (21 Dec, a slightly different setup) with the setting on but *without* the two PRs, a second clone still rebuilt `aurora_render` and `aurora_viewer` and took 532 s.
- **First edit in a cache-restored clone:** the app crate arrives from the cache without incremental state, so the first edit compiles it fully (396 s). Later edits take 45 s. Second clone plus first edit: 802 s plain, 543 s with mbx + PRs, 418 s with share.
- **Disk:** a managed target is 3.4 GiB per clone against 7.2 GB for a plain `target`, because files are block-cloned from the cache on a ReFS Dev Drive.
- **Caveats:** one sample per cell (the share edit loop: three). Two fully cold plain builds differed by 8 % (690 vs 746 s). No compiler crash or retry during the run.

## What you get today, and what is still in progress

**Works today with mbx 2.5.1 (official release):**

- Caching inside Aurora's own build gate (`wrap_existing_wrapper = true`, mbx #1241).
- Dependency crates restored in every new clone, after branch switches and after `cargo clean`.
- C and C++ built by build scripts (ring, mimalloc, ogg, hidapi, V-HACD…) reused across clones on Windows, also from a plain terminal (fixes 1 and 2). Exception: aws-lc-sys, see #1307 below.
- The app crate itself can be cached (fix 3), so undoing an edit or returning to a built state takes seconds.
- Incremental compilation at Aurora's opt-level 1 (fix 7); with Aurora [#6879](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6879) (merged 21 Dec) no extra environment variable is needed.
- Smaller build folders: one shared cache, block-cloned into each clone on a Dev Drive (Windows), APFS (macOS) or btrfs/XFS (Linux).

**Still in progress or experimental:**

| Item | What it would add | State on 21 Dec |
|---|---|---|
| Aurora #6898, #6940 (fixes 6, 8) | `aurora_render` and `aurora_viewer` reusable across clones | Open, CI green, `waiting-for-slot`, no maintainer review yet |
| mbx #1306 fix | Safe build-script caching on Windows; makes `share_workspace_root` usable again | Fork PR #6 open, no reply yet |
| mbx #1307 fix | aws-lc-sys's 256 C files hit the cache on Windows (today they miss on every build) | Issue open, fix on a fork branch, PR not opened yet; Aurora check running |
| `share_workspace_root` | 22 s second clone | Off; waits for #1306 in a release |
| mbx #1305 | `mbx explain` suggests the setting for C misses on `${workspace}` paths | Issue open, no reply |
| Carry incremental state between clones ([#1304](https://github.com/jdx/mr-boxington/discussions/1304)) | First edit in a new clone ~39 s instead of ~5–6 min (same commit only) | Idea posted, no reply |
| Concurrent clones wait for each other ([#1303](https://github.com/jdx/mr-boxington/discussions/1303)) | Two clones of one commit built at once share work (today +11 min CPU) | Idea posted, no reply |
| Windows memory accounting ([#1299](https://github.com/jdx/mr-boxington/discussions/1299), [#1300](https://github.com/jdx/mr-boxington/discussions/1300)) | mbx's memory-pressure scheduler working on Windows | Ideas posted, no reply |

## Install and use

Short version below; step-by-step pages: [Windows](docs/setup-windows.md) · [Linux](docs/setup-linux.md) · [macOS](docs/setup-macos.md).

| | Windows 11 | Linux | macOS |
|---|---|---|---|
| Install | `scoop install mr-boxington`, or the release `.zip` (check `SHA256SUMS`) | release `.tar.gz` (x86_64/ARM64, glibc or musl), `cargo install mbx --locked`, mise, Nix | release `.tar.gz` (Apple Silicon only), `cargo install mbx --locked` (Intel), mise, Nix |
| Space saving needs | a ReFS **Dev Drive** for the cache (Windows never hard links; NTFS = full copies) and Developer Mode (for the `target` link) | btrfs, XFS (`reflink=1`), ZFS 2.2+: nothing to do; ext4 still hard links libraries | nothing: APFS clones files |
| Make `cargo` use mbx | `mbx setup`, new terminal | `mbx setup`, add `~/.local/share/mbx/bin` to `PATH` | `mbx setup`, add `~/Library/Application Support/mbx/bin` to `PATH` |
| Check | `mbx doctor` should say reflink | `mbx doctor` | `mbx doctor` |
| Tested by us with Aurora | **yes** | one check only (C++ part, WSL, see below) | no |

Settings we use (`%APPDATA%\mbx\config.toml` on Windows, `~/.config/mbx/config.toml` on Linux, `~/Library/Application Support/mbx/config.toml` on macOS):

```toml
cache_dir = 'R:\mbx'              # a folder on the Dev Drive / clone-capable filesystem
wrap_existing_wrapper = true      # cache inside Aurora's build gate (harmless without it)
build_script_execution = false    # WINDOWS ONLY, until the #1306 fix is released

[gc]
max_total_size = "200GiB"         # cache + managed targets + incremental state
[target]
max_age = "14d"                   # drop a checkout's build output after 14 days unused
```

**Linux (GCC 13.3, measured in WSL2 Ubuntu 24.04, 21 Dec):** Aurora's C++ (V-HACD in `aurora-assets`) is shared across clones with `share_workspace_root`: three more clones built it in 1–4 s, 4 hits / 0 misses each, no extra fix needed. Its build script passes relative source paths, so GCC's `__FILE__` holds no checkout path. (GCC and Clang get only `-fdebug-prefix-map` from mbx, so a workspace build script that passes *absolute* paths would still miss; Aurora's does not.) macOS/Clang: untested, expected the same.

Do **not** set `share_workspace_root = true` until #1306 is fixed in a release. After a build, `mbx stats` and `mbx explain --last` show hits and misses.

## Choosing a cache: every tool we considered

✅ yes · ⚠️ partly or with caveats · ❌ no · – not checked. "Gate" = works with Aurora's build gate (a `rustc-wrapper`).

| Tool | Windows | Linux | macOS | Stable Rust | Gate | Hits across clones | C/C++ | Incremental | Maintenance (Dec 2026) | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| **mbx** (jdx/mr-boxington) | ✅ | ✅ | ✅ Apple Silicon; Intel via cargo | ✅ | ✅ since 2.4.0 | ✅ deps today; workspace crates after #6898/#6940/#1306 | ✅ (⚠️ aws-lc-sys, #1307) | ✅ | Very active: 5 releases 16–21 Dec; our fixes merged within a day of each report | **Chosen** |
| sccache | ✅ | ✅ | ✅ | ✅ | ✅ as the gate's next step | ⚠️ deps on a small project; none on Aurora (2nd clone 52 vs 49 min no-cache) | ✅ | ❌ skips incremental crates | Active | Little gain for clones; uninstalled |
| kache | ✅ | – | – | ✅ | ⚠️ as the gate's next step | ⚠️ 2nd clone 26 vs 49 min, but a no-change rebuild took 2 min | – | – | Not assessed | Slower and less complete than mbx |
| Cargo, one shared `target` / `build-dir` | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ builds take turns (lock); a stale crate from another commit was reused (E0432) | ✅ (no caching) | ✅ | Built in | Not safe across clones |
| Cargo `-Zshared-object-storage` | ✅ | ✅ | ✅ | ❌ nightly | ✅ | ❌ disk only: −9 % (−16 % with trim-paths), no speed change | ❌ | ❌ workspace crates excluded | In development (cargo#17453) | Watch |
| Forge (0xtlt/forge) | ⚠️ experimental opt-in | ✅ | ✅ | ⚠️ own backend only for 1.100.1/1.99.1/nightly; Aurora's 1.100.0 falls back to LLVM | ❌ replaces the wrapper | ✅ small test: 12 of 20 units | – | – | Active (v0.2.3, 18 Dec) | Rejected: bypasses the gate; its codegen is not rustc+LLVM output |
| Relax (makepad/relax) | ⚠️ builds and runs; "Windows isn't tested" upstream | ✅ | ✅ | ✅ | ❌ not a rustc tool | ⚠️ per package, small test 6.8 vs 24 s | ❌ | – | Active | Rejected: JIT runner, produces no binaries, cannot build Aurora |
| Blaze (indexable-inc/blaze) | ❌ no Windows release; MSVC builds broken (12 Dec) | ✅ | ✅ Apple Silicon | ❌ replaces rustc and Cargo | ❌ | – | – | – | Active | Rejected: no Windows; build scripts sandboxed with Linux features |
| Flint (Ataraxy-Labs/flint) | ❌ does not compile on Windows | ✅ | ✅ Apple Silicon | ❌ nightly only | – | – | ❌ no COFF objects | – | Active | Rejected |

The sccache and kache minutes come from the 18 Dec tool benchmark on an older Aurora commit and a busy PC (see [Earlier numbers](#earlier-numbers-outdated)); they are not comparable with the final benchmark.

**Why mbx:** it is the only tool that runs on stable Rust on all three systems, caches *inside* Aurora's build gate, reuses C/C++ objects across clones, keeps incremental compilation, and has a maintainer who reviewed and shipped eight of our fixes in under two days. Its costs: a 17–27 % slower first build, and the Windows-only #1306/#1307 problems above.

## How we got here

```mermaid
flowchart TD
  classDef problem fill:#f9bebe,stroke:#a33,color:#000
  classDef released fill:#caecc8,stroke:#383,color:#000
  classDef open fill:#f9dca4,stroke:#a70,color:#000
  classDef noreply fill:#e0e0e0,stroke:#666,color:#000
  classDef local fill:#cce3fd,stroke:#36a,color:#000

  P0["Problem: every task clone rebuilds Aurora from scratch<br/>~1,060 build units, ~1.1 TB of build folders"]:::problem
  T1["Tool benchmark 18 Dec<br/>sccache / kache / mbx 2.2.0"]:::local
  T2["Blaze / Flint / Forge / Relax<br/>on Windows: rejected"]:::local
  T3["Cargo shared object storage<br/>nightly, disk only"]:::local
  P0 --> T1 & T2 & T3
  T1 -->|"mbx chosen; blocked by Aurora's build gate"| G1["#1239 wrapper + /EXPORT"]:::released
  G1 --> B1["#1241 wrap_existing_wrapper<br/>v2.4.0"]:::released
  G1 --> B2["#1240 /EXPORT<br/>v2.4.0"]:::released
  B1 & B2 --> R4["Runs 4-7: second clone still<br/>10-44 misses"]:::local
  R4 --> F1["Fix 1 MSVC C objects<br/>#1260 #1266 #1289, v2.5.0"]:::released
  F1 --> F2["Fix 2 find cl.exe<br/>#1262, v2.5.0"]:::released
  R4 --> F3["Fix 3 app icon resource<br/>#1259, v2.5.0"]:::released
  R4 --> F4["Fix 4 git metadata<br/>#1270, v2.5.0"]:::released
  R4 --> F5["Fix 5 C++ workspace root<br/>#1261, v2.5.0"]:::released
  R4 --> F7["Fix 7 incremental at opt-level 1<br/>#1251 -> #1253, v2.5.0"]:::released
  R4 --> F6["Fix 6 render shader path<br/>Aurora #6898"]:::open
  R4 --> F8["Fix 8 viewer skins path<br/>Aurora #6940"]:::open
  F1 & F2 & F3 & F4 & F5 & F6 & F7 & F8 --> BF["Final benchmark 20 Dec<br/>2nd clone 746 s -> 504 s; 22 s with share"]:::local
  BF --> H1305["#1305 explain hint"]:::noreply
  BF --> SWR["share_workspace_root on, 21 Dec"]:::local
  SWR --> I1306["#1306 build-script OUT_DIR<br/>restored into other clones"]:::problem
  I1306 --> OFF["share off + build_script_execution = false<br/>16 entries quarantined"]:::local
  I1306 --> GUARD["Local scanner<br/>found 64 more entries"]:::local
  GUARD -->|"8.3 short paths"| FIX6["Fix PR SmurfCat1234/mr-boxington#6"]:::open
  I1306 --> FIX6
  BF --> DEDUP["Concurrent clones test"]:::local
  DEDUP --> D1303["#1303 idea"]:::noreply
  DEDUP --> I1307["#1307 aws-lc-sys C misses<br/>every build (8.3 /I paths)"]:::problem
  I1307 --> FX1307["Fix branch, PR not opened<br/>Aurora check running"]:::local
  BF --> RS["Rebuild-scope research"]:::local
  RS --> D1304["#1304 carry incremental state"]:::noreply
  T1 --> SCHED["Windows memory research"]:::local
  SCHED --> D1299["#1299 / #1300 ideas"]:::noreply
```

Green = released in an official mbx release · amber = open, waiting for review · grey = posted, no reply yet · blue = our local research or tool · red = a problem or bug. A per-item list with links is in [docs/timeline.md](docs/timeline.md).

## Our eight fixes

Each remaining miss had one concrete cause: something that differs between two clones got into the cache key, or mbx refused a build step it did not understand. Each mbx problem went to the maintainer as its own Discussion with a working fix; he merged his own versions on 19–20 Dec and they shipped in **mbx v2.5.0 and v2.5.1** (21 Dec). Fixes 6 and 8 are Aurora changes.

| # | What went wrong | Why | Fix | Where | Status |
|---|---|---|---|---|---|
| 1 | C libraries (ring, mimalloc, ogg, hidapi, aws-lc…) rebuilt in every clone, and every Rust crate on top missed too | MSVC writes the folder path and timestamps into objects and archives | Map clone paths to a placeholder, drop timestamps | [disc #1254](https://github.com/jdx/mr-boxington/discussions/1254) → [#1260](https://github.com/jdx/mr-boxington/pull/1260), [#1266](https://github.com/jdx/mr-boxington/pull/1266); edge cases [#1289](https://github.com/jdx/mr-boxington/pull/1289) | Released v2.5.0 |
| 2 | Fix 1 did nothing from a normal terminal | mbx looked for `cl.exe` only on `PATH` | Find `cl.exe` the way Visual Studio's tools do | [disc #1255](https://github.com/jdx/mr-boxington/discussions/1255) → [#1262](https://github.com/jdx/mr-boxington/pull/1262) | Released v2.5.0 |
| 3 | The app crate (8–11 min) was never cached | Its build script links the app icon/version resource; mbx treated the unknown linker input as unsafe | Recognise a compiled `.res` file and hash its content | [disc #1256](https://github.com/jdx/mr-boxington/discussions/1256) → [#1259](https://github.com/jdx/mr-boxington/pull/1259) | Released v2.5.0 |
| 4 | `aurora-version` and 5 crates on it missed in every clone | Its build script watches git's log file, whose content differs per clone | Skip watched-file content for crates that cannot run code at compile time | [disc #1257](https://github.com/jdx/mr-boxington/discussions/1257) → [#1270](https://github.com/jdx/mr-boxington/pull/1270) | Released v2.5.0 |
| 5 | `aurora_assets` (C++) missed in every clone | The C++ compiler embeds the clone path in debug info, asserts and lambda names | Map the workspace root for C/C++ too, under `share_workspace_root` | [disc #1258](https://github.com/jdx/mr-boxington/discussions/1258) → [#1261](https://github.com/jdx/mr-boxington/pull/1261) | Released v2.5.0 (Linux/GCC: not needed for Aurora, measured) |
| 6 | `aurora_render` missed in every clone | Shader hot-reload bakes the source folder path into the code | Find the shader folder at run time | Aurora [#6898](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6898) | Open, waiting for review |
| 7 | One-line edits took 8–9 min under mbx | mbx turned incremental off at opt-level 1 to dodge an old compiler bug | Allow it on Rust 1.100+, where the bug is fixed | [disc #1251](https://github.com/jdx/mr-boxington/discussions/1251) → [#1253](https://github.com/jdx/mr-boxington/pull/1253) | Released v2.5.0 |
| 8 | The app crate still missed in every clone | Skin and Blender add-on lookups bake the source folder path into the code | Find those folders at run time | Aurora [#6940](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6940) | Open, waiting for review |

Before these, [discussion #1239](https://github.com/jdx/mr-boxington/discussions/1239) led to [#1241](https://github.com/jdx/mr-boxington/pull/1241) (cache inside a project's own `rustc-wrapper`) and [#1240](https://github.com/jdx/mr-boxington/pull/1240) (`/EXPORT:` link flags), both in v2.4.0. Two install fixes shipped in v2.3.0: [#1231](https://github.com/jdx/mr-boxington/pull/1231) (doctor warning on NTFS) and [#1228](https://github.com/jdx/mr-boxington/pull/1228) (Scoop in the docs).

## Other issues found along the way

| Item | What | State on 21 Dec |
|---|---|---|
| [#1306](https://github.com/jdx/mr-boxington/issues/1306) + [fork PR #6](https://github.com/SmurfCat1234/mr-boxington/pull/6) | Build-script output naming the checkout with escaped backslashes or 8.3 short names restored into other clones (Windows) | Issue open; fix tested locally (unit, probe, Windows e2e 13/13); fork CI did not run; no maintainer reply |
| [#1307](https://github.com/jdx/mr-boxington/issues/1307) | aws-lc-sys passes 8.3 short `/I` paths while `cl /sourceDependencies` reports long ones, so the lookup key never equals the stored key: 256/256 C files miss on every build, even in the same clone, and nothing is stored | Issue open, no reply. Fix (2 files, +96/−4) on a fork branch: probe 256/256 hits, wall 55–65 s → 33 s. Aurora check in progress: second clone with the fix had **0 C-object misses** (was 256); its wall time overlapped another benchmark and is not usable |
| [#1305](https://github.com/jdx/mr-boxington/issues/1305) | `mbx explain` should suggest `share_workspace_root` for C objects that miss on `${workspace}` paths | Open, no reply |
| [#1304](https://github.com/jdx/mr-boxington/discussions/1304) | Carry a crate's incremental state to a clone at another path (`-Zremap-cwd-prefix=.`): viewer 334 s → 39 s at the same commit; from 2–16 commits back 281–395 s, so it pays only at the same commit | Idea, no reply |
| [#1303](https://github.com/jdx/mr-boxington/discussions/1303) | Two clones of one commit built at the same time: 818 s for both, vs 800 s one after the other, and 650 s of duplicate compiler time | Idea, no reply |
| [#1299](https://github.com/jdx/mr-boxington/discussions/1299), [#1300](https://github.com/jdx/mr-boxington/discussions/1300) | mbx records no peak memory on Windows and its memory-pressure gate is inactive there | Ideas, no reply |
| Re-measurement | Second clone with build-script caching off (today's safe Windows setting), with and without `share_workspace_root` | Running |
| Cargo [#17453](https://github.com/rust-lang/cargo/issues/17453) | Windows data for `-Zshared-object-storage`: −9 % disk, −16 % with trim-paths; PDBs never identical | Data prepared, not posted |

## Earlier numbers (outdated)

These runs came before the final benchmark and are kept only as history. They used pre-release mbx builds, other Aurora commits, and often a busy PC (other builds running), so their minutes are **not comparable** with the final benchmark; the miss counts show the progression.

| Run (18–20 Dec) | mbx setup | Second clone: hits / misses | Note |
|---|---|---|---|
| Tool benchmark, 18 Dec | 2.2.0, gate not wrapped | 0 hits (mbx deferred to the gate) | Old Aurora commit before #6766/#6779; no cache 49 min, sccache 52 min, kache 26 min, mbx 40 min |
| Run 4 | main with #1240 + #1241 | 14 / 10 | One-line edit 8–9.5 min (incremental off) |
| Run 5 | + fix 1 (inactive: plain terminal), incremental on | 16 / 44 | Edits 44–51 s |
| Run 6 | + fixes 1, 2 | 51 / 10 | |
| Run 7 | + fixes 4, 5, Aurora fix 6 | 59 / 1 | App crate still uncached (no fix 3) |
| 20 Dec | official main with fixes 1–5, 7 + Aurora fix 6 | 59 / 2 | 6 min 31 s on a busy PC |

## How this was measured, and what is not verified

- **Machine:** one Windows 11 PC (Ryzen 5 5600X, 64 GB RAM at 2133 MHz), MSVC 14.44, Rust 1.100.0 (pinned by Aurora). Cache and build output on a ReFS Dev Drive. CPU at BIOS defaults since 20 Dec; earlier runs used a manual all-core clock that later proved unstable. Every long build ran through a wrapper that reruns once if the compiler itself crashes; no rerun happened in the final benchmark.
- **Build:** `cargo build -p aurora-viewer --locked`, dev profile (opt-level 1, dependencies opt-level 3, `lto = "off"`). Plain Cargo runs called the rustup Cargo directly with no wrapper.
- **Counts:** hits and misses from mbx's own summary and `mbx explain --last`. Times are wall clock around the whole build.
- **Not verified:** any Linux or macOS number (only the C++ fix-5 check ran on Linux, in WSL; macOS nothing); a clean second-clone time with today's safe Windows setting (running); repeat runs of the final benchmark (one sample per cell); the #1306 and #1307 fixes in upstream CI (fork CI did not start; tests ran locally); whether the maintainer accepts either fix.
- **`share_workspace_root` side effects (checked 20 Dec):** the app exe was byte-identical between two clones; panic messages keep relative paths. Debugger source paths in the PDB read `${workspace}\…`, one C++ assert text in V-HACD shows the placeholder, and paths into generated code can name the first clone's build folder.

## Sources

mbx: [repository](https://github.com/jdx/mr-boxington) · releases [v2.3.0](https://github.com/jdx/mr-boxington/releases/tag/v2.3.0), [v2.4.0](https://github.com/jdx/mr-boxington/releases/tag/v2.4.0), [v2.5.0](https://github.com/jdx/mr-boxington/releases/tag/v2.5.0), [v2.5.1](https://github.com/jdx/mr-boxington/releases/tag/v2.5.1) · issues [#1305](https://github.com/jdx/mr-boxington/issues/1305), [#1306](https://github.com/jdx/mr-boxington/issues/1306), [#1307](https://github.com/jdx/mr-boxington/issues/1307) · discussions [#1239](https://github.com/jdx/mr-boxington/discussions/1239), [#1251](https://github.com/jdx/mr-boxington/discussions/1251), [#1254](https://github.com/jdx/mr-boxington/discussions/1254)–[#1258](https://github.com/jdx/mr-boxington/discussions/1258), [#1287](https://github.com/jdx/mr-boxington/discussions/1287), [#1299](https://github.com/jdx/mr-boxington/discussions/1299), [#1300](https://github.com/jdx/mr-boxington/discussions/1300), [#1303](https://github.com/jdx/mr-boxington/discussions/1303), [#1304](https://github.com/jdx/mr-boxington/discussions/1304). Aurora: [#6898](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6898), [#6940](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6940), [#6879](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6879), [#6766](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6766), [#6779](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6779). Other tools: [sccache](https://github.com/mozilla/sccache), [Forge](https://github.com/0xtlt/forge), [Relax](https://github.com/makepad/relax), [Blaze](https://github.com/indexable-inc/blaze), [Flint](https://github.com/Ataraxy-Labs/flint), [cargo#17453](https://github.com/rust-lang/cargo/issues/17453).

---

Text and figures: [CC BY 4.0](LICENSE). AI-assisted: written with Claude Code from our own measurement notes.
