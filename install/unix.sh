#!/bin/sh
# Set up the mbx (Mr Boxington) Rust build cache on Linux or macOS, as described in the report
# "Faster Rust builds for Aurora Viewer with mbx":
# https://smurfcat1234.github.io/aurora-mbx-build-cache/#7-install-and-use
#
# Run it in a terminal (no sudo needed; it only writes inside your home folder):
#
#   curl -fsSL https://raw.githubusercontent.com/SmurfCat1234/aurora-mbx-build-cache/main/install/unix.sh | sh
#
# Options go after `sh -s --`, for example:
#   ... | sh -s -- --dry-run        print what would be done, change nothing
#   ... | sh -s -- --with-fixes     build official mbx main at a fixed commit, newer than the release (needs cargo)
#
# What it does. Every step checks first and is skipped when it is already done:
#   1. Installs mbx: the official prebuilt release (SHA-256 checked against SHA256SUMS) into
#      ~/.local/bin (and updates it there when a newer one is out), or `cargo install` where there is no prebuilt build (Intel Macs) or with --with-fixes.
#   2. Runs `mbx setup` and adds its Cargo shim folder (and ~/.local/bin) to the front of PATH in
#      your shell's startup file, so plain `cargo` goes through mbx.
#   3. Writes mbx settings with `mbx settings set`: cache inside a project's own rustc wrapper
#      (Aurora's build gate), and a size budget from the free space where the cache lives
#      (half of it, 20 to 200 GiB).
#   4. Checks the filesystem (clone-capable or not) and runs `mbx doctor`.
# It deletes nothing and touches nothing in your projects.
set -eu

SOURCE=https://github.com/jdx/mr-boxington
FIX_REV=a325ec1167e9d973e37fe70a087d1fe9eaf67237   # official main, 23 Dec 2026
RELEASE=https://github.com/jdx/mr-boxington/releases/latest/download
WITH_FIXES=0
DRY=0
for arg in "$@"; do
  case $arg in
    --with-fixes) WITH_FIXES=1 ;;
    --dry-run) DRY=1 ;;
    -h|--help) sed -n '2,24p' "$0" 2>/dev/null || true; exit 0 ;;
    *) echo "unknown option: $arg (use --with-fixes or --dry-run)" >&2; exit 2 ;;
  esac
done

say() { printf '\033[36m==> %s\033[0m\n' "$*"; }
note() { printf '    %s\n' "$*"; }
act() {  # act "description" command args...
  desc=$1; shift
  if [ "$DRY" = 1 ]; then printf '\033[33m    [dry run] %s\033[0m\n' "$desc"; return 0; fi
  printf '    %s\n' "$desc"
  "$@"
}

OS=$(uname -s)
ARCH=$(uname -m)
case $OS in
  Linux)
    SHIM_DIR=${XDG_DATA_HOME:-$HOME/.local/share}/mbx/bin
    CACHE_PARENT=${XDG_CACHE_HOME:-$HOME/.cache}
    case $ARCH in
      x86_64|amd64) TRIPLE=x86_64-unknown-linux-musl ;;
      aarch64|arm64) TRIPLE=aarch64-unknown-linux-musl ;;
      *) TRIPLE= ;;
    esac ;;
  Darwin)
    SHIM_DIR="$HOME/Library/Application Support/mbx/bin"
    CACHE_PARENT="$HOME/Library/Caches"
    case $ARCH in
      arm64) TRIPLE=aarch64-apple-darwin ;;
      *) TRIPLE= ;;   # no prebuilt build for Intel Macs
    esac ;;
  *) echo "This script is for Linux and macOS. On Windows use install/windows.ps1." >&2; exit 1 ;;
esac
BIN_DIR=$HOME/.local/bin

