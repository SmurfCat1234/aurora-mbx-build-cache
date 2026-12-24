#!/bin/sh
# Set up the mbx (Mr Boxington) Rust build cache on Linux or macOS, as described in the report
# "Faster Rust builds for Aurora Viewer with mbx":
# https://smurfcat1234.github.io/aurora-mbx-build-cache/#7-install-and-use
#
# Run it in a terminal (no sudo needed; it only writes inside your home folder):
#
#   curl -fsSL https://raw.githubusercontent.com/SmurfCat1234/aurora-mbx-build-cache/main/install/unix.sh | sh
#
# You can run it again at any time, also when mbx is already installed another way.
#
# Options go after `sh -s --`, for example:
#   ... | sh -s -- --dry-run            print what would be done, change nothing
#   ... | sh -s -- --auto-update        turn automatic updates on without asking
#   ... | sh -s -- --no-auto-update     only turn automatic updates off, and do nothing else
#   ... | sh -s -- --keep-version       stay on the installed mbx; also turns automatic updates off
#   ... | sh -s -- --use-our-settings   also replace settings that are a matter of taste (default: keep yours)
#   ... | sh -s -- --restore-settings   only put back the settings from before the last change by this script
#   ... | sh -s -- --release            take the newest official release, even while it is older than 2.6.0
#   ... | sh -s -- --with-fixes         build the newest official mbx main, also when 2.6.0 or later is released
#
# What it does. It first looks at what is there; every step is skipped when it is already done:
#   1. mbx itself. Until mbx 2.6.0 is released, it builds the newest commit of the official mbx main
#      branch with cargo (needs Rust, takes several minutes) and says which commit it installed. It is
#      built and tried in a folder of its own first; only when it works does it replace an mbx that
#      this script or `cargo install` put there earlier. From 2.6.0 on, or with --release now, it
#      takes the official release: a prebuilt one, checked against SHA256SUMS, or `cargo install`
#      where there is none (Intel Macs). mbx goes into ~/.local/bin. Your own build, a newer mbx, or
#      one from mise, Nix or elsewhere is left alone. --keep-version keeps the mbx you have.
#   2. Runs `mbx setup` and adds its Cargo shim folder (and ~/.local/bin) to the front of PATH in
#      your shell's startup file, so plain `cargo` goes through mbx.
#   3. Writes the mbx settings that are missing: cache inside a project's own rustc wrapper
#      (Aurora's build gate), and a size budget from the free space where the cache lives
#      (half of it, 20 to 200 GiB). Values you set yourself stay, except
#      the first one: Aurora is not cached at all without it. config.toml is copied first.
#   4. Checks the filesystem (clone-capable or not) and runs `mbx doctor`.
#   5. Automatic updates, only if you say yes: a daily systemd user timer (Linux) or LaunchAgent
#      (macOS) that installs new official mbx releases once they are 3 days old. It runs a small
#      script stored on this computer, never code from the report's repository. It does nothing
#      while a build runs, checks the SHA-256, never jumps to a new major version, and goes back
#      to the old mbx when the new one does not work.
# It deletes nothing and touches nothing in your projects.
set -eu

SOURCE=https://github.com/jdx/mr-boxington
RELEASE=https://github.com/jdx/mr-boxington/releases/latest/download
WITH_FIXES=0
TAKE_RELEASE=0
DRY=0
KEEP=0
OURS=0
AUTO=ask
RESTORE=0
REPLACED=
for arg in "$@"; do
  case $arg in
    --with-fixes) WITH_FIXES=1 ;;
    --release) TAKE_RELEASE=1 ;;
    --dry-run) DRY=1 ;;
    --keep-version) KEEP=1 ;;
    --use-our-settings) OURS=1 ;;
    --restore-settings) RESTORE=1 ;;
    --auto-update) AUTO=yes ;;
    --no-auto-update) AUTO=no ;;
    -h|--help) sed -n '2,/^set -eu/p' "$0" 2>/dev/null || true; exit 0 ;;
    *) echo "unknown option: $arg (see the top of the script for the options)" >&2; exit 2 ;;
  esac
done
if [ "$WITH_FIXES" = 1 ] && [ "$TAKE_RELEASE" = 1 ]; then echo "Use either --release or --with-fixes." >&2; exit 2; fi

