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
  1. mbx itself. Until mbx 2.6.0 is released, it builds the newest commit of the official mbx main
     branch with cargo (needs Rust, takes several minutes) and says which commit it installed,
     because the newest release, 2.5.1, does not have the fixes that Aurora on Windows needs. It is
     built and tried in a folder of its own first; only when it works does it replace an mbx that
     this script or `cargo install` put there earlier. From 2.6.0 on, or with -Release now, it takes
     the official release instead, checked against the release's SHA256SUMS. Both go into
     %LOCALAPPDATA%\Programs\mbx. Your own build, a newer mbx, or one from mise or WinGet is left
     alone; one from Scoop is only updated through Scoop. -KeepVersion keeps the mbx you have.
  2. Turns on Developer Mode, so mbx can link each project's `target` folder to the Dev Drive.
  3. Creates a Dev Drive: a dynamically expanding VHDX (it takes space only as it fills),
     formatted ReFS, on the drive with the most free space, sized from that free space
     (half of it, 64 to 400 GB), plus a scheduled task that re-attaches it at every boot.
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
  6. Automatic updates, only if you say yes (it asks; -AutoUpdate says yes in advance,
     -NoAutoUpdate only turns them off): a daily task for your user that installs new official mbx releases once they are
     3 days old. It runs a small script stored on this PC, never code from the report's repository.
     It does nothing while a build runs, checks the SHA-256, never jumps to a new major version,
     and goes back to the old mbx when the new one does not work.

