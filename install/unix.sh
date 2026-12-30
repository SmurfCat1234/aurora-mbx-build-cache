#!/bin/sh
# Set up the mbx (Mr Boxington) Rust build cache on Linux or macOS, as described in the report
# "Faster Rust builds for Aurora Viewer with mbx":
# https://smurfcat1234.github.io/aurora-mbx-build-cache/#7-install-and-use
#
# Run it in a terminal (no sudo needed, it only writes inside your home folder; the one exception is the
# btrfs volume on Linux, which you have to ask for or say yes to):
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
#   ... | sh -s -- --release            take the newest official release, even if that is older than 2.6.0
#   ... | sh -s -- --with-fixes         build the newest official mbx main instead of the release (needs Rust);
#                                       also turns automatic updates off
#   ... | sh -s -- --old-builds=ask     only look for old build folders (step 5) and ask what to do with them
#       --old-builds=move|delete|keep   only that step, without asking; keep just lists them
#       --old-builds-in=DIR             only that step, and search DIR instead of all disks
#   ... | sh -s -- --switch-off-other-cache   switch sccache, kache and the like off for Rust without asking
#   ... | sh -s -- --no-fast-first-edit turn off share_workspace_root and shared_incremental_any_path. They make first
#       edits in new clones and after a commit fast, cost about 1 GB per commit you build, and are on by default from
#       mbx 2.6.0 and Rust 1.100 on, unless you set them yourself. --fast-first-edit: on, also over your own values
#   ... | sh -s -- --btrfs-volume       Linux with systemd: put mbx's cache on a btrfs volume in a file (needs sudo and
#       --btrfs-volume=100G             btrfs-progs), so that clones can share file blocks on an ext4 computer. Without a
#                                       size: half the free space (needs 40 GiB), 20 to 200, on WSL at most 50. At least 10G.
#   ... | sh -s -- --no-btrfs-volume    do not ask about that volume
#   ... | sh -s -- --remove-btrfs-volume      only remove that volume (asks first; =yes does not ask)
#
# What it does. It first looks at what is there; every step is skipped when it is already done.
# Another cache tool (sccache, kache, cachepot, ccache) set as Cargo's rustc wrapper does not work
# together with mbx: it asks whether to switch that line of your Cargo config off (a copy is kept).
#   1. mbx itself: the newest official release, a prebuilt one, checked against SHA256SUMS, or
#      `cargo install` where there is none (Intel Macs). With --with-fixes it instead builds the
#      newest commit of the official mbx main branch with cargo (needs Rust, takes several minutes)
#      and says which commit it installed. That is built and tried in a folder of its own first;
#      only when it works does it replace an mbx that this script or `cargo install` put there
#      earlier. (The same happens if the newest release is older than 2.6.0.)
#      mbx goes into ~/.local/bin; one from `cargo install` is updated to the release where it is, with
#      cargo (several minutes). An mbx main that this script built is changed to the release, unless you
#      add --with-fixes again. Your own build, a newer mbx, or one from mise, Nix or elsewhere is left alone. --keep-version keeps the mbx you have.
#      Building from source needs a C compiler; without one it stops and says what to install.
#   2. Runs `mbx setup` and adds its Cargo shim folder (and ~/.local/bin) to the front of PATH in
#      your shell's startup file, so plain `cargo` goes through mbx. zsh on macOS also
#      gets it in ~/.zprofile, bash on Linux also in its login file (scripts, IDE tasks). At the end it checks which
#      cargo a new terminal and a new non-interactive login shell find.
#   3. Writes the mbx settings that are missing: cache inside a project's own rustc wrapper
#      (Aurora's build gate), and a size budget from the free space where the cache lives
#      (half of it, 20 to 200 GiB; on WSL at most 50). Values you set yourself stay, except
#      the first one: Aurora is not cached at all without it. config.toml is copied first.
#      Linux with systemd, only with --btrfs-volume or a yes: first puts the cache on a btrfs volume. It is one
#      sparse file, ~/.local/share/mbx-setup/mbx-btrfs.img, mounted on /var/lib/mbxcache by a unit of its own,
#      /etc/systemd/system/var-lib-mbxcache.mount (/etc/fstab is not touched); the budget is then 80 % of its size.
#      Builds start from an empty cache there. Every sudo command is printed, and a failed step is undone. It
#      asks only on ext2/3/4 with 40 GiB free, without a cache_dir of yours and before mbx has a cache. Without
#      the option and without your yes, sudo is not used. The file reserves no space: a full disk makes builds
#      fail. It is a cache: leave it out of backups.
#   4. Checks the filesystem (clone-capable or not) and runs `mbx doctor`.
#   5. Old build folders: if you say yes at the start, searches all disks of this computer for `target`
#      folders that plain Cargo left there (no time limit, hidden folders too), lists them and asks whether
#      to move them into mbx, delete them or leave them.
#   6. Automatic updates, only if you say yes: a daily systemd user timer (Linux) or LaunchAgent
#      (macOS) that installs the newest official mbx release as soon as it sees it. It runs a small
#      script stored on this computer, never code from the report's repository. It does nothing
#      while a build runs, checks the SHA-256, never jumps to a new major version, and goes back
#      to the old mbx when the new one does not work.
# Without your answer (or --old-builds=move|delete) nothing in your projects is moved or deleted.
# Everything below is one { ... } block: the shell reads all of it before it runs any of it, so a download that
# was cut in the middle does nothing.
{
set -eu
unset CDPATH   # it would send a relative `cd` somewhere else
ORIG_PATH=$PATH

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
OLD=ask
OLD_IN=
ONLY_OLD=0
SWITCH_OFF=0
FAST=auto
VOL_WANT=ask
VOL_SIZE=
REMOVE_VOL=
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
    --old-builds=ask|--old-builds=move|--old-builds=delete|--old-builds=keep) OLD=${arg#*=}; ONLY_OLD=1 ;;
    --old-builds-in=?*) OLD_IN=${arg#*=}; ONLY_OLD=1 ;;
    --switch-off-other-cache) SWITCH_OFF=1 ;;
    --fast-first-edit) FAST=1 ;;
    --no-fast-first-edit) FAST=0 ;;
    --btrfs-volume|--btrfs-volume=*)
      [ "$VOL_WANT" != no ] || { echo "Use either --btrfs-volume or --no-btrfs-volume." >&2; exit 2; }
      VOL_WANT=yes
      case $arg in *=*)
        VOL_SIZE=${arg#*=}; VOL_SIZE=${VOL_SIZE%iB}; VOL_SIZE=${VOL_SIZE%[Gg]}
        case $VOL_SIZE in ''|0*|*[!0-9]*|???????*) echo "--btrfs-volume takes a size in GiB, for example --btrfs-volume=100G." >&2; exit 2 ;; esac
        [ "$VOL_SIZE" -ge 10 ] || { echo "The btrfs volume needs at least 10G." >&2; exit 2; } ;;
      esac ;;
    --no-btrfs-volume)
      [ "$VOL_WANT" != yes ] || { echo "Use either --btrfs-volume or --no-btrfs-volume." >&2; exit 2; }
      VOL_WANT=no ;;
    --remove-btrfs-volume) REMOVE_VOL=ask ;;
    --remove-btrfs-volume=yes) REMOVE_VOL=yes ;;
    -h|--help)
      if [ -f "$0" ] && grep -q "^# Set up the mbx (Mr Boxington) Rust build cache" "$0"; then sed -n "2,/^set -eu/p" "$0"   # from a pipe, $0 is the shell
      else echo "All options: https://github.com/SmurfCat1234/aurora-mbx-build-cache/blob/main/docs/details.md#7-install-and-use (or save this script to a file and run it with --help)"; fi
      exit 0 ;;
    *) echo "unknown option: $arg (see the top of the script for the options)" >&2; exit 2 ;;
  esac