say() { printf '\033[36m==> %s\033[0m\n' "$*"; }
note() { printf '    %s\n' "$*"; }
act() {  # act "description" command args...
  desc=$1; shift
  if [ "$DRY" = 1 ]; then printf '\033[33m    [dry run] %s\033[0m\n' "$desc"; return 0; fi
  printf '    %s\n' "$desc"
  "$@" </dev/null   # with `curl | sh`, stdin is this script itself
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
CARGO_BIN=${CARGO_HOME:-$HOME/.cargo}/bin
if [ "$OS" = Darwin ] && [ -z "${XDG_CONFIG_HOME:-}" ]; then CONFIG="$HOME/Library/Application Support/mbx/config.toml"
else CONFIG=${XDG_CONFIG_HOME:-$HOME/.config}/mbx/config.toml; fi

if [ "$RESTORE" = 1 ]; then
  copy=; for f in "$CONFIG".before-*; do [ ! -f "$f" ] || copy=$f; done   # the last one is the newest
  if [ -z "$copy" ]; then say "There are no earlier settings to put back. Nothing was changed."; exit 0; fi
  put_back() {  # config.toml may be a link into a dotfiles folder: write through it
    if [ -f "$CONFIG" ]; then cp -p "$CONFIG" "$CONFIG.undone-$(date +%Y%m%d-%H%M%S)"; fi
    cat "$copy" > "$CONFIG"; rm "$copy"
  }
  act "put back $copy" put_back
  [ "$DRY" = 0 ] || exit 0
  say "Your earlier settings are back. Nothing else was changed."
  note "The settings from before that are kept as config.toml.undone-..., in the same folder."
  note "If Aurora builds are not cached now, run this script again without --restore-settings."
  exit 0
fi

# The real cargo, not the mbx shim: that would use the mbx that is being replaced. Empty without Rust.
real_cargo() {
  if [ -x "$CARGO_BIN/cargo" ]; then echo "$CARGO_BIN/cargo"; return 0; fi
  ( IFS=:; set -f; for d in $PATH; do if [ "$d" != "$SHIM_DIR" ] && [ -x "$d/cargo" ]; then echo "$d/cargo"; break; fi; done )
}
real=$(real_cargo)
version_of() { "$1" --version 2>/dev/null | sed -n 's/^[^0-9]*\([0-9][0-9]*\.[0-9][0-9]*\.[0-9][0-9]*\).*/\1/p' | head -n 1; }
newer() {  # newer A B: is version A higher than version B?
  awk -v a="$1" -v b="$2" 'BEGIN { split(a, x, "."); split(b, y, "."); for (i = 1; i <= 3; i++) { if (x[i]+0 > y[i]+0) exit 0; if (x[i]+0 < y[i]+0) exit 1 } exit 1 }'
}
configured() {  # value that is really written in config.toml, for example: configured gc.max_total_size
  [ -f "$CONFIG" ] || return 0
  awk -v want="$1" '
    /^[ \t]*\[[^][]+\]/ { s = $0; sub(/^[ \t]*\[/, "", s); sub(/\].*$/, "", s); gsub(/[ \t]/, "", s); section = s "."; next }
    /^[ \t]*[A-Za-z0-9_.]+[ \t]*=/ {
      k = $0; sub(/[ \t]*=.*$/, "", k); sub(/^[ \t]*/, "", k)
      v = $0; sub(/^[^=]*=[ \t]*/, "", v)
      if (v ~ /^[{]/ && index(want, section k ".") == 1) {   # gc = { max_total_size = "50GiB" }
        key = substr(want, length(section k) + 2)
        if (!match(v, "[{,][ \t]*" key "[ \t]*=[ \t]*")) next
        v = substr(v, RSTART + RLENGTH); k = k "." key
        if (v !~ /^["\047]/) sub(/[ \t]*[,}].*$/, "", v)
      }
      if (v ~ /^\047/) { sub(/^\047/, "", v); sub(/\047.*$/, "", v) }
      else if (v ~ /^"/) { sub(/^"/, "", v); sub(/".*$/, "", v) } else { sub(/[ \t]*#.*$/, "", v); sub(/[ \t]+$/, "", v) }
      if (section k == want) { print v; exit }
    }' "$CONFIG"
}

sha256() { if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1"; else shasum -a 256 "$1"; fi | cut -d' ' -f1; }

# The daily job: a systemd user timer on Linux, a LaunchAgent on macOS.
AGENT_ID=io.github.smurfcat1234.mbx-update
AGENT=$HOME/Library/LaunchAgents/$AGENT_ID.plist
UNITS=   # where the systemd user manager looks, which is not always this shell's XDG_CONFIG_HOME
[ "$OS" = Darwin ] || UNITS=$(systemctl --user show-environment 2>/dev/null | sed -n 's/^XDG_CONFIG_HOME=//p') || true
TIMER=${UNITS:-$HOME/.config}/systemd/user/mbx-update.timer
if [ "$OS" = Darwin ]; then JOB=$AGENT; else JOB=$TIMER; fi
remove_job() {
  if [ "$OS" = Darwin ]; then launchctl bootout "gui/$(id -u)/$AGENT_ID" 2>/dev/null || true; rm -f "$AGENT"
  else systemctl --user disable --now mbx-update.timer 2>/dev/null || true; rm -f "$TIMER" "${TIMER%.timer}.service"; fi
}
if [ "$AUTO" = no ]; then
  [ ! -f "$JOB" ] || act "turn automatic updates off" remove_job
  say "Automatic updates are off. Nothing else was changed."
  exit 0
fi

# The updater. Step 1 uses it to update an mbx that this script installed; the daily job of step 5 runs the same file.
SETUP_DIR=${XDG_DATA_HOME:-$HOME/.local/share}/mbx-setup
MAIN_FILE=$SETUP_DIR/mbx-main.txt   # commit and SHA-256 of the mbx main that this script built last
UPDATER=$SETUP_DIR/update-mbx.sh
write_updater() {
  mkdir -p "$SETUP_DIR"
  cat > "$UPDATER.new" <<'UPDATER_END'
#!/bin/sh
# Updates one mbx to a newer official release of https://github.com/jdx/mr-boxington
# Written by https://github.com/SmurfCat1234/aurora-mbx-build-cache (install/unix.sh).
# Usage: update-mbx.sh MBX TRIPLE [MIN_AGE_DAYS] [WAIT_MINUTES] [any-major | any-release | check]
# any-release: leave a build of mbx main for the newest release, also when that is older.
# check: change nothing; exit code 0 = an official build, 3 = not.
# MIN_AGE_DAYS (3): skip younger releases, so that a bad one can be noticed first.
# Exit code: 0 = updated or nothing to do, 1 = failed (the old mbx is still there), 2 = a build is running,
# 3 = left alone because this mbx is not an official build.
set -u
EXE=$1 TRIPLE=$2 AGE=${3:-3} WAIT=${4:-0} MAJOR=${5:-same-major}
HERE=$(cd "$(dirname "$0")" && pwd) || exit 1
LOG=$HERE/update.log
tmp=
cd "$HOME" || exit 1   # inside a project, mbx setup could edit that project's mise.toml
unset MISE_CONFIG_FILE
say() {
  printf '    %s\n' "$1"
  { tail -n 200 "$LOG" 2>/dev/null; printf '%s %s\n' "$(date '+%Y-%m-%d %H:%M')" "$1"; } > "$LOG.new" && mv "$LOG.new" "$LOG"
}
finish() { [ -z "$tmp" ] || rm -rf "$tmp"; exit "$1"; }
fail() { say "Update failed: $1"; finish 1; }
version_of() { "$1" --version 2>/dev/null | sed -n 's/^[^0-9]*\([0-9][0-9]*\.[0-9][0-9]*\.[0-9][0-9]*\).*/\1/p' | head -n 1; }
building() { ps -A -o comm= | grep -Eq '(^|/)(cargo|rustc|mbx|clippy-driver|rustdoc)$'; }
sha256() { if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1"; else shasum -a 256 "$1"; fi | cut -d' ' -f1; }

[ -x "$EXE" ] || { say "$EXE is gone: nothing to update."; finish 0; }
have=$(version_of "$EXE"); [ -n "$have" ] || fail "$EXE does not report a version"
tmp=$(mktemp -d "$HERE/tmp.XXXXXX") || fail "no temporary folder"   # not /tmp: programs may not start there
archive=mbx-$TRIPLE.tar.gz
official() {  # official VERSION FOLDER: download one official mbx, checked against its SHA256SUMS; sets $file
  from=https://github.com/jdx/mr-boxington/releases/download/v$1
  mkdir "$2" && curl -fsSL "$from/$archive" -o "$2/$archive" && curl -fsSL "$from/SHA256SUMS" -o "$2/SHA256SUMS" || fail "the download of mbx $1 did not work"
  want=$(grep " \*\{0,1\}$archive\$" "$2/SHA256SUMS" | cut -d' ' -f1)
  [ -n "$want" ] || fail "$archive is not listed in SHA256SUMS"
  [ "$(sha256 "$2/$archive")" = "$want" ] || fail "checksum mismatch for $archive"
  mkdir "$2/x" && tar -xzf "$2/$archive" -C "$2/x" || fail "$archive could not be unpacked"
  file=$(find "$2/x" -type f -name mbx | head -n 1)
  [ -n "$file" ] || fail "mbx not found in $archive"
}
# Only replace an official release: a build of your own can have the same version number.
is_official() {
  code=$(curl -sSLI -o /dev/null -w '%{http_code}' "https://github.com/jdx/mr-boxington/releases/download/v$have/$archive") || fail "GitHub could not be reached"
  case $code in
    200) official "$have" "$tmp/old"; cmp -s "$file" "$EXE" ;;
    404) return 1 ;;   # there is no such release
    *) fail "GitHub answered $code for mbx $have" ;;
  esac
}
# A build of mbx main that the setup script made waits for the release with its fixes, 2.6.0.
main=0; if [ "$(sed -n 2p "$HERE/mbx-main.txt" 2>/dev/null)" = "$(sha256 "$EXE")" ] || cmp -s "$HERE/main/bin/mbx" "$EXE"; then main=1; fi
if [ "$MAJOR" = check ]; then if [ "$main" = 1 ] || is_official; then finish 0; else finish 3; fi; fi
secs=$(( $(date +%s) - AGE * 86400 ))
limit=$(date -u -d "@$secs" +%Y-%m-%dT%H:%M:%SZ 2>/dev/null || date -u -r "$secs" +%Y-%m-%dT%H:%M:%SZ) || fail "date did not work"
api='https://api.github.com/repos/jdx/mr-boxington/releases?per_page=30'
if [ -n "${GITHUB_TOKEN:-}" ]; then curl -fsSL -H "Authorization: Bearer $GITHUB_TOKEN" "$api" -o "$tmp/list"
else curl -fsSL "$api" -o "$tmp/list"; fi || fail "the list of releases could not be read"
# One "key": value per line; keys inside release notes are escaped (\"key\") and do not match.
new=$(tr ',{' '\n\n' < "$tmp/list" | awk -v have="$have" -v limit="$limit" -v any="$MAJOR" -v main="$main" '
  function higher(a, b,   x, y, i) { split(a, x, "."); split(b, y, "."); for (i = 1; i <= 3; i++) { if (x[i]+0 > y[i]+0) return 1; if (x[i]+0 < y[i]+0) return 0 } return 0 }
  function value(s) { sub(/^[^:]*:[ \t]*/, "", s); gsub(/["\r]/, "", s); return s }
  /^[ \t]*"tag_name"[ \t]*:/ { tag = value($0); sub(/^v/, "", tag); hidden = 0 }
  /^[ \t]*"(draft|prerelease)"[ \t]*:[ \t]*true/ { hidden = 1 }
  /^[ \t]*"published_at"[ \t]*:/ {
    if (hidden || tag !~ /^[0-9]+\.[0-9]+\.[0-9]+$/ || value($0) > limit) next
    if (main ? (any != "any-release" && (higher("2.6.0", tag) || higher(have, tag))) : !higher(tag, have)) next
    split(tag, a, "."); split(have, b, ".")
    if (a[1] != b[1] && any !~ /^any-/) { if (higher(tag, big)) big = tag; next }
    if (higher(tag, best)) best = tag
  }
  END { print best " " big }')
big=${new#* } new=${new%% *}
[ -z "$big" ] || say "mbx $big is a new major version: not installed automatically. Run the setup script again to take it."
[ -n "$new" ] || { if [ "$main" = 1 ]; then say "This is a build of mbx main: waiting for the release of mbx 2.6.0 or later."; else say "mbx $have is up to date."; fi; finish 0; }

[ "$main" = 1 ] || is_official || { say "mbx $new is out, but this mbx $have is not the official build of that version (your own build?): left alone."; finish 3; }
official "$new" "$tmp/new"; fresh=$file
chmod 755 "$fresh"
[ "$(version_of "$fresh")" = "$new" ] || fail "the downloaded mbx is not version $new"

# Never swap mbx under a running build.
while building; do
  [ "$WAIT" -gt 0 ] || { say "mbx $new is ready, but a build is running: trying again next time."; finish 2; }
  sleep 60; WAIT=$((WAIT - 1))
done
cp -p "$EXE" "$EXE.previous" && cp "$fresh" "$EXE.new" && chmod 755 "$EXE.new" && mv -f "$EXE.new" "$EXE" || fail "could not write $EXE"
# An unknown or renamed setting in config.toml is an error in mbx; setup refreshes the Cargo shim, which must match mbx.
if "$EXE" settings ls >/dev/null && "$EXE" setup --yes >/dev/null; then
  [ "$main" = 0 ] || rm -f "$HERE/mbx-main.txt"
  say "Changed mbx $have to $new. The old one is kept as $EXE.previous."
  finish 0
fi
mv -f "$EXE.previous" "$EXE"
"$EXE" setup --yes >/dev/null 2>&1
fail "mbx $new did not work with your setup. Went back to mbx $have."
UPDATER_END
  chmod 755 "$UPDATER.new"
  mv -f "$UPDATER.new" "$UPDATER"
}
update_release() {
  write_updater
  rc=0; sh "$UPDATER" "$MBX" "$TRIPLE" 0 0 "${1:-any-major}" || rc=$?
  [ "$rc" != 3 ] || { ORIGIN=other; return 0; }
  [ "$rc" != 2 ] || { echo "A build (cargo, rustc or mbx) is running. Let it finish, or close 'mbx tui', and run this again." >&2; exit 1; }
  [ "$rc" = 0 ] || { echo "The update failed; mbx $HAVE is still installed. The reason is in the line above." >&2; exit 1; }
}

# ---------------------------------------------------------------- look first
say "What is on this computer already"
MBX=$(command -v mbx 2>/dev/null || true)
[ -n "$MBX" ] || { [ ! -x "$BIN_DIR/mbx" ] || MBX=$BIN_DIR/mbx; }   # installed, but this terminal is older than the PATH change
ORIGIN= HAVE= EARLY=0 entry=
if [ -n "$MBX" ]; then
  HAVE=$(version_of "$MBX")
  case $MBX in
    "$BIN_DIR/mbx") if [ -L "$MBX" ]; then ORIGIN=other; else ORIGIN=script; fi ;;
    "$CARGO_BIN/mbx") ORIGIN=cargo ;;
    */mise/*) ORIGIN=mise ;;
    *) ORIGIN=other ;;
  esac
  if [ "$ORIGIN" = cargo ]; then
    entry=$("$real" install --list 2>/dev/null </dev/null | grep '^mbx v' || true)
    # official main from cargo install: by hand, or by this script until 23 Dec 2026
    case $entry in *"jdx/mr-boxington?branch=main#"*|*"jdx/mr-boxington#"*|*"#a325ec11"*) EARLY=1 ;; esac
  fi
  # Did this script build it? The build folder counts too: a run can be interrupted before it is noted down.
  name="mbx main"
  if [ "$ORIGIN" = script ] && { [ "$(sed -n 2p "$MAIN_FILE" 2>/dev/null)" = "$(sha256 "$MBX")" ] || cmp -s "$SETUP_DIR/main/bin/mbx" "$MBX"; }; then
    EARLY=1; case $(sed -n 1p "$MAIN_FILE" 2>/dev/null) in release*) name=mbx ;; esac   # built from a release, where there is no prebuilt one
  fi
  case $ORIGIN in script) from="installed by this script" ;; cargo) from="from cargo install" ;; mise) from="from mise" ;; *) from="installed some other way" ;; esac
  if [ "$EARLY" = 1 ]; then note "$name ($HAVE), $from: $MBX"; else note "mbx ${HAVE:-(does not start)}, $from: $MBX"; fi
else note "mbx is not installed yet."; fi
LATEST=$(curl -fsSLI -o /dev/null -w '%{url_effective}' "$SOURCE/releases/latest" 2>/dev/null) || LATEST=
case $LATEST in */tag/v*) LATEST=${LATEST##*/tag/v} ;; *) LATEST= ;; esac
note "Newest official release: ${LATEST:-could not be looked up}"
if [ -f "$CONFIG" ]; then note "Settings file: $CONFIG"; else note "No mbx settings yet."; fi

# mbx main or the release? Main until 2.6.0 is out, unless you asked for something else or have an mbx that is not ours to replace.
MAIN=$WITH_FIXES OWN=0 HINT=
if [ "$WITH_FIXES" = 0 ] && [ "$TAKE_RELEASE" = 0 ] && { [ -z "$LATEST" ] || newer 2.6.0 "$LATEST"; }; then
  if [ -z "$MBX" ]; then MAIN=1
  elif [ "$KEEP" = 1 ] || [ -z "$LATEST" ] || { [ -n "$HAVE" ] && [ "$EARLY" = 0 ] && newer "$HAVE" "$LATEST"; }; then :   # step 1 says why it stays
  elif [ "$ORIGIN" = script ]; then
    if [ -n "$HAVE" ] && [ "$EARLY" = 0 ] && [ -n "$TRIPLE" ] && [ "$DRY" = 0 ]; then
      write_updater
      rc=0; sh "$UPDATER" "$MBX" "$TRIPLE" 0 0 check </dev/null || rc=$?
      case $rc in 0) ;; 3) OWN=1; ORIGIN=other ;; *) echo "Could not check whether your mbx $HAVE is an official release (see the line above). Nothing was changed; run this again." >&2; exit 1 ;; esac
    fi
    [ "$DRY" = 0 ] || [ "$EARLY" = 1 ] || note "(If that mbx turns out to be your own build, it stays; a preview does not check that.)"
    # Without a prebuilt release to compare with, anything that this script did not build is yours.
    if [ -n "$HAVE" ] && [ "$EARLY" = 0 ] && [ -z "$TRIPLE" ]; then OWN=1; ORIGIN=other; fi
    MAIN=$((1 - OWN))
  elif [ "$ORIGIN" = cargo ]; then case $entry in "") ;; *"("*) MAIN=$EARLY ;; *) MAIN=1 ;; esac
  else HINT="This mbx is $from, so it is not replaced by the newest mbx main. To get that: remove this one, then run this script again."; fi
fi
if [ "$MAIN" = 1 ] && [ -z "$real" ]; then
  no_rust="Rust was not found, and until mbx 2.6.0 is released this script builds mbx from source. Install Rust from https://rustup.rs, open a new terminal and run this again. Without Rust: add --release to take mbx ${LATEST:-(the newest release)}, which does not have the newest fixes."
  if [ "$DRY" = 1 ]; then note "WARNING: $no_rust"; else echo "$no_rust" >&2; exit 1; fi
fi

if [ "$AUTO" = yes ] && [ "$KEEP" = 1 ]; then echo "Use either --auto-update or --keep-version." >&2; exit 2; fi
if [ "$AUTO" = ask ]; then
  if [ "$KEEP" = 1 ]; then AUTO=off
    [ ! -f "$JOB" ] || act "turn automatic updates off, because you want to keep this version" remove_job
  elif [ -f "$JOB" ]; then AUTO=yes
  elif [ "$DRY" = 0 ] && [ "$WITH_FIXES" = 0 ] && [ -z "${CI:-}" ] && [ -n "$TRIPLE" ] && [ -t 1 ] && { [ -z "$MBX" ] || [ "$ORIGIN" = script ] || { [ "$MAIN" = 1 ] && [ "$ORIGIN" = cargo ]; }; } && (: </dev/tty) 2>/dev/null; then
    printf '    Keep mbx up to date automatically? Once a day, official releases only (from 2.6.0 on), 3 days after they come out [Y/n] '
    read -r answer </dev/tty || answer=n
    case $answer in [Nn]*) AUTO=off ;; *) AUTO=yes ;; esac
  else AUTO=off; fi
