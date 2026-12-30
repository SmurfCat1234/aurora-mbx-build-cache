# Faster new clones of Aurora Viewer

<p align="center"><a href="https://smurfcat1234.github.io/aurora-mbx-build-cache/" title="Open the website version"><img src="images/social-card.png" alt="Faster new clones of Aurora Viewer. Building a new clone: 14 s with mbx, 10 min 49 s with plain Cargo." width="820"></a></p> <!-- site:skip -->

<!-- github-only -->
**mbx is a build cache for Cargo: what one clone of [Aurora Viewer](https://github.com/Aurora-Viewer/Aurora-Viewer) has compiled, the next one reuses.**

<!-- table:front -->
| | Plain Cargo | mbx | |
|---|---|---|---|
| **Build a new clone** (same commit) | 10 min 49 s | **14 s** | ✅ much faster |
| Undo all your edits and build | 47 s | **3.6–3.8 s** | ✅ much faster |
| Extra disk for a second clone | 7.0 GB | **0.6 GB** | ✅ much less |
| First edit in a new clone | 39–42 s | 50–51 s | ⚠️ slower |
| Later small edits, two files | 41 s and 77 s | 43–44 s and 79–81 s | ⚠️ 2 to 4 s slower |
| Very first build, empty cache | 10 min 32 s to 12 min 11 s | 11 min 27 s to 11 min 44 s | ⚠️ up to 1 min slower |
<!-- /table -->

Both columns are current Aurora (since 29 Dec), measured with mbx 2.6.0 on one Windows laptop. Newer releases have not been timed yet.
<!-- /github-only -->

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

- **It asks before turning on automatic updates.** They install the newest release once a day.
- **Already have an older mbx?** Run the command: newer releases also fix security problems ([release notes](https://github.com/jdx/mr-boxington/releases)).
- ⚠️ **Microsoft Defender may block mbx** ([what we saw](docs/details.md#62-known-problems)).

## Good to know

- **The big win is a commit you have built before.** A clone of a newer commit takes about 7 minutes instead of 10 and a half.
- **Small edits are not faster.** They take a few seconds longer ([what helps instead](docs/details.md#faster-small-edits)).

## More

- **[Full report](docs/details.md):** all results, Mac, disk space, other tools, how we got here, manual setup.
- Setup by hand: [Windows](docs/setup-windows.md) · [Linux](docs/setup-linux.md) · [macOS](docs/setup-macos.md)
- [What is happening in mbx right now](docs/tracker.md) · [Timeline](docs/timeline.md)