done
if [ "$WITH_FIXES" = 1 ] && [ "$TAKE_RELEASE" = 1 ]; then echo "Use either --release or --with-fixes." >&2; exit 2; fi
if [ "$AUTO" = yes ] && [ "$KEEP" = 1 ]; then echo "Use either --auto-update or --keep-version." >&2; exit 2; fi
if [ -n "$REMOVE_VOL" ] && { [ "$VOL_WANT" != ask ] || [ "$RESTORE" = 1 ] || [ "$ONLY_OLD" = 1 ] || [ "$AUTO" = no ]; }; then echo "--remove-btrfs-volume goes alone." >&2; exit 2; fi
case $OLD_IN in "~") OLD_IN=$HOME ;; "~/"*) OLD_IN=$HOME/${OLD_IN#??} ;; esac   # the shell leaves ~ after = as it is

say() { if [ -t 1 ]; then printf '\033[36m==> %s\033[0m\n' "$*"; else printf '==> %s\n' "$*"; fi; }   # colour only in a terminal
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
  copy=; for f in "$CONFIG".before-[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]-[0-9][0-9][0-9][0-9][0-9][0-9]; do [ ! -f "$f" ] || copy=$f; done   # the last one is the newest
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

can_ask() { [ "$DRY" = 0 ] && [ -z "${CI:-}" ] && [ -t 1 ] && (: </dev/tty) 2>/dev/null; }
size_of() { du -sk -- "$1" 2>/dev/null | awk 'NR == 1 { print $1 }'; }   # in KiB
human() { awk -v k="$1" 'BEGIN { if (k >= 1048576) printf "%.1f GiB", k / 1048576; else if (k >= 1024) printf "%.0f MiB", k / 1024; else printf "%d KiB", k }'; }
mtime() { stat -c %Y "$1" 2>/dev/null || stat -f %m "$1" 2>/dev/null || echo 0; }
physical() { ( cd -- "$1" 2>/dev/null && pwd -P ) || printf '%s\n' "$1"; }
quoted() { printf "'%s'" "$(printf '%s' "$1" | sed "s/'/'\\\\''/g")"; }
git_clean() {  # git_clean PROJECT: git tracks no file in PROJECT/target
  up=$1
  while [ -n "$up" ] && [ ! -e "$up/.git" ]; do up=${up%/*}; done
  [ -n "$up" ] || [ -e /.git ] || return 0
  if ! command -v git >/dev/null 2>&1; then
    [ -n "$NO_GIT" ] || note "git was not found, so build folders of projects inside git repositories are left out."
    NO_GIT=1; return 1
  fi
  tracked=$(unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE; git -C "$1" ls-files -- target 2>/dev/null </dev/null) || return 1   # git cannot tell: leave it
  [ -z "$tracked" ]
}
NO_GIT=
device() { stat -c %d "$1" 2>/dev/null || stat -f %d "$1" 2>/dev/null; }
mounted() {  # is something mounted at $1 or below it? rm would empty that too. "yes" when the mounts cannot be read
  if [ -r /proc/self/mountinfo ]; then
    P=$1 awk '{ m = $5; gsub(/\\040/, " ", m); gsub(/\\011/, "\t", m); gsub(/\\134/, "\\", m); if (index(m "/", ENVIRON["P"] "/") == 1) found = 1 }
      END { exit !found }' /proc/self/mountinfo
    [ $? != 1 ]
  else
    table=$(mount 2>/dev/null) || return 0
    printf '%s\n' "$table" | P=$1 awk '{ p = ENVIRON["P"]; sub(" on /System/Volumes/Data/", " on /") }
      index($0, " on " p " ") || index($0, " on " p "/") { found = 1 } END { exit !found }'
    [ $? != 1 ]
  fi
}
# Files of containers look like projects, but belong to a container; snapshots are copies. Always the whole path is looked at,
# because each of these folders, or one above it, can be a disk of its own.
# In all checks here, only a clear "no" (status 1 of grep and awk) counts as no: one that failed or was killed by Ctrl+C means "keep off".
FOREIGN='/containers/storage/|/\.local/share/(docker|containerd|nerdctl|buildkit)/|/var/lib/(docker|containers|containerd|nerdctl|buildkit|rancher|kubelet|lxc|lxd|incus|machines)/|/\.local/share/(lxc|incus)/|/volumes/[^/]+/_data/|/var/snap/(docker|lxd|microk8s)/|/io\.containerd\.[^/]*/|/(overlay|overlay2|fuse-overlayfs)/[^/]+/(diff|merged)/|/\.snapshots/|/\.zfs/snapshot/|/timeshift/snapshots/|/timeshift-btrfs/|/run/timeshift/'
foreign() { printf '%s/\n' "$1" | grep -Eq "$FOREIGN"; [ $? != 1 ]; }   # foreign PATH: is it one of these, or inside one?
is_old_build() {  # is_old_build /absolute/project/target: a real build folder of Cargo that may be moved or deleted
  case $1 in /*/target) ;; *) return 1 ;; esac
  ! foreign "$1" || return 1
  [ -d "$1" ] && [ ! -L "$1" ] && [ -O "$1" ] && [ -w "$1" ] && [ -f "${1%/target}/Cargo.toml" ] || return 1
  grep -q '^Signature: 8a477f597d28d172789f06886806bc55' "$1/CACHEDIR.TAG" 2>/dev/null || return 1
  [ -f "$1/.rustc_info.json" ] || [ -d "$1/debug" ] || [ -d "$1/release" ] || ls "$1"/*/.cargo-lock >/dev/null 2>&1 || return 1
  # The path as found has no link in it. A different one now means that a folder above was swapped for a link.
  [ "$(cd -- "$1" 2>/dev/null && pwd -P)" = "$1" ] || return 1
  case $1/ in "$MBX_CACHE"/*|"$MBX_TARGETS"/*) return 1 ;; esac
  if [ "$(device "$1")" != "$(device "${1%/target}")" ] || mounted "$1"; then
    note "Left alone, something is mounted there (or that cannot be checked): $1"; return 1
  fi
  git_clean "${1%/target}"
}
building_now() {  # is a cargo, rustc or mbx of yours running? Also "yes" when that cannot be found out; BUSY says which
  BUSY="Cannot tell whether a build is running (no usable ps)"
  procs=$(ps -U "$(id -u)" -o comm= 2>/dev/null) || procs=$(ps -A -o comm= 2>/dev/null) || procs=$(ps -o comm= 2>/dev/null) || return 0
  BUSY="A build (cargo, rustc or mbx) is running"
  printf '%s\n' "$procs" | grep -Eq '(^|/)(cargo(-[A-Za-z0-9_-]+)?|rustc|mbx|clippy-driver|rustdoc)$'
  [ $? != 1 ]
}
runs_from() {  # runs_from FOLDER: is a program in it running? (`cargo run` leaves no cargo process behind)
  args=$(ps -ww -A -o args= 2>/dev/null) || args=$(ps -A -o args= 2>/dev/null) || args=$(ps -o args= 2>/dev/null) || return 0
  case $args in *"$1/"*) return 0 ;; esac
  # ps shows what was typed, which can be a relative path (`cargo run` does that): look at the program files too.
  exes=$(if [ -d /proc/self ]; then for p in /proc/[0-9]*/exe; do readlink "$p" 2>/dev/null || true; done
    else lsof -w -a -u "$(id -u)" -d txt -Fn 2>/dev/null | sed -n 's/^n//p' || true; fi) || return 0
  case $exes in *"$1/"*|*"$(physical "$1")/"*) return 0 ;; esac
  return 1
}
# ---- the search. It walks whole disks without a time limit: several `find` side by side, each with its own part.
disks() {  # disks [FOLDER]: the file systems on disks of this computer (only those mounted below FOLDER), one mount point per line
  if [ "$OS" = Darwin ]; then
    [ ! -d /System/Volumes/Data ] || echo /System/Volumes/Data   # /Users, /Applications, /private ... are links into it
    backups=$(tmutil destinationinfo 2>/dev/null | sed -n 's/^Mount Point *: //p') || backups=
    mount | sed -n 's/^\/dev\/[^ ]* on \(\/Volumes\/.*\) (\([a-z]*\), .*local.*/\2 \1/p' | while read -r kind m; do
      case $kind in apfs|hfs) printf '%s\n' "$backups" | grep -Fqx -- "$m" || printf '%s\n' "$m" ;; esac
    done
  elif [ -r /proc/self/mountinfo ]; then
    # A folder of a disk can be mounted a second time somewhere else: search it once. btrfs subvolumes are apart.
    FOREIGN=$FOREIGN BELOW=${1-} ALL=${1+no} awk '{ for (i = 7; i <= NF && $i != "-"; i++); kind = $(i + 1); m = $5
        if (kind !~ /^(ext[234]|btrfs|xfs|zfs|f2fs|bcachefs|jfs|reiserfs)$/ && !(kind == "overlay" && m == "/")) next
        if (m ~ /\\012/) next
        gsub(/\\040/, " ", m); gsub(/\\011/, "\t", m); gsub(/\\134/, "\\", m)
        if ((m "/") ~ ENVIRON["FOREIGN"]) next   # before the comparison: the same disk can be mounted at a place of yours too
        if (ENVIRON["ALL"] == "no" && (m == "/" || index(m, ENVIRON["BELOW"] "/") != 1)) next
        n++; dev[n] = $3; top[n] = $4; kinds[n] = kind; at[n] = m }
      END { for (a = 1; a <= n; a++) { keep = 1
          for (c = 1; c <= n && keep; c++) if (c != a && dev[c] == dev[a]) {
            if (top[c] == top[a]) { if (c < a) keep = 0 }
            else if (kinds[a] != "btrfs" && index(top[a], top[c] == "/" ? "/" : top[c] "/") == 1) keep = 0
          }
          if (keep) print at[a] } }' /proc/self/mountinfo
  fi
}
other_mounts() {  # network, Windows and USB drives: not searched, but named
  if [ "$OS" = Darwin ]; then mount | sed -n 's/^.* on \(\/Volumes\/.*\) (\([a-z]*\)[,)].*/\2 \1/p' | while read -r kind m; do case $kind in apfs|hfs) ;; *) printf '%s\n' "$m" ;; esac; done
  elif [ -r /proc/self/mountinfo ]; then
    awk '{ for (i = 7; i <= NF && $i != "-"; i++); if ($(i + 1) ~ /^(nfs4?|cifs|smb3|9p|drvfs|virtiofs|fuseblk|fuse\..*|ntfs3?|vfat|exfat)$/ &&
      $5 !~ /^\/(boot|efi|run|sys|proc|dev|init|usr|mnt\/wslg)(\/|$)/) { gsub(/\\040/, " ", $5); print $5 } }' /proc/self/mountinfo
  fi
}
is_mount() {  # is_mount PATH: is a disk mounted exactly there?
  P=$1 awk '{ m = $5; gsub(/\\040/, " ", m); gsub(/\\011/, "\t", m); gsub(/\\134/, "\\", m); if (m == ENVIRON["P"]) found = 1 } END { exit !found }' /proc/self/mountinfo 2>/dev/null
}
leave_out() { printf ' -o -path %s' "$(quoted "$1")"; }
plain_path() { printf '%s' "$1" | sed 's/[][*?\\]/\\&/g'; }   # for find -path, where * and [ mean something
walk() {  # walk FOLDER SHOWN: adds SHOWN/... of every `target` folder that has Cargo's mark to $work/found
  rm -rf "$work/hits"; mkdir "$work/hits"
  # Your own places that hold no projects you work on, or that macOS guards with a question for each app.
  out=
  for keep in "$MBX_CACHE" "$MBX_TARGETS"; do case $keep in "$2"/?*) out="$out$(leave_out "./$(plain_path "${keep#"$2"/}")")" ;; esac; done
  if [ -z "$OLD_IN" ]; then
    out="$out$(leave_out '*/.local/share/Trash')$(leave_out '*/.Trash')$(leave_out '*/.Trash-[0-9]*')$(leave_out '*/.Trashes')"
    if [ "$OS" = Darwin ]; then
      for keep in Calendars Reminders Containers 'Group Containers' 'Mobile Documents' CloudStorage 'Application Support/AddressBook'; do out="$out$(leave_out "*/Library/$keep")"; done
      out="$out$(leave_out '*.photoslibrary')$(leave_out '*.musiclibrary')$(leave_out '*.tvlibrary')"
      [ "$1" != /System/Volumes/Data ] || out="$out$(leave_out './Volumes')"
    fi
  fi
  # Containers and snapshots (FOREIGN): not even looked into, which saves time. is_old_build refuses them in any case.
  for keep in containers/storage .local/share/docker .local/share/containerd .local/share/nerdctl .local/share/buildkit .snapshots .zfs/snapshot timeshift/snapshots timeshift-btrfs; do
    out="$out$(leave_out "*/$keep")"; done
  for keep in docker containers containerd nerdctl buildkit rancher kubelet lxc lxd incus machines; do
    case /var/lib/$keep in "$2"/?*) keep=/var/lib/$keep; out="$out$(leave_out "./${keep#"$2"/}")" ;; esac; done
  # A btrfs subvolume counts as another disk, so `find` stops there: note it (its number is always 256) for a walk of its own. (`! -type d` after it: go on.)
  sub=; [ "$OS" = Darwin ] || sub="-type d -inum 256 ! -path . -exec sh -c 'printf \"%s\\n\" \"\$1\" >> \"\$2/subs\"' sh '{}' $(quoted "$work") \\; ! -type d -o"
  # Only a `target` with the mark is not looked into: below any other folder of that name there can be projects.
  seek="\\( -type d -name $(quoted "*$nl*") -exec sh -c 'echo \"find: ./(a folder with a line break in its name): not searched\" >&2' \\; -prune \\) -o \\( -name $(quoted "*$nl*")$out \\) -prune -o $sub -type d -name target -exec test -f '{}/CACHEDIR.TAG' \\;"
  if stat -c %d / >/dev/null 2>&1; then st="stat -c '%d %n'"; else st="stat -f '%d %N'"; fi
  cat > "$work/part.sh" <<EOF
disk=\$1; shift
found=\$($st "\$@" 2>/dev/null)   # a folder on another disk is that disk's turn
set --
while IFS= read -r one; do case \$one in "\$disk "*) set -- "\$@" "\${one#* }" ;; esac; done <<END
\$found
END
[ "\$#" -gt 0 ] || exit 0
# Each part has a file of its own: several writing into one could cut a line in two.
find "\$@" -xdev $seek -print -prune >> "$work/hits/\$\$"
exit 0
EOF
  side=4; printf x | xargs -P 4 echo >/dev/null 2>&1 || side=
  # The upper four levels first; each folder found on the fourth is one part.
  ( cd -- "$1" 2>/dev/null || exit 0; export LC_ALL=C
    eval "find . -maxdepth 4 -xdev $seek -print -prune -o -path './*/*/*/*' -type d -print" | tr '\n' '\0' |
      xargs -0 -n 32 ${side:+-P "$side"} sh "$work/part.sh" "$(device .)" ) 2> "$work/errors" </dev/null || true
  # With the whole path, and without what was only gone again before it was looked at.
  S=$2 awk '/: No such file or directory$/ { next }
    { sub(/^[^:]*: */, ""); if (substr($0, 1, 3) == "\047./") { $0 = substr($0, 2); sub(/\047: /, ": ") }
      if (substr($0, 1, 2) == "./") $0 = ENVIRON["S"] substr($0, 2); print }' "$work/errors" >> "$work/unread"
  for part in "$work/hits"/*; do [ ! -f "$part" ] || S=$2 awk '{ print ENVIRON["S"] substr($0, 2) }' "$part"; done >> "$work/found"
  rm -rf "$work/hits"; mkdir "$work/hits"
  [ -s "$work/subs" ] || return 0
  LC_ALL=C sort -u "$work/subs" > "$work/subs.now"; rm -f "$work/subs"
  while IFS= read -r part <&4; do
    part=$2${part#.}
    [ "$stopped" = 1 ] || [ "$(device "$part")" = "$(device "$1")" ] || is_mount "$part" || printf '%s\n' "$part" >> "$work/disks"   # the loop over the disks comes to it
  done 4< "$work/subs.now"
}
ticker() {  # shows that something happens; ends with the search or with this script
  t0=$(date +%s)
  while [ -e "$work/busy" ] && kill -0 $$ 2>/dev/null; do
    printf '\r    %s s, %s possible build folders so far (Ctrl+C stops only the search) ' "$(( $(date +%s) - t0 ))" "$(cat "$work/found" "$work/hits"/* 2>/dev/null | wc -l | tr -d ' ')" > /dev/tty; sleep 1
  done
  printf '\r%79s\r' '' > /dev/tty
}
old_builds() {
  root=${OLD_IN:-$HOME}
  base=$(cd -- "$root" 2>/dev/null && pwd -P) || { echo "cannot open the folder $root" >&2; exit 2; }
  nl='
'
  case $base in *"$nl"*) echo "cannot search a folder with a line break in its name" >&2; exit 2 ;; esac
  base=${base%/}
  MBX_CACHE=${MBX_CACHE_DIR:-$(configured cache_dir)}
  if [ -z "$MBX_CACHE" ]; then
    if [ "$OS" = Darwin ]; then MBX_CACHE=$HOME/Library/Caches/mbx; else MBX_CACHE=${XDG_CACHE_HOME:-$HOME/.cache}/mbx; fi
  fi
  MBX_TARGETS=${MBX_TARGET_ROOT:-$(configured target.root)}
  MBX_CACHE=$(physical "$MBX_CACHE"); MBX_TARGETS=$(physical "${MBX_TARGETS:-$MBX_CACHE/targets}")
  later="curl -fsSL https://raw.githubusercontent.com/SmurfCat1234/aurora-mbx-build-cache/main/install/unix.sh | sh -s -- --old-builds=ask"
  [ -z "$OLD_IN" ] || later="$later --old-builds-in=$(quoted "${base:-/}")"

  work=$(mktemp -d); : > "$work/found"; : > "$work/unread"; : > "$work/list"
  if [ -n "$OLD_IN" ]; then
    printf '%s\n' "$base" > "$work/disks"
    disks "$base" | while IFS= read -r m; do case $m in "$base"/?*) printf '%s\n' "$m" ;; esac; done >> "$work/disks" || true   # disks mounted below it
  else
    disks > "$work/disks" || : > "$work/disks"
    # Your home folder can be on something that is not in that list: a network drive, an encrypted folder.
    home_disk=$(device "${base:-/}"); known=0
    while IFS= read -r m <&3; do [ "$(device "$m")" != "$home_disk" ] || known=1; done 3< "$work/disks"
    [ "$known" = 1 ] || printf '%s\n' "$base" >> "$work/disks"
    [ "$OS" != Darwin ] || note "macOS may ask whether this terminal may read Documents, Desktop, Downloads or another disk: that is this search."
  fi
  while IFS= read -r m <&3; do foreign "$m" || printf '%s\n' "$m"; done 3< "$work/disks" > "$work/own"
  mv "$work/own" "$work/disks"
  if [ ! -s "$work/disks" ]; then note "${base:-/} holds files of containers or snapshots: not searched."; rm -rf "$work"; return 0; fi
  note "Searching everything in $(sed 's/^$/\//; s/^\/System\/Volumes\/Data$/\//' "$work/disks" | awk '{ printf "%s%s", (NR > 1 ? ", " : ""), $0 }') for build folders of plain Cargo ..."
  now_s=$(date +%s); count=0; total=0; movable=0; mtotal=0; stopped=0
  : > "$work/busy"; tick=
  if can_ask; then ticker & tick=$!; fi
  trap 'stopped=1' INT; set +e   # Ctrl+C ends the search, not the setup, whichever command it hits
  while IFS= read -r m <&3; do
    [ "$stopped" = 0 ] || break
    case $m in /System/Volumes/Data) walk "$m" "" ;; *) walk "${m:-/}" "${m%/}" ;; esac
  done 3< "$work/disks"
  up=$MBX_TARGETS; while [ -n "$up" ] && [ ! -d "$up" ]; do up=${up%/*}; done
  mbx_disk=$(device "${up:-/}")
  LC_ALL=C sort -u "$work/found" > "$work/each"; : > "$work/seen"
  while IFS= read -r d <&3; do
    [ "$stopped" = 0 ] || break
    is_old_build "$d" || continue
    same=$(stat -c '%d:%i' "$d" 2>/dev/null || stat -f '%d:%i' "$d" 2>/dev/null) || same=$d   # one folder, reachable by two paths
    if grep -Fqx -- "$same" "$work/seen"; then continue; fi
    printf '%s\n' "$same" >> "$work/seen"
    kb=$(size_of "$d"); [ "$stopped" = 0 ] || break
    kb=${kb:-0}; newest=0; can=0
    for f in "$d/.rustc_info.json" "$d/debug" "$d/release"; do
      [ ! -e "$f" ] || { t=$(mtime "$f"); t=${t:-0}; [ "$t" -le "$newest" ] || newest=$t; }
    done
    [ "$newest" != 0 ] || { newest=$(mtime "$d"); newest=${newest:-0}; }
    [ "${VOL_DOWN:-0}" = 1 ] || [ "$(device "$d")" != "$mbx_disk" ] || { can=1; movable=$((movable + 1)); mtotal=$((mtotal + kb)); }
    printf '%s %s %s %s\n' "$kb" $(( (now_s - newest) / 86400 )) "$can" "$d" >> "$work/list"
    count=$((count + 1)); total=$((total + kb))
  done 3< "$work/each"
  [ -z "$tick" ] || { kill "$tick" 2>/dev/null; wait "$tick" 2>/dev/null; printf '\r%79s\r' '' > /dev/tty; }
  rm -f "$work/end"; echo end 2>/dev/null > "$work/end"
  set -e; trap - INT
  if [ "$stopped" = 1 ]; then note "Search stopped, nothing was changed. To search later: $later"; rm -rf "$work"; return 0; fi
  trap 'rm -rf "$work"; exit 130' INT
  if [ ! -s "$work/end" ] || [ ! -e "$work/each" ]; then
    note "The search could not write to $work (is that disk full?), so it is not complete. Nothing was changed. To search again: $later"
    rm -rf "$work"; trap - INT; return 0
  fi
  note "Searched in $(( $(date +%s) - now_s )) seconds, sizes included."
  if [ -z "$OLD_IN" ]; then
    left="the files of containers (Docker, Podman, LXC and the like), system snapshots, the Trash, and mbx's own cache"
    [ "$OS" != Darwin ] || left="the private data of macOS apps (Contacts, Calendars, Photos, app containers), iCloud and other cloud folders, Time Machine disks, $left"
    note "Left out on purpose: $left."
    more=$(other_mounts | LC_ALL=C sort -u | awk '{ printf "%s%s", (NR > 1 ? ", " : ""), $0 }') || more=
    [ -z "$more" ] || note "Not searched, because they are network, Windows or USB drives: $more. To search one: add --old-builds-in=FOLDER"
  fi
  unread=$(wc -l < "$work/unread" | tr -d ' ')
  [ "$unread" = 0 ] || note "$unread folder(s) could not be read (mostly the system's or another user's), for example $(sed -n 1p "$work/unread")"
  if [ "$count" = 0 ]; then note "No old build folders found."; rm -rf "$work"; trap - INT; return 0; fi

  LC_ALL=C sort -n "$work/list" > "$work/sorted"   # all of them, the biggest last, next to the question
  while read -r kb days can d <&3; do
    case $days in 0) when=today ;; 1) when="1 day ago" ;; *) when="$days days ago" ;; esac
    note "$(human "$kb"), last build $when: $d"
  done 3< "$work/sorted"
  note "Total: $(human "$total") in $count folder(s)."
  note "Moved folders keep their contents, so the next build can go on from them; moving frees no space."
  note "A target folder can also hold programs you built and still use."

  choice=$OLD
  if [ "$choice" = ask ] && [ "$DRY" = 1 ]; then
    note "[dry run] Here it asks: move them into mbx, delete them, or leave them."
    choice=keep
  elif [ "$choice" = ask ]; then
    if ! can_ask; then
      note "Nothing was moved or deleted. To decide later, run in a terminal:"
      note "  $later"
      note "(or put --old-builds=move or --old-builds=delete there, which does not ask)"
      rm -rf "$work"; trap - INT; return 0
    fi
    age=${MBX_TARGET_MAX_AGE:-$(configured target.max_age)}; age=${age:-30d}
    case $age in none) age="keeps them until its space is full" ;; *d) age="deletes what has no build for ${age%d} days, or sooner when its space is full" ;; *) age="deletes what has no build for $age, or sooner when its space is full" ;; esac
    budget=${MBX_GC_MAX_TOTAL_SIZE:-$(configured gc.max_total_size)}
    over=$(printf '%s\n' "$budget" | awk -v total="$mtotal" '{ s = toupper($0) } s ~ /^[0-9.]+ *([KMGT]I?B?|B)?$/ { n = s + 0
      if (s ~ /T/) n *= 1073741824; else if (s ~ /G/) n *= 1048576; else if (s ~ /M/) n *= 1024; else if (s !~ /K/) n /= 1024
      if (total > n) print "yes" }')
    if [ -z "$MBX" ]; then :
    elif [ "${VOL_DOWN:-0}" = 1 ]; then note "  (They cannot be moved into mbx now: its btrfs volume is not mounted.)"
    elif [ "$movable" = 0 ]; then note "  (They cannot be moved into mbx: its folder $MBX_TARGETS is on another disk.)"
    else
      if [ "$movable" = "$count" ]; then what="them"; else what="$movable of them ($(human "$mtotal"); the others are on another disk than mbx's cache)"; fi
      note "  1) Move $what into mbx: nothing is lost now; mbx $age"
      [ -z "$over" ] || note "     (they are bigger than its budget of $budget, so mbx will soon delete the oldest)"
    fi
    note "  2) Delete them now: frees about $(human "$total")"
    note "  3) Leave them [Enter]"
    printf '    Your choice: '
    read -r answer </dev/tty || answer=3
    choice=keep
    case $answer in
      1) if [ -n "$MBX" ] && [ "$movable" != 0 ]; then choice=move; fi ;;
      2) printf '    Type delete to delete these %s folder(s) for good: ' "$count"
         read -r answer </dev/tty || answer=
         [ "$answer" != delete ] || choice=delete ;;
    esac
  fi

  if [ "$choice" = move ] && [ "$DRY" = 0 ] && ! "$MBX" adopt --help >/dev/null 2>&1 </dev/null; then
    note "This mbx has no 'mbx adopt' command: update mbx first. Nothing was moved."; choice=keep
  fi
  if [ "$choice" = keep ]; then note "Left as they are."
  else
    done_n=0; freed=0
    if [ "$choice" = move ] && [ "${VOL_DOWN:-0}" = 1 ]; then note "mbx's btrfs volume is not mounted, so nothing can be moved now: they stay."
    elif [ "$choice" = move ] && [ "$movable" != "$count" ]; then note "$((count - movable)) of them are on another disk than mbx's cache and cannot be moved: they stay."; fi
    trap 'stopped=1' INT; set +e   # Ctrl+C ends the moving or deleting, not the setup
    while read -r kb days can d <&3; do
      [ "$stopped" = 0 ] || break
      [ "$choice" != move ] || [ "$can" = 1 ] || continue
      if [ "$DRY" = 1 ]; then act "$choice $d" true; continue; fi
      if building_now; then [ "$stopped" = 1 ] || note "$BUSY, so this step stops here. Run it again when no build runs."; break; fi
      is_old_build "$d" || { [ "$stopped" = 1 ] || note "Skipped, it changed in the meantime: $d"; continue; }
      if runs_from "$d"; then [ "$stopped" = 1 ] || note "Skipped, a program in it is running: $d"; continue; fi
      plain=$(plain_path "$d")
      # Ctrl+C can have cut a check above short: nothing is touched after it.
      [ "$stopped" = 0 ] || break
      [ -n "$plain" ] || continue
      if [ "$choice" = move ]; then
        ( cd "$HOME" && unset MISE_CONFIG_FILE && "$MBX" adopt "${d%/target}" ) </dev/null || { [ $? != 130 ] || stopped=1; note "Not moved: $d"; }
        [ ! -L "$d" ] || { done_n=$((done_n + 1)); freed=$((freed + kb)); }
      else
        note "delete $d"
        # Cargo's marks go last: without them, a delete that was cut short would leave a folder that no search finds.
        find "$d" ! -path "$plain" -prune ! -name CACHEDIR.TAG ! -name .rustc_info.json -exec rm -rf -- {} + </dev/null || true
        [ -n "$(ls -A "$d" 2>/dev/null | grep -Ev '^(CACHEDIR.TAG|.rustc_info.json)$')" ] || rm -rf -- "$d" </dev/null || true
        if [ "$stopped" = 1 ] && [ -e "$d" ]; then note "Stopped. A part of it can be gone; the next search finds the rest: $d"; break
        elif [ -e "$d" ]; then
          left=$(size_of "$d"); left=${left:-0}; freed=$((freed + kb - left))
          note "WARNING: not everything could be deleted, $(human "$left") is left in $d"
        else done_n=$((done_n + 1)); freed=$((freed + kb)); fi
      fi
    done 3< "$work/sorted"
    set -e; trap 'rm -rf "$work"; exit 130' INT
    [ "$stopped" = 0 ] || note "Stopped with Ctrl+C: what was not moved or deleted yet stays as it is."
    if [ "$DRY" = 1 ]; then :
    elif [ "$choice" = move ]; then note "Moved $done_n of $count folder(s) ($(human "$freed")) into mbx. No disk space was freed."
    else note "Deleted $done_n of $count folder(s): about $(human "$freed") freed."; fi
  fi
  note "Later, this runs the search again: $later"
  [ -z "$MBX" ] || note "Projects you build again are taken in by mbx by itself, if they are on the same disk as mbx's cache."
  rm -rf "$work"; trap - INT
}
# ---------------------------------------------------------------- where the btrfs volume is (also for --old-builds)
UNIT=var-lib-mbxcache.mount                       # the name systemd wants for VOL_DIR (not under /mnt: many VMs mount a disk there)
UNIT_FILE=/etc/systemd/system/var-lib-mbxcache.mount   # these three are set here, never taken from the environment
VOL_DIR=/var/lib/mbxcache
SYSTEMD_RUN=/run/systemd/system
VOL_MARK='# mbx build cache volume:'              # first line of the unit: whose it is, and its file
VOL_BUDGET='# size budget set for it:'            # second line: what removing it takes back
VOL_DOWN=0  # 1: mbx's cache is on it, and it is not mounted
SETUP_DIR=${XDG_DATA_HOME:-$HOME/.local/share}/mbx-setup
vol_mounted() {  # only a plain "no" (status 1) counts as no: a check that failed or that a signal ended leaves it as in use
  rc=0
  if command -v findmnt >/dev/null 2>&1; then findmnt -rn --mountpoint "$1" >/dev/null 2>&1 || rc=$?; else mounted "$1" || rc=$?; fi
  [ "$rc" != 1 ]
}
vol_down() {  # vol_down CACHE_DIR: is the cache on this script's volume, and that not mounted?
  [ "$OS" = Linux ] && [ "$1" = "$VOL_DIR/mbx" ] && ! vol_mounted "$VOL_DIR" && { [ -e "$UNIT_FILE" ] || [ -e "$SETUP_DIR/mbx-btrfs.img" ]; }
}
if [ "$ONLY_OLD" = 1 ]; then
  say "Old build folders (only this step: nothing is installed or set)"
  MBX=$(command -v mbx 2>/dev/null || true)
  [ -n "$MBX" ] || { [ ! -x "$BIN_DIR/mbx" ] || MBX=$BIN_DIR/mbx; }
  if [ "$OLD" = move ] && [ -z "$MBX" ]; then
    echo "--old-builds=move needs an installed mbx, and there is none. Run this script without --old-builds first." >&2; exit 1
  fi
  ! vol_down "${MBX_CACHE_DIR:-$(configured cache_dir)}" || VOL_DOWN=1
  old_builds
  exit 0
fi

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

# The updater. Step 1 uses it to update an mbx that this script installed; the daily job of step 6 runs the same file.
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
# MIN_AGE_DAYS (0): 0 takes the newest release at once; a higher number skips younger releases.
# Exit code: 0 = updated or nothing to do, 1 = failed (the old mbx is still there), 2 = a build is running,
# 3 = left alone because this mbx is not an official build.
set -u
EXE=$1 TRIPLE=$2 AGE=${3:-0} WAIT=${4:-0} MAJOR=${5:-same-major}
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
  mkdir "$2" && curl -fsSL --retry 4 --retry-delay 2 "$from/$archive" -o "$2/$archive" && curl -fsSL --retry 4 --retry-delay 2 "$from/SHA256SUMS" -o "$2/SHA256SUMS" || fail "the download of mbx $1 did not work"
  want=$(grep " \*\{0,1\}$archive\$" "$2/SHA256SUMS" | cut -d' ' -f1)
  [ -n "$want" ] || fail "$archive is not listed in SHA256SUMS"
  [ "$(sha256 "$2/$archive")" = "$want" ] || fail "checksum mismatch for $archive"
  mkdir "$2/x" && tar -xzf "$2/$archive" -C "$2/x" || fail "$archive could not be unpacked"
  file=$(find "$2/x" -type f -name mbx | head -n 1)
  [ -n "$file" ] || fail "mbx not found in $archive"
}
# Only replace an official release: a build of your own can have the same version number.
is_official() {
  code=$(curl -sSLI --retry 4 --retry-delay 2 -o /dev/null -w '%{http_code}' "https://github.com/jdx/mr-boxington/releases/download/v$have/$archive") || fail "GitHub could not be reached"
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
if [ -n "${GITHUB_TOKEN:-}" ]; then curl -fsSL --retry 4 --retry-delay 2 -H "Authorization: Bearer $GITHUB_TOKEN" "$api" -o "$tmp/list"
else curl -fsSL --retry 4 --retry-delay 2 "$api" -o "$tmp/list"; fi || fail "the list of releases could not be read"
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
[ -n "$new" ] || { if [ "$main" = 1 ]; then say "This is a build of mbx main: no release that is at least as new (2.6.0 or later) is out yet."; else say "mbx $have is up to date."; fi; finish 0; }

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
# "settings ls" stops at a file it cannot read, setup also at a setting it does not know; setup refreshes the Cargo shim, which must match mbx.
if "$EXE" settings ls >/dev/null && "$EXE" setup --yes >/dev/null; then
  [ "$main" = 0 ] || rm -f "$HERE/mbx-main.txt"
  was=$have; [ "$main" = 0 ] || was="$have (main)"
  say "Changed mbx $was to $new. The old one is kept as $EXE.previous."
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

# What is wrong with config.toml for this mbx, or nothing. "settings ls" only warns about a setting it does not know,
# but every build would stop there; "setup --status" reads the file the way a build does.
config_error() {  # config_error MBX
  if ! bad=$("$1" settings ls 2>&1 >/dev/null </dev/null); then printf '%s\n' "${bad:-mbx settings ls failed}"; return 0; fi
  bad=$( cd "$HOME" && "$1" setup --status 2>&1 </dev/null ) || true
  case $bad in *"mbx settings unset"*) printf '%s\n' "$bad" ;; esac
}

# Another cache tool as Cargo's rustc wrapper does the same job as mbx. Other wrappers (Aurora's build gate) are left alone.
cache_tool() {  # cache_tool VALUE: prints the tool's name when VALUE is one of the known cache tools
  t=${1##*/}; t=${t##*\\}; t=${t%.[eE][xX][eE]}
  case $t in sccache|kache|cachepot|ccache) echo "$t" ;; esac
}
wrapper_lines() {  # wrapper_lines FILE: prints "LINE line|inline VALUE" for each rustc wrapper in a Cargo config file
  awk '
    function show(v, kind,   q) {
      sub(/^[ \t]+/, "", v); sub(/^\042\042\042/, "\042", v); sub(/^\047\047\047/, "\047", v); q = substr(v, 1, 1)
      if (q != "\042" && q != "\047") return
      v = substr(v, 2); if (index(v, q)) print NR, kind, substr(v, 1, index(v, q) - 1)
    }
    { l = $0; sub(/\r$/, "", l); sub(/^[ \t]+/, "", l) }
    l ~ /^#/ { next }
    l ~ /^\[/ { s = l; sub(/#.*/, "", s); gsub(/[][ \t"\047]/, "", s); section = s "."; next }
    index(l, "=") {
      k = substr(l, 1, index(l, "=") - 1); gsub(/[ \t"\047]/, "", k); v = substr(l, index(l, "=") + 1); k = section k
      if (k == "build") while (match(v, /rustc(-workspace)?-wrapper["\047]?[ \t]*=[ \t]*("[^"]*"|\047[^\047]*\047)/)) {
        w = substr(v, RSTART, RLENGTH); v = substr(v, RSTART + RLENGTH); sub(/^[^=]*=/, "", w); show(w, "inline")
      }
      else if (k == "build.rustc-wrapper" || k == "build.rustc-workspace-wrapper") show(v, "line")
    }' "$1"
}
OTHER=      # names of the tools found
OTHER_ON=0  # 1: one of them stays on
OFF=0       # 1: switch them off (switch_off does it once mbx is there)
HITS=       # lines "LINE line|inline FILE": where a Cargo config file names one
add_tool() { case /$OTHER/ in */"$1"/*) ;; *) OTHER=${OTHER:+$OTHER/}$1 ;; esac; }
other_tools() {
  cargo_home=${CARGO_HOME:-$HOME/.cargo}
  vars=
  for n in RUSTC_WRAPPER RUSTC_WORKSPACE_WRAPPER CARGO_BUILD_RUSTC_WRAPPER CARGO_BUILD_RUSTC_WORKSPACE_WRAPPER; do
    eval "v=\${$n:-}"
    t=$(cache_tool "$v"); [ -n "$t" ] || continue
    add_tool "$t"; vars="$vars $n"; note "$t is set by the environment variable $n=$v"
  done
  # Cargo reads the one in your home folder too, for projects under it, when CARGO_HOME is somewhere else.
  set -- "$cargo_home/config.toml" "$cargo_home/config"
  [ "$(physical "$cargo_home")" = "$(physical "$HOME/.cargo")" ] || set -- "$@" "$HOME/.cargo/config.toml" "$HOME/.cargo/config"
  for f in "$@"; do
    [ -f "$f" ] || continue
    while read -r nr kind v <&3; do
      t=$(cache_tool "$v"); [ -n "$t" ] || continue
      add_tool "$t"; note "$t is Cargo's rustc wrapper in $f, line $nr"
      HITS="$HITS$nr $kind $f
"
    done 3<<EOF
$(wrapper_lines "$f")
EOF
  done
  [ -n "$OTHER" ] || return 0
  note "$OTHER and mbx do the same job, and together they do not work (mbx's own docs say so)."
  OFF=$SWITCH_OFF
  if [ "$OFF" = 0 ] && can_ask; then
    printf '    Switch %s off for Rust, so that mbx can work? It stays installed. [Y/n] ' "$OTHER"
    read -r answer </dev/tty || answer=n
    case $answer in [Nn]*) ;; *) OFF=1 ;; esac
  elif [ "$OFF" = 0 ] && [ "$DRY" = 1 ]; then note "[dry run] With a terminal it asks whether to switch it off; this preview goes on as if you said no."
  fi
  [ "$OFF" = 1 ] || OTHER_ON=1
  for n in $vars; do
    OTHER_ON=1   # it comes back in every new terminal until you remove it
    where=
    for f in "$HOME/.zshenv" "$HOME/.zprofile" "$HOME/.zshrc" "$HOME/.bashrc" "$HOME/.bash_profile" "$HOME/.bash_login" "$HOME/.profile" "$HOME/.config/fish/config.fish" /etc/environment /etc/profile; do
      [ -f "$f" ] || continue
      for nr in $(grep -nE "^([^#]*[^A-Z_#])?$n([^A-Z_]|\$)" "$f" 2>/dev/null | cut -d: -f1); do where=1; note "Remove $n yourself: $f, line $nr"; done
    done
    [ -n "$where" ] || note "Remove the environment variable $n yourself, where it is set (not found in your shell's startup files)."
    [ "$OFF" = 0 ] || { unset "$n"; note "($n is unset for the rest of this run; run this script again once you have removed it.)"; }
  done
  case /$OTHER/ in */sccache/*)
    if [ "$OS" = Darwin ]; then c=${SCCACHE_DIR:-$HOME/Library/Caches/Mozilla.sccache}; else c=${SCCACHE_DIR:-${XDG_CACHE_HOME:-$HOME/.cache}/sccache}; fi
    [ ! -d "$c" ] || note "The cache of sccache is in $c ($(human "$(size_of "$c")")); you can delete it once sccache is no longer used." ;;
  esac
}
# The Cargo config is changed only when mbx is installed, so that a stopped run does not leave you with neither.
switch_off() {
  stamp=$(date +%Y%m%d-%H%M%S); copied=
  while read -r nr kind f <&3; do
    [ -n "$nr" ] || continue
    if [ "$OFF" = 0 ] || [ "$kind" = inline ]; then
      OTHER_ON=1; note "To switch it off yourself: remove the rustc wrapper from line $nr of $f"; continue
    fi
    if [ "$copied" != "$f" ]; then
      act "copy $f to $f.before-$stamp" cp -p "$f" "$f.before-$stamp" || { OTHER_ON=1; note "Could not copy $f, so it stays: remove line $nr yourself."; continue; }
      copied=$f
    fi
    act "comment out line $nr of $f" comment_out "$f" "$nr" || { OTHER_ON=1; note "Could not change $f: remove line $nr yourself."; }
  done 3<<EOF
$HITS
EOF
}
comment_out() {  # comment_out FILE LINE: writes through the file, which may be a link
  new=$(mktemp) || return 1
  rc=0
  { awk -v n="$2" -v d="$(date +%Y-%m-%d)" 'NR == n { print "# switched off for mbx by its setup script on " d ": " $0; next } { print }' "$1" > "$new" &&
    cat "$new" > "$1"; } || rc=1
  rm -f "$new"; return $rc
}

# ---------------------------------------------------------------- the btrfs volume (--btrfs-volume, Linux only)
# On ext4 files cannot share blocks. This puts mbx's cache on a btrfs volume inside one sparse file, mounted
# by a systemd unit of its own. /etc/fstab is never touched.
VOL=        # its mount point, when the cache is on it
VOL_GIB=0   # its largest size
VOL_NEW=0   # 1: this run moved the cache there
VOL_SET=0   # 1: and set the size budget to what fits on it

is_wsl() { [ "$OS" = Linux ] && grep -qi microsoft /proc/version 2>/dev/null; }
wsl_disks() {  # the registry list of WSL distributions, as Windows prints it. stdin closed: with "curl | sh" it would eat the script
  reg=$(command -v reg.exe) || reg=/mnt/c/Windows/System32/reg.exe
  "$reg" query 'HKCU\Software\Microsoft\Windows\CurrentVersion\Lxss' /s </dev/null 2>/dev/null
}
win_drive() {  # the Windows drive letter under this WSL disk; nothing when it cannot be told
  d=$([ -z "${WSL_DISTRO_NAME:-}" ] || wsl_disks | WANT=$WSL_DISTRO_NAME awk '
    { sub(/\r$/, "") }
    /^HKEY_/ { name = ""; path = "" }
    $1 == "DistributionName" { sub(/^[ \t]*DistributionName[ \t]+REG_SZ[ \t]+/, ""); name = $0 }
    $1 == "BasePath" { sub(/^[ \t]*BasePath[ \t]+REG(_EXPAND)?_SZ[ \t]+/, ""); path = $0; sub(/^\\\\\?\\/, "", path) }
    name == ENVIRON["WANT"] && path ~ /^[A-Za-z]:/ { print toupper(substr(path, 1, 1)); exit }') || d=
  echo "$d"
}
WIN=C; WIN_SAID="normally C:"   # WIN: the drive to measure. WIN_SAID: how to name it
if is_wsl; then d=$(win_drive); [ -z "$d" ] || { WIN=$d; WIN_SAID="$d:"; }; fi
win_free() {   # GiB free on that drive, seen from WSL
  wdir=$(wslpath -u "$WIN:\\" 2>/dev/null) || wdir=/mnt/$(echo "$WIN" | tr 'A-Z' 'a-z')
  wdir=${wdir%/}
  df -Pk "$wdir" 2>/dev/null | awk -v at="$wdir" 'NR==2 && $6 == at { printf "%d", $4 / 1048576 }'
}
half_gib() {  # half_gib FREE_GIB: half of it, 20 to 200; on WSL at most 50 and at most half of what that Windows drive has, but 10 or more
  half=$(($1 / 2))
  [ "$half" -ge 20 ] || half=20
  [ "$half" -le 200 ] || half=200
  if is_wsl; then
    [ "$half" -le 50 ] || half=50
    c_gib=$(win_free) || c_gib=
    if [ -n "$c_gib" ] && [ "$((c_gib / 2))" -lt "$half" ]; then half=$((c_gib / 2)); [ "$half" -ge 10 ] || half=10; fi
    if [ -z "$c_gib" ] && [ "$WIN" != C ] && [ "$half" -gt 20 ]; then half=20; fi   # that drive is not mounted: stay small
  fi
  echo "$half"
}
existing_dir() {  # existing_dir PATH: PATH, or the nearest folder above it that is there
  p=$1; while [ ! -d "$p" ] && [ "$p" != / ] && [ "$p" != . ]; do p=$(dirname "$p"); done; echo "$p"
}
has_files() { [ -n "$(find "$1/" -type f 2>/dev/null | head -n 1)" ]; }
is_root() { [ "$(id -u)" = 0 ]; }
as_root() {  # as_root command args...: print it, then run it as root (sudo asks for the password on the terminal)
  if is_root; then shown=; else shown=sudo; fi
  for a in "$@"; do
    case $a in ''|*[!A-Za-z0-9_./=:-]*) a=$(quoted "$a") ;; esac
    shown="$shown${shown:+ }$a"
  done
  note "$shown"
  if is_root; then "$@" </dev/null; else sudo "$@" </dev/null; fi
}
find_mkfs() { command -v mkfs.btrfs || { for f in /usr/sbin/mkfs.btrfs /sbin/mkfs.btrfs; do [ ! -x "$f" ] || { echo "$f"; return 0; }; done; return 1; }; }
ask_no() {  # ask_no "question": true only for a yes
  printf '    %s [y/N] ' "$1"
  read -r answer </dev/tty || answer=n
  case $answer in [Yy]|[Yy][Ee][Ss]) return 0 ;; *) return 1 ;; esac
}
skip() { [ "$VOL_WANT" != yes ] || note "No btrfs volume: $*"; }   # said only when you asked for one
unit_state() {  # unit: none, ours (vimg is its file) or other (another user's, or not made by this script)
  unit=none vimg=
  [ -e "$UNIT_FILE" ] || [ -L "$UNIT_FILE" ] || return 0
  unit=other
  line=$(grep "^$VOL_MARK user=" "$UNIT_FILE" 2>/dev/null | head -n 1) || true
  case $line in "$VOL_MARK user=$(id -un) image="*) unit=ours; vimg=${line#* image=} ;; esac
}
unit_text() {  # nofail keeps the unit out of local-fs.target, so a slow or missing disk cannot hold up the boot.
  # What= is taken as it is, only % is special; RequiresMountsFor= also splits at spaces
  printf '%s\n' "$VOL_MARK user=$(id -un) image=$img" "$VOL_BUDGET $((VOL_GIB * 80 / 100))GiB" '[Unit]' 'Description=mbx build cache volume' \
    "RequiresMountsFor=\"$(dirname "$img" | sed 's/%/%%/g')\"" '' '[Mount]' "What=$(printf '%s' "$img" | sed 's/%/%%/g')" \
    "Where=$VOL_DIR" 'Type=btrfs' \
    '# nofail must stay: without it the system waits for this disk before it goes on with the boot.' 'Options=loop,relatime,nosuid,nodev,nofail' '' '[Install]' 'WantedBy=multi-user.target'
}
login_home() {  # is the folder of the file only readable after you log in?
  [ ! -e "$HOME/.identity" ] || return 0   # systemd-homed
  d=$(existing_dir "$SETUP_DIR")
  case $(findmnt -no FSTYPE --target "$d" 2>/dev/null) in ecryptfs|fuse.gocryptfs|fuse.encfs|fuse.cryfs) return 0 ;; esac
  case $(lsattr -d "$d" 2>/dev/null | awk '{ print $1 }') in *E*) return 0 ;; esac   # fscrypt
  return 1
}
can_share() {  # can_share DIR FSTYPE: can files there share blocks already?
  case $2 in btrfs|zfs|bcachefs) return 0 ;; xfs) [ "$DRY" = 0 ] || return 0 ;; esac
  [ "$DRY" = 0 ] || return 1
  t=$(mktemp -d "$1/.mbx-probe.XXXXXX" 2>/dev/null) || return 1
  rc=1; echo x > "$t/a"; cp --reflink=always "$t/a" "$t/b" 2>/dev/null && rc=0
  rm -rf "$t"; return $rc
}
vol_mount_how() {  # what to do when the volume is not mounted; runs in a $( )
  unit_state; [ -n "$vimg" ] || vimg=$img
  if [ "$unit" = ours ] && [ ! -e "$vimg" ]; then
    echo "Its file $vimg is missing. Put it back and run sudo systemctl start $UNIT, or run this script with --remove-btrfs-volume; mbx then starts with an empty cache."
  elif [ -e "$UNIT_FILE" ]; then echo "To mount it: sudo systemctl start $UNIT"
  else echo "To mount it: run this script with --btrfs-volume"; fi
}
img_path() {  # img: the file, by its physical path (a symlinked /home) once its folder is there
  img=$SETUP_DIR/mbx-btrfs.img
  case $SETUP_DIR in /*) d=$(CDPATH= cd -P -- "$SETUP_DIR" 2>/dev/null && pwd -P) && img=$d/mbx-btrfs.img || true ;; esac
}
img_ok() {  # can this path go into a systemd unit?
  case $img in *[\"\'\\]*|*[[:cntrl:]]*) return 1 ;; esac
}
bad_img() { echo "the path $img has a quote, a backslash or a control character, which cannot safely go into a systemd unit."; }
vol_blocker() {  # something that rules a volume out; says what when you asked for one
  case ${MBX_CACHE_DIR:-} in ''|"$VOL_DIR/mbx") ;; *) skip "the environment variable MBX_CACHE_DIR sets the cache folder, and it wins over the settings file. Remove it first."; return 1 ;; esac
  t=${MBX_TARGET_ROOT:-$(configured target.root)}
  case $t in "$VOL_DIR"/*) ;; /*|"~"*) skip "your target.root (or MBX_TARGET_ROOT) puts the build folders in $t, outside the volume, where they cannot share blocks with the cache."; return 1 ;; esac
  is_root || command -v sudo >/dev/null 2>&1 || { skip "it needs sudo, which is not here."; return 1; }
  img_ok || { skip "$(bad_img)"; return 1; }
  ! login_home || { skip "your home folder is only readable after you log in (encrypted), so the system could not mount the file at its start."; return 1; }
}
dir_free() {  # VOL_DIR is not there yet, or an empty folder of root that nothing uses
  [ ! -L "$VOL_DIR" ] || return 1
  [ -e "$VOL_DIR" ] || return 0
  [ -d "$VOL_DIR" ] && [ "$(stat -c %u "$VOL_DIR")" = 0 ] && inside=$(ls -A "$VOL_DIR" 2>/dev/null) && [ -z "$inside" ] && ! vol_mounted "$VOL_DIR"   # unreadable: in use
}
too_big() {  # too_big SIZE GIB: is this gc.max_total_size more than GIB?
  printf '%s\n' "$1" | awk -v max="$2" '{ s = toupper($0) }
    s ~ /^[0-9.]+ *([KMGT]I?B?|B)?$/ { n = s + 0; if (s ~ /T/) n *= 1024; else if (s ~ /M/) n /= 1024; else if (s ~ /K/) n /= 1048576; else if (s !~ /G/) n /= 1073741824
      if (n > max) big = 1 } END { exit !big }'
}
vol_budget() {  # a budget that is missing, or bigger than the volume, becomes one that fits
  budget_was=$(configured gc.max_total_size); fits=$((VOL_GIB * 80 / 100))
  if [ -z "$budget_was" ]; then
    VOL_SET=1; set_mbx gc.max_total_size "${fits}GiB" "budget for cache + build output" || return
  elif too_big "$budget_was" "$fits"; then
    VOL_SET=1; set_mbx gc.max_total_size "${fits}GiB" "it has to fit on the volume; was $budget_was" || return
    REPLACED="$REPLACED gc.max_total_size: $budget_was -> ${fits}GiB;"
  fi
}
vol_why() {  # what systemd says about a mount that failed, before the undo takes the unit away; no root needed, never fails
  note "What systemd says about it:"
  { systemctl status --no-pager -n 20 "$UNIT"; systemctl --failed --no-pager --plain | head -n 10
    journalctl -b --no-pager -n 20 -u "$UNIT"; } 2>&1 </dev/null | sed 's/^/      /' || true
}
vol_steps() {  # vol_undo takes back what was done when one of these fails
  as_root true || return     # the password, before anything is changed
  if [ ! -e "$img" ]; then
    mkdir -p "$SETUP_DIR" || return
    img_path; img_ok || { note "No btrfs volume: $(bad_img)"; return 1; }
    tmp=$(mktemp "$img.XXXXXX") || return     # mode 600; gets its name only when it is complete
    act "create a sparse file that grows to at most $VOL_GIB GiB: $img" truncate -s "${VOL_GIB}G" "$tmp" || return
    # As root: as you, mkfs.btrfs stops when another user's btrfs image is mounted from a folder you cannot read.
    act "format that new file as btrfs" as_root "$mkfs" -q -L mbx "$tmp" || return
    ln "$tmp" "$img" || return     # fails rather than replace a file
    made_img=1; rm -f "$tmp"; tmp=
  fi
  if [ ! -d "$VOL_DIR" ]; then made_dir=1; as_root mkdir -p -m 755 "$VOL_DIR" || return; fi
  if [ "$unit" = none ]; then
    tmp=$(mktemp "$SETUP_DIR/unit.XXXXXX") || return
    unit_text > "$tmp" || return
    made_unit=1; as_root install -m 644 "$tmp" "$UNIT_FILE" || return
    rm -f "$tmp"; tmp=
  fi
  as_root systemctl daemon-reload || return
  vol_mounted "$VOL_DIR" || did_mount=1
  as_root systemctl enable --now "$UNIT" || { rc=$?; vol_why; return "$rc"; }
  fstype=$(stat -f -c %T "$VOL_DIR" 2>/dev/null) || fstype=
  vol_mounted "$VOL_DIR" && [ "$fstype" = btrfs ] || { note "No btrfs volume is mounted on $VOL_DIR."; vol_why; return 1; }
  if [ -n "$made_img" ] || [ ! -w "$VOL_DIR" ]; then as_root chown "$(id -u):$(id -g)" "$VOL_DIR" || return; fi
  probe=$(mktemp -d "$VOL_DIR/probe.XXXXXX") || return
  head -c 1048576 /dev/urandom > "$probe/a" && cp --reflink=always "$probe/a" "$probe/b" || { rc=$?; note "Cloning a file does not work on $VOL_DIR."; return "$rc"; }
  rm -rf "$probe"; probe=
  vol_budget || return     # before the cache moves: a run that stops in between must not leave a budget that does not fit
  if [ "$own" != "$VOL_DIR/mbx" ]; then
    switched=1; set_mbx cache_dir "$VOL_DIR/mbx" "the cache, on the btrfs volume" || return
    VOL_NEW=1
  fi
}
vol_undo() {  # in reverse order, only what this run did; every step is tried, whatever fails
  set +e
  trap '' INT TERM HUP
  note "Undoing what this run did for the volume ..."
  [ -z "$probe" ] || rm -rf "$probe"
  if [ -n "$switched" ] && [ "$(configured cache_dir)" = "$VOL_DIR/mbx" ]; then
    if [ -n "$yours" ]; then "$MBX" settings set cache_dir "$yours" </dev/null; else "$MBX" settings unset cache_dir </dev/null; fi ||
      note "WARNING: set cache_dir in $CONFIG back yourself (it was: ${yours:-not set})."
  fi
  if [ "$VOL_SET" = 1 ] && [ "$(configured gc.max_total_size)" = "$((VOL_GIB * 80 / 100))GiB" ]; then
    if [ -n "$budget_was" ]; then "$MBX" settings set gc.max_total_size "$budget_was" </dev/null; else "$MBX" settings unset gc.max_total_size </dev/null; fi ||
      note "WARNING: set gc.max_total_size in $CONFIG back yourself (it was: ${budget_was:-not set})."
  fi
  if [ -n "$made_unit" ]; then
    if [ -e "$UNIT_FILE" ]; then
      rc=0; as_root systemctl disable --now "$UNIT" || rc=$?
      [ "$rc" = 0 ] || note "WARNING: $UNIT could not be stopped."
      if [ "$rc" -ge 128 ] || vol_mounted "$VOL_DIR"; then   # the unit is what --remove-btrfs-volume goes by
        note "WARNING: $UNIT_FILE and its file stay. Close what uses $VOL_DIR, then run this script with --remove-btrfs-volume."
        made_img= made_dir=
      else
        as_root rm -f "$UNIT_FILE" || note "WARNING: $UNIT_FILE was not removed."
        as_root systemctl daemon-reload || note "WARNING: systemd was not reloaded."
        as_root systemctl reset-failed "$UNIT" 2>/dev/null || true   # else it stays in the list of failed units
      fi
    fi
  elif [ -n "$did_mount" ] && vol_mounted "$VOL_DIR"; then as_root systemctl stop "$UNIT" || note "WARNING: $UNIT could not be stopped."
  fi
  if [ -n "$made_dir" ] && [ -d "$VOL_DIR" ]; then as_root rmdir "$VOL_DIR" || note "WARNING: $VOL_DIR was not removed."; fi
  [ -z "$tmp" ] || rm -f "$tmp"
  if [ -n "$made_img" ]; then
    if vol_mounted "$VOL_DIR"; then note "WARNING: $img is still mounted on $VOL_DIR, so it stays."; else rm -f "$img" || note "WARNING: $img was not removed."; fi
  fi
  set -e
}
vol_run() {
  made_img= made_dir= made_unit= did_mount= switched= tmp= probe= budget_was=
  yours=$(configured cache_dir); replaced_before=$REPLACED
  if [ "$DRY" = 1 ]; then
    [ -e "$img" ] || act "create a sparse file of at most $VOL_GIB GiB and format it as btrfs: $img" true
    act "with sudo: write $UNIT_FILE, enable and start it, make $VOL_DIR yours, try cloning a file" true
    vol_budget
    [ "$own" = "$VOL_DIR/mbx" ] || { set_mbx cache_dir "$VOL_DIR/mbx" "the cache, on the btrfs volume"; VOL_NEW=1; }
    VOL=$VOL_DIR; return 0
  fi
  trap vol_undo EXIT; trap 'exit 130' INT; trap 'exit 143' TERM HUP
  if vol_steps; then
    trap - EXIT INT TERM HUP
    VOL=$VOL_DIR
    if [ "$VOL_NEW" = 1 ]; then
      [ -z "$yours" ] || REPLACED="$REPLACED cache_dir: $yours -> $VOL_DIR/mbx;"
      if [ "$old_cache" != "$VOL_DIR/mbx" ] && has_files "$old_cache"; then
        note "Your old cache is still in $old_cache ($(human "$(size_of "$old_cache")")), no longer used: new builds use the volume, and"
        note "nothing is copied there from the old cache. For clones you will not build again: MBX_CACHE_DIR=$(quoted "$old_cache") mbx clean --under FOLDER_OF_THEM"
        [ "$old_cache" != "${XDG_CACHE_HOME:-$HOME/.cache}/mbx" ] ||   # a folder of your own choice may hold other things
          note "Then, when no build runs, to delete the old cache: chmod -R u+w $(quoted "$old_cache") && rm -rf $(quoted "$old_cache")"
      fi
      note "The file reserves no space: when the disk is full, builds fail. 'sudo fstrim -v $VOL_DIR' gives deleted space back to the disk."
      note "To remove the volume later: run this script with --remove-btrfs-volume."
    fi
  else
    stopped=$?
    trap '' INT TERM HUP   # first: a Ctrl-C between these two lines must not skip the undo
    trap - EXIT
    vol_undo
    trap - INT TERM HUP
    VOL_NEW=0 VOL_SET=0 REPLACED=$replaced_before
    [ "$stopped" -lt 128 ] || { say "Stopped. The btrfs volume was not set up, and nothing after it was done. Run the script again to finish."; exit 130; }
    say "WARNING: the btrfs volume was not set up (see above). Going on with the normal cache folder."
  fi
}
vol_dir_why() {  # why the folder of our own unit cannot be mounted on, and the way out; nothing in it is deleted
  if [ -L "$VOL_DIR" ] || [ ! -d "$VOL_DIR" ]; then echo "$VOL_DIR is not a folder. Move it away (sudo mv $VOL_DIR $VOL_DIR.old), then run this again."
  elif [ "$(stat -c %u "$VOL_DIR")" != 0 ]; then echo "$VOL_DIR does not belong to root. Fix that (sudo chown root: $VOL_DIR), then run this again."
  elif ! inside=$(ls -A "$VOL_DIR" 2>/dev/null); then echo "$VOL_DIR cannot be read by you (made under a umask like 077). Fix that (sudo chmod 755 $VOL_DIR), then run this again."
  elif [ -n "$inside" ]; then echo "$VOL_DIR has files in it although the volume is not mounted there (mbx run as root, for example). Move the folder away, which keeps them (sudo mv $VOL_DIR $VOL_DIR.old), then run this again."
  else echo "$VOL_DIR is in use."; fi
}
vol_existing() {  # made by an earlier run, which may have been interrupted
  if [ -L "$img" ] || [ ! -f "$img" ] || [ ! -O "$img" ]; then
    note "No btrfs volume: $img is missing or is not a file of yours.${vimg:+ Remove the volume with --remove-btrfs-volume.}"; return 0
  fi
  VOL_GIB=$(($(stat -c %s "$img") / 1073741824))
  [ -z "$VOL_SIZE" ] || [ "$VOL_SIZE" = "$VOL_GIB" ] || note "The volume is there already, so its size stays $VOL_GIB GiB (for another: --remove-btrfs-volume, then make it again)."
  up=; [ "$unit" = none ] || ! vol_mounted "$VOL_DIR" || up=1
  if [ -n "$up" ] && [ "$own" = "$VOL_DIR/mbx" ] && [ -w "$VOL_DIR" ]; then
    VOL=$VOL_DIR; note "The cache is already on the btrfs volume $VOL_DIR."; return 0
  fi
  [ -z "$own" ] || [ "$own" = "$VOL_DIR/mbx" ] || [ "$VOL_WANT" = yes ] || return 0   # your own cache folder
  if [ "$unit" = ours ] && [ -z "$up" ]; then note "The btrfs volume of this script is not mounted ('sudo systemctl start $UNIT' mounts it): $img"
  else note "A btrfs volume of this script is not set up to the end: $img"; fi
  if [ "$VOL_WANT" != yes ]; then
    if [ "$DRY" = 1 ] && [ "$VOL_WANT" = ask ]; then note "[dry run] With a terminal it asks whether to start and use it."; return 0; fi
    if [ "$VOL_WANT" = no ] || ! { can_ask && ask_no "Start it and use it (needs your sudo password)?"; }; then
      note "Left as it is. To finish it, run this script with --btrfs-volume."
      return 0
    fi
    VOL_WANT=yes
  fi
  vol_blocker || return 0
  [ -n "$up" ] || dir_free || { if [ "$unit" = ours ]; then skip "$(vol_dir_why)"; else skip "$VOL_DIR is in use."; fi; return 0; }
  vol_run
}
vol_new() {
  d=$(existing_dir "$old_cache")
  fs=$(stat -f -c %T "$d" 2>/dev/null || echo unknown)
  if can_share "$d" "$fs"; then skip "not needed, files in $d can share blocks already ($fs)."; return 0; fi
  free=$(df -Pk "$(existing_dir "$SETUP_DIR")" | awk 'NR==2 { printf "%d", $4 / 1048576 }')
  VOL_GIB=${VOL_SIZE:-$(half_gib "$free")}
  if [ "$VOL_WANT" != yes ]; then   # ask only on ext2/3/4, with room, and before mbx has anything to lose
    [ "$VOL_WANT" = ask ] && [ -z "$own" ] && [ "$HAD_CACHE" = 0 ] && [ "$free" -ge 40 ] && [ "$VOL_GIB" -ge 20 ] || return 0   # WSL: the Windows drive can make it small
    case $fs in ext*) ;; *) return 0 ;; esac
    [ "$DRY" = 1 ] || can_ask || return 0
  fi
  vol_blocker || return 0
  dir_free || { skip "$VOL_DIR is in use (it has to be missing, or an empty folder of root)."; return 0; }
  if [ -z "$VOL_SIZE" ] && [ "$free" -lt 40 ]; then   # half of less than that would be most or all of it
    smaller=; [ "$free" -lt 10 ] || smaller=" You can give a size (10G or more), for example --btrfs-volume=10G."
    skip "only $free GiB free where its file would go; without a size it needs 40.$smaller"; return 0
  fi
  [ "$VOL_GIB" -le "$free" ] || { skip "$VOL_GIB GiB is more than the $free GiB free where its file would go."; return 0; }
  mkfs=$(find_mkfs) || { note "No btrfs volume: mkfs.btrfs was not found. Install it (Debian/Ubuntu: sudo apt install btrfs-progs. Fedora: sudo dnf install btrfs-progs. Arch: sudo pacman -S btrfs-progs), then run this again with --btrfs-volume."; return 0; }
  if is_wsl; then
    c_gib=$(win_free) || c_gib=
    [ -z "$c_gib" ] || [ "$VOL_GIB" -le "$c_gib" ] || note "WARNING: WSL: $WIN: has only $c_gib GiB free, less than the $VOL_GIB GiB the volume may grow to. When $WIN: is full, builds fail."
  fi
  if [ "$VOL_WANT" != yes ]; then
    if [ "$DRY" = 1 ]; then note "[dry run] With a terminal it asks whether to put the cache on a btrfs volume (at most $VOL_GIB GiB); this preview goes on as if you said no."; return 0; fi
    note "ext4 cannot share file blocks, so each further clone takes nearly the full space. A btrfs volume solves that:"
    note "one file that starts small and grows to at most $VOL_GIB GiB, and one systemd unit, $UNIT_FILE. It needs your sudo password."
  fi
  note "Builds start from an empty cache on the volume: build outputs you have now do not move along."
  [ "$VOL_WANT" = yes ] || ask_no "Put mbx's cache on such a volume?" || { VOL_WANT=no; return 0; }
  for f in "$img".??????; do [ ! -f "$f" ] || note "Left over from an interrupted run, not used; you can delete it: $f"; done
  vol_run
}
btrfs_volume() {
  if [ "$OS" != Linux ]; then [ "$VOL_WANT" != yes ] || note "--btrfs-volume is only for Linux: ignored."; return 0; fi
  img_path
  own=${MBX_CACHE_DIR:-$(configured cache_dir)}
  old_cache=${own:-$CACHE_PARENT/mbx}
  if [ ! -d "$SYSTEMD_RUN" ] || ! systemctl show-environment >/dev/null 2>&1; then
    skip "this computer does not run systemd. The steps by hand: https://github.com/SmurfCat1234/aurora-mbx-build-cache/blob/main/docs/setup-linux.md (step 4)."; return 0
  fi
  unit_state
  if [ "$unit" = other ]; then
    [ "$VOL_WANT" = no ] || note "No btrfs volume: $UNIT_FILE is another user's, or was not made by this script. It is left alone (one volume per computer)."
    return 0
  fi
  [ "$unit" = none ] || img=$vimg
  case $img in /*) ;; *) skip "XDG_DATA_HOME is not an absolute path."; return 0 ;; esac
  if [ "$unit" = ours ] || [ -e "$img" ] || [ -L "$img" ]; then vol_existing; else vol_new; fi
}
vol_gone() {  # vol_gone CACHE_DIR: it names the volume, but there is no unit, no file and nothing mounted
  [ "$OS" = Linux ] && [ "$1" = "$VOL_DIR/mbx" ] && ! vol_mounted "$VOL_DIR" && ! vol_down "$1"
}
vol_leftovers() {  # no unit: tidy what is still recognisably this script's
  cache=; [ "$(configured cache_dir)" != "$VOL_DIR/mbx" ] || vol_mounted "$VOL_DIR" || cache=1
  folder=; [ ! -d "$VOL_DIR" ] || ! dir_free || folder=1
  if [ -z "$cache$folder" ]; then say "There is no btrfs volume of this script here: nothing to remove."
  else say "There is no btrfs volume of this script here: tidying up what is left of one"; fi
  if [ ! -f "$SETUP_DIR/mbx-btrfs.img" ]; then :
  elif vol_mounted "$VOL_DIR"; then note "$SETUP_DIR/mbx-btrfs.img is there and something is mounted on $VOL_DIR: it may be in use, so leave it. Unmount first (sudo umount $VOL_DIR), then run this again."
  else note "A file of an interrupted run is left; delete it with: rm $(quoted "$SETUP_DIR/mbx-btrfs.img")"; fi
  if [ -n "$cache" ]; then
    act "mbx settings unset cache_dir   (it was $VOL_DIR/mbx)" "$MBX" settings unset cache_dir || { note "WARNING: remove the cache_dir line from $CONFIG yourself."; return 1; }
  fi
  if [ -n "$folder" ]; then
    act "with sudo: remove the empty folder $VOL_DIR" as_root rmdir "$VOL_DIR" || { note "WARNING: $VOL_DIR was not removed."; return 1; }
  fi
}
vol_stopped() {
  trap - INT TERM HUP
  say "Stopped. What was not removed yet stays; run this script with --remove-btrfs-volume again to finish."
  exit 130
}
vol_root() {  # as_root, for the removal: a command that a signal ended stops everything (Ctrl+C may reach only it, not this script)
  rc=0; as_root "$@" || rc=$?
  [ "$rc" -lt 128 ] || vol_stopped
  return "$rc"
}
vol_unset() {  # vol_unset KEY: take one of the volume's settings out; a signal that ended mbx stops everything here too
  rc=0; "$MBX" settings unset "$1" </dev/null || rc=$?
  [ "$rc" -lt 128 ] || vol_stopped
  return "$rc"
}
vol_remove() {  # --remove-btrfs-volume. The unit file goes last: as long as it is there, running this again finishes the job.
  if [ "$OS" != Linux ]; then note "--remove-btrfs-volume is only for Linux: ignored."; return 0; fi
  trap vol_stopped INT TERM HUP
  MBX=$(command -v mbx 2>/dev/null || echo "$BIN_DIR/mbx")
  unit_state
  if [ "$unit" = none ]; then vol_leftovers; return; fi
  if [ "$unit" = other ]; then say "$UNIT_FILE is another user's, or was not made by this script: left alone."; return 1; fi
  say "Remove the btrfs volume"
  budget=$(sed -n "s/^$VOL_BUDGET //p" "$UNIT_FILE") || return 1
  note "This deletes $vimg with everything in it (mbx's cache and build folders) and $UNIT_FILE."
  note "Run 'mbx clean --under FOLDER_OF_YOUR_CLONES' first, so that no clone keeps a link into it."
  if [ "$DRY" = 1 ]; then note "[dry run] Nothing was removed."; return 0; fi
  if [ "$REMOVE_VOL" != yes ] && ! { can_ask && ask_no "Remove it (needs your sudo password)?"; }; then
    note "Nothing was removed. Without a terminal, use --remove-btrfs-volume=yes."; return 1
  fi
  vol_root true || return 1
  if vol_mounted "$VOL_DIR"; then
    vol_root systemctl stop "$UNIT" || true
    ! vol_mounted "$VOL_DIR" || { note "$VOL_DIR is busy. Stop builds and close programs that use it, then run this again. Nothing was changed."; return 1; }
  fi
  vol_root systemctl disable "$UNIT" || { note "Could not disable $UNIT. The volume is stopped; nothing was deleted."; return 1; }
  now_cache=$(configured cache_dir) || return 1
  now_budget=$(configured gc.max_total_size) || return 1
  if [ "$now_cache" = "$VOL_DIR/mbx" ]; then
    vol_unset cache_dir || { note "WARNING: cache_dir could not be unset. Remove that line from $CONFIG, then run this again."; return 1; }
    note "cache_dir is unset: mbx uses its normal cache folder again."
  fi
  if [ -n "$budget" ] && [ "$now_budget" = "$budget" ]; then
    vol_unset gc.max_total_size || { note "WARNING: gc.max_total_size could not be unset. Remove that line from $CONFIG, then run this again."; return 1; }
    note "The size budget for the volume ($budget) is unset too; run this script again to set one."
  fi
  if [ -f "$vimg" ] && [ ! -L "$vimg" ] && [ -O "$vimg" ]; then
    rm -f "$vimg" || { note "WARNING: $vimg was not removed. Run this again."; return 1; }
  elif [ -e "$vimg" ] || [ -L "$vimg" ]; then note "WARNING: $vimg is not a file of yours, so it stays."
  fi
  if [ -d "$VOL_DIR" ]; then vol_root rmdir "$VOL_DIR" || note "WARNING: $VOL_DIR was not removed."; fi
  vol_root rm -f "$UNIT_FILE" || { note "WARNING: $UNIT_FILE was not removed. Run this again."; return 1; }
  vol_root systemctl daemon-reload || note "WARNING: systemd was not reloaded."
  vol_root systemctl reset-failed "$UNIT" 2>/dev/null || true   # else it stays in the list of failed units
  note "The volume is removed."
  note "If a build now says 'failed to create directory .../target': that target is a link into the volume. Delete the link (rm target)."
  note "All such links below your home folder: find ~ -type l -name target -lname '$VOL_DIR/*' -print -delete"
}
if [ -n "$REMOVE_VOL" ]; then vol_remove || exit 1; exit 0; fi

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
  # Only for a build of its own does this script know that it put the file there.
  case $ORIGIN in script) from="in ~/.local/bin"; [ "$EARLY" = 0 ] || from="installed by this script" ;; cargo) from="from cargo install" ;; mise) from="from mise" ;; *) from="installed some other way" ;; esac
  if [ "$EARLY" = 1 ]; then note "$name ($HAVE), $from: $MBX"; else note "mbx ${HAVE:-(does not start)}, $from: $MBX"; fi
else note "mbx is not installed yet."; fi
LATEST=$(curl -fsSLI --retry 4 --retry-delay 2 -o /dev/null -w '%{url_effective}' "$SOURCE/releases/latest" 2>/dev/null) || LATEST=
case $LATEST in */tag/v*) LATEST=${LATEST##*/tag/v} ;; *) LATEST= ;; esac
note "Newest official release: ${LATEST:-could not be looked up}"
if [ -f "$CONFIG" ]; then note "Settings file: $CONFIG"; else note "No mbx settings yet."; fi
other_tools
HAD_CACHE=0; ! has_files "$CACHE_PARENT/mbx" || HAD_CACHE=1   # before this run writes anything there

# mbx main or the release? Main only with --with-fixes, or if the newest release is older than 2.6.0. When it cannot be
# looked up, step 1 still takes the newest one.
MAIN=$WITH_FIXES OWN=0 HINT=
if [ "$WITH_FIXES" = 0 ] && [ "$TAKE_RELEASE" = 0 ] && [ -n "$LATEST" ] && newer 2.6.0 "$LATEST"; then
  if [ -z "$MBX" ]; then MAIN=1
  elif [ "$KEEP" = 1 ] || [ -z "$LATEST" ] || { [ -n "$HAVE" ] && [ "$EARLY" = 0 ] && newer "$HAVE" "$LATEST"; }; then :   # step 1 says why it stays
  elif [ "$ORIGIN" = script ]; then
    if [ -n "$HAVE" ] && [ "$EARLY" = 0 ] && [ -n "$TRIPLE" ] && [ "$DRY" = 0 ]; then
      write_updater
      rc=0; sh "$UPDATER" "$MBX" "$TRIPLE" 0 0 check </dev/null || rc=$?
      case $rc in 0) ;; 3) OWN=1; ORIGIN=other ;; *) echo "Could not check whether your mbx $HAVE is an official release (see the line above). Nothing was changed; run this again." >&2; exit 1 ;; esac
    fi
    [ "$DRY" = 0 ] || [ "$EARLY" = 1 ] || note "WARNING: If that mbx is your own build, it stays as it is and nothing is built. This preview does not check that; the real run does."
    # Without a prebuilt release to compare with, anything that this script did not build is yours.
    if [ -n "$HAVE" ] && [ "$EARLY" = 0 ] && [ -z "$TRIPLE" ]; then OWN=1; ORIGIN=other; fi
    MAIN=$((1 - OWN))
  elif [ "$ORIGIN" = cargo ]; then case $entry in "") ;; *"("*) MAIN=$EARLY ;; *) MAIN=1 ;; esac
  else HINT="This mbx is $from, so it is not replaced by the newest mbx main. To get that: remove this one, then run this script again."; fi
fi
if [ "$MAIN" = 1 ] && [ -z "$real" ]; then
  no_rust="Rust was not found, and mbx main has to be built from source. Install Rust from https://rustup.rs, open a new terminal and run this again. Without Rust: use --release instead, which takes the newest release${LATEST:+, $LATEST}."
  if [ "$DRY" = 1 ]; then note "WARNING: $no_rust"; else echo "$no_rust" >&2; exit 1; fi
fi

if [ "$AUTO" = ask ]; then
  if [ "$KEEP" = 1 ]; then AUTO=off
    [ ! -f "$JOB" ] || act "turn automatic updates off, because you want to keep this version" remove_job
  elif [ -f "$JOB" ]; then AUTO=yes
  elif [ "$DRY" = 0 ] && [ "$WITH_FIXES" = 0 ] && [ -z "${CI:-}" ] && [ -n "$TRIPLE" ] && [ -t 1 ] && { [ -z "$MBX" ] || [ "$ORIGIN" = script ] || { [ "$MAIN" = 1 ] && [ "$ORIGIN" = cargo ]; }; } && (: </dev/tty) 2>/dev/null; then
    printf '    Keep mbx up to date automatically? Once a day, the newest official release [Y/n] '
    read -r answer </dev/tty || answer=n
    case $answer in [Nn]*) AUTO=off ;; *) AUTO=yes ;; esac
  else AUTO=off; fi