fi

# ---------------------------------------------------------------- 1. mbx itself
say "Step 1 of 5: mbx itself"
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
  [ -n "$real" ] || { echo "cargo not found: install Rust from https://rustup.rs first." >&2; exit 1; }
  "$real" install "$@" mbx --locked
}
run_setup() { ( cd "$HOME" && unset MISE_CONFIG_FILE && "$1" setup --yes ); }   # inside a project it could edit that project's mise.toml
build_mbx() {  # build_mbx "what" cargo arguments: build in a folder of its own, try it, and only then put it in $BIN_DIR
  what=$1; shift
  root=$SETUP_DIR/main; new=$root/bin/mbx; dest=$BIN_DIR/mbx
  kept="Nothing was changed."; [ -z "$MBX" ] || kept="Nothing was changed: you still have the mbx from before."
  if [ -e "$root" ] && [ -z "$(version_of "$new")" ]; then rm -rf "$root"; fi   # damaged: cargo would call it up to date
  cargo_install --root "$root" "$@" || { echo "The build of $what failed (see above). $kept" >&2; exit 1; }
  [ -n "$(version_of "$new")" ] || { echo "The new $what does not start. $kept" >&2; exit 1; }
  "$new" settings ls >/dev/null || { echo "The new $what cannot read your settings file $CONFIG (see the message above). Fix or rename that file and run this again. $kept" >&2; exit 1; }
  commit=$("$real" install --root "$root" --list 2>/dev/null </dev/null | sed -n 's/^mbx v.*#\([0-9a-f]\{7,40\}\)).*/\1/p')
  if [ -x "$dest" ] && cmp -s "$new" "$dest"; then note "You already have the newest one${commit:+, commit $commit}."
  else
    mkdir -p "$BIN_DIR"; had=0
    if [ "$ORIGIN" = script ]; then keep=$dest.previous; else keep=$dest.before-$(date +%Y%m%d-%H%M%S); fi   # not used until now: may be yours
    if [ -e "$dest" ]; then had=1; cp -p "$dest" "$keep"; fi
    cp "$new" "$dest.new" && chmod 755 "$dest.new" && mv -f "$dest.new" "$dest" || { echo "Could not write $dest. $kept" >&2; exit 1; }
    if ! run_setup "$dest"; then
      if [ "$had" = 1 ]; then mv -f "$keep" "$dest"; else rm -f "$dest"; fi
      if [ -n "$MBX" ] && [ -x "$MBX" ]; then run_setup "$MBX" >/dev/null 2>&1 || true; kept="Went back to the mbx from before."; else kept=; fi
      echo "The new $what could not be set up (see above). $kept" >&2; exit 1
    fi
  fi
  { echo "${commit:-release}"; sha256 "$dest"; } > "$MAIN_FILE"
  note "Installed: official $what${commit:+ at commit $commit, $SOURCE/commit/$commit}"
}
[ -z "$HINT" ] || note "NOTE: $HINT"
if [ "$MAIN" = 1 ]; then
  note "The newest commit of the official mbx main branch: not a release yet, so it can have new problems."
  act "build it: cargo install --git $SOURCE --branch main mbx --locked   (several minutes the first time)" build_mbx "mbx main" --git "$SOURCE" --branch main
  # An older one from cargo install would be a second copy.
  case $ORIGIN:$entry in
    cargo:) note "Another mbx is in $CARGO_BIN and cargo does not know it. The new one, $BIN_DIR/mbx, has to come before it on PATH." ;;
    cargo:*"jdx/mr-boxington?branch=main#"*|cargo:*"jdx/mr-boxington#"*|cargo:*"#a325ec11"*) act "remove the older mbx from cargo install: cargo uninstall mbx" "$real" uninstall mbx ;;
    cargo:*"("*) note "Your own build in $CARGO_BIN stays. The new one is $BIN_DIR/mbx." ;;
    cargo:*) act "remove the older mbx from cargo install: cargo uninstall mbx" "$real" uninstall mbx ;;
  esac
  MBX=$BIN_DIR/mbx
