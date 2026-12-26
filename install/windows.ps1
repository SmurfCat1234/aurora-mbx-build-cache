<#
Set up the mbx (Mr Boxington) Rust build cache on Windows 11, as described in the report
"Faster Rust builds for Aurora Viewer with mbx":
https://smurfcat1234.github.io/aurora-mbx-build-cache/#7-install-and-use

Run it in PowerShell opened AS ADMINISTRATOR (Developer Mode and the Dev Drive need it):

    irm https://raw.githubusercontent.com/SmurfCat1234/aurora-mbx-build-cache/main/install/windows.ps1 | iex

With options (see the param block below), for example a preview that changes nothing:

    & ([scriptblock]::Create((irm https://raw.githubusercontent.com/SmurfCat1234/aurora-mbx-build-cache/main/install/windows.ps1))) -DryRun

You can run it again at any time, also when mbx is already installed another way. It first looks at
what is there, updates or fills in what is missing, and changes a setting of yours only when
Aurora builds need it.

What it does. Every step checks first and is skipped when it is already done:
  1. mbx itself: the newest commit of the official mbx main branch, built from source with cargo
     (needs Rust and the Visual Studio C++ build tools, takes several minutes), and it says which
     commit it installed. It is built and tried in a folder of its own first; only when it works
     does it take the place of no mbx, of a release or an older main that this script put there, or
     of an mbx from `cargo install`. When you have the newest commit already, nothing is installed.
     Without Rust or a C compiler it takes the newest official release instead (and keeps an mbx main
     that you already have, unless the release has a higher version). With -Release it always takes
     the newest official release, checked against the release's SHA256SUMS, also going back from
     main. mbx goes into %LOCALAPPDATA%\Programs\mbx. Your own build, an mbx newer than the newest
     release that is not main, or one from mise or WinGet is left alone; one from Scoop is only
     updated through Scoop. -KeepVersion keeps the mbx you have.
  2. Turns on Developer Mode, so mbx can link each project's `target` folder to the Dev Drive.
  3. Creates a Dev Drive: a dynamically expanding VHDX (it takes space only as it fills),
     formatted ReFS, on the drive with the most free space, sized from that free space
     (half of it, 64 to 200 GB; it asks, and Enter takes that), plus a scheduled task that re-attaches it at every boot.
     An existing ReFS volume (Dev Drive) is used instead when there is one, and when mbx already
     has a cache folder set, that folder is kept and no drive is made. If a Dev Drive
     cannot be made (old Windows, too little space), it warns and carries on without one.
  4. Writes mbx settings with `mbx settings set`: cache on the Dev Drive, cache inside a
     project's own rustc wrapper (Aurora's build gate), a size budget (80 % of the Dev Drive),
     and, only for releases before 2.6.0, the Windows workaround for mbx #1306 (build scripts not
     cached; removed again when this script moves you to mbx main or 2.6.0). Values you set
     yourself stay, except where Aurora would not be cached or files could get mixed up: those
     are set, and it says so. -UseOurSettings takes all of ours. config.toml is copied first, and
     -RestoreSettings puts that copy back.
  5. Runs `mbx setup` and puts its Cargo shim first on your user PATH, so plain `cargo` goes
     through mbx, then `mbx doctor`.
  6. Old build folders: searches your user profile and the local drives for `target` folders that
     plain Cargo left, lists them with size and age, and asks whether to move them into mbx (only
     on the same drive as mbx's cache), delete them or leave them.
  7. Automatic updates, only if you say yes (it asks; -AutoUpdate says yes in advance,
     -NoAutoUpdate only turns them off): a daily task for your user that installs new official mbx releases once they are
     3 days old, never a build of main; an mbx main is replaced only by a release with a higher version
     than it reports, and running this script again gives the newest main. It runs a small script stored on this PC, never code from the report's repository.
     It does nothing while a build runs, checks the SHA-256, never jumps to a new major version,
     and goes back to the old mbx when the new one does not work.

sccache, kache, cachepot and ccache do the same job as mbx and do not work together with it. When
one is set as Rust's compiler wrapper, the script asks whether to switch it off (it stays installed;
-SwitchOffOtherCache says yes in advance).

In your projects it touches only old `target` folders, and only as you answer in step 6. Run that
step alone at any later time with -OldBuilds ask, move, delete or keep (keep only lists), and
-OldBuildsIn <folder> to search one folder or disk. Undo: if you
turned automatic updates on, run this script with -NoAutoUpdate (it then only turns them off); `mbx setup --uninstall`,
remove %LOCALAPPDATA%\mbx\bin and the mbx folder from your user PATH, and delete
%APPDATA%\mbx\config.toml. ONLY if this script created the Dev Drive: delete the task
"Mount mbx Dev Drive", detach the drive in Settings > System > Storage > Disks & volumes, and
delete mbx-devdrive.vhdx. If you already had a Dev Drive, keep it and delete only its mbx folder.
#>
[CmdletBinding()]
param(
    # Take the newest official release instead of building mbx main (no Rust needed). Also goes back from mbx main.
    [switch]$Release,
    # For old commands: the plain command already builds mbx main. With this it stops when Rust is missing, instead of
    # taking the release, and it also builds main where the plain command leaves your mbx alone: a build of your own or
    # a newer mbx in the script's folder is replaced (kept as mbx.exe.previous). One installed another way stays, and
    # the script stops if that one comes first on your PATH.
    [switch]$WithFixes,
    # Only print what would be done.
    [switch]$DryRun,
    # Maximum size of a new Dev Drive in GB. 0 = automatic (half the free space, 64 to 200 GB; asks first).
    [int]$SizeGB = 0,
    # Folder for a new Dev Drive file. Default: <drive with the most free space>:\DevDrive
    [string]$VhdFolder = "",
    # Drive letter for a new Dev Drive. Default: the first free one of R M X Y Z Q P O.
    [string]$DriveLetter = "",
    # Also make the first edit in a new clone fast (needs mbx main or 2.6.0, and Rust 1.100). Only helps when the clone
    # gets the app from the cache, which Aurora does not do yet without our patch. Costs about 1 GB per commit you build.
    [switch]$FastFirstEdit,
    # Stay on the mbx that is already installed. Also turns automatic updates off.
    [switch]$KeepVersion,
    # Also replace the settings that are a matter of taste (default: keep yours and list the differences).
    # Settings that Aurora builds cannot do without are always set; config.toml is copied first.
    [switch]$UseOurSettings,
    # Only put back the settings from before the last change by this script, and do nothing else.
    [switch]$RestoreSettings,
    # Turn automatic updates on without asking.
    [switch]$AutoUpdate,
    # Only turn automatic updates off, and do nothing else.
    [switch]$NoAutoUpdate,
    # Only look for old build folders (step 6), nothing else: ask, move, delete (no further question) or keep.
    [string]$OldBuilds = "",
    # Only step 6, searching this folder or disk instead of your user profile and all local drives.
    [string]$OldBuildsIn = "",
    # Switch sccache (or kache, cachepot, ccache) off for Rust without asking.
    [switch]$SwitchOffOtherCache,
    # Skip Developer Mode and the Dev Drive: the cache stays on C: (works, but every clone gets full copies).
    [switch]$NoDevDrive,
    # Where the release build of mbx goes.
    [string]$InstallDir = "$env:LOCALAPPDATA\Programs\mbx",
    # Test mode: install mbx to -InstallDir and write settings, but leave PATH, Developer Mode,
    # the Dev Drive and `mbx setup` alone.
    [switch]$NoSystemChanges
)

$script:oldPreference = $ErrorActionPreference
$script:notOfficial = $false
$script:builtHere = ""
$startStamp = Get-Date -Format "yyyyMMdd-HHmmss"
$ErrorActionPreference = "Stop"
try {

# Run another program. When this script's output is recorded, Windows PowerShell turns every line that a program
# prints as a warning into an error; with "Stop" that would end the script. The exit code is what counts.
# Another program (a virus scanner, a backup) may be reading the file at that moment: wait up to 10 seconds.
function Move-File($from, $to) {
    foreach ($try in 1..20) {
        try { Move-Item $from $to -Force -ErrorAction Stop; return }
        catch { if ($try -eq 20 -or -not (Test-Path $from)) { throw }; Start-Sleep -Milliseconds 500 }
    }
}
function Run([scriptblock]$command) { $ErrorActionPreference = "Continue"; & $command }
function Say($text) { Write-Host "==> $text" -ForegroundColor Cyan }
function Note($text) { Write-Host "    $text" }
function Act($text, [scriptblock]$action) {
    if ($DryRun) { Write-Host "    [dry run] $text" -ForegroundColor Yellow; return }
    Write-Host "    $text"
    & $action
}
function Test-Admin {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    (New-Object Security.Principal.WindowsPrincipal $id).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}
function Update-SessionPath {
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
}

# Version of an mbx.exe, or $null when it does not start.
function Get-MbxVersion($exe) {
    try { $v = "$(Run { & $exe --version })" } catch { return $null }
    if ($v -match '(\d+\.\d+\.\d+)') { [version]$Matches[1] } else { $null }
}
# Values that are really written in config.toml ("gc.max_total_size" -> "200GiB"); defaults are not in it.
function Read-MbxConfig {
    $h = @{}; $section = ""
    foreach ($line in @(Get-Content $configFile -ErrorAction SilentlyContinue)) {
        if ($line -match '^\s*\[([^\[\]]+)\]') { $section = $Matches[1].Trim() + "." }
        elseif ($line -match '^\s*([\w.]+)\s*=\s*(.+?)\s*$') {
            $k = $section + $Matches[1]; $v = $Matches[2]
            if ($v[0] -eq '{') {   # gc = { max_total_size = "50GiB" }
                foreach ($m in [regex]::Matches($v, '([\w.]+)\s*=\s*("[^"]*"|''[^'']*''|[^,}\s]+)')) { $h["$k.$($m.Groups[1].Value)"] = $m.Groups[2].Value.Trim([char[]]"""'") -replace '\\\\', '\' }
                continue
            }
            if ($v -match '^"([^"]*)"' -or $v -match "^'([^']*)'") { $v = $Matches[1] } else { $v = ($v -replace '\s*#.*$', '') }
            $h[$k] = $v -replace '\\\\', '\'
        }
    }
    $h
}
# What is wrong with config.toml for this mbx, or nothing. "settings ls" only warns about a setting it does not know,
# but every build would stop there; "setup --status" reads the file the way a build does.
function Get-ConfigError($exe) {
    $out = Run { & $exe settings ls 2>&1 }
    if ($LASTEXITCODE -ne 0) { return (@($out | ForEach-Object { "$_" }) -join "`n") }
    Push-Location $env:USERPROFILE
    try { $out = @(Run { & $exe setup --status 2>&1 } | ForEach-Object { "$_" }) -join "`n" } finally { Pop-Location }
    if ($out -match 'mbx settings unset') { $out }
}
# The Cargo shim. From the home folder: inside a project, mbx setup could edit that project's mise.toml.
function Invoke-MbxSetup($exe) {
    Push-Location $env:USERPROFILE
    $mise = $env:MISE_CONFIG_FILE; $env:MISE_CONFIG_FILE = $null
    try { Run { & $exe setup --yes } | Out-Host; $LASTEXITCODE -eq 0 } finally { $env:MISE_CONFIG_FILE = $mise; Pop-Location }
}
# A virus scanner may take a new program away, or refuse to open it, some seconds after it was put in place.
# Reads mbx and the Cargo shim (a scanner looks when a file is read) and gives back the first one that is missing or blocked.
function Get-BlockedFile($exe) {
    $files = @($exe); $cargoShim = Join-Path $env:LOCALAPPDATA "mbx\bin\cargo.exe"
    if (-not $NoSystemChanges) { $files += $cargoShim }
    foreach ($f in $files) { try { [void](Get-FileHash -LiteralPath $f -ErrorAction Stop) } catch { return $f } }
    if (-not (Get-MbxVersion $exe)) { return $exe }
}
$blockedText = "Microsoft Defender or another virus scanner may have blocked it (look in Windows Security > Protection history). Leave it blocked. With -Release this script installs the released mbx instead"
function Add-MbxFolder($dir) {
    $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
    if ($NoSystemChanges) { Note "Test mode: not adding $dir to PATH." }
    elseif (($userPath -split ";") -notcontains $dir) {
        Act "Add $dir to your user PATH" {
            [Environment]::SetEnvironmentVariable("Path", ("$userPath".TrimEnd(";") + ";" + $dir), "User")
            Update-SessionPath
        }
    }
}
# The real cargo, not the mbx shim: that would use the mbx that is being replaced. $null without Rust.
function Get-RealCargo {
    $exe = Join-Path $cargoHome "bin\cargo.exe"
    if (Test-Path $exe) { return $exe }
    Get-Command cargo -CommandType Application -All -ErrorAction SilentlyContinue | ForEach-Object { $_.Source } |
        Where-Object { (Split-Path $_) -ne (Join-Path $env:LOCALAPPDATA "mbx\bin") } | Select-Object -First 1
}
# Can cargo compile C here? Which compiler counts depends on Rust's host: gcc for *-windows-gnu, else the Visual Studio C++ tools.
function Test-CCompiler {
    $rustc = Get-Command rustc.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    $rustc = if ($rustc) { $rustc.Source } else { Join-Path $cargoHome "bin\rustc.exe" }
    $version = try { "$(Run { & $rustc -vV })" } catch { "" }
    if ($version -match 'host: \S+-windows-gnu') { return [bool](Get-Command gcc.exe -CommandType Application -ErrorAction SilentlyContinue) }
    if (Get-Command cl.exe -CommandType Application -ErrorAction SilentlyContinue) { return $true }
    $vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
    if (-not (Test-Path $vswhere)) { return $false }
    [bool](Run { & $vswhere -products * -prerelease -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 Microsoft.VisualStudio.Component.VC.Tools.ARM64 -requiresAny -property installationPath })
}
# Did this script build that mbx.exe from mbx main? The build folder counts too: a run can be interrupted before it is noted down.
function Test-MbxMain($exe) {
    $known = @(Get-Content $mainFile -ErrorAction SilentlyContinue)[1], (Get-FileHash (Join-Path $setupDir "main\bin\mbx.exe") -ErrorAction SilentlyContinue).Hash
    $hash = (Get-FileHash $exe -ErrorAction SilentlyContinue).Hash   # nothing when a virus scanner blocks the file
    [bool]$hash -and $known -contains $hash
}
$cargoMain = "jdx/mr-boxington(\?branch=main)?#|#a325ec11"   # official main from cargo install: by hand, or by this script until 23 Dec 2026
# What cargo knows about an installed mbx: "mbx v2.5.1:" or "mbx v2.5.1 (https://...?branch=main#a23f49f3):", or nothing.
function Get-CargoEntry($cargoExe) { "$(Run { & $cargoExe install --list } | Where-Object { $_ -match '^mbx v' })" }
# Where an mbx.exe came from, by its folder.
function Get-MbxOrigin($exe) {
    $dir = Split-Path $exe
    if ($dir -eq $InstallDir -or $exe -eq $script:builtHere -or ($task -and "$($task.Actions[0].Arguments)" -like "*-Exe `"$exe`"*")) { "script" }   # the daily task names a folder chosen with -InstallDir
    elseif ($exe -match '\\scoop\\') { "scoop" }
    elseif ($dir -eq (Join-Path $cargoHome "bin")) { "cargo" }
    elseif ($exe -match '\\mise\\') { "mise" }
    elseif ($exe -match '\\WinGet\\') { "winget" }
    else { "other" }
}

# $null when nobody can answer.
function Test-Terminal {
    $quiet = @([Environment]::GetCommandLineArgs() | Where-Object { $_ -match '^[-/]noni' })   # powershell -NonInteractive
    -not ($env:CI -or $quiet -or [Console]::IsInputRedirected -or -not [Environment]::UserInteractive)
}
function Ask($text) { if (Test-Terminal) { try { "$(Read-Host "    $text")" } catch { $null } } }

# ---- other compiler caches
function Get-Env($name, $scope) { [Environment]::GetEnvironmentVariable($name, $scope) }
function Set-UserEnv($name, $value) { [Environment]::SetEnvironmentVariable($name, $value, "User") }
# Where sccache and the like are set as Rust's compiler wrapper. Other wrappers are left alone.
function Find-OtherCache {
    $tools = '(^|[\\/])(sccache|kache|cachepot|ccache)(\.exe)?["'']?\s*$'
    foreach ($name in "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER", "CARGO_BUILD_RUSTC_WRAPPER", "CARGO_BUILD_RUSTC_WORKSPACE_WRAPPER") {
        $user = Get-Env $name "User"; $machine = Get-Env $name "Machine"; $session = Get-Env $name "Process"
        $places = @(@("machine", $machine), @("user", $user))
        if ($session -ne $user -and $session -ne $machine) { $places += , @("session", $session) }
        foreach ($p in $places) {
            if ($p[1] -match $tools) { [pscustomobject]@{ Tool = $Matches[2].ToLower(); Kind = $p[0]; Name = $name; Value = $p[1]; Line = 0 } }
        }
    }
    $file = Join-Path $cargoHome "config"   # cargo prefers this one when both exist
    if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { $file = "$file.toml" }
    if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { return }
    $table = ""; $n = 0
    foreach ($line in [IO.File]::ReadAllLines($file)) {
        $n++
        if ($line -match '^\s*\[') { $table = if ($line -match '^\s*\[\s*([^\[\]]+?)\s*\]\s*(#.*)?$') { $Matches[1] -replace '["'']' } else { "?" }; continue }
        $key = ""; $value = ""
        if ($line -match '^\s*(["'']?build["'']?\s*\.\s*)?["'']?(rustc(-workspace)?-wrapper)["'']?\s*=\s*(?:"((?:\\.|[^"\\])*)"|''([^'']*)'')') {
            $dotted = [bool]$Matches[1]; $key = $Matches[2]
            $value = if ($Matches[5]) { $Matches[5] } else { "$($Matches[4])" -replace '\\(["\\])', '$1' }
        }
        if ($value) {
            if ((($table -eq "build" -and -not $dotted) -or ($table -eq "" -and $dotted)) -and $value -match $tools) {
                [pscustomobject]@{ Tool = $Matches[2].ToLower(); Kind = "config"; Name = $key; Value = $file; Line = $n }
            }
        } elseif (($line -replace '^\s*#.*') -match 'rustc(-workspace)?-wrapper.*?[\\/"''](sccache|kache|cachepot|ccache)(\.exe)?["'']') {
            # inline table, triple quotes: valid, but too risky to edit. Only tell.
            [pscustomobject]@{ Tool = $Matches[2].ToLower(); Kind = "tell"; Name = "rustc-wrapper"; Value = $file; Line = $n }
        }
    }
}
function Get-HowOff($c) {
    switch ($c.Kind) {
        "tell" { "take $($c.Tool) out of line $($c.Line) of $($c.Value)" }
        "config" { "put # in front of line $($c.Line) ($($c.Name)) of $($c.Value)" }
        "user" { "run: [Environment]::SetEnvironmentVariable('$($c.Name)', `$null, 'User')" }
        "machine" { "remove the system environment variable $($c.Name) (System Properties > Environment Variables, as administrator)" }
        "session" { "remove `$env:$($c.Name) from your PowerShell profile or whatever starts this terminal" }
    }
}
# Not machine-wide variables (only an administrator should change those), and not lines of kind "tell".
function Disable-OtherCache($found) {
    foreach ($c in $found) {
        if ($c.Kind -eq "config") {
            $copy = "$($c.Value).before-$startStamp"
            Act "Switch off line $($c.Line) of $($c.Value) ($($c.Name), $($c.Tool)); a copy stays in $copy" {
                if (-not (Test-Path -LiteralPath $copy)) { Copy-Item -LiteralPath $c.Value $copy }
                $bytes = [IO.File]::ReadAllBytes($c.Value)
                $bom = $bytes.Length -ge 3 -and $bytes[0] -eq 0xEF -and $bytes[1] -eq 0xBB -and $bytes[2] -eq 0xBF
                $lines = [IO.File]::ReadAllText($c.Value) -split '(?<=\n)'
                $lines[$c.Line - 1] = "# switched off for mbx by its setup script: " + $lines[$c.Line - 1]
                [IO.File]::WriteAllText($c.Value, ($lines -join ""), (New-Object Text.UTF8Encoding $bom))
            }
        } elseif ($c.Kind -eq "user") {
            Act "Remove your user environment variable $($c.Name) (it was: $($c.Value))" {
                Set-UserEnv $c.Name $null
                if ((Get-Env $c.Name "Process") -eq $c.Value) { Remove-Item "Env:$($c.Name)" }
                Note "To put it back: [Environment]::SetEnvironmentVariable('$($c.Name)', '$($c.Value -replace "'", "''")', 'User')"
            }
        } elseif ($c.Kind -eq "session") {
            Act "Unset $($c.Name) for this run" { Remove-Item "Env:$($c.Name)" }
            Note "To keep it off: $(Get-HowOff $c)."
        }
    }
}

# ---- old build folders. \\?\ paths, so that nothing fails at 260 characters.
function Get-LongPath($path) { if ($path.StartsWith("\\?\")) { $path } elseif ($path.StartsWith("\\")) { "\\?\UNC\" + $path.Substring(2) } else { "\\?\$path" } }
function Get-ShortPath($path) { $path -replace '^\\\\\?\\UNC\\', '\\' -replace '^\\\\\?\\', '' }
function Get-FolderSize($dir) {
    # Cargo hard-links its programs: the same name, size and time means the same file, counted once.
    $sum = [long]0; $seen = @{}; $todo = New-Object Collections.Stack
    $todo.Push([IO.DirectoryInfo]::new((Get-LongPath $dir)))
    while ($todo.Count) {
        try {
            foreach ($e in $todo.Pop().EnumerateFileSystemInfos()) {
                if ($e.Attributes -band [IO.FileAttributes]::ReparsePoint) { continue }
                if ($e -is [IO.DirectoryInfo]) { $todo.Push($e); continue }
                $id = "$($e.Name)/$($e.Length)/$($e.LastWriteTimeUtc.Ticks)"
                if (-not $seen.ContainsKey($id)) { $seen[$id] = $true; $sum += $e.Length }
            }
        } catch { }
    }
    $sum
}
# "D:" alone means the current folder on D:, not its root.
function Get-Folder($path) { if ($path -match '^[A-Za-z]:$') { "$path\" } else { $path } }
# The path with junctions and symbolic links followed (GetFullPath also turns / into \).
function Get-RealPath($path) {
    $full = [IO.Path]::GetFullPath($path); $real = [IO.Path]::GetPathRoot($full)
    foreach ($part in $full.Substring($real.Length).Split("\") | Where-Object { $_ }) {
        $real = [IO.Path]::Combine($real, $part)
        $item = Get-Item -LiteralPath $real -Force -ErrorAction SilentlyContinue
        if ("Junction", "SymbolicLink" -contains $item.LinkType) { $real = [IO.Path]::GetFullPath([IO.Path]::Combine((Split-Path $real), @($item.Target)[0])) }
    }
    $real
}
# Is <project>\target a folder that Cargo made, and safe to move or delete? $keepOut: mbx's own folders.
function Test-OldBuild($project, $keepOut) {
    try {
        $p = $project.TrimEnd("\"); $t = "$p\target"
        if ($p -match '[. ](\\|$)') { return $false }   # git and mbx would look at another folder: Windows drops the dot
        $dir = [IO.DirectoryInfo]::new((Get-LongPath $t))
        if (-not $dir.Exists -or ($dir.Attributes -band [IO.FileAttributes]::ReparsePoint)) { return $false }
        if (-not [IO.File]::Exists((Get-LongPath "$p\Cargo.toml"))) { return $false }
        if ([IO.File]::ReadAllText((Get-LongPath "$t\CACHEDIR.TAG")) -notmatch '^Signature: 8a477f597d28d172789f06886806bc55') { return $false }
        if (-not ([IO.File]::Exists((Get-LongPath "$t\.rustc_info.json")) -or [IO.Directory]::Exists((Get-LongPath "$t\debug")) -or [IO.Directory]::Exists((Get-LongPath "$t\release")))) { return $false }
        foreach ($k in $keepOut) {
            if ("$t\".StartsWith("$k\", "OrdinalIgnoreCase") -or "$k\".StartsWith("$t\", "OrdinalIgnoreCase")) { return $false }
        }
        $git = Get-Command git -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
        $up = Get-Folder $p
        while ($up -and -not (Test-Path -LiteralPath "$up\.git")) { $up = [IO.Path]::GetDirectoryName($up) }
        if ($up) {   # nothing that git tracks; when git cannot tell, leave the folder alone and say so
            $tracked = $null; $code = 1
            if ($git) {
                # From the top and ignoring case, as Windows does: the index may spell the folders differently.
                $spec = ":(icase,literal)" + $t.Substring($up.TrimEnd("\").Length + 1).Replace("\", "/")
                $saved = @(Get-ChildItem Env: | Where-Object { $_.Name -match '^GIT_(DIR|WORK_TREE|INDEX_FILE|COMMON_DIR)$' })   # would point git elsewhere
                $saved | ForEach-Object { Remove-Item "Env:$($_.Name)" }
                try { $tracked = Run { & $git.Source -c core.fsmonitor=false -C $up ls-files -- $spec 2>$null }; $code = $LASTEXITCODE }
                finally { $saved | ForEach-Object { Set-Item "Env:$($_.Name)" $_.Value } }
            }
            if ($code -ne 0) { $script:unsure["$p\target"] = $true }
            if ($code -ne 0 -or $tracked) { return $false }
        }
        $true
    } catch { $false }
}
# The search itself is C#: a disk can have a million folders, and PowerShell alone would take many minutes for them.
# Both ways only read names, and change nothing. MbxSetupIndex: as administrator, a whole NTFS drive from its own list of
# files, in one go (about half a minute). MbxSetupSearch: any other folder or drive, from the upper folders down with two
# threads for each; links are never followed.
$searchCode = @"
using System; using System.Collections.Concurrent; using System.Collections.Generic; using System.IO; using System.Runtime.InteropServices; using System.Text; using System.Threading; using System.Threading.Tasks; using Microsoft.Win32.SafeHandles;
public class MbxSetupIndex {
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern SafeFileHandle CreateFileW(string name, uint access, uint share, IntPtr security, uint how, uint flags, IntPtr template);
    [DllImport("kernel32.dll", SetLastError = true)] static extern bool DeviceIoControl(SafeFileHandle h, uint code, IntPtr input, int inputSize, byte[] output, int outputSize, out int got, IntPtr overlapped);
    struct Dir { public long Parent; public string Name; }
    public readonly char Drive; public readonly List<string> Found = new List<string>();
    public volatile bool Stop, Done; public string Error = ""; public long Read, Size = 1; public int Lost;
    readonly Dictionary<long, Dir> dirs = new Dictionary<long, Dir>(); readonly List<long> hits = new List<long>(); int recordSize;
    public MbxSetupIndex(char drive) {
        Drive = drive; Thread t = new Thread(Run); t.IsBackground = true; t.Priority = ThreadPriority.BelowNormal; t.Start();
    }
    void Run() { try { Error = Look() ?? ""; } catch (Exception e) { Error = e.Message; } finally { Done = true; } }
    static bool Fill(FileStream f, byte[] b, int n) { int got = 0; while (got < n) { int r = f.Read(b, got, n - got); if (r <= 0) return false; got += r; } return true; }
    // NTFS puts a check number at the end of each 512 bytes of a record; this checks it and puts the real bytes back.
    bool Repair(byte[] b, int p) {
        if (b[p] != 'F' || b[p + 1] != 'I' || b[p + 2] != 'L' || b[p + 3] != 'E') return false;
        int list = p + BitConverter.ToUInt16(b, p + 4), n = BitConverter.ToUInt16(b, p + 6);
        if (n < 2 || (n - 1) * 512 != recordSize || list + n * 2 > p + recordSize) return false;
        for (int i = 1; i < n; i++) {
            int end = p + i * 512 - 2;
            if (b[end] != b[list] || b[end + 1] != b[list + 1]) return false;
            b[end] = b[list + i * 2]; b[end + 1] = b[list + i * 2 + 1];
        }
        return true;
    }
    string Look() {
        using (SafeFileHandle h = CreateFileW(@"\\.\" + Drive + ":", 0x80000000, 3, IntPtr.Zero, 3, 0x08000000, IntPtr.Zero)) {   // for reading only
            if (h.IsInvalid) return "cannot be opened (error " + Marshal.GetLastWin32Error() + ")";
            byte[] v = new byte[128]; int got;
            if (!DeviceIoControl(h, 0x90064, IntPtr.Zero, 0, v, v.Length, out got, IntPtr.Zero)) return "not NTFS";
            long cluster = BitConverter.ToInt32(v, 44), start = BitConverter.ToInt64(v, 64);
            recordSize = BitConverter.ToInt32(v, 48); Size = Math.Max(1, BitConverter.ToInt64(v, 56));
            using (FileStream f = new FileStream(h, FileAccess.Read, 1)) {
                // The first record says where the pieces of the list are.
                byte[] b = new byte[(int)Math.Max(cluster, recordSize)];
                f.Position = start * cluster; if (!Fill(f, b, b.Length) || !Repair(b, 0)) return "its list of files cannot be read";
                List<long[]> pieces = new List<long[]>(); long at = 0, total = 0;
                for (int a = BitConverter.ToUInt16(b, 20); a + 8 <= recordSize && BitConverter.ToUInt32(b, a) != 0xFFFFFFFF; ) {
                    int len = BitConverter.ToInt32(b, a + 4); if (len <= 0 || a + len > recordSize) break;
                    if (BitConverter.ToUInt32(b, a) == 0x80 && b[a + 8] == 1 && b[a + 9] == 0) {
                        for (int q = a + BitConverter.ToUInt16(b, a + 32); q < a + len && b[q] != 0; ) {
                            int ln = b[q] & 15, on = b[q] >> 4; long count = 0, jump = 0;
                            for (int i = 0; i < ln; i++) count |= (long)b[q + 1 + i] << (8 * i);
                            for (int i = 0; i < on; i++) jump |= (long)b[q + 1 + ln + i] << (8 * i);
                            if (on > 0 && on < 8 && (b[q + ln + on] & 0x80) != 0) jump |= -1L << (8 * on);
                            at += jump; pieces.Add(new long[] { at, count }); total += count * cluster; q += 1 + ln + on;
                        }
                    }
                    a += len;
                }
                if (total < Size) return "its list of files is in too many pieces";
                byte[] one = new byte[8 << 20], two = new byte[8 << 20]; Task work = null;   // reads one part while it looks through the other
                foreach (long[] piece in pieces) {
                    long pos = piece[0] * cluster, left = Math.Min(piece[1] * cluster, Size - Read);
                    while (left > 0) {
                        if (Stop) return "stopped";
                        int n = (int)Math.Min(left, one.Length); f.Position = pos; if (!Fill(f, one, n)) return "its list of files cannot be read to the end";
                        if (work != null) work.Wait();
                        byte[] now = one; one = two; two = now; long first = Read / recordSize;
                        work = Task.Factory.StartNew(() => Parse(now, n, first));
                        pos += n; left -= n; Read += n;
                    }
                }
                if (work != null) work.Wait();
            }
        }
        HashSet<long> seen = new HashSet<long>();
        foreach (long hit in hits) {
            if (!seen.Add(hit)) continue;
            List<string> parts = new List<string>(); long id = hit; bool root = false; Dir d;
            for (int k = 0; k < 500 && dirs.TryGetValue(id, out d); k++) { if (id == 5) { root = true; break; } parts.Add(d.Name); id = d.Parent; }   // 5 is the root folder
            if (!root) { Lost++; continue; }
            parts.Reverse(); Found.Add(Drive + ":\\" + string.Join("\\", parts.ToArray()));
        }
        return null;
    }
    void Parse(byte[] b, int n, long first) {
        for (int p = 0; p + recordSize <= n; p += recordSize) {
            if (b[p] != 'F' || (b[p + 22] & 1) == 0) continue;   // not in use
            bool dir = (b[p + 22] & 2) != 0; long owner = BitConverter.ToInt64(b, p + 32) & 0xFFFFFFFFFFFF;
            if (!dir && owner == 0) continue;   // a file
            if (!Repair(b, p)) { Lost++; continue; }
            int end = p + Math.Min(recordSize, BitConverter.ToInt32(b, p + 24));
            for (int a = p + BitConverter.ToUInt16(b, p + 20); a + 8 <= end && BitConverter.ToUInt32(b, a) != 0xFFFFFFFF; ) {
                int len = BitConverter.ToInt32(b, a + 4); if (len <= 0 || a + len > end) break;
                if (BitConverter.ToUInt32(b, a) == 0x30 && b[a + 8] == 0) {   // a name
                    int c = a + BitConverter.ToUInt16(b, a + 20), chars = b[c + 64];
                    if (b[c + 65] != 2 && (dir || (BitConverter.ToUInt32(b, c + 56) & 0x10000000) != 0)) {   // not the short 8.3 name
                        Dir d; d.Parent = BitConverter.ToInt64(b, c) & 0xFFFFFFFFFFFF; d.Name = Encoding.Unicode.GetString(b, c + 66, chars * 2);
                        long id = owner == 0 ? first + (p / recordSize) : owner; dirs[id] = d;
                        if (chars == 6 && d.Name.Equals("target", StringComparison.OrdinalIgnoreCase)) hits.Add(id);
                        break;
                    }
                }
                a += len;
            }
        }
    }
}
public class MbxSetupSearch {
    public readonly ConcurrentQueue<string> Found = new ConcurrentQueue<string>();
    public readonly ConcurrentQueue<string> Unread = new ConcurrentQueue<string>();
    public volatile bool Stop; public volatile string Current = ""; public int Folders;
    readonly List<Walk> walks = new List<Walk>(); readonly HashSet<string> paths;
    class Walk { public string Root; public int Open; public readonly ConcurrentQueue<string> Todo = new ConcurrentQueue<string>(); }
    static string Plain(string p) { return p.StartsWith(@"\\?\UNC\") ? @"\\" + p.Substring(8) : p.StartsWith(@"\\?\") ? p.Substring(4) : p; }
    static string Long(string p) { return p.StartsWith(@"\\?\") ? p : p.StartsWith(@"\\") ? @"\\?\UNC\" + p.Substring(2) : @"\\?\" + p; }
    public MbxSetupSearch(string[] roots, string[] skipPaths) {
        paths = new HashSet<string>(skipPaths, StringComparer.OrdinalIgnoreCase);
        foreach (string r in roots) {
            string root = r.TrimEnd('\\'); paths.Add(root);   // a root inside another one is searched once
            Walk w = new Walk { Root = r, Open = 1 }; w.Todo.Enqueue(Long(r)); walks.Add(w);
        }
        foreach (Walk one in walks) for (int i = 0; i < 2; i++) {
            Walk w = one; Thread t = new Thread(() => Run(w)); t.IsBackground = true; t.Priority = ThreadPriority.BelowNormal; t.Start();
        }
    }
    public bool Busy() { foreach (Walk w in walks) if (Volatile.Read(ref w.Open) > 0) return true; return false; }
    void Run(Walk w) {
        while (!Stop && Volatile.Read(ref w.Open) > 0) {
            string dir;
            if (!w.Todo.TryDequeue(out dir)) { Thread.Sleep(2); continue; }
            try { Look(w, dir); } catch (DirectoryNotFoundException) { } catch (Exception) { Unread.Enqueue(Plain(dir)); } finally { Interlocked.Decrement(ref w.Open); }
        }
    }
    void Look(Walk w, string dir) {
        Interlocked.Increment(ref Folders);
        string path = Plain(dir).TrimEnd('\\'); Current = path;
        DirectoryInfo[] subs = new DirectoryInfo(dir).GetDirectories();
        foreach (DirectoryInfo s in subs) {
            if ((s.Attributes & FileAttributes.ReparsePoint) != 0) continue;   // a link
            string full = path + "\\" + s.Name;
            // Only a target folder with Cargo's mark is not looked into: below any other one there can be projects.
            if (s.Name.Equals("target", StringComparison.OrdinalIgnoreCase) && File.Exists(Long(full + "\\CACHEDIR.TAG"))) {
                if (File.Exists(Long(path + "\\Cargo.toml"))) Found.Enqueue(path);
                continue;
            }
            if (paths.Contains(full)) continue;
            Interlocked.Increment(ref w.Open); w.Todo.Enqueue(Long(full));
        }
    }
    // Cargo hard-links its programs: the same name, size and time means the same file, counted once.
    public static long[] Sizes(string[] dirs) {
        long[] sizes = new long[dirs.Length];
        Parallel.For(0, dirs.Length, new ParallelOptions { MaxDegreeOfParallelism = 4 }, i => {
            long sum = 0; HashSet<string> seen = new HashSet<string>(); Stack<DirectoryInfo> todo = new Stack<DirectoryInfo>();
            todo.Push(new DirectoryInfo(Long(dirs[i])));
            while (todo.Count > 0) {
                try {
                    foreach (FileSystemInfo x in todo.Pop().EnumerateFileSystemInfos()) {
                        if ((x.Attributes & FileAttributes.ReparsePoint) != 0) continue;
                        DirectoryInfo d = x as DirectoryInfo; if (d != null) { todo.Push(d); continue; }
                        long n = ((FileInfo)x).Length;
                        if (seen.Add(x.Name + "/" + n + "/" + x.LastWriteTimeUtc.Ticks)) sum += n;
                    }
                } catch (Exception) { }
            }
            sizes[i] = sum;
        });
        return sizes;
    }
}
"@
function Test-FastSearch {
    if (-not ("MbxSetupSearch" -as [type])) { try { Add-Type -TypeDefinition $searchCode -ErrorAction Stop } catch { return $false } }   # some companies forbid it
    [bool]("MbxSetupSearch" -as [type])
}
# Projects with a `target` folder below the roots: everything is searched, without a time limit. Esc stops it.
# Sets $script:unread (folders that Windows did not let us read) and $script:stopped.
function Test-Esc { try { while ([Console]::KeyAvailable) { if ([Console]::ReadKey($true).Key -eq "Escape") { return $true } } } catch { }; $false }
function Find-Targets($roots, $skip) {
    $script:unread = @(); $script:stopped = $false; $script:lost = 0; $script:nextLine = 60; $script:waited = 0
    $clock = [Diagnostics.Stopwatch]::StartNew(); $esc = if (Test-Terminal) { "Esc stops the search. " }
    $show = { param($n, $where) Write-Progress -Activity "Searching for old build folders" -Status "$esc$n folders in $([int]$clock.Elapsed.TotalSeconds) s: $where"
        # Without a window there is no progress bar: a line a minute, so that a log does not look stuck.
        if (-not $esc -and $clock.Elapsed.TotalSeconds -ge $script:nextLine) { $script:nextLine += 60; Note "Still searching: $n folders in $([int]$clock.Elapsed.TotalSeconds) s, now in $where" }
    }
    if (Test-FastSearch) {
        # Whole drives first from their list of files. What cannot be read that way is walked through, folder by folder.
        $index = @($roots | Where-Object { $_ -match '^[A-Za-z]:\\$' } | ForEach-Object { New-Object MbxSetupIndex $_[0] })
        try {
            while ($index | Where-Object { -not $_.Done }) {
                if ($esc -and (Test-Esc)) { $script:stopped = $true; return }
                Write-Progress -Activity "Searching for old build folders" -Status "$esc$([int]$clock.Elapsed.TotalSeconds) s: list of files of $(($index | Where-Object { -not $_.Done } | ForEach-Object { "$($_.Drive): $([math]::Min(100, [int](100 * $_.Read / $_.Size))) %" }) -join ', ')"
                Start-Sleep -Milliseconds 200
            }
        } finally { foreach ($i in $index) { $i.Stop = $true } }
        $whole = @($index | Where-Object { -not $_.Error })
        foreach ($i in $whole) {
            if ($i.Lost) { $script:lost += $i.Lost }
            foreach ($t in $i.Found) {
                $p = Split-Path $t
                if (-not [IO.File]::Exists((Get-LongPath "$t\CACHEDIR.TAG")) -or -not [IO.File]::Exists((Get-LongPath "$($p.TrimEnd('\'))\Cargo.toml"))) { continue }
                if ($skip | Where-Object { "$t\".StartsWith("$($_.TrimEnd('\'))\", "OrdinalIgnoreCase") -and -not ("$t\".StartsWith("$env:USERPROFILE\", "OrdinalIgnoreCase") -and "$env:USERPROFILE\".StartsWith("$($_.TrimEnd('\'))\", "OrdinalIgnoreCase")) }) { continue }
                # Inside another build folder: that one counts, with everything in it.
                $up = $p; $inner = $false
                while ($up -and -not $inner) { $inner = (Split-Path $up -Leaf) -eq "target" -and [IO.File]::Exists((Get-LongPath "$up\CACHEDIR.TAG")); $up = Split-Path $up }
                if (-not $inner) { $p.TrimEnd("\") }
            }
        }
        $drives = @($whole | ForEach-Object { "$($_.Drive):\" })
        $roots = @($roots | Where-Object { $drives -notcontains [IO.Path]::GetPathRoot($_) })
        if (-not $roots) { Write-Progress -Activity "Searching for old build folders" -Completed; return }
        $slow = @($index | Where-Object { $_.Error -match "error 5\)" })
        if ($slow) {
            Write-Progress -Activity "Searching for old build folders" -Completed; $clock.Restart()
            Note "Without administrator rights every folder has to be looked at one by one. That can take long: on our PC, with other builds running, 24 minutes instead of about 2."
            Note "The quick way: close this search, right-click PowerShell > Run as administrator, and run there: $again"
            $answer = Ask "Press Enter to search the slow way now, or type n and Enter to stop here"
            if ("$answer".Trim() -match '^n') { $script:stopped = $true; return }
            $script:waited = $clock.Elapsed.TotalSeconds; $clock.Restart()   # reading the question is not searching
        }
        $search = New-Object MbxSetupSearch ([string[]]$roots), ([string[]]@($skip))
        try {
            while ($search.Busy()) {
                if ($esc -and (Test-Esc)) { $script:stopped = $true; break }
                & $show $search.Folders $search.Current; Start-Sleep -Milliseconds 200
            }
        } finally { $search.Stop = $true }   # also after Ctrl+C
        $script:unread = $search.Unread.ToArray(); $search.Found.ToArray()
    } else {
        $seen = @{}; $count = 0; $shown = -1000
        $no = @{}; foreach ($k in $skip) { $no[$k] = $true }
        $todo = New-Object Collections.Queue
        foreach ($root in $roots) { $todo.Enqueue([IO.DirectoryInfo]::new((Get-LongPath $root))) }
        while ($todo.Count) {
            $dir = $todo.Dequeue()
            $path = (Get-ShortPath $dir.FullName).TrimEnd("\")
            if ($seen.ContainsKey($path)) { continue }
            $seen[$path] = $true; $count++
            if ($clock.ElapsedMilliseconds - $shown -ge 500) {
                $shown = $clock.ElapsedMilliseconds; & $show $count $path
                if ($esc -and (Test-Esc)) { $script:stopped = $true; break }
            }
            try { $subs = $dir.GetDirectories() } catch { $script:unread += $path; continue }
            foreach ($s in $subs) {
                if ($s.Attributes -band [IO.FileAttributes]::ReparsePoint) { continue }
                $name = $s.Name
                if ($name -eq "target" -and [IO.File]::Exists((Get-LongPath "$path\target\CACHEDIR.TAG"))) { if ([IO.File]::Exists((Get-LongPath "$path\Cargo.toml"))) { $path }; continue }
                if (-not $no.ContainsKey("$path\$name")) { $todo.Enqueue($s) }
            }
        }
    }
    Write-Progress -Activity "Searching for old build folders" -Completed
}
# Sizes of folders, in the same order.
function Get-FolderSizes($dirs) {
    if (Test-FastSearch) { return ,[MbxSetupSearch]::Sizes([string[]]$dirs) }
    ,@(foreach ($d in $dirs) { Get-FolderSize $d })
}
function Format-Size($bytes) { if ($bytes -ge 1GB) { "{0:N1} GiB" -f ($bytes / 1GB) } else { "{0:N0} MiB" -f ($bytes / 1MB) } }
function Building { [bool](Get-Process cargo, rustc, mbx, clippy-driver, rustdoc -ErrorAction SilentlyContinue) }
function Format-Folders($n) { "$n folder$(if ($n -ne 1) { 's' })" }

# $planned: settings that a preview has not written yet.
function Invoke-OldBuilds($mode, $in, $mbx, [bool]$haveMbx, $planned) {
    $config = Read-MbxConfig
    function Get-Setting($key) {
        $v = [Environment]::GetEnvironmentVariable("MBX_" + ($key -replace '\.', '_').ToUpper())
        if (-not $v) { $v = $config[$key] }
        if (-not $v -and $planned) { $v = $planned[$key] }
        $v
    }
    $cache = Get-Setting "cache_dir"; if (-not $cache) { $cache = "$env:LOCALAPPDATA\mbx" }
    $targets = Get-Setting "target.root"; if (-not $targets) { $targets = "targets" }
    if (-not [IO.Path]::IsPathRooted($targets)) { $targets = "$($cache.TrimEnd('\'))\$targets" }
    $keepOut = @(foreach ($d in $cache, $targets) { [IO.Path]::GetFullPath($d).TrimEnd("\"); (Get-RealPath $d).TrimEnd("\") }) | Select-Object -Unique
    $targets = [IO.Path]::GetFullPath($targets)
    $script:unsure = @{}

    $again = "& ([scriptblock]::Create((irm https://raw.githubusercontent.com/SmurfCat1234/aurora-mbx-build-cache/main/install/windows.ps1))) -OldBuilds ask"
    if ($in) {
        $in = Get-Folder $in
        if (-not (Test-Path -LiteralPath $in -PathType Container)) { throw "-OldBuildsIn: $in is not a folder." }
        $in = Get-RealPath (Resolve-Path -LiteralPath $in).ProviderPath
        $roots = @($in); $skip = $keepOut
        $again += " -OldBuildsIn '$($in -replace "'", "''")'"
    } else {
        $volumes = @(Get-Volume | Where-Object { $_.DriveLetter -and $_.Size } | Sort-Object DriveLetter)
        $roots = @($env:USERPROFILE) + @($volumes | Where-Object { $_.DriveType -eq "Fixed" } | ForEach-Object { "$($_.DriveLetter):\" })
        $skip = $keepOut + @($env:SystemRoot, (Split-Path $env:USERPROFILE), "$env:ProgramData\Docker", "$env:ProgramData\containerd") + @($roots | ForEach-Object { "$($_)`$Recycle.Bin"; "$($_)System Volume Information" })
        $elsewhere = @($volumes | Where-Object { $_.DriveType -ne "Fixed" } | ForEach-Object { "$($_.DriveLetter):" }) + @([IO.DriveInfo]::GetDrives() | Where-Object { $_.DriveType -eq "Network" } | ForEach-Object { $_.Name.TrimEnd("\") })
    }
    Note "Searching everything in $($roots -join ', ') ... (no time limit; $(if (Test-Terminal) { 'Esc stops only the search, ' })nothing is changed yet)"
    $clock = [Diagnostics.Stopwatch]::StartNew()
    $projects = @(Find-Targets $roots $skip | Sort-Object -Unique | Where-Object { Test-OldBuild $_ $keepOut })
    if ($script:stopped) { Note "Search stopped, nothing was changed. To search later: $again"; return }
    Note "Searched in $([int]($clock.Elapsed.TotalSeconds - $script:waited)) seconds."
    if (-not $in) {
        Note "Left out on purpose: $env:SystemRoot, the Recycle Bin, the folders of other Windows users, the files of Docker containers, and mbx's own cache."
        if ($elsewhere) { Note "Not searched, because they are USB or network drives: $($elsewhere -join ', '). To search one: add -OldBuildsIn X:\" }
    }
    $unread = @($script:unread | Where-Object { $_ -notmatch '^.:\\(System Volume Information|\$Recycle\.Bin)' })
    if ($unread) { Note "$(Format-Folders $unread.Count) could not be read (mostly Windows' own), for example $($unread[0])" }
    if ($script:lost) { Note "$($script:lost) entries of the drives' lists of files changed while they were read; a folder made or renamed just now can be missing." }
    $sizes = if ($projects) { Note "Measuring $(Format-Folders $projects.Count) ..."; Get-FolderSizes @($projects | ForEach-Object { "$_\target" }) }
    $i = 0
    $old = @($projects | ForEach-Object {
        $project = $_; $size = [long]@($sizes)[$i++]
        $times = foreach ($n in ".rustc_info.json", "debug", "release") {
            $x = Get-LongPath "$project\target\$n"
            if ([IO.File]::Exists($x) -or [IO.Directory]::Exists($x)) { [IO.File]::GetLastWriteTime($x) }
        }
        [pscustomobject]@{ Project = $project; Size = $size; Built = ($times | Sort-Object | Select-Object -Last 1)
            Movable = [IO.Path]::GetPathRoot($project) -eq [IO.Path]::GetPathRoot($targets) }
    } | Sort-Object Size -Descending)
    $leftOut = "$(Format-Folders $script:unsure.Count) left out, because git could not say whether it tracks files there: $(@($script:unsure.Keys | Sort-Object | Select-Object -First 5) -join ', ')"
    if (-not $old) { Note "No old build folders found."; if ($script:unsure.Count) { Note $leftOut }; return }
    $total = [long]($old | Measure-Object Size -Sum).Sum
    $movable = @($old | Where-Object { $_.Movable })
    foreach ($o in $old | Sort-Object Size) {   # all of them, the biggest last, next to the question
        $days = [int][math]::Floor(((Get-Date) - $o.Built).TotalDays)
        Note ("{0,10}  {1}  {2}\target" -f (Format-Size $o.Size), $(if ($days -lt 7) { "built THIS WEEK    " } else { "built {0,4} days ago" -f $days }), $o.Project)
    }
    Note "Total: $(Format-Size $total) in $(Format-Folders $old.Count)."
    if ($script:unsure.Count) { Note $leftOut }
    Note "Moved folders keep their contents, so the next build can go on from them; moving frees no space."
    $fresh = @($old | Where-Object { ((Get-Date) - $_.Built).TotalDays -lt 7 }).Count
    if ($fresh) { Note "$fresh of them were built this week, so they are probably still in use, by you or by another program." }
    Note "A target folder can hold programs you built and still use."

    $age = "$(Get-Setting 'target.max_age')"; if (-not $age) { $age = "30d" }
    $age = $age -replace '^(\d+)d$', '$1 days'
    $budget = "$(Get-Setting 'gc.max_total_size')" -replace '([\d.])\s*([KMGT]i?B)', '$1 $2'
    if (-not $mode) { $mode = "ask" }
    if ($mode -eq "ask" -and -not (Test-Terminal)) {
        Note "Nobody to ask here: nothing was changed. To do it later: $again"
        return
    }
    if ($mode -eq "ask") {
        if ($haveMbx -and $movable) {
            Note "  1) Move $($movable.Count) of them into mbx: nothing is lost now; mbx deletes what has no build for $age, or sooner when its space is full."
            if ($budget -match '^\s*([\d.]+)\s*([KMGT])i?B\s*$' -and ($movable | Measure-Object Size -Sum).Sum -gt [double]$Matches[1] * @{ K = 1KB; M = 1MB; G = 1GB; T = 1TB }[$Matches[2]]) {
                Note "     They are bigger than its budget of $budget, so it will soon delete the oldest ones."
            }
        } else { Note "  (Moving into mbx: not possible, $(if (-not $haveMbx) { 'mbx is not installed' } else { 'none is on the same drive as its cache' }).)" }
        Note "  2) Delete them now: frees about $(Format-Size $total)"
        Note "  3) Leave them [Enter]"
        if ($DryRun) { Note "[dry run] would ask here; nothing is changed."; return }
        $answer = "$(Ask 'Your choice')".Trim()
        $mode = if ($answer -eq "1" -and $haveMbx -and $movable) { "move" } elseif ($answer -eq "2") { "delete" } else { "keep" }
        if ($mode -eq "delete" -and "$(Ask "Type delete to delete $(Format-Folders $old.Count) for good")".Trim() -cne "delete") { $mode = "keep" }
    }

    if ($mode -eq "move" -and -not $haveMbx) { Write-Warning "-OldBuilds move needs an installed mbx, and there is none. Nothing was changed." }
    elseif ($mode -eq "move" -and $old.Count -gt $movable.Count) { Note "$($old.Count - $movable.Count) are on another drive than mbx's cache and cannot be moved: they stay." }
    $done = 0; $freed = [long]0
    $list = @(); if ($mode -eq "delete") { $list = $old } elseif ($mode -eq "move" -and $haveMbx) { $list = $movable }
    foreach ($o in $list) {
        $project = $o.Project; $t = "$project\target"
        if (-not $DryRun -and (Building)) { Write-Warning "A build (cargo, rustc or mbx) is running: stopped here, nothing more was changed. Run this again when it is done."; break }
        if (-not (Test-OldBuild $project $keepOut)) { Note "Left alone, it changed since the search: $t"; continue }
        # Deleting around a running program would leave it without its files.
        $running = @(Get-Process | Where-Object { $_.Path -and $_.Path.StartsWith("$t\", "OrdinalIgnoreCase") } | ForEach-Object { $_.ProcessName } | Sort-Object -Unique)
        if ($running) { Write-Warning "Left alone, $($running -join ', ') is running from it: $t"; continue }
        if ($mode -eq "move") {
            Act "mbx adopt $project" { Run { & $mbx adopt (Get-Folder $project) } | Out-Host }
        } else {
            Act "Delete $t" {
                # Cargo's marks go last: without them, a delete that was cut short would leave a folder that no search finds.
                # rd does not follow junctions. The path goes in as a variable, so that cmd does not read %, & or ^ in it.
                $parts = @([IO.Directory]::GetDirectories((Get-LongPath $t)))
                try {
                    foreach ($x in $parts) { $env:MBX_OLD_TARGET = $x; Run { cmd /d /v:on /c 'rd /s /q "!MBX_OLD_TARGET!"' } | Out-Host }
                    if (-not [IO.Directory]::GetDirectories((Get-LongPath $t))) { $env:MBX_OLD_TARGET = Get-LongPath $t; Run { cmd /d /v:on /c 'rd /s /q "!MBX_OLD_TARGET!"' } | Out-Host }
                } finally { Remove-Item Env:MBX_OLD_TARGET -ErrorAction SilentlyContinue }
            }
        }
        if ($DryRun) { continue }
        $now = [IO.DirectoryInfo]::new((Get-LongPath $t))
        if (-not $now.Exists -or ($now.Attributes -band [IO.FileAttributes]::ReparsePoint)) { $done++; $freed += $o.Size }
        elseif ($mode -eq "move") { Note "Not moved: $t" }
        else {
            $left = Get-FolderSize $t; $freed += [math]::Max(0, $o.Size - $left)
            # rd may have removed what marks the folder as Cargo's: put it back, so that a later run finds the rest.
            try {
                [IO.File]::WriteAllText((Get-LongPath "$t\CACHEDIR.TAG"), "Signature: 8a477f597d28d172789f06886806bc55`n")
                [void][IO.Directory]::CreateDirectory((Get-LongPath "$t\debug"))
            } catch { }
            Write-Warning "Not all of $t could be deleted ($(Format-Size $left) left; something may have it open). Close that and run this again."
        }
    }
    if ($DryRun) { Note "[dry run] Nothing was changed." }
    elseif ($mode -eq "delete") { Note "Deleted $(Format-Folders $done), $(Format-Size $freed) freed." }
    elseif ($mode -eq "move" -and $haveMbx) { Note "Moved $(Format-Folders $done) ($(Format-Size $freed)) into mbx." }
    else { Note "Nothing was moved or deleted." }
    Note "To run this search again later: $again"
    Note "Projects you build again on the same drive as mbx's cache are taken in by mbx by itself."
}

$cargoHome = if ($env:CARGO_HOME) { $env:CARGO_HOME } else { Join-Path $env:USERPROFILE ".cargo" }
$configFile = "$env:APPDATA\mbx\config.toml"
$source = "https://github.com/jdx/mr-boxington"
$downloads = "https://github.com/jdx/mr-boxington/releases/latest/download"
if ($AutoUpdate -and $NoAutoUpdate) { throw "Use either -AutoUpdate or -NoAutoUpdate." }
$taskName = "Update mbx"
$task = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
function Remove-UpdateTask($text) {
    Act $text {
        try { Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction Stop }
        catch { throw "Windows did not allow it: $($_.Exception.Message) Run this once in PowerShell as administrator." }
    }
}
if ($Release -and $WithFixes) { throw "Use either -Release or -WithFixes." }
if ($AutoUpdate -and $KeepVersion) { throw "Use either -AutoUpdate or -KeepVersion." }
# Given but empty (an unset variable in somebody's script) must not widen what is done.
foreach ($n in "OldBuilds", "OldBuildsIn") {
    if ($PSBoundParameters.ContainsKey($n) -and -not "$($PSBoundParameters[$n])".Trim()) { throw "-$n was given without a value. Nothing was changed." }
}
if ($OldBuilds -or $OldBuildsIn) {
    if ($OldBuilds -and "ask", "move", "delete", "keep" -notcontains $OldBuilds) { throw "-OldBuilds takes ask, move, delete or keep." }
    $exe = (Get-Command mbx -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1).Source
    if (-not $exe) { $exe = Join-Path $InstallDir "mbx.exe" }
    Say "Old build folders (nothing else is installed or changed)"
    Invoke-OldBuilds $OldBuilds $OldBuildsIn $exe (Test-Path -LiteralPath $exe) $null
    return
}
if ($NoAutoUpdate) {
    if ($task) { Remove-UpdateTask "Remove the scheduled task '$taskName'" }
    Say "Automatic updates are off. Nothing else was changed."
    return
}
if ($RestoreSettings) {
    $copy = Get-ChildItem "$configFile.before-*" -ErrorAction SilentlyContinue | Where-Object { $_.Name -match '\.before-\d{8}-\d{6}$' } | Sort-Object Name | Select-Object -Last 1
    if (-not $copy) { Say "There are no earlier settings to put back. Nothing was changed."; return }
    Act "Put back $($copy.Name)" {
        if (Test-Path $configFile) { Copy-Item $configFile "$configFile.undone-$(Get-Date -Format 'yyyyMMdd-HHmmss')" }
        [IO.File]::WriteAllBytes($configFile, [IO.File]::ReadAllBytes($copy.FullName))   # config.toml may be a link: write through it
        Remove-Item $copy.FullName
    }
    if ($DryRun) { return }
    Say "Your earlier settings are back. Nothing else was changed."
    Note "The settings from before that are kept as config.toml.undone-..., in the same folder."
    Note "If Aurora builds are not cached now, run this script again without -RestoreSettings."
    return
}
$needAdmin = -not ($NoDevDrive -or $NoSystemChanges)
if ($needAdmin -and -not $DryRun -and -not (Test-Admin)) {
    throw "Please run PowerShell as Administrator (right-click > Run as administrator) for Developer Mode and the Dev Drive, or add -NoDevDrive."
}
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

# The updater. Step 1 uses it to update an mbx that this script installed; the daily task of step 7 runs the same file.
$setupDir = Join-Path $env:LOCALAPPDATA "mbx-setup"
$updater = Join-Path $setupDir "update-mbx.ps1"
$mainFile = Join-Path $setupDir "mbx-main.txt"   # commit and SHA-256 of the mbx main that this script built last
$updaterText = @'
# Updates one mbx.exe to a newer official release of https://github.com/jdx/mr-boxington
# Written by https://github.com/SmurfCat1234/aurora-mbx-build-cache (install/windows.ps1).
# Exit code: 0 = updated or nothing to do, 1 = failed (the old mbx is still there), 2 = a build is running,
# 3 = left alone because this mbx is not an official build.
param(
    [Parameter(Mandatory)][string]$Exe,
    [int]$MinAgeDays = 3,      # skip releases younger than this, so that a bad one can be noticed first
    [switch]$AllowMajor,       # also go from 2.x to 3.x
    [int]$WaitMinutes = 0,     # how long to wait for running builds to end
    [switch]$AnyRelease,       # leave a build of mbx main for the newest release, also when that is older
    [switch]$CheckOnly         # change nothing: exit code 0 = an official build, 3 = not
)
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
# Another program (a virus scanner, a backup) may be reading the file at that moment: wait up to 10 seconds.
function Move-File($from, $to) {
    foreach ($try in 1..20) {
        try { Move-Item $from $to -Force -ErrorAction Stop; return }
        catch { if ($try -eq 20 -or -not (Test-Path $from)) { throw }; Start-Sleep -Milliseconds 500 }
    }
}
function Run([scriptblock]$command) { $ErrorActionPreference = "Continue"; & $command }   # a warning on stderr is no error
$log = Join-Path $PSScriptRoot "update.log"
function Log($text) {
    Write-Host "    $text"
    $old = @(Get-Content $log -ErrorAction SilentlyContinue | Select-Object -Last 200)
    ($old + "$(Get-Date -Format 'yyyy-MM-dd HH:mm') $text") | Set-Content $log -Encoding UTF8
}
function VersionOf($file) { if ("$(Run { & $file --version })" -match '(\d+\.\d+\.\d+)') { [version]$Matches[1] } else { throw "$file does not report a version" } }
function Building { [bool](Get-Process cargo, rustc, mbx, clippy-driver, rustdoc -ErrorAction SilentlyContinue) }
function Get-Official($version, $folder) {   # download one official mbx.exe, checked against its SHA256SUMS
    $arch = if ($env:PROCESSOR_ARCHITECTURE -eq "ARM64") { "aarch64" } else { "x86_64" }
    $archive = "mbx-$arch-pc-windows-msvc.zip"
    $from = "https://github.com/jdx/mr-boxington/releases/download/v$version"
    New-Item -ItemType Directory $folder | Out-Null
    Invoke-WebRequest "$from/$archive" -OutFile "$folder\$archive" -UseBasicParsing
    Invoke-WebRequest "$from/SHA256SUMS" -OutFile "$folder\SHA256SUMS" -UseBasicParsing
    $line = Get-Content "$folder\SHA256SUMS" | Where-Object { $_ -match ("\s\*?" + [regex]::Escape($archive) + "$") }
    if (-not $line) { throw "$archive is not listed in SHA256SUMS" }
    if ((Get-FileHash "$folder\$archive" -Algorithm SHA256).Hash -ne ("$line" -split "\s+")[0].ToUpper()) { throw "checksum mismatch for $archive" }
    Expand-Archive "$folder\$archive" -DestinationPath "$folder\x"
    $file = Get-ChildItem "$folder\x" -Recurse -Filter mbx.exe | Select-Object -First 1
    if (-not $file) { throw "mbx.exe not found in $archive" }
    $file.FullName
}
function Setup {   # from the home folder: inside a project, mbx setup could edit that project's mise.toml
    Push-Location $env:USERPROFILE
    $mise = $env:MISE_CONFIG_FILE; $env:MISE_CONFIG_FILE = $null
    try { Run { & $Exe setup --yes } | Out-Null; $LASTEXITCODE -eq 0 } finally { $env:MISE_CONFIG_FILE = $mise; Pop-Location }
}
$tmp = $null
$previous = "$Exe.previous"
try {
    Remove-Item "$Exe.failed-*", "$Exe.new" -Force -ErrorAction SilentlyContinue
    if (-not (Test-Path $Exe) -and (Test-Path $previous)) { Copy-Item $previous $Exe; Log "$Exe was missing (an update was interrupted): put the previous one back." }
    if (-not (Test-Path $Exe)) { Log "$Exe is gone: nothing to update."; exit 0 }
    $have = VersionOf $Exe
    # Only replace an official release: a build of your own can have the same version number.
    function Test-Official {
        $official = ""
        try { $official = (Get-FileHash (Get-Official $have "$tmp\old")).Hash }
        catch { if ("$([int]$_.Exception.Response.StatusCode)" -ne "404") { throw } }   # 404: there is no such release
        (Get-FileHash $Exe).Hash -eq $official
    }
    $tmp = Join-Path ([IO.Path]::GetTempPath()) ("mbx-update-" + [guid]::NewGuid())
    New-Item -ItemType Directory $tmp | Out-Null
    # A build of mbx main that the setup script made is newer than the release with the same version number:
    # only a release with a higher version replaces it (and at least 2.6.0).
    $mainFile = Join-Path $PSScriptRoot "mbx-main.txt"
    $known = @(Get-Content $mainFile -ErrorAction SilentlyContinue)[1], (Get-FileHash (Join-Path $PSScriptRoot "main\bin\mbx.exe") -ErrorAction SilentlyContinue).Hash
    $isMain = $known -contains (Get-FileHash $Exe).Hash
    if ($CheckOnly) { if ($isMain -or (Test-Official)) { exit 0 } else { exit 3 } }
    $headers = @{ "User-Agent" = "mbx-updater" }
    if ($env:GITHUB_TOKEN) { $headers.Authorization = "Bearer $env:GITHUB_TOKEN" }
    $all = Invoke-RestMethod "https://api.github.com/repos/jdx/mr-boxington/releases?per_page=30" -Headers $headers -UseBasicParsing
    $limit = (Get-Date).ToUniversalTime().AddDays(-$MinAgeDays)
    $newer = @($all | Where-Object { $_.tag_name -match '^v\d+\.\d+\.\d+$' -and -not $_.draft -and -not $_.prerelease } |
        Where-Object { ([datetime]$_.published_at).ToUniversalTime() -le $limit } |
        ForEach-Object { [version]$_.tag_name.Substring(1) } |
        Where-Object { if ($isMain) { $AnyRelease -or ($_ -ge [version]"2.6.0" -and $_ -gt $have) } else { $_ -gt $have } } | Sort-Object -Descending)
    $new = $newer | Where-Object { $AllowMajor -or $_.Major -eq $have.Major } | Select-Object -First 1
    if ($newer -and $newer[0].Major -ne $have.Major -and -not $AllowMajor) {
        Log "mbx $($newer[0]) is a new major version: not installed automatically. Run the setup script again to take it."
    }
    if (-not $new) { Log $(if ($isMain) { "This is a build of mbx main ($have): no release with a higher version is old enough yet." } else { "mbx $have is up to date." }); exit 0 }

    if (-not $isMain -and -not (Test-Official)) { Log "mbx $new is out, but this mbx $have is not the official build of that version (your own build?): left alone."; exit 3 }
    $fresh = Get-Official $new "$tmp\new"
    if ((VersionOf $fresh) -ne $new) { throw "the downloaded mbx is not version $new" }
    Copy-Item $fresh "$Exe.new"

    # Never swap mbx under a running build.
    $end = (Get-Date).AddMinutes($WaitMinutes)
    while (Building) {
        if ((Get-Date) -ge $end) { Log "mbx $new is ready, but a build is running: trying again next time."; exit 2 }
        Start-Sleep 30
    }
    Move-File $Exe $previous
    try {
        Move-File "$Exe.new" $Exe
        Run { & $Exe settings ls } | Out-Null      # a file it cannot read at all; Setup below also stops at a setting that it does not know
        if ($LASTEXITCODE -ne 0) { throw "mbx $new cannot read your config.toml" }
        if (-not (Setup)) { throw "mbx $new setup failed" }      # refreshes the Cargo shim, which must match mbx
        # Releases before 2.6.0 needed build-script caching off on Windows (mbx #1306). Back to the default now.
        if ($have -lt [version]"2.6.0" -and $new -ge [version]"2.6.0" -and "$(Run { & $Exe settings get build_script_execution })" -eq "false") {
            $config = "$env:APPDATA\mbx\config.toml"
            if (Test-Path $config) { Copy-Item $config "$config.before-$(Get-Date -Format 'yyyyMMdd-HHmmss')" }
            Run { & $Exe settings unset build_script_execution } | Out-Null
            if ($LASTEXITCODE -ne 0) { throw "could not remove the build_script_execution workaround" }
            Log "Build-script caching is on again: mbx $new has the fix for #1306."
        }
    } catch {
        $why = $_.Exception.Message
        # A running file cannot be deleted on Windows, but it can be renamed.
        if (Test-Path $Exe) { Move-File $Exe "$Exe.failed-$([guid]::NewGuid())" }
        Move-File $previous $Exe
        try { [void](Setup) } catch { }
        Remove-Item "$Exe.failed-*" -Force -ErrorAction SilentlyContinue
        throw "$why. Went back to mbx $have."
    }
    if ($isMain) { Remove-Item $mainFile -ErrorAction SilentlyContinue }
    Log "Changed mbx $have$(if ($isMain) { ' (main)' }) to $new. The old one is kept as $previous."
    exit 0
} catch {
    Log "Update failed: $($_.Exception.Message)"
    exit 1
} finally {
    if ($tmp) { Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue }
    Remove-Item "$Exe.new" -Force -ErrorAction SilentlyContinue
}
'@
function Write-Updater {
    New-Item -ItemType Directory $setupDir -Force | Out-Null
    Set-Content $updater $updaterText -Encoding UTF8
}

# ---------------------------------------------------------------- look first
Say "What is on this PC already"
$config = Read-MbxConfig
$latest = $null
try {
    $page = Invoke-WebRequest "https://github.com/jdx/mr-boxington/releases/latest" -Method Head -UseBasicParsing
    if ("$($page.BaseResponse.ResponseUri)$($page.BaseResponse.RequestMessage.RequestUri)" -match '/tag/v(\d+\.\d+\.\d+)$') { $latest = [version]$Matches[1] }
} catch { }
$ownExe = Join-Path $InstallDir "mbx.exe"
$found = @(Get-Command mbx -CommandType Application -All -ErrorAction SilentlyContinue | ForEach-Object { $_.Source } | Select-Object -Unique)
if (-not $found -and (Test-Path $ownExe)) { $found = @($ownExe) }   # installed, but this terminal is older than the PATH change
if ($NoSystemChanges) { $found = @() }
$origin = $null; $have = $null; $entry = ""; $early = $false; $ownBuild = $false; $planned = $null
if ($found) {
    if (Test-MbxMain $found[0]) { $early = $true; $script:builtHere = $found[0] }
    $origin = Get-MbxOrigin $found[0]
    $have = Get-MbxVersion $found[0]
    if ($found | Where-Object { (Get-MbxOrigin $_) -eq "cargo" }) {
        $realCargo = Get-RealCargo
        if ($realCargo) { $entry = Get-CargoEntry $realCargo }
    }
    if ($origin -eq "cargo" -and $entry -match $cargoMain) { $early = $true }
    $names = @{ script = "installed by this script"; scoop = "from Scoop"; cargo = "from cargo install"; mise = "from mise"; winget = "from WinGet"; other = "installed some other way" }
    Note "mbx $(if ($early) { "main ($have)" } elseif ($have) { $have } else { '(does not start)' }), $($names[$origin]): $($found[0])"
    if ($found.Count -gt 1) { Write-Warning "There is more than one mbx on your PATH. The first one is used; the others are: $($found[1..($found.Count - 1)] -join ', ')" }
} else { Note "mbx is not installed yet." }
Note "Newest official release: $(if ($latest) { $latest } else { 'could not be looked up' })"
if ($config.Count) { Note "Settings file: $configFile ($($config.Count) values)" } else { Note "No mbx settings yet." }
$env:MBX_CACHE_DIR, $env:MBX_WRAP_EXISTING_WRAPPER, $env:MBX_BUILD_SCRIPT_EXECUTION, $env:MBX_SHARE_WORKSPACE_ROOT | Where-Object { $_ } | Select-Object -First 1 |
    ForEach-Object { Write-Warning "MBX_... environment variables are set here. They win over the settings file that this script writes." }

$otherCaches = @(Find-OtherCache)
$switchOff = $false; $stayOn = @()
if ($otherCaches) {
    $otherName = ($otherCaches | ForEach-Object { $_.Tool } | Sort-Object -Unique) -join " and "
    Write-Warning "$otherName is set as Rust's compiler wrapper ($(($otherCaches | ForEach-Object { if ($_.Line) { $_.Value } else { "$($_.Kind) variable $($_.Name)" } }) -join ', '))."
    Note "It does the same job as mbx, and together they do not work (mbx's own docs say so)."
    if (($otherCaches | Where-Object { "machine", "tell" -notcontains $_.Kind }) -and -not ($NoSystemChanges -and -not $DryRun)) {
        if ($SwitchOffOtherCache) { $switchOff = $true }
        elseif ($DryRun) { $switchOff = Test-Terminal; if ($switchOff) { Note "[dry run] would ask whether to switch it off; shown here as if you say yes." } }
        else {
            $answer = Ask "Switch $otherName off for Rust, so that mbx can work? It stays installed. [Y/n]"
            $switchOff = $null -ne $answer -and $answer -notmatch '^\s*n'
        }
    }
    $stayOn = @($otherCaches | Where-Object { -not $switchOff -or "machine", "tell" -contains $_.Kind } | ForEach-Object {
        if ($_.Kind -eq "machine") { "This script does not change system-wide variables. To switch it off: $(Get-HowOff $_)" }
        elseif ($_.Kind -eq "tell" -or $SwitchOffOtherCache) { "To switch it off yourself: $(Get-HowOff $_)" }
        else { "To switch it off yourself (or run this again with -SwitchOffOtherCache): $(Get-HowOff $_)" }
    })
    $stayOn | ForEach-Object { Note $_ }
    foreach ($dir in $(if ($otherName -match '\bsccache') { if ($env:SCCACHE_DIR) { $env:SCCACHE_DIR } else { "$env:LOCALAPPDATA\Mozilla\sccache\cache" } }),
                     $(if ($otherName -match '\bccache') { if ($env:CCACHE_DIR) { $env:CCACHE_DIR } else { "$env:LOCALAPPDATA\ccache" } })) {
        if ($dir -and (Test-Path -LiteralPath $dir)) { Note "Its cache: $dir ($(Format-Size (Get-FolderSize (Resolve-Path -LiteralPath $dir).ProviderPath))). You can delete it once it is no longer used." }
    }
}

# mbx main or the release? Main, unless you asked for the release or have an mbx that is not ours to replace.
$buildMain = [bool]$WithFixes; $hint = ""
if (-not ($WithFixes -or $Release -or $NoSystemChanges)) {
    if (-not $found) { $buildMain = $true }
    # Step 1 says why it stays. Without the newest version, a release of this script cannot be checked either.
    elseif ($KeepVersion -or ($latest -and $have -and $have -gt $latest -and -not $early) -or
        (-not $latest -and $origin -eq "script" -and -not $early)) { }
    elseif ($origin -eq "script") {
        if ($have -and -not $early -and -not $DryRun) {
            Write-Updater
            Run { & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $updater -Exe $found[0] -CheckOnly }
            if ($LASTEXITCODE -eq 3) { $ownBuild = $true }
            elseif ($LASTEXITCODE -ne 0) { throw "Could not check whether your mbx $have is an official release (see the line above). Nothing was changed; run this again." }
        }
        if ($have -and -not $early -and $DryRun) { Write-Warning "If that mbx is your own build, it stays as it is and nothing is built. This preview does not check that; the real run does." }
        $buildMain = -not $ownBuild
    } elseif ($origin -eq "cargo") { $buildMain = [bool]($entry -and ($early -or $entry -notmatch '\(')) }
    else { $hint = "This mbx is $($names[$origin]), so it is not replaced by the newest mbx main. To get that: remove this one$(if ($origin -eq 'scoop') { ' (scoop uninstall mr-boxington)' }), then run this script again." }
}
$noRust = $buildMain -and -not (Get-RealCargo)
$noCompiler = $buildMain -and -not $noRust -and -not $WithFixes -and -not (Test-CCompiler)   # with -WithFixes: let cargo try
if ($noRust -and $WithFixes) {
    $why = "Rust was not found, and mbx main has to be built from source. Install Rust from https://rustup.rs (it also offers the Visual Studio C++ build tools, which are needed too), open a new terminal and run this again. Without Rust: use -Release instead, which downloads the newest release$(if ($latest) { ", $latest" })."
    if ($DryRun) { Write-Warning $why } else { throw $why }
} elseif ($noRust -or $noCompiler) {
    $buildMain = $false
    $missing = if ($noRust) { "Rust" } else { "a C compiler (the Visual Studio C++ build tools)" }
    $instead = if ($early -and $have -and -not ($latest -and $latest -gt $have)) { "keeping the mbx main you have" }
        elseif ($noCompiler -and $origin -eq "cargo") { "keeping the mbx from cargo install" }
        else { "using the newest official release instead" }
    Write-Warning "mbx main has to be built from source and needs $missing, which was not found: $instead."
}

$wantUpdates = [bool]$AutoUpdate
if (-not ($AutoUpdate -or $KeepVersion -or $task -or $DryRun -or $NoSystemChanges -or $env:CI) -and (-not $found -or ($origin -eq "script" -and -not $ownBuild) -or ($buildMain -and $origin -eq "cargo"))) {
    if ($buildMain -or $early) { Note "Automatic updates install releases, not mbx main: main is replaced by the next release with a higher version. Running this command again gives the newest main." }
    $answer = Ask "Keep mbx up to date automatically? Once a day, official releases only, 3 days after they come out [Y/n]"
    $wantUpdates = $null -ne $answer -and $answer -notmatch '^\s*n'
    if ($null -eq $answer) { Note "No answer possible here: automatic updates stay off (-AutoUpdate turns them on)." }
}

# The questions of the later steps come now, before the long build.
# Internal drives that can be written to, the one to prefer first: not a hard disk with moving parts, then most free space.
function Get-GoodVolumes($fileSystem) {
    $all = foreach ($v in Get-Volume | Where-Object { $_.FileSystem -eq $fileSystem -and $_.DriveLetter }) {
        $ok = $v.DriveType -eq "Fixed"; $slow = $false
        try {
            $disk = Get-Partition -DriveLetter $v.DriveLetter -ErrorAction Stop | Get-Disk -ErrorAction Stop | Select-Object -First 1
            if ($disk.IsReadOnly -or "USB", "SD", "MMC", "1394" -contains "$($disk.BusType)") { $ok = $false }
            $slow = "$((Get-PhysicalDisk -ErrorAction Stop | Where-Object { $_.DeviceId -eq "$($disk.Number)" }).MediaType)" -eq "HDD"
        } catch { }   # Windows does not say: go by the drive type
        [pscustomobject]@{ Volume = $v; Ok = $ok; Slow = $slow; FreeGB = [math]::Floor($v.SizeRemaining / 1GB) }
    }
    $all | Sort-Object Slow, @{ Expression = "FreeGB"; Descending = $true }
}
$refs = $null; $hostVol = $null; $why = $null; $notRefs = @()
if (-not ($NoDevDrive -or $NoSystemChanges -or $env:MBX_CACHE_DIR -or ($config["cache_dir"] -and -not $UseOurSettings))) {
    $all = @(Get-GoodVolumes "ReFS")
    $good = @($all | Where-Object { $_.Ok -and ($_.FreeGB -ge 40 -or (Test-Path "$($_.Volume.DriveLetter):\mbx")) })
    $notRefs = @($all | Where-Object { $good -notcontains $_ } | ForEach-Object { "$($_.Volume.DriveLetter):" })
    if ($good) { $refs = $good[0].Volume }
    else {
        $disks = @(Get-GoodVolumes "NTFS" | Where-Object { $_.Ok })
        $need = if ($SizeGB -gt 0) { $SizeGB + 20 } else { 84 }
        $best = @($disks | Where-Object { $_.FreeGB -ge $need }) + $disks | Select-Object -First 1
        $freeGB = if ($best) { $hostVol = $best.Volume; $best.FreeGB } else { 0 }
        $asked = $SizeGB -gt 0
        if (-not $asked) { $SizeGB = [math]::Max(64, [math]::Min(200, [math]::Floor($freeGB / 2 / 10) * 10)) }
        if (-not (Get-Command Format-Volume).Parameters.ContainsKey("DevDrive")) {
            $why = "this Windows cannot make Dev Drives (it needs Windows 11 22H2 or later)"
        } elseif (-not $hostVol) {
            $why = "no internal NTFS drive was found for the Dev Drive file"
        } elseif ($SizeGB -gt $freeGB - 20) {
            $why = "drive $($hostVol.DriveLetter): has only $freeGB GB free, and a $SizeGB GB Dev Drive needs $($SizeGB + 20) GB"
        } elseif (-not $asked -and -not $DryRun) {
            $max = $freeGB - 20
            foreach ($try in 1..3) {
                $answer = "$(Ask "Dev Drive for the cache: $($hostVol.DriveLetter): has $freeGB GB free, so a file there that can grow to $SizeGB GB. Enter = yes, or another size in GB (50 to $max)")".Trim() -replace '\s*GB?$', ''
                if (-not $answer) { break }
                $n = 0
                if ([int]::TryParse($answer, [ref]$n) -and $n -ge 50 -and $n -le $max) { $SizeGB = $n; break }
                Note "Please type a whole number from 50 to $max, or just Enter$(if ($try -eq 3) { ". Going on with $SizeGB GB" })."
            }
        }
    }
}
$answer = if (-not $NoSystemChanges -and -not $DryRun) { Ask "At the end, look for old build folders of plain Cargo on all disks of this PC (often a minute or two; nothing is changed without another question)? [Y/n]" }
$searchOld = $null -ne $answer -and $answer -notmatch '^\s*n'

# ---------------------------------------------------------------- 1. mbx itself
Say "Step 1 of 7: mbx itself"
$mbx = $null
# Releases before 2.6.0 do not know this setting (-FastFirstEdit) and would stop at every build. Take it out first.
if (-not $buildMain -and $latest -and $latest -lt [version]"2.6.0" -and $config["shared_incremental_any_path"] -and
    (-not $have -or ($early -and $Release -and -not $KeepVersion) -or "$(Get-ConfigError $found[0])" -match "shared_incremental_any_path")) {   # an mbx that stays is asked whether it knows it
    Act "Remove shared_incremental_any_path from ${configFile}: mbx $(if ($have) { $have } else { $latest }) does not know it" {
        $copy = "$configFile.before-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
        Copy-Item $configFile $copy
        Note "(your settings file was copied to $copy first)"
        [IO.File]::WriteAllText($configFile, ([IO.File]::ReadAllText($configFile) -replace '(?m)^[ \t]*shared_incremental_any_path[ \t]*=[^\n]*(\n|\z)', ''))
    }
}
if ($buildMain) {
    $realCargo = Get-RealCargo
    # A daily task from an earlier run must not swap the new main for the release with the same version number.
    if ($task -and -not $DryRun) { Write-Updater }
    $mbx = if ($origin -eq "script") { $found[0] } else { $ownExe }
    # Another mbx that comes earlier on PATH would be used instead of the new one. Look before the long build.
    $dirs = @($env:Path -split ";" | ForEach-Object { $_.TrimEnd("\").ToLower() })
    $place = $dirs.IndexOf((Split-Path $mbx).ToLower())
    $ahead = @($found | Where-Object { $_ -ne $mbx -and ($place -lt 0 -or $dirs.IndexOf((Split-Path $_).ToLower()) -lt $place) })
    $fromCargo = @($ahead | Where-Object { (Get-MbxOrigin $_) -eq "cargo" -and $entry -and ($entry -notmatch '\(' -or $entry -match $cargoMain) })
    foreach ($other in $ahead | Where-Object { $fromCargo -notcontains $_ }) {
        $why = "Another mbx comes first on your PATH: $other. Cargo would use that one, not the new mbx main. Remove it (for example: scoop uninstall mr-boxington) or put $(Split-Path $mbx) before it, then run this again."
        if ($DryRun) { Write-Warning $why } else { throw $why }
    }
    Note "The newest commit of the official mbx main branch: not a release yet, so it can have new problems."
    $root = Join-Path $setupDir "main"   # cargo builds into this folder; nothing of yours is touched until it works
    Act "Build it: cargo install --git $source --branch main mbx --locked   (several minutes the first time)" {
        $fresh = Join-Path $root "bin\mbx.exe"
        # Damaged (cargo would call it up to date), or a file that cargo has no record of (it would not replace that one).
        $recorded = @(Get-Content "$root\.crates.toml" -ErrorAction SilentlyContinue) -match '^"mbx '
        if ((Test-Path $root) -and (-not (Get-MbxVersion $fresh) -or -not $recorded)) { Remove-Item $root -Recurse -Force }
        $env:MBX_REQUIRE_BUILD_SCRIPT_LAUNCHER = "1"   # stop if the Windows helper cannot be built in
        try { Run { & $realCargo install --root $root --git $source --branch main mbx --locked } } finally { Remove-Item Env:MBX_REQUIRE_BUILD_SCRIPT_LAUNCHER }
        $kept = if ($found) { "Nothing was changed: you still have the mbx from before." } else { "Nothing was changed. With -Release this script installs the newest release instead." }
        if ($LASTEXITCODE -ne 0) { throw "The build of mbx main failed (exit $LASTEXITCODE; see above). $kept" }
        if (-not (Get-MbxVersion $fresh)) { throw "The new mbx main is missing or does not start. $blockedText. $kept" }
        if ($bad = Get-ConfigError $fresh) { throw "The new mbx main cannot read your settings file ${configFile}: $bad`nFix or rename that file and run this again. $kept" }
        $commit = if ("$(Run { & $realCargo install --root $root --list } | Where-Object { $_ -match '^mbx v' })" -match '#([0-9a-f]{7,40})\)') { $Matches[1] }
        $hash = (Get-FileHash $fresh).Hash
        if ((Test-Path $mbx) -and (Get-FileHash $mbx).Hash -eq $hash) { Note "You already have the newest commit, ${commit}." }
        else {
            New-Item -ItemType Directory (Split-Path $mbx) -Force | Out-Null
            Remove-Item "$mbx.failed-*", "$mbx.new" -Force -ErrorAction SilentlyContinue
            Copy-Item $fresh "$mbx.new"
            $keep = if ($origin -eq "script") { "$mbx.previous" } else { "$mbx.before-$startStamp" }   # not used until now: may be yours
            $old = if (Test-Path $mbx) {
                try { Move-File $mbx $keep } catch { throw "Another program is using $mbx, so it cannot be replaced: $($_.Exception.Message) $kept Run this again in a moment." }
                $keep
            }
            try {
                Move-File "$mbx.new" $mbx
                if (-not $NoSystemChanges -and -not (Invoke-MbxSetup $mbx)) { throw "mbx setup failed" }
                # Microsoft Defender's answer can take more than two minutes; once it is there, the next look at the file sets it off.
                Note "Watching for 3 minutes whether a virus scanner blocks the new mbx (if so, the old one comes back)..."
                foreach ($i in 1..19) {
                    $blocked = Get-BlockedFile $mbx
                    if ($blocked) { Start-Sleep -Seconds 2; $blocked = Get-BlockedFile $mbx }   # or was it only in use for a moment?
                    if ($blocked) { throw "$blocked is gone or cannot be opened. $blockedText" }
                    if ($i -lt 19) { Start-Sleep -Seconds 10 }
                }
            } catch {
                $what = $_.Exception.Message
                if (Test-Path $mbx) { try { Move-File $mbx "$mbx.failed-$([guid]::NewGuid())" } catch { } }   # a running file can be renamed, not deleted
                Remove-Item "$mbx.new" -Force -ErrorAction SilentlyContinue
                if ($old) {
                    try { Move-File $old $mbx }
                    catch {   # the blocked file can be neither opened nor moved
                        if (-not $NoSystemChanges) { Remove-Item (Join-Path $env:LOCALAPPDATA "mbx\bin\cargo.exe") -Force -ErrorAction SilentlyContinue }
                        throw "The new mbx main could not be set up: $what. The old mbx could not be put back either; it is $old. Plain cargo works without mbx. Run this script with -Release."
                    }
                }
                $before = @($found + @($mbx) | Where-Object { Test-Path $_ })
                if ($before) { [void](Invoke-MbxSetup $before[0]) }
                elseif (-not $NoSystemChanges) { Remove-Item (Join-Path $env:LOCALAPPDATA "mbx\bin\cargo.exe") -Force -ErrorAction SilentlyContinue }   # or plain cargo would stop working
                Remove-Item "$mbx.failed-*" -Force -ErrorAction SilentlyContinue
                throw "The new mbx main could not be set up: $what (see above; a running build can also be the reason). $(if ($before) { 'Went back to the mbx from before.' } else { 'There is no mbx now; plain cargo works as before.' })"
            }
        }
        Set-Content $mainFile "$commit", $hash -Encoding ASCII
        Note "Installed: official mbx main at commit $commit, $source/commit/$commit"
    }
    if ($fromCargo) {
        Act "Remove the older mbx from cargo install, so that the new one is used: cargo uninstall mbx" {
            Run { & $realCargo uninstall mbx }
            if ($LASTEXITCODE -ne 0) { throw "cargo uninstall mbx failed (see above). The new mbx is $mbx, but the old one comes first on your PATH." }
        }
    }
    Add-MbxFolder (Split-Path $mbx)
} else {
    $install = -not $found; $dropCargo = $false
    if ($hint) { Write-Warning $hint }
    if ($found) {
        $mbx = $found[0]
        if (-not $have) {
            if ($origin -ne "script") { throw "$mbx does not start. Reinstall or remove it, then run this again." }
            $install = $true
        } elseif (-not $latest) { Note "Keeping mbx ${have}: the newest release could not be looked up."
        } elseif ($early -and $KeepVersion) { Note "Keeping the mbx main build you have (-KeepVersion)."
        } elseif ($early -and $origin -eq "script" -and ($Release -or $have -lt $latest)) {
            $planned = $latest; $early = $false
            Act "Change mbx main to the release $latest (keeps the old one as mbx.exe.previous)" {
                Write-Updater
                Run { & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $updater -Exe $mbx -MinAgeDays 0 -AllowMajor -AnyRelease }
                if ($LASTEXITCODE -eq 2) { throw "A build (cargo, rustc or mbx) is running. Let it finish, or close 'mbx tui', and run this again." }
                if ($LASTEXITCODE -ne 0) { throw "That failed; you still have mbx main. The reason is in the line above." }
            }
        } elseif ($early -and $origin -eq "cargo" -and $Release) {   # the ready-made download, not another build on this PC
            $early = $false; $install = $true; $dropCargo = $true
        } elseif ($early -and $origin -eq "script") { Note "Keeping the mbx main you have: the newest release ($latest) does not have a higher version."
        } elseif ($have -gt $latest) { Note "Keeping mbx ${have}: it is newer than the newest release ($latest)."
        } elseif ($ownBuild) { Note "Keeping mbx ${have}: it is not an official build (your own?). To use the newest mbx main instead: add -WithFixes."
        } elseif ($have -eq $latest -and -not ($early -and $Release)) { Note "mbx $have is already installed, the same version as the newest release: nothing to install."
        } elseif ($KeepVersion) { Note "Keeping mbx $have (-KeepVersion); $latest is out."
        } elseif ($origin -eq "script") {
            Act "Update mbx $have to $latest (keeps the old one as mbx.exe.previous)" {
                Write-Updater
                Run { & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $updater -Exe $mbx -MinAgeDays 0 -AllowMajor }
                if ($LASTEXITCODE -eq 3) { $script:notOfficial = $true; return }
                if ($LASTEXITCODE -eq 2) { throw "A build (cargo, rustc or mbx) is running. Let it finish, or close 'mbx tui', and run this again." }
                if ($LASTEXITCODE -ne 0) { throw "The update failed; mbx $have is still installed. The reason is in the line above." }
            }
            $ownBuild = $script:notOfficial; $planned = $latest
        } elseif ($origin -eq "scoop") {
            Act "Update mbx $have to $latest with Scoop (scoop update mr-boxington)" {
                Run { cmd /c "scoop update & scoop update mr-boxington" } | ForEach-Object { Note $_ }
                $now = Get-MbxVersion $mbx
                if ($now -eq $have) { Write-Warning "Scoop kept mbx $have. Its package may not be ready yet, or you pinned or held this version. Going on with $have." }
            }
            $planned = $latest
        } elseif ($origin -eq "cargo") {
            if (-not $entry) { Note "Keeping mbx ${have}: cargo does not know where it came from. $latest is out." }
            elseif ($entry -match '\(' -and -not $early) { Note "Keeping mbx ${have}: you built it yourself ($entry). $latest is out." }
            elseif ($noCompiler) { Note "Keeping mbx ${have}: updating it with cargo needs a C compiler too. $latest is out." }
            else {
                # $realCargo, not the mbx shim: that would hold the mbx.exe that is being replaced.
                $planned = $latest; $early = $false
                Act "Update mbx $have to $latest with cargo install   (several minutes)" {
                    Run { & $realCargo install mbx --version "$latest" --locked --force }
                    if ($LASTEXITCODE -ne 0) { throw "cargo install failed (exit $LASTEXITCODE)" }
                }
            }
        } else {
            $how = @{ mise = "mise upgrade mr-boxington"; winget = "winget upgrade mbx"; other = "the way you installed it" }[$origin]
            Note "Keeping mbx $have. $latest is out; update it with: $how"
        }
    }
    if ($install) {
        $planned = $latest
        $arch = if ($env:PROCESSOR_ARCHITECTURE -eq "ARM64") { "aarch64" } else { "x86_64" }
        $archive = "mbx-$arch-pc-windows-msvc.zip"
        $mbx = Join-Path $InstallDir "mbx.exe"
        Act "Download $archive from the latest official release, check its SHA-256, unpack to $InstallDir" {
            $tmp = Join-Path ([IO.Path]::GetTempPath()) ("mbx-setup-" + [guid]::NewGuid())
            New-Item -ItemType Directory $tmp | Out-Null
            try {
                if (Test-Path $mbx) { Move-Item $mbx "$mbx.previous" -Force }   # one that did not start
                Invoke-WebRequest "$downloads/$archive" -OutFile "$tmp\$archive" -UseBasicParsing
                Invoke-WebRequest "$downloads/SHA256SUMS" -OutFile "$tmp\SHA256SUMS" -UseBasicParsing
                $line = Get-Content "$tmp\SHA256SUMS" | Where-Object { $_ -match ("\s\*?" + [regex]::Escape($archive) + "$") }
                if (-not $line) { throw "$archive is not listed in SHA256SUMS" }
                $expected = ($line -split "\s+")[0]
                $actual = (Get-FileHash "$tmp\$archive" -Algorithm SHA256).Hash
                if ($actual -ne $expected.ToUpper()) { throw "Checksum mismatch for $archive" }
                Write-Host "    checksum OK ($actual)"
                New-Item -ItemType Directory $InstallDir -Force | Out-Null
                Expand-Archive "$tmp\$archive" -DestinationPath $InstallDir -Force
            } finally { Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue }
        }
        if (-not $DryRun -and -not (Test-Path $mbx)) {
            $unpacked = Get-ChildItem $InstallDir -Recurse -Filter mbx.exe | Select-Object -First 1
            if (-not $unpacked) { throw "mbx.exe not found in $archive" }
            $mbx = $unpacked.FullName
        }
        if ($dropCargo) {
            Act "Remove the mbx main from cargo install, so that the release is used: cargo uninstall mbx" {
                Run { & $realCargo uninstall mbx }
                if ($LASTEXITCODE -ne 0) { throw "cargo uninstall mbx failed (see above). The release is $mbx, but the old one may come first on your PATH." }
            }
        }
        Add-MbxFolder (Split-Path $mbx)
    }
}

# ---------------------------------------------------------------- 2. Developer Mode
Say "Step 2 of 7: Developer Mode"
if ($NoDevDrive -or $NoSystemChanges) {
    Note "Skipped (-NoDevDrive or test mode)."
} else {
    $key = "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\AppModelUnlock"
    $on = (Get-ItemProperty $key -Name AllowDevelopmentWithoutDevLicense -ErrorAction SilentlyContinue).AllowDevelopmentWithoutDevLicense -eq 1
    if ($on) { Note "Already on." } else {
        Act "Turn on Developer Mode (same as Settings > System > For developers)" {
            if (-not (Test-Path $key)) { New-Item $key -Force | Out-Null }   # -Force on an existing key would empty it
            Set-ItemProperty $key -Name AllowDevelopmentWithoutDevLicense -Value 1 -Type DWord
        }
    }
}

# ---------------------------------------------------------------- 3. Dev Drive
Say "Step 3 of 7: Dev Drive"
$cacheDir = $null
$devDriveGB = 0
if ($NoDevDrive -or $NoSystemChanges) {
    Note "Skipped$(if (-not $config['cache_dir']) { ": the cache stays in mbx's default folder on C:" })."
} elseif ($env:MBX_CACHE_DIR -or ($config["cache_dir"] -and -not $UseOurSettings)) {
    $own = if ($env:MBX_CACHE_DIR) { $env:MBX_CACHE_DIR } else { $config["cache_dir"] }
    if ($env:MBX_CACHE_DIR) { Note "The environment variable MBX_CACHE_DIR sets the cache folder. Remove it first if you want this script to choose one." }
    $vol = if ($own -match '^([A-Za-z]):') { Get-Volume -DriveLetter $Matches[1] -ErrorAction SilentlyContinue }
    if (-not $vol) { Write-Warning "Your cache folder $own is on a drive that is not there right now. Attach it, or run this with -UseOurSettings to choose a new place." }
    elseif ($vol.FileSystem -eq "ReFS") { $devDriveGB = [math]::Floor($vol.Size / 1GB); Note "mbx already uses $own, on a ReFS drive: keeping it." }
    else { Note "mbx already uses ${own}: keeping it. That drive is $($vol.FileSystem), so each clone gets full copies; -UseOurSettings sets up a Dev Drive instead." }
} else {
    if ($notRefs) { Note "Not used: ReFS volume $($notRefs -join ', ') (removable, read-only, or less than 40 GB free)." }
    if ($refs) {
        $cacheDir = "$($refs.DriveLetter):\mbx"
        # Where mbx has been before, most of what is used is its own. Elsewhere it gets a share of what is free.
        $devDriveGB = [math]::Floor($(if (Test-Path $cacheDir) { $refs.Size } else { $refs.SizeRemaining }) / 1GB)
        Note "Using the existing ReFS volume $($refs.DriveLetter): ($([math]::Floor($refs.Size / 1GB)) GB, $([math]::Floor($refs.SizeRemaining / 1GB)) GB free)."
    }
    if (-not $refs -and $why) {
        Write-Warning "No Dev Drive: $why."
        Note "Carrying on without one: mbx still works, but each clone gets full copies instead of shared blocks."
        Note "Free some space (or pass -SizeGB) and run the script again to add the Dev Drive later."
    } elseif (-not $refs) {
        if (-not $VhdFolder) { $VhdFolder = "$($hostVol.DriveLetter):\DevDrive" }
        if (-not $DriveLetter) {
            # Network drives count too, also those that are not connected right now.
            $used = @((Get-PSDrive -PSProvider FileSystem).Name) + @([IO.DriveInfo]::GetDrives() | ForEach-Object { $_.Name.Substring(0, 1) }) +
                @(Get-ChildItem HKCU:\Network -ErrorAction SilentlyContinue | ForEach-Object { $_.PSChildName })
            $DriveLetter = @("R", "M", "X", "Y", "Z", "Q", "P", "O") | Where-Object { $used -notcontains $_ } | Select-Object -First 1
            if (-not $DriveLetter) { throw "No free drive letter; pass -DriveLetter." }
        }
        $DriveLetter = $DriveLetter.TrimEnd(":")
        $vhd = Join-Path $VhdFolder "mbx-devdrive.vhdx"
        $devDriveGB = $SizeGB
        $cacheDir = "${DriveLetter}:\mbx"
        Note "Drive $($hostVol.DriveLetter): has $freeGB GB free: a $SizeGB GB Dev Drive file there, as ${DriveLetter}:."
        Note "The file grows only as the cache fills; $SizeGB GB is its ceiling."
        try {
        Act "Create $vhd ($SizeGB GB, dynamically expanding), format it as a ReFS Dev Drive, mount it as ${DriveLetter}:" {
            New-Item -ItemType Directory $VhdFolder -Force | Out-Null
            if (-not (Test-Path $vhd)) {
                $dp = Join-Path ([IO.Path]::GetTempPath()) "mbx-devdrive-diskpart.txt"
                Set-Content $dp "create vdisk file=`"$vhd`" maximum=$($SizeGB * 1024) type=expandable" -Encoding ASCII
                diskpart /s $dp | Out-Null
                Remove-Item $dp -Force
                if (-not (Test-Path $vhd)) { throw "diskpart could not create $vhd" }
            }
            $disk = Mount-DiskImage -ImagePath $vhd -PassThru | Get-DiskImage | Get-Disk
            if ($disk.PartitionStyle -eq "RAW") { Initialize-Disk -Number $disk.Number -PartitionStyle GPT }
            $part = Get-Partition -DiskNumber $disk.Number -ErrorAction SilentlyContinue | Where-Object { $_.Type -eq "Basic" } | Select-Object -First 1
            if (-not $part) { $part = New-Partition -DiskNumber $disk.Number -UseMaximumSize -DriveLetter $DriveLetter }
            if ((Get-Volume -Partition $part).FileSystem -ne "ReFS") {   # never reformat an existing Dev Drive
                Format-Volume -Partition $part -DevDrive -NewFileSystemLabel "mbx" -Confirm:$false | Out-Null
            }
            fsutil devdrv trust "${DriveLetter}:" | Out-Null
        }
        Act "Register the scheduled task 'Mount mbx Dev Drive' (re-attaches the file at every boot)" {
            $action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -WindowStyle Hidden -Command `"Mount-DiskImage -ImagePath '$vhd' -ErrorAction SilentlyContinue`""
            $trigger = New-ScheduledTaskTrigger -AtStartup
            $principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
            Register-ScheduledTask -TaskName "Mount mbx Dev Drive" -Action $action -Trigger $trigger -Principal $principal -Force | Out-Null
        }
        } catch {
            Write-Warning "Could not set up the Dev Drive: $($_.Exception.Message)"
            Note "Carrying on without one (the cache stays on C:). Run the script again after fixing the problem."
            $cacheDir = $null
            $devDriveGB = 0
        }
    }
}

# ---------------------------------------------------------------- 4. settings
Say "Step 4 of 7: mbx settings ($env:APPDATA\mbx\config.toml)"
$config = Read-MbxConfig   # again: step 1 may have changed it
if ($devDriveGB -gt 0) { $budget = [math]::Max(20, [math]::Floor($devDriveGB * 0.8)) }
else {
    $where = if ($env:MBX_CACHE_DIR) { $env:MBX_CACHE_DIR } elseif ($config["cache_dir"]) { $config["cache_dir"] } else { $env:LOCALAPPDATA }
    $vol = if ($where -match '^([A-Za-z]):') { Get-Volume -DriveLetter $Matches[1] -ErrorAction SilentlyContinue }
    $budget = if ($vol) { [math]::Max(20, [math]::Min(200, [math]::Floor($vol.SizeRemaining / 1GB * 0.3))) } else { 0 }   # 0: leave it to mbx
}
$now = if ($mbx -and (Test-Path $mbx)) { Get-MbxVersion $mbx } else { $latest }
if ($DryRun -and $planned) { $now = $planned }   # preview the version that would be there
$fixed = $buildMain -or $early -or -not $now -or $now -ge [version]"2.6.0"   # has the fix for #1306
if ($switchOff) { Disable-OtherCache $otherCaches }
$settings = [ordered]@{}
if ($cacheDir) { $settings["cache_dir"] = $cacheDir }
if ($now -and $now -lt [version]"2.4.0") { Write-Warning "mbx $now cannot cache Aurora builds: that needs 2.4.0 or later. Update mbx, then run this again." }
elseif (-not $stayOn) { $settings["wrap_existing_wrapper"] = "true" }   # cache inside Aurora's build gate
# Releases before 2.6.0 can restore another clone's build-script output on Windows (#1306), so keep that off there.
# Your own build may have that fix whatever its version number says: only you know, so leave both settings alone there.
$unsure = -not $fixed -and $ownBuild
if ($unsure) { Write-Warning "Your own mbx build: it is safe on Windows only if it has the fix for #1306 (official main from 23 Dec 2026 on, or 2.6.0). If it does not, run this: mbx settings set build_script_execution false" }
elseif (-not $fixed) { $settings["build_script_execution"] = "false" }
if ($budget) { $settings["gc.max_total_size"] = "${budget}GiB" }     # cache + build output budget
$settings["target.max_age"] = "14d"                                  # drop a clone's build output after 14 idle days

if ($FastFirstEdit) {
    $rust = try { "$(Run { & rustc --version })" } catch { "" }
    $rust = if ($rust -match '(\d+\.\d+\.\d+)') { [version]$Matches[1] }
    if (-not $fixed) { Write-Warning "-FastFirstEdit needs mbx main or 2.6.0: not set." }
    elseif (-not $rust -or $rust -lt [version]"1.100.0") { Write-Warning "-FastFirstEdit needs Rust 1.100 or later$(if ($rust) { " (this is $rust)" }): not set." }
    else { $settings["share_workspace_root"] = "true"; $settings["shared_incremental_any_path"] = "true" }
}

# One copy per run, of the settings from before it: none when there were none, or when step 1 already made it.
$script:copied = -not (Test-Path $configFile) -or [bool](Get-ChildItem "$configFile.before-*" -ErrorAction SilentlyContinue | Where-Object { $_.Name -match '\.before-\d{8}-\d{6}$' -and $_.Name -ge "config.toml.before-$startStamp" })
function Set-Mbx($what, [string[]]$arguments) {
    Act "mbx settings $($arguments -join ' ')$what" {
        if (-not $script:copied -and (Test-Path $configFile)) {
            $copy = "$configFile.before-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
            Copy-Item $configFile $copy; $script:copied = $true
            Note "(your settings file was copied to $copy first)"
        }
        Run { & $mbx settings @arguments } | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "mbx settings $($arguments -join ' ') failed" }
    }
}
if (Test-Path "$mbx") {
    if ($bad = Get-ConfigError $mbx) { throw "mbx cannot read ${configFile}: $bad`nFix or rename that file, then run this again." }
}
# Without these, Aurora builds are not cached at all, or a clone can get files that belong to another clone.
$needed = @{
    "wrap_existing_wrapper"  = "without it Aurora builds are not cached at all"
    "build_script_execution" = "mbx $now can mix up files between clones on Windows, #1306"
}
if ($FastFirstEdit) { $needed["share_workspace_root"] = $needed["shared_incremental_any_path"] = "you asked for it with -FastFirstEdit" }
$script:replaced = @()
foreach ($k in $settings.Keys) {
    $v = $settings[$k]; $yours = $config[$k]
    if ($null -eq $yours) { Set-Mbx "" @("set", $k, $v) }
    elseif ($yours -eq $v) { Note "$k = ${v}: already set." }
    elseif ($UseOurSettings -or $needed[$k]) {
        Set-Mbx "   (was $yours$(if ($needed[$k]) { '; ' + $needed[$k] }))" @("set", $k, $v)
        $script:replaced += "${k}: $yours -> $v"
    }
    else { Note "$k = $yours is your own value: keeping it (ours would be $v)." }
}
$size = $config["gc.max_total_size"]
if (-not $UseOurSettings -and $size -match '^\s*([\d.]+)\s*([KMG]?)(i?B)?\s*$' -and [double]$Matches[1] * @{ "" = 1; K = 1KB; M = 1MB; G = 1GB }[$Matches[2]] -lt 18GB) {
    Write-Warning "gc.max_total_size = $size is small for Aurora: mbx may delete builds before you use them again. We suggest 20GiB or more."
}
if ($fixed -and $config["build_script_execution"] -eq "false") {
    # Ours only when there was no mbx, or one older than 2.6.0: on a newer one you set it yourself.
    if ($UseOurSettings -or -not ($found -or $NoSystemChanges) -or ($have -and $have -lt [version]"2.6.0")) { Set-Mbx "   (this mbx has the fix, the workaround is not needed)" @("unset", "build_script_execution") }
    else { Note "build_script_execution = false was only needed before mbx 2.6.0. To cache build scripts again: mbx settings unset build_script_execution" }
}
if (-not $fixed -and -not $unsure -and $config["share_workspace_root"] -eq "true") {
    Set-Mbx "   (was true; $($needed['build_script_execution']))" @("unset", "share_workspace_root")
    $script:replaced += "share_workspace_root: true -> off"
}
# An environment variable (MBX_...) wins over config.toml, so look at what mbx really uses.
if (-not $DryRun -and (Test-Path "$mbx")) {
    foreach ($k in $needed.Keys) {
        if ($settings[$k] -and "$(Run { & $mbx settings get $k })" -ne $settings[$k]) {
            Write-Warning "$k is still not $($settings[$k]): $($needed[$k]). Probably the environment variable MBX_$($k.ToUpper()) sets it. Remove that variable."
        }
    }
}
if ($found) { Note "You used mbx before: run 'mbx clean' once in each existing clone, so no old build-script output stays behind." }

# ---------------------------------------------------------------- 5. hook into cargo
Say "Step 5 of 7: make plain 'cargo' use mbx"
if ($NoSystemChanges) {
    Note "Test mode: not running 'mbx setup'."
} else {
    Act "mbx setup --yes   (installs the Cargo shim)" {
        if (-not (Invoke-MbxSetup $mbx)) { throw "mbx setup failed" }
    }
    $shim = Join-Path $env:LOCALAPPDATA "mbx\bin"
    $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
    if (($userPath -split ";")[0] -ne $shim) {
        Act "Put $shim first on your user PATH (mbx never edits PATH itself)" {
            $rest = ($userPath -split ";" | Where-Object { $_ -and $_ -ne $shim }) -join ";"
            [Environment]::SetEnvironmentVariable("Path", "$shim;$rest", "User")
            Update-SessionPath
        }
    } else { Note "$shim is already first on your user PATH." }
}
if (-not $NoSystemChanges -and -not $DryRun) {
    Update-SessionPath
    $c = Get-Command cargo -ErrorAction SilentlyContinue
    if ($c -and (Split-Path $c.Source) -ne $shim) { Write-Warning "Another cargo comes first on your PATH: $($c.Source). Builds will not use mbx until $shim is before it in the system PATH." }
}
if (-not (Get-Command rustc -ErrorAction SilentlyContinue)) { Note "Rust was not found: install it from https://rustup.rs (mbx caches Cargo builds, it does not install Rust)." }
Act "mbx doctor" { Run { & $mbx doctor } }

# ---------------------------------------------------------------- 6. old build folders
Say "Step 6 of 7: old build folders"
if ($NoSystemChanges) {
    Note "Test mode: skipped."
} elseif (-not $searchOld) {
    Note "$(if ($DryRun) { '[dry run] The setup asks whether to search all disks for them.' } else { 'Not searched.' }) To do only this step, at any time: & ([scriptblock]::Create((irm https://raw.githubusercontent.com/SmurfCat1234/aurora-mbx-build-cache/main/install/windows.ps1))) -OldBuilds ask"
} else {
    try { Invoke-OldBuilds "ask" "" $mbx ([bool](Test-Path "$mbx")) $settings }
    catch { Write-Warning "Old build folders: $($_.Exception.Message) The rest of the setup goes on." }
}

# ---------------------------------------------------------------- 7. automatic updates
Say "Step 7 of 7: automatic updates"
$canUpdate = -not $ownBuild -and $mbx -and (Get-MbxOrigin $mbx) -eq "script"
if ($NoSystemChanges) {
    Note "Test mode: skipped."
} elseif ($KeepVersion) {
    if ($task) { Remove-UpdateTask "Remove the scheduled task '$taskName', because you want to keep this version" }
    Note "Off (-KeepVersion)."
} elseif (-not $wantUpdates -and -not $task) {
    Note "Off. Run this script again whenever you want to update, or add -AutoUpdate."
} elseif (-not $canUpdate) {
    if ($task) { Remove-UpdateTask "Remove the scheduled task '$taskName': it would switch cargo back to another mbx" }
    Write-Warning "Automatic updates only work for the mbx that this script installs. Your mbx came from somewhere else ($mbx): update it there, or run this script again."
} else {
    Act "$(if ($task) { 'Refresh' } else { 'Add' }) the scheduled task '$taskName': once a day, new official releases that are at least 3 days old" {
        Write-Updater
        $run = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$updater`" -Exe `"$mbx`" -WaitMinutes 60"
        $when = New-ScheduledTaskTrigger -Daily -At "12:30" -RandomDelay (New-TimeSpan -Hours 1)
        $who = New-ScheduledTaskPrincipal -UserId ([Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
        $rules = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 2)
        try { Register-ScheduledTask -TaskName $taskName -Action $run -Trigger $when -Principal $who -Settings $rules -Force -ErrorAction Stop | Out-Null }
        catch { Write-Warning "The scheduled task could not be saved: $($_.Exception.Message) Run this script once in PowerShell as administrator. mbx itself is ready." }
    }
    if ($buildMain -or $early) { Note "It only installs official releases: mbx main is replaced by the next release with a higher version. To get the newest main, run this command again." }
    Note "What it did: $setupDir\update.log. To turn it off: run this script with -NoAutoUpdate."
}

if ($script:replaced -and -not $DryRun) {
    Say "Settings of yours that were changed: $($script:replaced -join '; ')"
    Note "Your old settings file was copied first. To put it back: run this script with -RestoreSettings."
}
if (-not $DryRun -and $buildMain -and ($blocked = Get-BlockedFile $mbx)) {
    throw "mbx was installed, but now $blocked is gone or cannot be opened. $blockedText. Run it with -Release now: until then plain cargo may not work."
}
if ($stayOn) {
    Write-Warning "mbx is installed, but it caches nothing until $otherName is switched off:"
    $stayOn | ForEach-Object { Note $_ }
}
if ($buildMain) { Note "If Windows Security blocks mbx later, leave it blocked and run this script again with -Release." }
Say "Done. Open a NEW terminal and build as usual (cargo build, or Aurora's scripts)."
Note "After a build: 'mbx stats' and 'mbx explain --last' show what came from the cache."

} finally {
    $ErrorActionPreference = $script:oldPreference
}