fi

# This question comes now, before the long build.
SEARCH_OLD=0
if can_ask; then
  printf '    At the end, look for old build folders of plain Cargo on all disks of this computer (often under a minute, longer on big disks; nothing is changed without another question)? [Y/n] '
  read -r answer </dev/tty || answer=n
  case $answer in [Nn]*) ;; *) SEARCH_OLD=1 ;; esac
fi

# ---------------------------------------------------------------- 1. mbx itself
say "Step 1 of 6: mbx itself"
install_release() {
  tmp=$(mktemp -d)
  archive=mbx-$TRIPLE.tar.gz
  curl -fsSL --retry 4 --retry-delay 2 "$RELEASE/$archive" -o "$tmp/$archive"
  curl -fsSL --retry 4 --retry-delay 2 "$RELEASE/SHA256SUMS" -o "$tmp/SHA256SUMS"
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
need_cc() {  # call before a build from source: nothing has been changed yet
  if [ "$OS" = Darwin ]; then   # /usr/bin/cc is there even without the tools, so ask xcode-select
    ! xcode-select -p >/dev/null 2>&1 </dev/null || return 0
    cc_hint="Run: xcode-select --install"
  else
    ! command -v cc >/dev/null 2>&1 || return 0
    cc_hint="Debian/Ubuntu: sudo apt install build-essential. Fedora: sudo dnf group install development-tools. Arch: sudo pacman -S base-devel."
  fi
  no_cc="No C compiler was found, and building mbx from source needs one. $cc_hint Then run this again."
  [ "$MAIN" = 0 ] || [ -z "$TRIPLE" ] || no_cc="$no_cc Or use --release instead: that is a ready-made mbx, which needs no compiler."
  if [ "$DRY" = 1 ]; then note "WARNING: $no_cc"; else echo "$no_cc" >&2; exit 1; fi
}
cargo_install() {
  [ -n "$real" ] || { echo "cargo not found: install Rust from https://rustup.rs first." >&2; exit 1; }
  target=$SETUP_DIR/build   # a build folder of our own, removed also after a failure, so nothing stays in /tmp
  rc=0; CARGO_TARGET_DIR="$target" "$real" install "$@" mbx --locked || rc=$?
  rm -rf "$target"
  return $rc
}
run_setup() { ( cd "$HOME" && unset MISE_CONFIG_FILE && "$1" setup --yes ); }   # inside a project it could edit that project's mise.toml
build_mbx() {  # build_mbx "what" cargo arguments: build in a folder of its own, try it, and only then put it in $BIN_DIR
  what=$1; shift
  root=$SETUP_DIR/main; new=$root/bin/mbx; dest=$BIN_DIR/mbx
  kept="Nothing was changed."; [ -z "$MBX" ] || kept="Nothing was changed: you still have the mbx from before."
  # Damaged (cargo would call it up to date), or a file that cargo has no record of (it would not replace that one).
  if [ -e "$root" ] && { [ -z "$(version_of "$new")" ] || ! grep -q '^"mbx ' "$root/.crates.toml" 2>/dev/null; }; then rm -rf "$root"; fi
  # $root/bin on PATH only here: else cargo asks you to add it, and mbx does not run from there.
  ( PATH=$PATH:$root/bin; export PATH; cargo_install --root "$root" "$@" ) || { echo "The build of $what failed (see above). $kept" >&2; exit 1; }
  [ -n "$(version_of "$new")" ] || { echo "The new $what does not start. $kept" >&2; exit 1; }
  bad=$(config_error "$new")
  [ -z "$bad" ] || { printf '%s\n' "$bad" "The new $what cannot read your settings file $CONFIG (see the message above). Fix or rename that file and run this again. $kept" >&2; exit 1; }
  commit=$("$real" install --root "$root" --list 2>/dev/null </dev/null | sed -n 's/^mbx v.*#\([0-9a-f]\{7,40\}\)).*/\1/p')
  same=0
  if [ -x "$dest" ] && cmp -s "$new" "$dest"; then same=1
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
  if [ "$same" = 1 ]; then note "You already have the newest one: official $what${commit:+ at commit $commit}. Nothing was installed."
  else note "Installed: official $what${commit:+ at commit $commit, $SOURCE/commit/$commit}"; fi
}
[ -z "$HINT" ] || note "NOTE: $HINT"
will=$HAVE   # the version that will be there after this step, for a preview; empty: mbx main or not looked up
COPIED=0     # 1: config.toml was copied in this run
# Releases before 2.6.0 do not know this setting (fast first edits) and would stop at every build. Take it out first.
drop_key() {
  copy=$CONFIG.before-$(date +%Y%m%d-%H%M%S); cp -p "$CONFIG" "$copy"; COPIED=1; note "(your settings file was copied to $copy first)"
  rest=$(sed '/^[[:space:]]*shared_incremental_any_path[[:space:]]*=/d' "$CONFIG"); printf '%s\n' "$rest" > "$CONFIG"   # it may be a link: write through it
}
# An mbx that stays (your own build, for example) is asked whether it knows the setting.
if [ "$MAIN" = 0 ] && [ -n "$LATEST" ] && newer 2.6.0 "$LATEST" && [ -n "$(configured shared_incremental_any_path)" ]; then
  drop=0
  if [ -z "$HAVE" ] || { [ "$EARLY" = 1 ] && [ "$TAKE_RELEASE" = 1 ] && [ "$KEEP" = 0 ] && { [ "$ORIGIN" = script ] || ! newer "$HAVE" "$LATEST"; }; }; then drop=1
  else case $(config_error "$MBX") in *shared_incremental_any_path*) drop=1 ;; esac; fi
  [ "$drop" = 0 ] || act "remove shared_incremental_any_path from $CONFIG: mbx ${HAVE:-$LATEST} does not know it" drop_key