elif [ -n "$MBX" ]; then
  if [ -z "$HAVE" ]; then
    if [ "$ORIGIN" = script ] && [ -n "$TRIPLE" ]; then act "$MBX does not start: install the newest release again" install_release
    else echo "$MBX does not start. Reinstall or remove it, then run this again." >&2; exit 1; fi
  elif [ -z "$LATEST" ]; then note "Already installed; the newest release could not be looked up. Keeping mbx $HAVE."
  elif [ "$EARLY" = 1 ] && [ "$KEEP" = 1 ]; then note "Keeping $name $HAVE (--keep-version)."
  elif [ "$EARLY" = 1 ] && [ "$ORIGIN" = script ] && { [ "$TAKE_RELEASE" = 1 ] || ! newer "$HAVE" "$LATEST"; }; then
    if [ -n "$TRIPLE" ]; then act "change mbx main to the release $LATEST (keeps the old one as mbx.previous)" update_release any-release
    else act "build the release $LATEST: cargo install mbx --locked   (several minutes)" build_mbx "mbx $LATEST" --version "$LATEST"; fi
  elif newer "$HAVE" "$LATEST"; then note "Keeping mbx $HAVE: it is newer than the newest release ($LATEST)."
  elif [ "$OWN" = 1 ]; then note "Keeping mbx $HAVE: it is not an official build (your own?). To use the newest mbx main instead: add --with-fixes."
  elif [ "$HAVE" = "$LATEST" ] && ! { [ "$EARLY" = 1 ] && [ "$TAKE_RELEASE" = 1 ]; }; then note "mbx $HAVE is the newest release: nothing to install."
  elif [ "$KEEP" = 1 ]; then note "Keeping mbx $HAVE (--keep-version); $LATEST is out."
  elif [ "$ORIGIN" = script ] && [ -n "$TRIPLE" ]; then
    act "update mbx $HAVE to $LATEST (keeps the old one as mbx.previous)" update_release
  elif [ "$ORIGIN" = cargo ]; then
    case $entry in
      "") note "Keeping mbx $HAVE: cargo does not know where it came from. $LATEST is out." ;;
      *"("*) if [ "$EARLY" = 1 ]; then act "update mbx $HAVE to $LATEST with cargo install   (several minutes)" cargo_install --version "$LATEST" --force
        else note "Keeping mbx $HAVE: you built it yourself ($entry). $LATEST is out."; fi ;;
      *) act "update mbx $HAVE to $LATEST with cargo install   (several minutes)" cargo_install --version "$LATEST" --force ;;
    esac
  else
    case $ORIGIN in mise) how="mise upgrade mr-boxington" ;; *) how="the way you installed it" ;; esac
    note "Keeping mbx $HAVE. $LATEST is out; update it with: $how"
  fi
