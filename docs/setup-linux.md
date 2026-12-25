# mbx setup on Linux

*Part of [Faster new clones of Aurora Viewer](../README.md). As of 2026-12-24: newest release mbx v2.5.1; mbx 2.6.0 is not out yet.*

**The whole of Aurora is not tested on Linux yet.** The steps follow mbx's own documentation; we tried the script in WSL2 with small projects (24 Dec). Of Aurora itself we have one check: on 21 Dec, in WSL2 Ubuntu 24.04 with GCC 13.3, Aurora's C++ part (`aurora-assets`) hit the cache in every further clone with `share_workspace_root` (4 hits / 0 misses, 1–4 s).

**One command does all of this** (in a terminal; it checks each step first, and you can read it first: [install/unix.sh](../install/unix.sh)):

```sh
curl -fsSL https://raw.githubusercontent.com/SmurfCat1234/aurora-mbx-build-cache/main/install/unix.sh | sh
```

It also works when mbx is already installed: it updates it, changes a setting of yours only when Aurora needs it, and can keep mbx up to date for you ([which case are you?](../README.md#which-case-are-you)).

The steps below are what it does, for doing it by hand.

## Steps

1. **Install mbx.** Build the newest official mbx main, because the release 2.5.1 does not have the newest fixes; the script does the same until 2.6.0 is released ([why](../README.md#which-mbx-you-get)). This needs Rust 1.91+ and takes several minutes:
   ```sh
   cargo install --git https://github.com/jdx/mr-boxington --branch main mbx --locked
   ```
   Or the release 2.5.1:
   ```sh
   # prebuilt, x86-64 (use aarch64-unknown-linux-gnu on ARM64, or -musl for a static binary)
   mkdir -p ~/.local/bin
   archive=mbx-x86_64-unknown-linux-gnu.tar.gz
   release=https://github.com/jdx/mr-boxington/releases/latest/download
   curl -fsSLO "$release/$archive" &&
     curl -fsSLO "$release/SHA256SUMS" &&
     grep "  $archive$" SHA256SUMS | sha256sum --check --strict - &&
     tar -xzf "$archive" -C ~/.local/bin
   ```
   or `cargo install mbx --locked` (Rust 1.91+), or with mise (2026.9.2+):
   `mise use --global --tool-option mr_boxington=true rust mr-boxington`.
2. **Make plain `cargo` use mbx**: `mbx setup`, then add the line it prints to your shell startup (for zsh use `~/.zshenv`), usually:
   ```sh
   export PATH="$HOME/.local/share/mbx/bin:$PATH"
   ```
   Open a new shell; `command -v cargo` should point at that shim.
3. **Check your filesystem**:
   ```sh
   df -T ~/.cache          # btrfs / xfs / zfs / bcachefs = clone-capable; ext4 = no clones
   mbx doctor              # says reflink, hard link or copy
   ```
   - **btrfs, XFS (created with `reflink=1`, the default in recent xfsprogs), ZFS 2.2+ with block cloning, bcachefs**: nothing to do. The default `cache_dir` (`~/.cache/mbx`) is on the same filesystem as your managed targets.
   - **ext4**: mbx still works and still saves time, but **little space**. What it restores from the cache is partly hard linked, yet a new clone of a project you already built gets its dependencies from the other clone as real copies. In our small test (a project with tokio and serde in WSL, one run each), a second clone took 221 MiB on ext4 and 4 MiB on btrfs. If you keep several clones, use step 4. Another caveat: hard-linked outputs are read-only, so plain Cargo (without mbx) in that target can fail with `output file ... is not writeable`; set `restore_hardlink = false` if that bothers you (costs space).
4. **Optional: a dedicated clone-capable volume on an ext4 machine.**

   **The script can do the image-file variant for you** (Linux with systemd): add `--btrfs-volume` (or `--btrfs-volume=100G`):
   ```sh
   curl -fsSL https://raw.githubusercontent.com/SmurfCat1234/aurora-mbx-build-cache/main/install/unix.sh | sh -s -- --btrfs-volume
   ```
   It needs `sudo` and `mkfs.btrfs` (package `btrfs-progs`; the script does not install it). `mkfs.btrfs` runs with `sudo` on the new file only: run as you, it fails when another user's btrfs image is mounted.
   - It makes a sparse file `~/.local/share/mbx-setup/mbx-btrfs.img` that grows to at most the size you give (at least 10G; without one it needs 40 GiB free and takes half of it, 20 to 200 GiB, in WSL at most 50), mounts it on `/var/lib/mbxcache` with a systemd unit of its own, `/etc/systemd/system/var-lib-mbxcache.mount` (`/etc/fstab` is not touched), and sets `cache_dir` and a budget of 80 % of the size. It prints every `sudo` command and undoes its steps if one fails.
   - Builds start from an empty cache on the volume; build outputs you have now do not move along. An old cache is not deleted; the script says where it is.
   - Without the option it asks only on ext2/3/4 with at least 40 GiB free, in a terminal, when you have no `cache_dir` of your own and mbx has no cache yet (Enter means no; `--no-btrfs-volume` never asks).
   - It skips the volume when the cache folder can share blocks already, when `target.root` points elsewhere, when your home folder is only readable after login (encrypted), and when `/var/lib/mbxcache` is in use. One volume per computer: another user's is left alone.
   - The file reserves no space: when the disk is full, builds fail. `sudo fstrim -v /var/lib/mbxcache` gives deleted space back. It only holds a cache, so leave it out of backups.
   - A full disk can also turn the volume read-only until it is mounted again (stop builds, free some space, then `sudo systemctl restart var-lib-mbxcache.mount`).
   - If your home folder is only opened when you log in (pam_mount, a separate LUKS volume), the file is not there after a restart, so the volume is not mounted then.
   - If it is not mounted after a restart, builds through mbx fail until you mount it: `sudo systemctl start var-lib-mbxcache.mount`.

   To remove it, run `mbx clean --under <folder with your clones>` first, then:
   ```sh
   curl -fsSL https://raw.githubusercontent.com/SmurfCat1234/aurora-mbx-build-cache/main/install/unix.sh | sh -s -- --remove-btrfs-volume
   ```
   It asks first (without a terminal: `--remove-btrfs-volume=yes`). It deletes the unit, `/var/lib/mbxcache` and the file with everything in it, and unsets `cache_dir` and the size budget it set for the volume. While the volume is in use it stops and changes nothing. Removing unsets the two settings; it does not put earlier values back. If it stops half way, run it again.

   If you skipped `mbx clean`, the `target` of a clone built on the volume is now a link to nothing, and its build fails with `failed to create directory`. Delete the link (`rm target`), or all of them below your home folder:
   ```sh
   find ~ -type l -name target -lname '/var/lib/mbxcache/*' -print -delete
   ```

   By hand:
   - A spare partition (**this erases it**; double-check the device name):
     ```sh
     sudo mkfs.btrfs -L rustdev /dev/<spare-partition>
     sudo mkdir -p /mnt/rustdev
     sudo cp /etc/fstab /etc/fstab.before-rustdev      # copy /etc/fstab first
     echo 'LABEL=rustdev /mnt/rustdev btrfs relatime,nosuid,nodev,nofail 0 0' | sudo tee -a /etc/fstab
     sudo mount /mnt/rustdev && sudo chown "$USER": /mnt/rustdev
     ```
   - Or a sparse loopback image file on the existing disk (closest to the Windows Dev Drive VHDX):
     ```sh
     truncate -s 300G ~/rustdev.img          # sparse: takes space only as it fills
     mkfs.btrfs -L rustdev ~/rustdev.img
     sudo mkdir -p /mnt/rustdev
     sudo cp /etc/fstab /etc/fstab.before-rustdev      # copy /etc/fstab first
     echo "$HOME/rustdev.img /mnt/rustdev btrfs loop,relatime,nosuid,nodev,nofail 0 0" | sudo tee -a /etc/fstab
     sudo mount /mnt/rustdev && sudo chown "$USER": /mnt/rustdev
     ```
     (XFS instead of btrfs: `mkfs.xfs -m reflink=1 ~/rustdev.img` and `xfs` in fstab.)
     We tried this in WSL2 on 24 Dec: the steps work, and the volume is there again after a restart of WSL (tried with `noatime` and without `nosuid,nodev`). `relatime` rather than `noatime`, because mbx's clean-up by last use needs access times. `nofail` lets the computer start even if the file is missing (not tried).
     To give freed space back to the host disk: `sudo fstrim -v /mnt/rustdev`.
   - Then in `~/.config/mbx/config.toml`: `cache_dir = "/mnt/rustdev/mbx"`. Your checkouts can stay where they are; their `target` links point into the cache directory.
   - Test cloning first: `cd /mnt/rustdev && head -c 1M /dev/urandom > a && cp --reflink=always a b && echo clones-ok; rm -f a b`.
5. Do not put `cache_dir` on NFS: mbx refuses to build there on Linux and macOS.
6. **Old `target` folders** from plain Cargo: delete them, or move them into mbx with `mbx adopt -r ~/code` (add `--dry-run` to look first; works only on the same filesystem as the cache, and frees no space). The script lists them all and asks ([details](../README.md#old-build-folders-and-other-caches)).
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

Two more, which our desktop PC has had on since 24 Dec: `share_workspace_root = true` and `shared_incremental_any_path = true`. They pay off once Aurora has our patch, and the second one needs mbx main ([what they do](../README.md#fast-first-edits-in-new-clones)).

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
| `build_script_execution = false` | Workaround for [jdx/mr-boxington#1306](https://github.com/jdx/mr-boxington/issues/1306), which we used until 24 Dec: on Windows with the release 2.5.1, a build script that writes its manifest dir with `{:?}` (escaped backslashes) could be restored into another clone. | Only Windows with the release 2.5.1. mbx main has the fixes ([#1320](https://github.com/jdx/mr-boxington/pull/1320) and [#1333](https://github.com/jdx/mr-boxington/pull/1333)). Not needed on Linux/macOS (paths there have no backslashes to escape). |
| `CARGO_PROFILE_DEV_LTO=off` (env) | Lets mbx keep incremental state for Aurora's opt-level 1 dev profile. | Nobody on current Aurora main: [Aurora-Viewer#6879](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6879) (merged 2026-12-21) sets `lto = "off"` in the dev profile. |
| Windows Developer Mode | Lets mbx create the `target` symlink. | Windows only; optional since mbx 2.5.0 ([#1295](https://github.com/jdx/mr-boxington/pull/1295)). |