fi
swapped=0    # 1: this step puts a release in place of the mbx found
if [ "$MAIN" = 1 ]; then
  note "The newest commit of the official mbx main branch: not a release yet, so it can have new problems."
  build_desc="build it: cargo install --git $SOURCE --branch main mbx --locked   (several minutes the first time)"
  [ -z "$(version_of "$SETUP_DIR/main/bin/mbx")" ] || build_desc="look for a newer commit, and build only then: cargo install --git $SOURCE --branch main mbx --locked"
  will=
  need_cc
  act "$build_desc" build_mbx "mbx main" --git "$SOURCE" --branch main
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
    if [ "$ORIGIN" = script ] && [ -n "$TRIPLE" ]; then will=$LATEST swapped=1; act "$MBX does not start: install the newest release again" install_release
    else echo "$MBX does not start. Reinstall or remove it, then run this again." >&2; exit 1; fi
  elif [ -z "$LATEST" ]; then note "Already installed; the newest release could not be looked up. Keeping mbx $HAVE."
  elif [ "$EARLY" = 1 ] && [ "$KEEP" = 1 ]; then note "Keeping $name $HAVE (--keep-version)."
  elif [ "$EARLY" = 1 ] && [ "$ORIGIN" = script ] && { [ "$TAKE_RELEASE" = 1 ] || ! newer "$HAVE" "$LATEST"; }; then
    will=$LATEST swapped=1
    if [ -n "$TRIPLE" ]; then act "change mbx main to the release $LATEST (keeps the old one as mbx.previous)" update_release any-release
    else need_cc; act "build the release $LATEST: cargo install mbx --locked   (several minutes)" build_mbx "mbx $LATEST" --version "$LATEST"; fi
  elif newer "$HAVE" "$LATEST"; then note "Keeping mbx $HAVE: it is newer than the newest release ($LATEST)."
  elif [ "$OWN" = 1 ]; then note "Keeping mbx $HAVE: it is not an official build (your own?). To use the newest mbx main instead: add --with-fixes."
  elif [ "$HAVE" = "$LATEST" ] && ! { [ "$EARLY" = 1 ] && [ "$TAKE_RELEASE" = 1 ]; }; then note "mbx $HAVE is already installed, the same version as the newest release: nothing to install."
  elif [ "$KEEP" = 1 ]; then note "Keeping mbx $HAVE (--keep-version); $LATEST is out."
  elif [ "$ORIGIN" = script ] && [ -n "$TRIPLE" ]; then
    will=$LATEST swapped=1
    own_note=; [ "$DRY" = 0 ] || own_note="; not if it is your own build: that stays, and this preview does not check it"
    act "update mbx $HAVE to $LATEST (keeps the old one as mbx.previous)$own_note" update_release
  elif [ "$ORIGIN" = cargo ]; then
    case $entry in
      "") note "Keeping mbx $HAVE: cargo does not know where it came from. $LATEST is out." ;;
      *"("*) if [ "$EARLY" = 1 ]; then will=$LATEST swapped=1; need_cc; act "update mbx $HAVE to $LATEST with cargo install   (several minutes)" cargo_install --version "$LATEST" --force
        else note "Keeping mbx $HAVE: you built it yourself ($entry). $LATEST is out."; fi ;;
      *) will=$LATEST swapped=1; need_cc; act "update mbx $HAVE to $LATEST with cargo install   (several minutes)" cargo_install --version "$LATEST" --force ;;
    esac
  else
    case $ORIGIN in mise) how="mise upgrade mr-boxington" ;; *) how="the way you installed it" ;; esac
    note "Keeping mbx $HAVE. $LATEST is out; update it with: $how"
  fi