It deletes nothing and touches nothing in your projects. Undo: if you
turned automatic updates on, run this script with -NoAutoUpdate (it then only turns them off); `mbx setup --uninstall`,
remove %LOCALAPPDATA%\mbx\bin and the mbx folder from your user PATH, and delete
%APPDATA%\mbx\config.toml. ONLY if this script created the Dev Drive: delete the task
"Mount mbx Dev Drive", detach the drive in Settings > System > Storage > Disks & volumes, and
delete mbx-devdrive.vhdx. If you already had a Dev Drive, keep it and delete only its mbx folder.
#>
[CmdletBinding()]
param(
    # Take the newest official release, even while it is older than 2.6.0 (no Rust needed).
    [switch]$Release,
    # Build the newest official mbx main, also when 2.6.0 or later is released.
    [switch]$WithFixes,
    # Only print what would be done.
    [switch]$DryRun,
    # Maximum size of a new Dev Drive in GB. 0 = automatic (half the free space, 64 to 400 GB).
    [int]$SizeGB = 0,
    # Folder for a new Dev Drive file. Default: <drive with the most free space>:\DevDrive
    [string]$VhdFolder = "",
    # Drive letter for a new Dev Drive. Default: the first free one of R M X Y Z Q P O.
    [string]$DriveLetter = "",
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
if ($NoAutoUpdate) {
    if ($task) { Remove-UpdateTask "Remove the scheduled task '$taskName'" }
    Say "Automatic updates are off. Nothing else was changed."
    return
}
if ($RestoreSettings) {
    $copy = Get-ChildItem "$configFile.before-*" -ErrorAction SilentlyContinue | Sort-Object Name | Select-Object -Last 1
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

# The updater. Step 1 uses it to update an mbx that this script installed; the daily task of step 6 runs the same file.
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
    # A build of mbx main that the setup script made waits for the release with its fixes, 2.6.0.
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
        Where-Object { if ($isMain) { $AnyRelease -or ($_ -ge [version]"2.6.0" -and $_ -ge $have) } else { $_ -gt $have } } | Sort-Object -Descending)
    $new = $newer | Where-Object { $AllowMajor -or $_.Major -eq $have.Major } | Select-Object -First 1
    if ($newer -and $newer[0].Major -ne $have.Major -and -not $AllowMajor) {
        Log "mbx $($newer[0]) is a new major version: not installed automatically. Run the setup script again to take it."
    }
    if (-not $new) { Log $(if ($isMain) { "This is a build of mbx main: waiting for the release of mbx 2.6.0 or later." } else { "mbx $have is up to date." }); exit 0 }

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
    Move-Item $Exe $previous -Force
    try {
        Move-Item "$Exe.new" $Exe
        Run { & $Exe settings ls } | Out-Null      # an unknown or renamed setting in config.toml is an error in mbx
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
        if (Test-Path $Exe) { Move-Item $Exe "$Exe.failed-$([guid]::NewGuid())" -Force }
        Move-Item $previous $Exe -Force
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

# mbx main or the release? Main until 2.6.0 is out, unless you asked for something else or have an mbx that is not ours to replace.
$buildMain = [bool]$WithFixes; $hint = ""
if (-not ($WithFixes -or $Release -or $NoSystemChanges) -and -not ($latest -and $latest -ge [version]"2.6.0")) {
    if (-not $found) { $buildMain = $true }
    elseif ($KeepVersion -or -not $latest -or ($have -and $have -gt $latest -and -not $early)) { }   # step 1 says why it stays
    elseif ($origin -eq "script") {
        if ($have -and -not $early -and -not $DryRun) {
            Write-Updater
            Run { & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $updater -Exe $found[0] -CheckOnly }
            if ($LASTEXITCODE -eq 3) { $ownBuild = $true }
            elseif ($LASTEXITCODE -ne 0) { throw "Could not check whether your mbx $have is an official release (see the line above). Nothing was changed; run this again." }
        }
        if ($have -and -not $early -and $DryRun) { Note "(If that mbx turns out to be your own build, it stays; a preview does not check that.)" }
        $buildMain = -not $ownBuild
    } elseif ($origin -eq "cargo") { $buildMain = [bool]($entry -and ($early -or $entry -notmatch '\(')) }
    else { $hint = "This mbx is $($names[$origin]), so it is not replaced by the newest mbx main, which has fixes that Aurora on Windows needs. To get that: remove this one$(if ($origin -eq 'scoop') { ' (scoop uninstall mr-boxington)' }), then run this script again." }
}
if ($buildMain -and -not (Get-RealCargo)) {
    $why = "Rust was not found, and until mbx 2.6.0 is released this script builds mbx from source. Install Rust from https://rustup.rs (it also offers the Visual Studio C++ build tools, which are needed too), open a new terminal and run this again. Without Rust: add -Release to take mbx $latest, which does not have the newest fixes."
    if ($DryRun) { Write-Warning $why } else { throw $why }
}

$wantUpdates = [bool]$AutoUpdate
if (-not ($AutoUpdate -or $KeepVersion -or $task -or $WithFixes -or $DryRun -or $NoSystemChanges -or $env:CI) -and (-not $found -or ($origin -eq "script" -and -not $ownBuild) -or ($buildMain -and $origin -eq "cargo"))) {
    try { $wantUpdates = (Read-Host "    Keep mbx up to date automatically? Once a day, official releases only (from 2.6.0 on), 3 days after they come out [Y/n]") -notmatch '^\s*n' }
    catch { Note "No answer possible here: automatic updates stay off (-AutoUpdate turns them on)." }
}

# ---------------------------------------------------------------- 1. mbx itself
Say "Step 1 of 6: mbx itself"
$mbx = $null
if ($buildMain) {
    $realCargo = Get-RealCargo
    $mbx = if ($origin -eq "script") { $found[0] } else { $ownExe }
    # Another mbx that comes earlier on PATH would be used instead of the new one. Look before the long build.
    $dirs = @($env:Path -split ";" | ForEach-Object { $_.TrimEnd("\").ToLower() })
    $place = $dirs.IndexOf((Split-Path $mbx).ToLower())
    $ahead = @($found | Where-Object { $_ -ne $mbx -and ($place -lt 0 -or $dirs.IndexOf((Split-Path $_).ToLower()) -lt $place) })
    $fromCargo = @($ahead | Where-Object { (Get-MbxOrigin $_) -eq "cargo" -and $entry -and ($entry -notmatch '\(' -or $entry -match $cargoMain) })
    foreach ($other in $ahead | Where-Object { $fromCargo -notcontains $_ }) {
        $why = "Another mbx comes first on your PATH: $other. Cargo would use that one, without the fixes. Remove it (for example: scoop uninstall mr-boxington) or put $(Split-Path $mbx) before it, then run this again."
        if ($DryRun) { Write-Warning $why } else { throw $why }
    }
    Note "The newest commit of the official mbx main branch: not a release yet, so it can have new problems."
    $root = Join-Path $setupDir "main"   # cargo builds into this folder; nothing of yours is touched until it works
    Act "Build it: cargo install --git $source --branch main mbx --locked   (several minutes the first time)" {
        $fresh = Join-Path $root "bin\mbx.exe"
        if ((Test-Path $root) -and -not (Get-MbxVersion $fresh)) { Remove-Item $root -Recurse -Force }   # damaged: cargo would call it up to date
        $env:MBX_REQUIRE_BUILD_SCRIPT_LAUNCHER = "1"   # stop if the Windows helper cannot be built in
        try { Run { & $realCargo install --root $root --git $source --branch main mbx --locked } } finally { Remove-Item Env:MBX_REQUIRE_BUILD_SCRIPT_LAUNCHER }
        $kept = if ($found) { "Nothing was changed: you still have the mbx from before." } else { "Nothing was changed. With -Release this script installs the newest release instead." }
        if ($LASTEXITCODE -ne 0) { throw "The build of mbx main failed (exit $LASTEXITCODE; see above). $kept" }
        if (-not (Get-MbxVersion $fresh)) { throw "The new mbx main is missing or does not start. $blockedText. $kept" }
        Run { & $fresh settings ls } | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "The new mbx main cannot read your settings file $configFile (see the message above). Fix or rename that file and run this again. $kept" }
        $commit = if ("$(Run { & $realCargo install --root $root --list } | Where-Object { $_ -match '^mbx v' })" -match '#([0-9a-f]{7,40})\)') { $Matches[1] }
        $hash = (Get-FileHash $fresh).Hash
        if ((Test-Path $mbx) -and (Get-FileHash $mbx).Hash -eq $hash) { Note "You already have the newest commit, ${commit}." }
        else {
            New-Item -ItemType Directory (Split-Path $mbx) -Force | Out-Null
            Remove-Item "$mbx.failed-*", "$mbx.new" -Force -ErrorAction SilentlyContinue
            Copy-Item $fresh "$mbx.new"
            $keep = if ($origin -eq "script") { "$mbx.previous" } else { "$mbx.before-$startStamp" }   # not used until now: may be yours
            $old = if (Test-Path $mbx) { Move-Item $mbx $keep -Force; $keep }
            try {
                Move-Item "$mbx.new" $mbx
                if (-not $NoSystemChanges -and -not (Invoke-MbxSetup $mbx)) { throw "mbx setup failed" }
                Note "Watching for half a minute whether a virus scanner blocks the new mbx..."
                foreach ($i in 1..4) {
                    if ($blocked = Get-BlockedFile $mbx) { throw "$blocked is gone or cannot be opened. $blockedText" }
                    if ($i -lt 4) { Start-Sleep -Seconds 10 }
                }
            } catch {
                $what = $_.Exception.Message
                if (Test-Path $mbx) { Move-Item $mbx "$mbx.failed-$([guid]::NewGuid())" -Force -ErrorAction SilentlyContinue }   # a running file can be renamed, not deleted
                Remove-Item "$mbx.new" -Force -ErrorAction SilentlyContinue
                if ($old) { Move-Item $old $mbx -Force }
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
        } elseif ($early -and $origin -eq "script" -and ($Release -or $have -le $latest)) {
            $planned = $latest; $early = $false
            Act "Change mbx main to the release $latest (keeps the old one as mbx.exe.previous)" {
                Write-Updater
                Run { & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $updater -Exe $mbx -MinAgeDays 0 -AllowMajor -AnyRelease }
                if ($LASTEXITCODE -eq 2) { throw "A build (cargo, rustc or mbx) is running. Let it finish, or close 'mbx tui', and run this again." }
                if ($LASTEXITCODE -ne 0) { throw "That failed; you still have mbx main. The reason is in the line above." }
            }
        } elseif ($early -and $origin -eq "cargo" -and $Release) {   # the ready-made download, not another build on this PC
            $early = $false; $install = $true; $dropCargo = $true
        } elseif ($have -gt $latest) { Note "Keeping mbx ${have}: it is newer than the newest release ($latest)."
        } elseif ($ownBuild) { Note "Keeping mbx ${have}: it is not an official build (your own?). To use the newest mbx main instead: add -WithFixes."
        } elseif ($have -eq $latest -and -not ($early -and $Release)) { Note "mbx $have is the newest release: nothing to install."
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
Say "Step 2 of 6: Developer Mode"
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
Say "Step 3 of 6: Dev Drive"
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
    $refs = Get-Volume | Where-Object { $_.FileSystem -eq "ReFS" -and $_.DriveLetter } | Sort-Object SizeRemaining -Descending | Select-Object -First 1
    if ($refs) {
        $cacheDir = "$($refs.DriveLetter):\mbx"
        $devDriveGB = [math]::Floor($refs.Size / 1GB)
        Note "Using the existing ReFS volume $($refs.DriveLetter): ($devDriveGB GB, $([math]::Floor($refs.SizeRemaining / 1GB)) GB free)."
    } else {
        $hostVol = Get-Volume | Where-Object { $_.DriveType -eq "Fixed" -and $_.FileSystem -eq "NTFS" -and $_.DriveLetter } |
            Sort-Object SizeRemaining -Descending | Select-Object -First 1
        $freeGB = if ($hostVol) { [math]::Floor($hostVol.SizeRemaining / 1GB) } else { 0 }
        if ($SizeGB -le 0) {
            $SizeGB = [math]::Max(64, [math]::Min(400, [math]::Floor($freeGB / 2 / 10) * 10))
        }
        $why = $null
        if (-not (Get-Command Format-Volume).Parameters.ContainsKey("DevDrive")) {
            $why = "this Windows cannot make Dev Drives (it needs Windows 11 22H2 or later)"
        } elseif (-not $hostVol) {
            $why = "no fixed NTFS drive was found for the Dev Drive file"
        } elseif ($SizeGB -gt $freeGB - 20) {
            $why = "drive $($hostVol.DriveLetter): has only $freeGB GB free, and a $SizeGB GB Dev Drive needs $($SizeGB + 20) GB"
        }
    }
    if (-not $refs -and $why) {
        Write-Warning "No Dev Drive: $why."
        Note "Carrying on without one: mbx still works, but each clone gets full copies instead of shared blocks."
        Note "Free some space (or pass -SizeGB) and run the script again to add the Dev Drive later."
    } elseif (-not $refs) {
        if (-not $VhdFolder) { $VhdFolder = "$($hostVol.DriveLetter):\DevDrive" }
        if (-not $DriveLetter) {
            $used = (Get-PSDrive -PSProvider FileSystem).Name
            $DriveLetter = @("R", "M", "X", "Y", "Z", "Q", "P", "O") | Where-Object { $used -notcontains $_ } | Select-Object -First 1
            if (-not $DriveLetter) { throw "No free drive letter; pass -DriveLetter." }
        }
        $DriveLetter = $DriveLetter.TrimEnd(":")
        $vhd = Join-Path $VhdFolder "mbx-devdrive.vhdx"
        $devDriveGB = $SizeGB
        $cacheDir = "${DriveLetter}:\mbx"
        Note "Drive $($hostVol.DriveLetter): has the most free space ($freeGB GB): a $SizeGB GB Dev Drive file there, as ${DriveLetter}:."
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
Say "Step 4 of 6: mbx settings ($env:APPDATA\mbx\config.toml)"
$config = Read-MbxConfig   # again: step 1 may have changed it
if ($devDriveGB -gt 0) { $budget = [math]::Max(20, [math]::Floor($devDriveGB * 0.8)) }
else {
    $where = if ($env:MBX_CACHE_DIR) { $env:MBX_CACHE_DIR } elseif ($config["cache_dir"]) { $config["cache_dir"] } else { $env:LOCALAPPDATA }
    $vol = if ($where -match '^([A-Za-z]):') { Get-Volume -DriveLetter $Matches[1] -ErrorAction SilentlyContinue }
    $budget = if ($vol) { [math]::Max(20, [math]::Min(200, [math]::Floor($vol.SizeRemaining / 1GB * 0.3))) } else { 0 }   # 0: leave it to mbx
}
$now = if ($mbx -and (Test-Path $mbx)) { Get-MbxVersion $mbx } else { $latest }
if ($DryRun -and $planned) { $now = $planned }   # preview the version that would be there
$fixed = $buildMain -or $early -or ($now -and $now -ge [version]"2.6.0")   # has the fix for #1306
$settings = [ordered]@{}
if ($cacheDir) { $settings["cache_dir"] = $cacheDir }
if ($now -and $now -lt [version]"2.4.0") { Write-Warning "mbx $now cannot cache Aurora builds: that needs 2.4.0 or later. Update mbx, then run this again." }
else { $settings["wrap_existing_wrapper"] = "true" }                 # cache inside Aurora's build gate
# Releases before 2.6.0 can restore another clone's build-script output on Windows (#1306), so keep that off there.
if (-not $fixed) { $settings["build_script_execution"] = "false" }
if ($budget) { $settings["gc.max_total_size"] = "${budget}GiB" }     # cache + build output budget
$settings["target.max_age"] = "14d"                                  # drop a clone's build output after 14 idle days

# One copy per run, of the settings from before it: none when there were none, or when step 1 already made it.
$script:copied = -not (Test-Path $configFile) -or [bool](Get-ChildItem "$configFile.before-*" -ErrorAction SilentlyContinue | Where-Object { $_.Name -ge "config.toml.before-$startStamp" })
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
    Run { & $mbx settings ls } | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "mbx cannot read $configFile (see the message above). Fix or rename that file, then run this again." }
}
# Without these, Aurora builds are not cached at all, or a clone can get files that belong to another clone.
$needed = @{
    "wrap_existing_wrapper"  = "without it Aurora builds are not cached at all"
    "build_script_execution" = "mbx $now can mix up files between clones on Windows, #1306"
}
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
    if ($UseOurSettings -or ($buildMain -and -not $early) -or ($have -and $have -lt [version]"2.6.0")) { Set-Mbx "   (this mbx has the fix, the workaround is not needed)" @("unset", "build_script_execution") }
    else { Note "build_script_execution = false was only needed before mbx 2.6.0. To cache build scripts again: mbx settings unset build_script_execution" }
}
if (-not $fixed -and $config["share_workspace_root"] -eq "true") {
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
Say "Step 5 of 6: make plain 'cargo' use mbx"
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

# ---------------------------------------------------------------- 6. automatic updates
Say "Step 6 of 6: automatic updates"
$canUpdate = -not $WithFixes -and -not $ownBuild -and $mbx -and (Get-MbxOrigin $mbx) -eq "script"
if ($NoSystemChanges) {
    Note "Test mode: skipped."
} elseif ($KeepVersion) {
    if ($task) { Remove-UpdateTask "Remove the scheduled task '$taskName', because you want to keep this version" }
    Note "Off (-KeepVersion)."
} elseif (-not $wantUpdates -and -not $task) {
    Note "Off. Run this script again whenever you want to update, or add -AutoUpdate."
} elseif (-not $canUpdate) {
    if ($task) { Remove-UpdateTask "Remove the scheduled task '$taskName': it would switch cargo back to another mbx" }
    Write-Warning "Automatic updates only work for the release that this script installs. $(if ($WithFixes) { 'With -WithFixes you stay on mbx main: run this again to update it.' } else { "Your mbx came from somewhere else ($mbx): update it there, or run this script again." })"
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
    if ($buildMain -or $early) { Note "It leaves mbx main alone until mbx 2.6.0 is released, and then installs that release." }
    Note "What it did: $setupDir\update.log. To turn it off: run this script with -NoAutoUpdate."
}

if ($script:replaced -and -not $DryRun) {
    Say "Settings of yours that were changed: $($script:replaced -join '; ')"
    Note "Your old settings file was copied first. To put it back: run this script with -RestoreSettings."
}
if (-not $DryRun -and $buildMain -and ($blocked = Get-BlockedFile $mbx)) {
    throw "mbx was installed, but now $blocked is gone or cannot be opened. $blockedText. Run it with -Release now: until then plain cargo may not work."
}
Say "Done. Open a NEW terminal and build as usual (cargo build, or Aurora's scripts)."
Note "After a build: 'mbx stats' and 'mbx explain --last' show what came from the cache."

} finally {
    $ErrorActionPreference = $script:oldPreference
}
