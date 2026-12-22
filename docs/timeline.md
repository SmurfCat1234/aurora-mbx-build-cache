# Timeline: every item in the mbx work for Aurora Viewer

*Part of [Faster Rust builds for Aurora Viewer with mbx](../README.md). Status as of 2026-12-21 16:35 UTC, checked on GitHub.*

Status: ✅ released or merged · 🔬 our own test or workaround · ⏳ waiting for review · 💬 no reply yet · ❗ problem. Words: **released vX** = in an official mbx release · **merged** · **open, waiting for review** · **open, no reply** · **local** = our own research, test or tool (not posted) · **running** = a measurement in progress (none left on 21 Dec).

## mbx releases that contain our work

| Release | Published (UTC) | Ours in it |
|---|---|---|
| [v2.3.0](https://github.com/jdx/mr-boxington/releases/tag/v2.3.0) | 2026-12-19 | [#1228](https://github.com/jdx/mr-boxington/pull/1228) (Scoop in the docs), [#1231](https://github.com/jdx/mr-boxington/pull/1231) (doctor warning on NTFS) |
| [v2.4.0](https://github.com/jdx/mr-boxington/releases/tag/v2.4.0) | 2026-12-19 | [#1240](https://github.com/jdx/mr-boxington/pull/1240) (`/EXPORT:`), [#1241](https://github.com/jdx/mr-boxington/pull/1241) (`wrap_existing_wrapper`) |
| [v2.5.0](https://github.com/jdx/mr-boxington/releases/tag/v2.5.0) | 2026-12-21 | [#1253](https://github.com/jdx/mr-boxington/pull/1253), [#1259](https://github.com/jdx/mr-boxington/pull/1259), [#1260](https://github.com/jdx/mr-boxington/pull/1260), [#1261](https://github.com/jdx/mr-boxington/pull/1261), [#1262](https://github.com/jdx/mr-boxington/pull/1262), [#1266](https://github.com/jdx/mr-boxington/pull/1266), [#1270](https://github.com/jdx/mr-boxington/pull/1270), [#1289](https://github.com/jdx/mr-boxington/pull/1289) |
| [v2.5.1](https://github.com/jdx/mr-boxington/releases/tag/v2.5.1) | 2026-12-21 | same as v2.5.0 plus unrelated ARM64 fixes |

## Items

| Code | What | Link | Status | Came from | Led to |
|---|---|---|---|---|---|
| Start | Every task clone rebuilt Aurora from scratch; ~1.1 TB of build folders across three drives | — | ❗ problem | one fresh clone per task | tool tests, Dev Drive |
| Dev Drive | One ReFS Dev Drive for all caches and build output | — | local | Start | all measurements |
| Tool test | sccache / kache / mbx 2.2.0 on a small project and on Aurora (18 Dec, busy PC, old commit) | — | local | Start | mbx chosen; [#1239](https://github.com/jdx/mr-boxington/discussions/1239) |
| Other tools | Blaze, Flint, Forge, Relax checked on Windows | — | local | Start | all rejected for Aurora |
| Cargo storage | `-Zshared-object-storage` on Windows: −9 % disk (−16 % with trim-paths), no speed change | [cargo#17453](https://github.com/rust-lang/cargo/issues/17453) | local (data not posted) | Start | — |
| Doctor | `mbx doctor` claimed hard links on NTFS | [disc #1226](https://github.com/jdx/mr-boxington/discussions/1226) → [#1231](https://github.com/jdx/mr-boxington/pull/1231) | ✅ released v2.3.0 | first install | — |
| Scoop docs | Scoop install missing from the docs | [disc #1227](https://github.com/jdx/mr-boxington/discussions/1227) → [#1228](https://github.com/jdx/mr-boxington/pull/1228) | ✅ released v2.3.0 | first install | — |
| WinGet | WinGet package for mbx 2.2.0 | [winget-pkgs#510776](https://github.com/microsoft/winget-pkgs/pull/510776) | ⏳ open, waiting for review (version now stale) | first install | — |
| Gate | mbx stepped aside for Aurora's build gate; `/EXPORT:` link flags refused | [disc #1239](https://github.com/jdx/mr-boxington/discussions/1239) | ✅ closed | Tool test | [#1240](https://github.com/jdx/mr-boxington/pull/1240), [#1241](https://github.com/jdx/mr-boxington/pull/1241) |
| [#1241](https://github.com/jdx/mr-boxington/pull/1241) | Cache inside a project's own `rustc-wrapper` | [#1241](https://github.com/jdx/mr-boxington/pull/1241) | ✅ released v2.4.0 | Gate | runs 4–7 |
| [#1240](https://github.com/jdx/mr-boxington/pull/1240) | Cache exes with `/EXPORT:` | [#1240](https://github.com/jdx/mr-boxington/pull/1240) | ✅ released v2.4.0 | Gate | fix 3 |
| Fix 1 | MSVC C objects and archives differ per clone | [disc #1254](https://github.com/jdx/mr-boxington/discussions/1254) → [#1260](https://github.com/jdx/mr-boxington/pull/1260), [#1266](https://github.com/jdx/mr-boxington/pull/1266); [disc #1287](https://github.com/jdx/mr-boxington/discussions/1287) → [#1289](https://github.com/jdx/mr-boxington/pull/1289) | ✅ released v2.5.0 | run 4 (32 of 39 misses) | fix 2 |
| Fix 2 | No C caching outside a Visual Studio prompt | [disc #1255](https://github.com/jdx/mr-boxington/discussions/1255) → [#1262](https://github.com/jdx/mr-boxington/pull/1262) | ✅ released v2.5.0 | run 5 | — |
| Fix 3 | App crate never cached (icon/version resource) | [disc #1256](https://github.com/jdx/mr-boxington/discussions/1256) → [#1259](https://github.com/jdx/mr-boxington/pull/1259) | ✅ released v2.5.0 | [#1240](https://github.com/jdx/mr-boxington/pull/1240) | app crate cacheable |
| Fix 4 | `aurora-version` watches git metadata | [disc #1257](https://github.com/jdx/mr-boxington/discussions/1257) → [#1270](https://github.com/jdx/mr-boxington/pull/1270) | ✅ released v2.5.0 | runs 5–6 | — |
| Fix 5 | C++ in `aurora_assets` embeds the clone path | [disc #1258](https://github.com/jdx/mr-boxington/discussions/1258) → [#1261](https://github.com/jdx/mr-boxington/pull/1261) | ✅ released v2.5.0 | runs 6–7 | needs `share_workspace_root` |
| Fix 6 | `aurora_render` reads `CARGO_MANIFEST_DIR` | [Aurora #6898](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6898) | ✅ merged 21 Dec (reviewed and merged by circuskid) | run 7 | final benchmark |
| Fix 7 | Incremental off at opt-level 1 | [disc #1251](https://github.com/jdx/mr-boxington/discussions/1251) → [#1253](https://github.com/jdx/mr-boxington/pull/1253) | ✅ released v2.5.0; carrying state between clones not done | runs 4–5 | [#1304](https://github.com/jdx/mr-boxington/discussions/1304) |
| Fix 8 | `aurora_viewer` reads `CARGO_MANIFEST_DIR` | [Aurora #6940](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6940) | ✅ merged 21 Dec (reviewed and merged by circuskid) | fix 6 measurement | final benchmark |
| Dev LTO | Aurora dev profile `lto = "off"` (by another contributor; we posted a Windows test: edit loop 139–152 s → 42 s) | [Aurora #6879](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6879) | ✅ merged 21 Dec | — | no env var needed |
| Final benchmark | mbx 2.5.1 vs plain Cargo, quiet PC | README | local | fixes 1–8 | results posted on [#6898](https://github.com/Aurora-Viewer/Aurora-Viewer/pull/6898)/#6940 |
| [#1305](https://github.com/jdx/mr-boxington/issues/1305) | `mbx explain` should suggest `share_workspace_root` for `${workspace}` C misses | [#1305](https://github.com/jdx/mr-boxington/issues/1305) | 💬 open, no reply | final benchmark | — |
| [#1306](https://github.com/jdx/mr-boxington/issues/1306) | Build-script output naming the checkout with escaped backslashes restored into other clones | [#1306](https://github.com/jdx/mr-boxington/issues/1306) | ⏳ open, no maintainer reply | `share_workspace_root` turned on | setting off, build-script caching off, scanner, fix |
| Fix for [#1306](https://github.com/jdx/mr-boxington/issues/1306) | Search every path spelling (incl. 8.3 short names), new key version | [fork PR #6](https://github.com/SmurfCat1234/mr-boxington/pull/6) | ⏳ open, waiting for review; tests pass locally, fork CI did not run | [#1306](https://github.com/jdx/mr-boxington/issues/1306), scanner | — |
| Scanner | Scheduled local scan for cached build-script results naming another checkout | — | local (64 entries quarantined) | [#1306](https://github.com/jdx/mr-boxington/issues/1306) | 8.3 case added to the fix |
| [#1307](https://github.com/jdx/mr-boxington/issues/1307) | aws-lc-sys C files miss on every build on Windows (8.3 `/I` paths) | [#1307](https://github.com/jdx/mr-boxington/issues/1307) | 💬 open, no reply; fix in [fork PR #7](https://github.com/SmurfCat1234/mr-boxington/pull/7), waiting for review | concurrent-clones test | Aurora check |
| Aurora check of [#1307](https://github.com/jdx/mr-boxington/issues/1307) fix | Two Aurora clones with the fixed mbx | [results](https://github.com/jdx/mr-boxington/issues/1307#issuecomment-7920770154) | 🔬 passed 21 Dec: second clone 0 C-object misses (was 257) | [#1307](https://github.com/jdx/mr-boxington/issues/1307) | — |
| Re-measurement | Second clone with build-script caching off, with and without `share_workspace_root` | — | 🔬 done 21 Dec: second clone 11 min 27 s either way; share adds nothing while build scripts are not cached | [#1306](https://github.com/jdx/mr-boxington/issues/1306) | today's Windows numbers |
| [#1303](https://github.com/jdx/mr-boxington/discussions/1303) | Idea: concurrent clones of one commit wait for each other | [disc #1303](https://github.com/jdx/mr-boxington/discussions/1303) | 💬 open, no reply | concurrent-clones test | — |
| [#1304](https://github.com/jdx/mr-boxington/discussions/1304) | Idea: carry incremental state to a clone at another path | [disc #1304](https://github.com/jdx/mr-boxington/discussions/1304) | 💬 open, no reply | rebuild-scope research | — |
| [#1299](https://github.com/jdx/mr-boxington/discussions/1299), [#1300](https://github.com/jdx/mr-boxington/discussions/1300) | Ideas: peak memory and memory pressure on Windows | [#1299](https://github.com/jdx/mr-boxington/discussions/1299), [#1300](https://github.com/jdx/mr-boxington/discussions/1300) | 💬 open, no reply | memory research | — |
| Rebuild scope | Why one edit rebuilds so much: `aurora_viewer` is 81 % of Aurora's code, one bin crate, 94 of 143 top-level modules in one cycle | — | local | build-speed study | [#1304](https://github.com/jdx/mr-boxington/discussions/1304) |