elif [ -n "$TRIPLE" ]; then
  act "download mbx-$TRIPLE.tar.gz from the latest official release, check its SHA-256, install to $BIN_DIR" install_release
  MBX=$BIN_DIR/mbx
else
  note "No prebuilt mbx for $OS $ARCH: building it with cargo."
  act "build it: cargo install mbx --locked   (several minutes)" build_mbx "mbx $LATEST" ${LATEST:+--version "$LATEST"}
  MBX=$BIN_DIR/mbx
fi

# ---------------------------------------------------------------- 2. hook into cargo
say "Step 2 of 5: make plain 'cargo' use mbx"
act "mbx setup --yes   (installs the Cargo shim in $SHIM_DIR)" run_setup "$MBX"
case ${SHELL:-} in
  */zsh) RC=$HOME/.zshenv ;;
  */bash) RC=$HOME/.bashrc
    if [ "$OS" = Darwin ]; then   # Terminal opens login shells there, and bash then reads the first of these
      RC=$HOME/.bash_profile
      for f in .bash_profile .bash_login .profile; do if [ -f "$HOME/$f" ]; then RC=$HOME/$f; break; fi; done
    fi ;;
  */fish) RC= ; note "fish: add this yourself: fish_add_path --prepend '$SHIM_DIR' '$BIN_DIR'" ;;
  *) RC=$HOME/.profile ;;