sha256() { if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1"; else shasum -a 256 "$1"; fi | cut -d' ' -f1; }

# ---------------------------------------------------------------- 1. mbx itself
say "Step 1 of 4: install mbx"
install_release() {
  tmp=$(mktemp -d)
  archive=mbx-$TRIPLE.tar.gz
  curl -fsSL "$RELEASE/$archive" -o "$tmp/$archive"
  curl -fsSL "$RELEASE/SHA256SUMS" -o "$tmp/SHA256SUMS"
  expected=$(grep " \*\{0,1\}$archive\$" "$tmp/SHA256SUMS" | cut -d' ' -f1)
  [ -n "$expected" ] || { echo "$archive is not listed in SHA256SUMS" >&2; exit 1; }
  actual=$(sha256 "$tmp/$archive")
  [ "$actual" = "$expected" ] || { echo "checksum mismatch for $archive" >&2; exit 1; }
  note "checksum OK ($actual)"
  mkdir -p "$tmp/x" "$BIN_DIR"
  tar -xzf "$tmp/$archive" -C "$tmp/x"
  found=$(find "$tmp/x" -type f -name mbx | head -n 1)
  [ -n "$found" ] || { echo "mbx not found in $archive" >&2; exit 1; }
  install -m 755 "$found" "$BIN_DIR/mbx"
  rm -rf "$tmp"
}
cargo_install() {
  command -v cargo >/dev/null 2>&1 || { echo "cargo not found: install Rust from https://rustup.rs first." >&2; exit 1; }
  cargo install "$@" mbx --locked
}
if [ "$WITH_FIXES" = 1 ]; then
  note "Official mbx main at a fixed commit: not a release yet. The fixes we waited for only matter on Windows."
  act "cargo install --git $SOURCE --rev $FIX_REV mbx --locked   (several minutes)" cargo_install --git "$SOURCE" --rev "$FIX_REV"
  if [ -x "$BIN_DIR/mbx" ]; then note "Another mbx is in $BIN_DIR and comes first on PATH: remove it (rm $BIN_DIR/mbx), or typing 'mbx' runs the old one."; fi
  MBX=${CARGO_HOME:-$HOME/.cargo}/bin/mbx
elif command -v mbx >/dev/null 2>&1; then
  MBX=$(command -v mbx)
  have=$("$MBX" --version | sed 's/[^0-9]*\([0-9.]*\).*/\1/')
  latest=$(curl -fsSLI -o /dev/null -w '%{url_effective}' "$SOURCE/releases/latest" 2>/dev/null) || latest=
  case $latest in */tag/v*) latest=${latest##*/tag/v} ;; *) latest= ;; esac
  if [ -n "$latest" ] && [ "$latest" != "$have" ] && [ "$MBX" = "$BIN_DIR/mbx" ] && [ -n "$TRIPLE" ]; then
    act "update mbx $have to $latest in $BIN_DIR" install_release
  else
    note "Already installed: $MBX ($have, latest release: ${latest:-unknown}). Skipping the download."
  fi
elif [ -n "$TRIPLE" ]; then
  act "download mbx-$TRIPLE.tar.gz from the latest official release, check its SHA-256, install to $BIN_DIR" install_release
  MBX=$BIN_DIR/mbx
else
  note "No prebuilt mbx for $OS $ARCH: building it with cargo."
  act "cargo install mbx --locked" cargo_install
  MBX=${CARGO_HOME:-$HOME/.cargo}/bin/mbx
fi

# ---------------------------------------------------------------- 2. hook into cargo
say "Step 2 of 4: make plain 'cargo' use mbx"
act "mbx setup --yes   (installs the Cargo shim in $SHIM_DIR)" "$MBX" setup --yes
case ${SHELL:-} in
  */zsh) RC=$HOME/.zshenv ;;
  */bash) RC=$HOME/.bashrc ;;
  */fish) RC= ; note "fish: add this yourself: fish_add_path --prepend '$SHIM_DIR' '$BIN_DIR'" ;;
  *) RC=$HOME/.profile ;;
esac
LINE="export PATH=\"$SHIM_DIR:$BIN_DIR:\$PATH\"  # mbx build cache"
if [ -n "${RC:-}" ]; then
  if [ -f "$RC" ] && grep -qF "# mbx build cache" "$RC"; then
    note "$RC already puts mbx first on PATH."
  else
    act "add to $RC: $LINE" sh -c 'printf "\n%s\n" "$1" >> "$2"' sh "$LINE" "$RC"
  fi
fi
PATH="$SHIM_DIR:$BIN_DIR:$PATH"

# ---------------------------------------------------------------- 3. settings
say "Step 3 of 4: mbx settings"
[ "$DRY" = 1 ] || mkdir -p "$CACHE_PARENT"
dir=$CACHE_PARENT; [ -d "$dir" ] || dir=$HOME
free_gib=$(df -Pk "$dir" | awk 'NR==2 { printf "%d", $4 / 1048576 }')
budget=$((free_gib / 2))
[ "$budget" -lt 20 ] && budget=20
[ "$budget" -gt 200 ] && budget=200
note "$free_gib GiB free where the cache lives ($CACHE_PARENT): budget ${budget} GiB for cache + build output."
act "mbx settings set wrap_existing_wrapper true   (cache inside Aurora's build gate)" "$MBX" settings set wrap_existing_wrapper true
# Run again later (for example to update): keep a budget and age that are already set.
if [ "$OS" = Darwin ] && [ -z "${XDG_CONFIG_HOME:-}" ]; then CONFIG="$HOME/Library/Application Support/mbx/config.toml"
else CONFIG=${XDG_CONFIG_HOME:-$HOME/.config}/mbx/config.toml; fi
if grep -q max_total_size "$CONFIG" 2>/dev/null; then note "Size budget already set: keeping it."
else act "mbx settings set gc.max_total_size ${budget}GiB" "$MBX" settings set gc.max_total_size "${budget}GiB"; fi
if grep -q max_age "$CONFIG" 2>/dev/null; then note "target.max_age already set: keeping it."
else act "mbx settings set target.max_age 14d   (drop a clone's build output after 14 idle days)" "$MBX" settings set target.max_age 14d; fi

# ---------------------------------------------------------------- 4. filesystem check
say "Step 4 of 4: check"
if [ "$OS" = Linux ]; then
  fs=$(stat -f -c %T "$CACHE_PARENT" 2>/dev/null || echo unknown)
  case $fs in
    btrfs|xfs|zfs|bcachefs) note "$CACHE_PARENT is on $fs: build output is block-cloned from the cache (best case)." ;;
    ext2/ext3|ext4|ext*) note "$CACHE_PARENT is on ext4: no clones; mbx hard links libraries instead, which still saves most of the space." ;;
    *) note "$CACHE_PARENT is on $fs; 'mbx doctor' below says whether mbx can clone (reflink), hard link or only copy there." ;;
  esac
else
  note "macOS: APFS clones files, nothing to set up."
fi
command -v rustc >/dev/null 2>&1 || note "Rust was not found: install it from https://rustup.rs (mbx caches Cargo builds, it does not install Rust)."
act "mbx doctor" "$MBX" doctor || true

say "Done. Open a NEW terminal and build as usual (cargo build, or Aurora's scripts)."
note "After a build: 'mbx stats' and 'mbx explain --last' show what came from the cache."
