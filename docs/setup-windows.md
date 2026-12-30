# mbx setup on Windows 11 (tested)

*Part of [Faster new clones of Aurora Viewer](../README.md). As of 2026-12-29: newest release mbx v2.7.1.*

> **Have 2.6.1?** It does not cache Aurora's app: update to 2.7.0 or newer ([why](../README.md#62-known-problems)).

**One command does all of this** (in PowerShell as Administrator; it checks each step first, and you can read it first: [install/windows.ps1](../install/windows.ps1)):

```powershell
irm https://raw.githubusercontent.com/SmurfCat1234/aurora-mbx-build-cache/main/install/windows.ps1 | iex
```

It also works when mbx is already installed: it updates it, changes a setting of yours only when Aurora needs it, and can keep mbx up to date for you ([which case are you?](../README.md#which-case-are-you)).

The steps below are what it does, for doing it by hand.

## Steps

1. **Install mbx.** Take the newest official release, 2.6.0 or later ([why](../README.md#which-mbx-you-get)). **Microsoft Defender may block mbx** (seen on our own PC on 24 Dec with self-built files, and by another user with an older release, [details](../README.md#62-known-problems)). A release probably has a lower risk, not none. With Scoop (its package can lag behind a new release):
   ```powershell
   scoop install mr-boxington
   ```
   or as the verified release archive:
   ```powershell
   $ErrorActionPreference = "Stop"
   $archive = "mbx-x86_64-pc-windows-msvc.zip"
   $release = "https://github.com/jdx/mr-boxington/releases/latest/download"
   Invoke-WebRequest "$release/$archive" -OutFile $archive
   Invoke-WebRequest "$release/SHA256SUMS" -OutFile SHA256SUMS
   $expected = (Select-String -Path SHA256SUMS -Pattern $archive).Line.Split(" ")[0]
   if ((Get-FileHash $archive -Algorithm SHA256).Hash -ne $expected.ToUpper()) { throw "checksum mismatch" }
   Expand-Archive $archive -DestinationPath "$env:LOCALAPPDATA\Programs\mbx" -Force
   ```
   Add `%LOCALAPPDATA%\Programs\mbx` to your user `PATH`.
2. **Turn on Developer Mode**: Settings › System › For developers › Developer Mode. Without it, mbx uses a junction instead of a symlink since 2.5.0 ([#1295](https://github.com/jdx/mr-boxington/pull/1295)); we have only tested with it on.
3. **Create a Dev Drive** (ReFS). Without it, every cached output is a full copy (Windows never hard links).
   - Easiest: Settings › System › Storage › Advanced storage settings › Disks & volumes › **Create Dev Drive** › *Create new VHD*, dynamically expanding, e.g. 300 GB, on the disk with the most free space. Give it a drive letter, e.g. `R:`.
   - Or on a spare partition/unallocated space in the same dialog (a real partition avoids the VHD layer).
4. **Point mbx at it** (`%APPDATA%\mbx\config.toml`):
   ```toml
   cache_dir = 'R:\mbx'
   wrap_existing_wrapper = true
   [gc]
   max_total_size = "200GiB"
   [target]
   max_age = "14d"
   ```
5. **Make plain `cargo` use mbx**: `mbx setup`, then put its shim folder first on your user PATH (mbx does not do that itself):
   ```powershell
   [Environment]::SetEnvironmentVariable("Path", "$env:LOCALAPPDATA\mbx\bin;" + [Environment]::GetEnvironmentVariable("Path", "User"), "User")
   ```
   Open a new terminal; `(Get-Command cargo).Path` should be the shim in `%LOCALAPPDATA%\mbx\bin`.
6. `mbx doctor` should report **reflink** for the managed target root.
7. **Old `target` folders** from plain Cargo: delete them, or move those on the Dev Drive into mbx with `mbx adopt -r <folder>` (add `--dry-run` to look first). The script lists them all and asks ([details](../README.md#old-build-folders-and-other-caches)).
8. **Using sccache, kache or another compiler cache?** Remove it from `RUSTC_WRAPPER` and from `rustc-wrapper` in Cargo's `config.toml`; mbx cannot work together with it.

Windows notes:
- A dynamically expanding VHDX grows but does not shrink when you delete files inside it. To give space back, detach it and run `diskpart` › `select vdisk file=<path>` › `compact vdisk` (we script this; it needs admin and no build running).
- Our VHDX is re-attached at boot by a scheduled task we added. Whether a Dev Drive VHD created from Settings re-attaches by itself at every boot was **not checked** by us.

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

Notes on three settings (with mbx 2.6.0 or newer and current Aurora you do not need the first two; Developer Mode is optional, but we have only tested with it on):

| Setting | What it is for | Who needs it |
|---|---|---|
| `build_script_execution = false` | Workaround for [jdx/mr-boxington#1306](https://github.com/jdx/mr-boxington/issues/1306), which we used until 24 Dec: on Windows with the release 2.5.1, a build script that writes its manifest dir with `{:?}` (escaped backslashes) could be restored into another clone. | Only Windows with 2.5.1 or older. mbx 2.6.0 has the fixes ([#1320](https://github.com/jdx/mr-boxington/pull/1320) and [#1333](https://github.com/jdx/mr-boxington/pull/1333)). Not needed on Linux/macOS (paths there have no backslashes to escape). |
| `CARGO_PROFILE_DEV_LTO=off` (env) | Lets mbx keep incremental state for Aurora's opt-level 1 dev profile. | Nobody on current Aurora main: [Aurora-Viewer#6879](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6879) (merged 2026-12-21) sets `lto = "off"` in the dev profile. |
| Windows Developer Mode | Lets mbx create the `target` symlink. | Windows only; optional since mbx 2.5.0 ([#1295](https://github.com/jdx/mr-boxington/pull/1295)). |