esac
LINE="export PATH=\"$SHIM_DIR:$BIN_DIR:\$PATH\"  # mbx build cache"
# No Rust yet: rustup will add its folder in front later, unless it is already on PATH. So name it now, after mbx.
if [ ! -x "$CARGO_BIN/cargo" ] && ! command -v rustc >/dev/null 2>&1; then LINE="export PATH=\"$SHIM_DIR:$BIN_DIR:$CARGO_BIN:\$PATH\"  # mbx build cache"; fi
if [ -n "${RC:-}" ]; then
  # The line has to come after rustup's own line, or plain cargo goes past mbx.
  if [ -f "$RC" ] && awk '/# mbx build cache/ { ok = 1; if (index($0, "/.cargo/bin")) safe = 1 } /\.cargo\/env/ { if (!safe) ok = 0 } END { exit !ok }' "$RC"; then
    note "$RC already puts mbx first on PATH."
  else
    act "add to $RC: $LINE" sh -c 'printf "\n%s\n" "$1" >> "$2"' sh "$LINE" "$RC"
  fi
fi
PATH="$SHIM_DIR:$BIN_DIR:$PATH"

# ---------------------------------------------------------------- 3. settings
say "Step 3 of 5: mbx settings"
own=${MBX_CACHE_DIR:-$(configured cache_dir)}
if [ -n "$own" ]; then CACHE_PARENT=$own; while [ ! -d "$CACHE_PARENT" ] && [ "$CACHE_PARENT" != / ] && [ "$CACHE_PARENT" != . ]; do CACHE_PARENT=$(dirname "$CACHE_PARENT"); done; note "mbx already uses the cache folder $own: keeping it."; fi
[ "$DRY" = 1 ] || mkdir -p "$CACHE_PARENT"
dir=$CACHE_PARENT; [ -d "$dir" ] || dir=$HOME
free_gib=$(df -Pk "$dir" | awk 'NR==2 { printf "%d", $4 / 1048576 }')
budget=$((free_gib / 2))
[ "$budget" -lt 20 ] && budget=20
[ "$budget" -gt 200 ] && budget=200
note "$free_gib GiB free where the cache lives ($CACHE_PARENT): budget ${budget} GiB for cache + build output."
COPIED=0; [ -f "$CONFIG" ] || COPIED=1   # nothing of yours to copy
set_mbx() {  # set_mbx key value "why"
  if [ "$DRY" = 0 ] && [ "$COPIED" = 0 ] && [ -f "$CONFIG" ]; then
    copy=$CONFIG.before-$(date +%Y%m%d-%H%M%S); cp -p "$CONFIG" "$copy"; COPIED=1; note "(your settings file was copied to $copy first)"
  fi
  act "mbx settings set $1 $2   ($3)" "$MBX" settings set "$1" "$2"
}
if [ -x "$MBX" ] && ! "$MBX" settings ls >/dev/null; then
  echo "mbx cannot read $CONFIG (see the message above). Fix or rename that file, then run this again." >&2; exit 1
