# mbx on Windows, Linux and macOS: what differs

*Part of [Faster new clones of Aurora Viewer](../README.md). As of 2026-12-25: newest release mbx v2.6.0. The marks and archive names were read in v2.5.1.*

Marks: **[V]** read in mbx v2.5.1 source or docs on 2026-12-21; **[2]** documentation claim, not checked further; **[I]** our inference. The whole of Aurora was tested on Windows and on one Mac ([M4](../README.md#on-a-mac)); on Linux so far only its C++ part (WSL2).

## Support matrix

| | Windows 11 | Linux | macOS |
|---|---|---|---|
| Prebuilt binary (v2.5.1) | x86_64 + ARM64 `.zip` [V] | x86_64 + ARM64, glibc and static musl `.tar.gz` [V] | **Apple Silicon only** (`aarch64-apple-darwin`) [V]. Intel Mac: `cargo install mbx --locked` [V docs] |
| Other install methods | Scoop `mr-boxington` (main bucket), cargo, mise [V docs] | mise, cargo, Nix flake (x86_64 + ARM64) [V docs] | mise, cargo, Nix flake (x86_64 + ARM64) [V docs]. No Homebrew formula mentioned in the docs [V: not in installation.md] |
| Upstream CI runs tests on it | yes, `windows-latest` [V] | yes, `ubuntu-latest` + Linux runners [V] | yes, `macos-latest` [V] |
| Cache works | yes [V, our daily use] | yes [V, small projects in WSL2, 24 Dec] | yes [V, Aurora on an M4, 24 and 26 Dec] |
| Copy-on-write restore (reflink) | ReFS / Dev Drive only (`FSCTL_DUPLICATE_EXTENTS_TO_FILE`) [V source] | Btrfs, XFS with `reflink=1`, ZFS (block cloning) [V docs], bcachefs [I: supports `FICLONE`]; via `FICLONE` ioctl [V source] | APFS (`clonefile`) [V source] — the default macOS filesystem |
| Fallback without reflink | **copy** (never hard links on Windows) [V source: `hard_link_cached_output` returns false on `cfg(windows)`] | **hard link** for `.rlib`/`.rmeta`, proc macros, build scripts, test/bench harnesses; copy for bins, examples, cdylib/dylib/staticlib [V source+docs] | same as Linux (rarely needed: APFS clones) [V] |
| Managed `target` symlink | a symlink with Developer Mode (or admin), otherwise a junction since 2.5.0 ([#1295](https://github.com/jdx/mr-boxington/pull/1295); not tested by us) [V docs] | works by default [V docs] | works by default [V docs] |
| Default `cache_dir` | `%LOCALAPPDATA%\mbx` [V] | `~/.cache/mbx` (`$XDG_CACHE_HOME`) [V] | `~/Library/Caches/mbx` [V] |
| Config file | `%APPDATA%\mbx\config.toml` [V] | `~/.config/mbx/config.toml` (`$XDG_CONFIG_HOME`) [V] | `~/Library/Application Support/mbx/config.toml`, or `$XDG_CONFIG_HOME/mbx/config.toml` if that variable is an absolute path [V] |
| Cargo shim dir after `mbx setup` | `%LOCALAPPDATA%\mbx\bin` (ours) [V] | `~/.local/share/mbx/bin` [V docs] | `~/Library/Application Support/mbx/bin` [V docs] |
| NFS cache/target | not checked [V docs] | refused [V docs] | refused [V docs] |
| Native link caching | link.exe / lld-link, keyed on MSVC + SDK + CRT [V docs] | cc driver + linker + startup objects/libc [V docs] | cc driver + linker + SDK (needs `xcrun`) [V docs] |
| C/C++ caching (cc / cmake crates) | yes, cl.exe adapter [V docs] | yes, gcc/clang [V docs] | yes, clang [V docs] |
| Aurora tested by us | **yes** (most of our numbers) | C++ part only (WSL2, 21 Dec) | **yes**, [timed on an M4](../README.md#on-a-mac) (26 Dec, mbx 2.6.0) |

Key rule for space saving, all three OSes [V docs + source]: the cache store and the target directory must be on **the same filesystem/volume**. Managed targets live under `<cache_dir>/targets/` by default, so where the **checkout** lives does not matter: only `cache_dir` (and `target.root`, if you set it) must sit on a clone-capable filesystem. A `target.root` on another volume gets plain copies; moving managed targets across volumes deletes the old outputs instead of copying them (they are restored from the cache on the next build).

## Our fixes and issues: which OS they matter on

| # | What | Upstream | Windows | Linux / macOS |
|---|---|---|---|---|
| fix 1 | MSVC objects and `lib.exe` archive dates made reproducible across checkouts | [jdx/mr-boxington#1260](https://github.com/jdx/mr-boxington/pull/1260), [#1266](https://github.com/jdx/mr-boxington/pull/1266) (merged) [V] | yes | no (MSVC-only) [I] |
| fix 2 | Find `cl.exe` outside a developer prompt | [#1262](https://github.com/jdx/mr-boxington/pull/1262) (merged) [V] | yes | no [I] |
| fix 3 | Cache a binary that links a `.res` icon/version resource (winresource) | [#1259](https://github.com/jdx/mr-boxington/pull/1259) (merged) [V] | yes | no (no `.res` on Unix) [I] |
| fix 4 | Share a crate whose build script watches `.git` metadata (`aurora-version`) | [#1270](https://github.com/jdx/mr-boxington/pull/1270) (merged) [V] | yes | **yes**, OS-independent [I] |
| fix 5 | Map the workspace root for build-script C/C++ under `share_workspace_root` | [#1261](https://github.com/jdx/mr-boxington/pull/1261) (merged) [V] | yes (`/pathmap`, also rewrites `__FILE__`) | **not needed for Aurora** [V, measured 21 Dec in WSL2 Ubuntu 24.04, GCC 13.3, mbx v2.5.1]: GCC/Clang only get `-fdebug-prefix-map`, which does not touch `__FILE__`, but `aurora-assets`' build script passes `native/vhacd/bridge.cpp` as a relative path, so `__FILE__` holds no checkout path; clones b/c/d built it in 1–4 s, 4 hits / 0 misses. A workspace build script that passes absolute paths would still miss (probe). macOS/Clang: not needed for Aurora either; on our Mac a new clone took 37 of its 38 steps from the cache [V, 24 Dec] |
| fix 6 | Find the shader reload folder at run time, not from `CARGO_MANIFEST_DIR` | [Aurora-Viewer#6898](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6898) (merged 21 Dec) [V] | yes | yes (only matters with `share_workspace_root`) [I] |
| fix 7 | Keep incremental state for opt-level 1 compiles | [#1253](https://github.com/jdx/mr-boxington/pull/1253) (merged) [V] | yes | **yes**, OS-independent [I] |
| fix 8 | Find the skins folder at run time, not from `CARGO_MANIFEST_DIR` | [Aurora-Viewer#6940](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6940) (merged 21 Dec) [V] | yes | yes (only with `share_workspace_root`) [I] |
| — | `mbx explain` should suggest `share_workspace_root` when a C object misses on `${workspace}` | [#1305](https://github.com/jdx/mr-boxington/issues/1305), fixed by [#1316](https://github.com/jdx/mr-boxington/pull/1316) (released in v2.6.0) [V] | yes | the hint would apply there too, but on GCC/Clang the root map cannot fix `__FILE__`, so the hint should be worded differently there [I] |
| — | Build-script `OUT_DIR` naming the manifest dir with escaped backslashes restored into other checkouts | [#1306](https://github.com/jdx/mr-boxington/issues/1306), fixed by [#1320](https://github.com/jdx/mr-boxington/pull/1320) and [#1333](https://github.com/jdx/mr-boxington/pull/1333) (released in v2.6.0) [V] | yes → with 2.5.1 or older, set `build_script_execution = false`; 2.6.0 has the fix | not affected: Unix paths have no `\` for `{:?}` to escape, so mbx's literal path scan finds them [I from [#1306](https://github.com/jdx/mr-boxington/issues/1306)'s root-cause analysis] |

Aurora's build gate is not Windows-only: `scripts/common.ps1` builds it with a platform-specific extension (`$IsWindows` / `$IsLinux` / `$IsMacOS` branches) and writes `<root>/.cargo/config.toml` from `check.ps1` and `new-task.ps1` [V, Aurora 23a1dd1c]. So `wrap_existing_wrapper = true` is the right default for Aurora developers on every OS that runs those scripts with pwsh [I].

**`share_workspace_root` on Windows:** leave it off with 2.5.1 or older, because of [#1306](https://github.com/jdx/mr-boxington/issues/1306). mbx 2.6.0 has the fixes ([#1320](https://github.com/jdx/mr-boxington/pull/1320), [#1333](https://github.com/jdx/mr-boxington/pull/1333)). We had it off from 21 to 24 Dec. Since then it is on again, together with `shared_incremental_any_path` and build-script caching, and since 25 Dec with the released 2.6.0 in daily use on our desktop PC.
