# mbx setup on macOS

*Part of [Faster new clones of Aurora Viewer](../README.md). As of 2026-12-29: newest release mbx v2.6.1.*

> **2.6.1 and Aurora:** 2.6.1 does not cache Aurora's app (every edit and every new clone compiles it) until the fix is released. [What to do](../README.md#62-known-problems).

**Tested on one Mac** (M4, macOS 27): the installer works. With mbx 2.6.0 and Aurora before #7093 a new clone built in 4 min 30 s, and the first edit in it took 20 s. With our Aurora patch (merged on 29 Dec) the clone took 5 to 7 seconds, but the first edit about 4 minutes, because of [a problem in mbx](../README.md#the-first-edit-on-a-mac) that 2.6.1 fixes (we have not timed 2.6.1): [all numbers](../README.md#on-a-mac).

**One command does all of this** (in a terminal; it checks each step first, and you can read it first: [install/unix.sh](../install/unix.sh)):

```sh
curl -fsSL https://raw.githubusercontent.com/SmurfCat1234/aurora-mbx-build-cache/main/install/unix.sh | sh
```

It also works when mbx is already installed: it updates it, changes a setting of yours only when Aurora needs it, and can keep mbx up to date for you ([which case are you?](../README.md#which-case-are-you)).

The steps below are what it does, for doing it by hand.

## Steps

1. **Install mbx.** Take the newest official release, 2.6.0 or later ([why](../README.md#which-mbx-you-get)):
   - Apple Silicon, prebuilt:
     ```sh
     mkdir -p ~/.local/bin
     archive=mbx-aarch64-apple-darwin.tar.gz
     release=https://github.com/jdx/mr-boxington/releases/latest/download
     curl -fsSLO "$release/$archive" &&
       curl -fsSLO "$release/SHA256SUMS" &&
       grep "  $archive$" SHA256SUMS | shasum -a 256 --check --strict - &&
       tar -xzf "$archive" -C ~/.local/bin
     ```
     (make sure `~/.local/bin` is on `PATH`)
   - Intel Mac: no prebuilt binary; `cargo install mbx --locked` (Rust 1.91+). Aurora's macOS build itself targets Apple Silicon.
   - Or mise (2026.9.2+): `mise use --global --tool-option mr_boxington=true rust mr-boxington`.
2. **Make plain `cargo` use mbx**: `mbx setup`, then add to `~/.zshenv` **and** `~/.zprofile` (macOS puts its own folders in front between the two):
   ```sh
   export PATH="$HOME/Library/Application Support/mbx/bin:$PATH"
   ```
   Open a new terminal; `command -v cargo` should point at that shim.
3. **Space saving needs no extra setup.** APFS clones files (`clonefile`), and the default cache (`~/Library/Caches/mbx`) and the managed targets under it are on the same APFS volume. `mbx doctor` should say reflink.
4. Optional: a separate APFS volume (for example on an external SSD, or to keep the cache out of Time Machine) — volumes in one APFS container share free space, so this costs nothing up front:
   ```sh
   diskutil apfs list                                   # find your container, e.g. disk3
   diskutil apfs addVolume disk3 APFS RustDev -quota 300g
   ```
   Then `cache_dir = "/Volumes/RustDev/mbx"` in `~/Library/Application Support/mbx/config.toml`. Clones work only **within** a volume, so the cache and the targets must both be on it (they are, by default, when `cache_dir` is there).
5. Config: put the settings from [Settings we use](#settings-we-use-all-systems) below into `~/Library/Application Support/mbx/config.toml` (only `cache_dir` if you moved it; `wrap_existing_wrapper`, `[gc]`, `[target]` as above). Do not set `build_script_execution = false` (Windows-only workaround).
6. **Old `target` folders** from plain Cargo: delete them, or move them into mbx with `mbx adopt -r ~/code` (add `--dry-run` to look first; works only on the same volume as the cache). The script lists them all and asks ([details](../README.md#old-build-folders-and-other-caches)).
7. **Using sccache, kache or another compiler cache?** Remove it from `RUSTC_WRAPPER` and from `rustc-wrapper` in `~/.cargo/config.toml`; mbx cannot work together with it.

## Settings we use (all systems)

`config.toml` (where it is on each system: [platform-support.md](platform-support.md)):

```toml
# Where the cache AND the managed target directories live.
# Must be on a filesystem that can clone files (`mbx doctor` tells you).
cache_dir = "<path>"

# Aurora's scripts (check.ps1, new-task.ps1) install a build gate as Cargo's
# rustc-wrapper. Without this line mbx defers to the gate and caches nothing.
# Harmless when there is no gate.
wrap_existing_wrapper = true

[gc]
# One budget for cache + managed targets + incremental state.
# Size this to the disk you give mbx.
max_total_size = "200GiB"

[target]
# Remove a checkout's managed target after 14 days without a build.
max_age = "14d"
```

Two more, which our script also sets: `share_workspace_root = true` and `shared_incremental_any_path = true`, for fast first edits in new clones and after a commit. They need mbx 2.6.0 and Rust 1.100 ([what they do and cost](../README.md#fast-first-edits-in-new-clones)).

The same settings can be set from the command line instead of editing the file:

```sh
mbx settings set cache_dir "<path>"
mbx settings set wrap_existing_wrapper true
mbx settings set gc.max_total_size 200GiB
mbx settings set target.max_age 14d
```

Then check:

```sh
mbx doctor      # reports reflink / hard link / copy for the cache and the current target
mbx setup --status
```

After the first build: `mbx stats` and `mbx explain --last` show hits and misses.

Settings that **you probably do not need**:

| Setting | What it is for | Who needs it |
|---|---|---|
| `build_script_execution = false` | Workaround for [jdx/mr-boxington#1306](https://github.com/jdx/mr-boxington/issues/1306), which we used until 24 Dec: on Windows with the release 2.5.1, a build script that writes its manifest dir with `{:?}` (escaped backslashes) could be restored into another clone. | Only Windows with 2.5.1 or older. mbx 2.6.0 has the fixes ([#1320](https://github.com/jdx/mr-boxington/pull/1320) and [#1333](https://github.com/jdx/mr-boxington/pull/1333)). Not needed on Linux/macOS (paths there have no backslashes to escape). |
| `CARGO_PROFILE_DEV_LTO=off` (env) | Lets mbx keep incremental state for Aurora's opt-level 1 dev profile. | Nobody on current Aurora main: [Aurora-Viewer#6879](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6879) (merged 2026-12-21) sets `lto = "off"` in the dev profile. |
| Windows Developer Mode | Lets mbx create the `target` symlink. | Windows only; optional since mbx 2.5.0 ([#1295](https://github.com/jdx/mr-boxington/pull/1295)). |