elif [ -n "$TRIPLE" ]; then
  will=$LATEST swapped=1
  act "download mbx-$TRIPLE.tar.gz from the latest official release, check its SHA-256, install to $BIN_DIR" install_release
  MBX=$BIN_DIR/mbx
else
  note "No prebuilt mbx for $OS $ARCH: building it with cargo."
  will=$LATEST swapped=1
  need_cc
  act "build it: cargo install mbx --locked   (several minutes)" build_mbx "mbx $LATEST" ${LATEST:+--version "$LATEST"}
  MBX=$BIN_DIR/mbx
fi

# ---------------------------------------------------------------- 2. hook into cargo
login_cargo() {  # login_cargo -lic|-lc: sets FOUND to the cargo such a new shell of yours runs (empty: none); fails when that cannot be told
  FOUND= FOUND_MBX=
  case ${SHELL:-} in */sh|*/bash|*/zsh|*/dash|*/ksh|*/fish) ;; *) return 1 ;; esac
  [ -x "$SHELL" ] || return 1
  answer_file=$(mktemp) || return 1
  # A new terminal does not have the cargo folders from this one: its startup files have to add them.
  clean=$( IFS=:; set -f; p=; for d in $ORIG_PATH; do [ "$d" = "$SHIM_DIR" ] || [ "$d" = "$CARGO_BIN" ] || p=${p:+$p:}$d; done; printf '%s' "$p" )
  set -- "$SHELL" "$1" 'echo; echo mbx-check; command -v cargo; echo mbx-check-2; command -v mbx'
  # In a session of its own, so that an interactive shell cannot take the terminal away from the script.
  if command -v setsid >/dev/null 2>&1; then set -- setsid "$@"
  elif command -v perl >/dev/null 2>&1; then set -- perl -MPOSIX -e 'POSIX::setsid(); exec @ARGV; exit 127' "$@"; fi
  ( cd "$HOME" && PATH=$clean && export PATH && exec "$@" ) </dev/null >"$answer_file" 2>/dev/null &
  pid=$!; waited=0; late=0
  while kill -0 "$pid" 2>/dev/null; do   # no `timeout` command: macOS has none
    if [ "$waited" -ge 10 ]; then late=1; kill -9 "-$pid" 2>/dev/null || kill -9 "$pid" 2>/dev/null || true; break; fi
    sleep 1; waited=$((waited + 1))
  done
  wait "$pid" 2>/dev/null || true
  # Your startup files may print things too: the answer is the line after the mark.
  FOUND=$(awk '$0 == "mbx-check-2" { exit } f && $0 != "" { print; exit } $0 == "mbx-check" { f = 1 }' "$answer_file")
  FOUND_MBX=$(awk 'f && $0 != "" { print; exit } $0 == "mbx-check-2" { f = 1 }' "$answer_file")
  case $FOUND in /*|alias\ *|cargo) ;; *) FOUND= ;; esac
  told=0; grep -qx mbx-check "$answer_file" || told=1
  [ "$late" = 0 ] || [ -n "$FOUND" ] || told=1
  rm -f "$answer_file"
  return "$told"
}
shim_first() {  # both kinds of new login shell run mbx's cargo
  # ... and find mbx itself, so that "mbx stats" works there too
  login_cargo -lic && shim_found && [ -n "$FOUND_MBX" ] && login_cargo -lc && shim_found && [ -n "$FOUND_MBX" ]
}
shim_found() {  # is FOUND the cargo shim of mbx?
  case $FOUND in /*/cargo) [ "$(physical "${FOUND%/*}")" = "$(physical "$SHIM_DIR")" ] ;; *) return 1 ;; esac
}
add_line() {  # add_line FILE: put $LINE into that startup file, unless it is there and still wins
  # The line has to come after rustup's own line, or plain cargo goes past mbx.
  if [ -f "$1" ] && awk '/# mbx build cache/ { ok = 1; if (index($0, "/.cargo/bin")) safe = 1 } /\.cargo\/env/ { if (!safe) ok = 0 } END { exit !ok }' "$1"; then
    note "$1 already puts mbx first on PATH."
  else
    act "add to $1: $LINE" sh -c 'printf "\n%s\n" "$1" >> "$2"' sh "$LINE" "$1" || note "WARNING: $1 could not be changed. Add that line yourself."
  fi
}
say "Step 2 of 6: make plain 'cargo' use mbx"
act "mbx setup --yes   (installs the Cargo shim in $SHIM_DIR)" run_setup "$MBX"
[ "$DRY" = 1 ] || note "If mbx says above that you should put the shim on your PATH: this script does that for you now."
LOGIN_RC=   # a second startup file that needs the line
case ${SHELL:-} in
  */zsh) RC=$HOME/.zshenv
    # macOS login shells reorder PATH after .zshenv (path_helper), so the line also goes into .zprofile.
    [ "$OS" != Darwin ] || LOGIN_RC=${ZDOTDIR:-$HOME}/.zprofile ;;
  */bash) login=$HOME/.profile   # a login shell reads only the first of these that exists
    for f in .bash_profile .bash_login .profile; do if [ -f "$HOME/$f" ]; then login=$HOME/$f; break; fi; done
    if [ "$OS" = Darwin ]; then RC=$login   # Terminal opens login shells there
    else RC=$HOME/.bashrc LOGIN_RC=$login; fi ;;   # .bashrc often returns early when the shell is not interactive
  */fish) RC= ; note "fish: add this yourself: fish_add_path --prepend '$SHIM_DIR' '$BIN_DIR'" ;;
  *) RC=$HOME/.profile ;;