fi
setting() {  # setting key value "why": fill in what is missing, keep what you chose
  yours=$(configured "$1")
  if [ -z "$yours" ]; then set_mbx "$1" "$2" "$3"
  elif [ "$yours" = "$2" ]; then note "$1 = $2: already set."
  elif [ "$OURS" = 1 ] || [ "$1" = wrap_existing_wrapper ]; then   # without that one, Aurora is not cached at all
    set_mbx "$1" "$2" "$3; was $yours"; REPLACED="$REPLACED $1: $yours -> $2;"
  else note "$1 = $yours is your own value: keeping it (ours would be $2)."; fi
}
now=$HAVE; [ "$DRY" = 1 ] || now=$(version_of "$MBX")
if [ -n "$now" ] && newer 2.4.0 "$now"; then note "WARNING: mbx $now cannot cache Aurora builds: that needs 2.4.0 or later. Update mbx, then run this again."
else
  setting wrap_existing_wrapper true "cache inside Aurora's build gate"
  # An environment variable (MBX_...) wins over config.toml, so look at what mbx really uses.
  if [ "$DRY" = 0 ] && [ "$("$MBX" settings get wrap_existing_wrapper)" != true ]; then
    note "WARNING: wrap_existing_wrapper is still off, so Aurora is not cached. Probably the environment variable MBX_WRAP_EXISTING_WRAPPER sets it. Remove that variable."
  fi
