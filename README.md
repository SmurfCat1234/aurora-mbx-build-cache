# Faster new clones of Aurora Viewer

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/" title="Open the website version"><img src="images/social-card.png" alt="Faster new clones of Aurora Viewer. Building a new clone: 18 s with mbx, 11 min 27 s with plain Cargo." width="820"></a></p> <!-- site:skip -->

<!-- github-only -->
**mbx is a build cache for Cargo with one cache for your whole computer. For [Aurora Viewer](https://github.com/Aurora-Viewer/Aurora-Viewer):**

- **Reuses builds:** what one clone has compiled, the next one does not compile again.
- **Saves disk:** one more clone takes 0.12 GB instead of 7.2 GB (on a disk that can share files, such as a Dev Drive or APFS, before any edit).
- **Saves time:** code built before is ready in 18 s instead of 11 min 27 s.

<!-- table:front -->
| | Plain Cargo | mbx 2.7.1 | |
|---|---|---|---|
| **Build a new clone** (same commit) | 11 min 27 s | **18 s** | ✅ much faster |
| Extra disk for one more clone | 7.2 GB | **0.12 GB** | ✅ much less |
| First edit in a new clone | 43–45 s | 56–62 s | ⏳ about 15 s slower |
| Later small edits, average of three files | 67 s | 69 s | ⏳ about the same |
| Very first build, empty cache (one run) | 11 min 9 s | 12 min 58 s | ⏳ about 2 min slower |
<!-- /table -->

Measured on 30 Dec on one Windows laptop, the same Aurora commit on both sides. The very first build was timed once, and Windows was installing something during the plain run. Single small edits vary a lot between runs.
<!-- /github-only -->

## When it helps

- ✅ **`cargo build` of the same commit** in a new clone or worktree: seconds instead of minutes. Tests and clippy there still take about 10 minutes instead of 18 (timed with mbx 2.6.0).
- ✅ **A newer commit:** about 7 minutes instead of 10 and a half (timed with mbx 2.6.0).
- ⏳ **Small edits:** the first one in a new clone is about 15 s slower, later ones about the same ([what helps](docs/details.md#faster-small-edits)).

## Disk space

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/docs/details.html#mbx-271-30-dec" title="Open the full report"><picture><source media="(prefers-color-scheme: light)" srcset="images/light/extra-disk-boxes-271.svg"><img src="images/extra-disk-boxes-271.svg" alt="Extra disk for one more clone: 7.2 GB with plain Cargo, 0.12 GB with mbx 2.7.1." width="900"></picture></a></p>

## mbx against other tools

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/docs/details.html#3-compared-with-other-tools" title="Open the full report"><picture><source media="(prefers-color-scheme: light)" srcset="images/light/front-tools.svg"><img src="images/front-tools.svg" alt="A second clone of Aurora Viewer: plain Cargo 10 min 49 s, sccache 9 min 43 s, kache 6 min 39 s, mbx 14 s." width="900"></picture></a></p>

These four tools were timed earlier, together, with mbx 2.6.0, so do not compare these seconds with the cards at the top. [All tools and features compared](docs/details.md#3-compared-with-other-tools)

## How it works

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/docs/details.html#how-mbx-works" title="Open the full report"><picture><source media="(prefers-color-scheme: light)" srcset="images/light/how-mbx-works.svg"><img src="images/how-mbx-works.svg" alt="mbx stores what one clone compiles; the next clone gets the files from the cache instead of compiling them." width="900"></picture></a></p>

## Feature by feature

What each tool can do for Aurora. The column that matters most is **reuse across clones**: does a second clone get the work of the first?

<!-- tools-table -->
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
<!-- /tools-table -->

[What we found, tool by tool](docs/details.md#3-compared-with-other-tools)

## Install

One command installs the newest mbx release and sets it up for Aurora. Run it again any time to update.

**Windows 11** (PowerShell, **as Administrator**):

```powershell
irm https://raw.githubusercontent.com/SmurfCat1234/aurora-mbx-build-cache/main/install/windows.ps1 | iex
```

**Linux and macOS:**

```sh
curl -fsSL https://raw.githubusercontent.com/SmurfCat1234/aurora-mbx-build-cache/main/install/unix.sh | sh
```

Then open a **new** terminal and build as before: `cargo build`.

**Nothing hidden:** read the script before you run it ([Windows](https://github.com/SmurfCat1234/aurora-mbx-build-cache/blob/main/install/windows.ps1) · [Linux and macOS](https://github.com/SmurfCat1234/aurora-mbx-build-cache/blob/main/install/unix.sh)), or do it by hand, step by step ([Windows](docs/setup-windows.md) · [Linux](docs/setup-linux.md) · [macOS](docs/setup-macos.md)).

<details>
<summary><b>What the script does</b></summary>

1. Looks at what is already on your computer.
2. Downloads mbx from its official release page and checks its SHA-256 (on Intel Macs it builds mbx from source instead).
3. On Windows: turns on Developer Mode and creates a Dev Drive (a virtual disk file), with a task that attaches it at startup.
4. Writes mbx's settings and puts mbx first on your `PATH`, so `cargo` goes through mbx for every Rust project on this computer. If sccache or kache is set up, it asks whether to switch it off.
5. Asks what to do with old build folders, and whether to update automatically.

On Linux without a disk that can share files (such as ext4), it may offer a btrfs volume for the cache; it uses `sudo` only if you say yes. In your projects it touches only old `target` folders, and only if you say so. [Preview mode, what it sends and how to undo it](docs/details.md#check-it-before-you-run-it).

</details>

- **It asks before turning on automatic updates.** They install the newest release once a day.
- **Already have an older mbx?** Run the command: newer releases also fix security problems ([release notes](https://github.com/jdx/mr-boxington/releases)).
- **Microsoft Defender may block mbx** ([what we saw](docs/details.md#62-known-problems)).

<!-- github-only -->
## More

- **[Full report](docs/details.md):** all results, Mac, disk space, other tools, how we got here, manual setup.
- Setup by hand: [Windows](docs/setup-windows.md) · [Linux](docs/setup-linux.md) · [macOS](docs/setup-macos.md)
- [What is happening in mbx right now](docs/tracker.md) · [Timeline](docs/timeline.md)
<!-- /github-only -->