esac
LINE="export PATH=\"$SHIM_DIR:$BIN_DIR:\$PATH\"  # mbx build cache"
# No Rust yet: rustup will add its folder in front later, unless it is already on PATH. So name it now, after mbx.
if [ ! -x "$CARGO_BIN/cargo" ] && ! command -v rustc >/dev/null 2>&1; then LINE="export PATH=\"$SHIM_DIR:$BIN_DIR:$CARGO_BIN:\$PATH\"  # mbx build cache"; fi
if [ -n "${RC:-}" ]; then
  # Without Rust yet the line is needed anyway: rustup would otherwise put its cargo in front later.
  # A preview can tell only when the shim is there already.
  if { [ "$DRY" = 0 ] || [ -x "$SHIM_DIR/cargo" ]; } && { [ -x "$CARGO_BIN/cargo" ] || command -v rustc >/dev/null 2>&1; } && shim_first; then
    note "A new login shell already finds mbx's cargo first: no PATH line added."
  else
    add_line "$RC"
    [ -z "$LOGIN_RC" ] || add_line "$LOGIN_RC"
  fi
fi
PATH="$SHIM_DIR:$BIN_DIR:$PATH"
# Rust was installed in this terminal: rustup's folder is only on PATH in new ones, but mbx doctor needs rustc now.
case :$PATH: in *":$CARGO_BIN:"*) ;; *) [ ! -x "$CARGO_BIN/rustc" ] || PATH=$PATH:$CARGO_BIN ;; esac