fi
setting gc.max_total_size "${budget}GiB" "budget for cache + build output"
if [ "$OURS" = 0 ]; then
  small=$(configured gc.max_total_size | awk '{ s = toupper($0) } s ~ /^[0-9.]+ *([KMG]I?B?|B)?$/ { n = s + 0
    if (s ~ /M/) n /= 1024; else if (s ~ /K/) n /= 1048576; else if (s !~ /G/) n /= 1073741824
    if (n < 18) print "yes" }')
  [ -z "$small" ] || note "WARNING: gc.max_total_size = $(configured gc.max_total_size) is small for Aurora: mbx may delete builds before you use them again. We suggest 20GiB or more."
fi
setting target.max_age 14d "drop a clone's build output after 14 idle days"

# ---------------------------------------------------------------- 4. filesystem check
say "Step 4 of 5: check"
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

# ---------------------------------------------------------------- 5. automatic updates
say "Step 5 of 5: automatic updates"
# The job does not read your shell's startup files, so give it the folders that mbx looks in.
job_env() {  # prints NAME=value lines
  echo "PATH=$CARGO_BIN:/usr/local/bin:/usr/bin:/bin"
  for n in XDG_CONFIG_HOME XDG_DATA_HOME XDG_CACHE_HOME MBX_CACHE_DIR; do eval "v=\${$n:-}"; [ -z "$v" ] || echo "$n=$v"; done
}
unit() { printf '%s' "$1" | sed 's/%/%%/g'; }                              # % is special in unit files
xml() { printf '%s' "$1" | sed 's/&/\&amp;/g; s/</\&lt;/g'; }
add_timer() {
  write_updater
  mkdir -p "$(dirname "$TIMER")"
  cat > "${TIMER%.timer}.service" <<EOF
[Unit]
Description=Update mbx to a new official release
[Service]
Type=oneshot
$(job_env | while IFS= read -r l; do printf 'Environment="%s"\n' "$(unit "$l")"; done)
ExecStart=/bin/sh "$(unit "$UPDATER")" "$(unit "$MBX")" $TRIPLE 3 60
EOF
  cat > "$TIMER" <<EOF
[Unit]
Description=Look for a new mbx release once a day
[Timer]
OnCalendar=*-*-* 12:30:00
RandomizedDelaySec=1h
Persistent=true
[Install]
WantedBy=timers.target
EOF
  systemctl --user daemon-reload && systemctl --user enable --now mbx-update.timer
}
add_agent() {
  write_updater
  mkdir -p "$(dirname "$AGENT")"
  cat > "$AGENT" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$AGENT_ID</string>
  <key>ProgramArguments</key><array>
    <string>/bin/sh</string><string>$(xml "$UPDATER")</string><string>$(xml "$MBX")</string><string>$TRIPLE</string><string>3</string><string>60</string>
  </array>
  <key>EnvironmentVariables</key><dict>$(job_env | while IFS= read -r l; do printf '<key>%s</key><string>%s</string>' "${l%%=*}" "$(xml "${l#*=}")"; done)</dict>
  <key>StartCalendarInterval</key><dict><key>Hour</key><integer>12</integer><key>Minute</key><integer>30</integer></dict>
</dict></plist>
EOF
  launchctl bootout "gui/$(id -u)/$AGENT_ID" 2>/dev/null || true
  launchctl bootstrap "gui/$(id -u)" "$AGENT"
}
if [ "$AUTO" = off ]; then
  note "Off. Run this script again whenever you want to update, or add --auto-update."
elif [ "$WITH_FIXES" = 1 ] || [ -z "$TRIPLE" ] || [ "$MBX" != "$BIN_DIR/mbx" ] || [ "$ORIGIN" = other ]; then
  [ ! -f "$JOB" ] || act "turn automatic updates off: they would switch cargo back to another mbx" remove_job
  note "Automatic updates only work for the release that this script installs. Your mbx is $MBX: run this script again to update it, or update it where you got it."
elif [ "$OS" = Linux ] && ! systemctl --user show-environment >/dev/null 2>&1; then
  note "This system has no systemd user session (common in containers and some WSL setups), so there is no daily job. Run this script again to update."
else
  if [ "$OS" = Darwin ]; then add=add_agent; else add=add_timer; fi
  if act "once a day, install new official releases that are at least 3 days old ($JOB)" "$add"; then
    if [ "$MAIN" = 1 ]; then note "It leaves mbx main alone until mbx 2.6.0 is released, and then installs that release."; fi
    note "What it did: $SETUP_DIR/update.log. To turn it off: run this script with --no-auto-update."
  else note "WARNING: the daily job could not be started. mbx itself is installed; run this script again to update."; fi
fi

if [ -n "$REPLACED" ] && [ "$DRY" = 0 ]; then
  say "Settings of yours that were changed:$REPLACED"
  note "Your old settings file was copied first. To put it back: run this script with --restore-settings."
fi
say "Done. Open a NEW terminal and build as usual (cargo build, or Aurora's scripts)."
note "After a build: 'mbx stats' and 'mbx explain --last' show what came from the cache."