# ---------------------------------------------------------------- 3. settings
say "Step 3 of 6: mbx settings"
[ -f "$CONFIG" ] || COPIED=1   # nothing of yours to copy
set_mbx() {  # set_mbx key value "why"
  if [ "$DRY" = 0 ] && [ "$COPIED" = 0 ] && [ -f "$CONFIG" ]; then
    copy=$CONFIG.before-$(date +%Y%m%d-%H%M%S); cp -p "$CONFIG" "$copy" || return 1; COPIED=1; note "(your settings file was copied to $copy first)"
  fi
  act "mbx settings set $1 $2   ($3)" "$MBX" settings set "$1" "$2"
}
bad=; [ ! -x "$MBX" ] || bad=$(config_error "$MBX")
if [ -n "$bad" ]; then
  printf '%s\n' "$bad" >&2; echo "mbx cannot read $CONFIG (see the message above). Fix or rename that file, then run this again." >&2; exit 1
fi
btrfs_volume
own=${MBX_CACHE_DIR:-$(configured cache_dir)}
if [ -z "$VOL" ] && vol_down "$own"; then VOL_DOWN=1; fi
if [ -z "$VOL" ] && vol_gone "$own"; then
  note "WARNING: cache_dir is $own, but there is no btrfs volume of this script (no $UNIT_FILE, no file of it). To tidy that up: run this script with --remove-btrfs-volume."
fi
if [ "$VOL_DOWN" = 1 ]; then
  note "mbx's cache is on the btrfs volume of this script, which is not mounted on $VOL_DIR: the size budget stays as it is."
elif [ -n "$VOL" ]; then
  CACHE_PARENT=$VOL
  budget=$((VOL_GIB * 80 / 100))
  note "The cache is on the btrfs volume $VOL (at most $VOL_GIB GiB): budget ${budget} GiB for cache + build output."
  if is_wsl; then
    c_gib=$(win_free) || c_gib=
    note "WSL: the volume's file is inside the Linux disk, itself a file on a Windows drive ($WIN_SAID) that grows and does not shrink by itself."
    [ "${c_gib:-99}" -ge 20 ] || note "WARNING: $WIN: has only $c_gib GiB free. Builds need several GiB: free some space there first."
  fi
else
  if [ -n "$own" ]; then CACHE_PARENT=$(existing_dir "$own"); note "mbx already uses the cache folder $own: keeping it."; fi
  [ "$DRY" = 1 ] || mkdir -p "$CACHE_PARENT"
  dir=$CACHE_PARENT; [ -d "$dir" ] || dir=$HOME
  free_gib=$(df -Pk "$dir" | awk 'NR==2 { printf "%d", $4 / 1048576 }')
  # WSL: df shows the free space of the virtual disk, which can be far more than the Windows drive under it has.
  budget=$(half_gib "$free_gib")
  note "$free_gib GiB free where the cache lives ($CACHE_PARENT): budget ${budget} GiB for cache + build output."
  if is_wsl; then
    c_gib=$(win_free) || c_gib=
    yours=$(configured gc.max_total_size)
    if [ -z "$yours" ] || [ "$yours" = "${budget}GiB" ] || [ "$OURS" = 1 ]; then
      note "WSL: the Linux disk is a file on a Windows drive ($WIN_SAID) that grows and does not shrink by itself, so the budget is at most 50 GiB${c_gib:+, and at most half of what is free on $WIN:, which has $c_gib GiB free}."
      [ -n "$c_gib" ] || [ "$WIN" = C ] || note "The free space on $WIN: could not be read (not mounted in WSL?), so the budget stays at 20 GiB or less."
      [ "${c_gib:-99}" -ge 20 ] || note "WARNING: $WIN: has only $c_gib GiB free. Builds need several GiB: free some space there first."
    fi
  fi
fi
setting() {  # setting key value "why": fill in what is missing, keep what you chose
  yours=$(configured "$1")
  if [ -z "$yours" ]; then set_mbx "$1" "$2" "$3"
  elif [ "$yours" = "$2" ]; then note "$1 = $2: already set."
  elif [ "$OURS" = 1 ] || [ "$1" = wrap_existing_wrapper ]; then   # without that one, Aurora is not cached at all
    set_mbx "$1" "$2" "$3; was $yours"; REPLACED="$REPLACED $1: $yours -> $2;"
  else note "$1 = $yours is your own value: keeping it (ours would be $2)."; fi
}
now=$will; [ "$DRY" = 1 ] || now=$(version_of "$MBX")
switch_off
if [ -n "$now" ] && newer 2.4.0 "$now"; then note "WARNING: mbx $now cannot cache Aurora builds: that needs 2.4.0 or later. Update mbx, then run this again."
elif [ "$OTHER_ON" = 1 ]; then note "wrap_existing_wrapper is not changed while $OTHER is still on."
else
  setting wrap_existing_wrapper true "cache inside Aurora's build gate"
  # An environment variable (MBX_...) wins over config.toml, so look at what mbx really uses.
  if [ "$DRY" = 0 ] && [ "$("$MBX" settings get wrap_existing_wrapper)" != true ]; then
    note "WARNING: wrap_existing_wrapper is still off, so Aurora is not cached. Probably the environment variable MBX_WRAP_EXISTING_WRAPPER sets it. Remove that variable."
  fi
fi
if [ "$VOL_DOWN" = 0 ]; then
# On a volume the budget has to fit on it (an old one can be bigger). A run that set the volume up has seen to that already.
[ -z "$VOL" ] || [ "$VOL_SET" = 1 ] || vol_budget
[ "$VOL_SET" = 1 ] || setting gc.max_total_size "${budget}GiB" "budget for cache + build output"
if [ "$OURS" = 0 ]; then
  small=$(configured gc.max_total_size | awk '{ s = toupper($0) } s ~ /^[0-9.]+ *([KMG]I?B?|B)?$/ { n = s + 0
    if (s ~ /M/) n /= 1024; else if (s ~ /K/) n /= 1048576; else if (s !~ /G/) n /= 1073741824
    if (n < 18) print "yes" }')
  more="We suggest 20GiB or more."
  [ -z "$VOL" ] || more="The volume holds at most $VOL_GIB GiB; for more, remove it (--remove-btrfs-volume) and make a bigger one."
  [ -z "$small" ] || { [ -z "$VOL" ] && [ "$(configured gc.max_total_size)" = "${budget:-0}GiB" ]; } || note "WARNING: gc.max_total_size = $(configured gc.max_total_size) is small for Aurora: mbx may delete builds before you use them again. $more"
fi
fi
setting target.max_age 14d "drop a clone's build output after 14 idle days"
if true; then   # fast first edits in new clones
  want=true; opt=--fast-first-edit; [ "$FAST" != 0 ] || { want=false; opt=--no-fast-first-edit; }
  is_main=$MAIN; [ "$EARLY" = 0 ] || [ "$swapped" = 1 ] || [ "$name" != "mbx main" ] || is_main=1
  rustc=$(command -v rustc || echo "$CARGO_BIN/rustc")
  rust=$(version_of "$rustc" </dev/null)
  if [ "$is_main" = 0 ] && { [ -z "$now" ] || newer 2.6.0 "$now"; }; then [ "$FAST" != 1 ] || note "WARNING: --fast-first-edit needs mbx main or 2.6.0: not set."
  elif [ "$want" = true ] && { [ -z "$rust" ] || newer 1.100.0 "$rust"; }; then
    note "Fast first edits in new clones need Rust 1.100 or later${rust:+ (this is $rust)}: not turned on. Update Rust (rustup update), then run this again."
  elif [ "$FAST" = auto ]; then
    setting share_workspace_root true "new clones can reuse more, and first edits in them are fast"
    setting shared_incremental_any_path true "first edits in new clones and after a commit are fast"
  else
    for key in share_workspace_root shared_incremental_any_path; do   # asked for, so also over your own value
      yours=$(configured "$key")
      if [ "$yours" = "$want" ]; then note "$key = $want: already set."
      else
        set_mbx "$key" "$want" "you asked for it with $opt${yours:+; was $yours}"
        [ -z "$yours" ] || REPLACED="$REPLACED $key: $yours -> $want;"
      fi
      if [ "$DRY" = 0 ] && [ "$("$MBX" settings get "$key")" != "$want" ]; then
        note "WARNING: $key is still not $want. Probably the environment variable MBX_$(echo "$key" | tr '[:lower:]' '[:upper:]') sets it. Remove that variable."
      fi
    done
  fi
fi

# ---------------------------------------------------------------- 4. filesystem check
say "Step 4 of 6: check"
if [ "$VOL_DOWN" = 1 ]; then
  note "The btrfs volume is not mounted, so mbx cannot use its cache (that is why 'mbx doctor' below fails, and builds fail too). $(vol_mount_how)"
elif [ "$OS" = Linux ]; then
  fs=$(stat -f -c %T "$CACHE_PARENT" 2>/dev/null || echo unknown)
  [ "$DRY" = 0 ] || [ "$VOL_NEW" = 0 ] || fs=btrfs   # not made in a preview
  case $fs in
    btrfs|xfs|zfs|bcachefs) note "$CACHE_PARENT is on $fs: build output is block-cloned from the cache (best case)." ;;
    ext2/ext3|ext4|ext*) note "$CACHE_PARENT is on ext4, which cannot share blocks: a further clone takes nearly the full space."
      [ "$VOL_WANT" = no ] || note "A btrfs volume in a file solves that: run this script with --btrfs-volume (https://github.com/SmurfCat1234/aurora-mbx-build-cache/blob/main/docs/setup-linux.md, step 4)." ;;
    *) note "$CACHE_PARENT is on $fs; 'mbx doctor' below says whether mbx can clone (reflink), hard link or only copy there." ;;
  esac
else
  note "macOS: APFS clones files, nothing to set up."
fi
command -v rustc >/dev/null 2>&1 || note "Rust was not found: install it from https://rustup.rs (mbx caches Cargo builds, it does not install Rust)."
act "mbx doctor" "$MBX" doctor || true
[ "$OS" != Darwin ] || [ "$DRY" = 1 ] || note "On macOS a warning above about access times (atime) is normal."

# ---------------------------------------------------------------- 5. old build folders
say "Step 5 of 6: old build folders"
if [ "$SEARCH_OLD" = 1 ]; then old_builds
else
  if [ "$DRY" = 1 ]; then note "[dry run] The setup asks whether to search all disks for them."; else note "Not searched."; fi
  note "To do only this step, at any time: curl -fsSL https://raw.githubusercontent.com/SmurfCat1234/aurora-mbx-build-cache/main/install/unix.sh | sh -s -- --old-builds=ask"
fi

# ---------------------------------------------------------------- 6. automatic updates
say "Step 6 of 6: automatic updates"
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
ExecStart=/bin/sh "$(unit "$UPDATER")" "$(unit "$MBX")" $TRIPLE 0 60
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
    <string>/bin/sh</string><string>$(xml "$UPDATER")</string><string>$(xml "$MBX")</string><string>$TRIPLE</string><string>0</string><string>60</string>
  </array>
  <key>EnvironmentVariables</key><dict>$(job_env | while IFS= read -r l; do printf '<key>%s</key><string>%s</string>' "${l%%=*}" "$(xml "${l#*=}")"; done)</dict>
  <key>StartCalendarInterval</key><dict><key>Hour</key><integer>12</integer><key>Minute</key><integer>30</integer></dict>
</dict></plist>
EOF
  launchctl bootout "gui/$(id -u)/$AGENT_ID" 2>/dev/null || true
  launchctl bootstrap "gui/$(id -u)" "$AGENT"
}
if [ "$AUTO" = off ]; then
  if [ "$WITH_FIXES" = 1 ]; then note "Off: they only install releases, and you chose mbx main. Run this with --with-fixes again to update it."
  else note "Off. Run this script again whenever you want to update, or add --auto-update."; fi
elif [ "$WITH_FIXES" = 1 ] || [ -z "$TRIPLE" ] || [ "$MBX" != "$BIN_DIR/mbx" ] || [ "$ORIGIN" = other ]; then
  [ ! -f "$JOB" ] || act "turn automatic updates off: they would switch cargo back to another mbx" remove_job
  note "Automatic updates only work for the release that this script installs. Your mbx is $MBX: run this script again to update it, or update it where you got it."
elif [ "$OS" = Linux ] && ! systemctl --user show-environment >/dev/null 2>&1; then
  # A job from an earlier run may still be there: give it the new updater, without the old 3-day wait.
  svc=${TIMER%.timer}.service
  renew_job() { write_updater && sed 's/ 3 60$/ 0 60/' "$svc" > "$svc.new" && mv "$svc.new" "$svc"; }
  [ ! -f "$svc" ] || act "let the existing daily job take the newest release at once ($svc)" renew_job
  note "This system has no systemd user session (common in containers and some WSL setups), so there is no daily job. Run this script again to update."
else
  if [ "$OS" = Darwin ]; then add=add_agent; else add=add_timer; fi
  if act "once a day, install the newest official release ($JOB)" "$add"; then
    if [ "$MAIN" = 1 ]; then note "It only installs releases: mbx main is replaced by the next release that is at least as new (2.6.0 or later)."; fi
    note "What it did: $SETUP_DIR/update.log. To turn it off: run this script with --no-auto-update."
  else note "WARNING: the daily job could not be started. mbx itself is installed; run this script again to update."; fi
fi

if [ -n "$REPLACED" ] && [ "$DRY" = 0 ]; then
  say "Settings of yours that were changed:$REPLACED"
  note "Your old settings file was copied first. To put it back: run this script with --restore-settings."
fi
if [ "$OTHER_ON" = 1 ]; then
  if [ "$(configured wrap_existing_wrapper)" = true ]; then say "WARNING: $OTHER is still on, and wrap_existing_wrapper is true in your mbx settings: do not use the two together."
  else say "mbx is installed, but it caches nothing yet."; fi
  note "Switch $OTHER off, then run this script again (with --switch-off-other-cache it changes your Cargo config for you)."
fi
if [ "$DRY" = 0 ]; then
  for mode in -lic -lc; do
    if [ "$mode" = -lic ]; then who="a new terminal"; else who="a new login shell that is not interactive (scripts, IDE tasks)"; fi
    if ! login_cargo "$mode"; then note "Could not check which cargo $who finds: 'command -v cargo' there should print $SHIM_DIR/cargo"; break
    elif ! shim_found; then
      say "WARNING: $who runs ${FOUND:-no cargo at all}, not mbx's cargo ($SHIM_DIR/cargo), so it goes past mbx."
      note "Something in your shell's startup files puts another folder first. Put this after it:"
      note "  export PATH=\"$SHIM_DIR:\$PATH\""
      break
    fi
  done
fi
[ "$VOL_DOWN" = 0 ] || say "WARNING: the btrfs volume with mbx's cache is not mounted. $(vol_mount_how)"
say "Done. Open a NEW terminal and build as usual (cargo build, or Aurora's scripts)."
note "After a build: 'mbx stats' and 'mbx explain --last' show what came from the cache."
}
