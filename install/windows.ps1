<#
Set up the mbx (Mr Boxington) Rust build cache on Windows 11, as described in the report
"Faster Rust builds for Aurora Viewer with mbx":
https://smurfcat1234.github.io/aurora-mbx-build-cache/#7-install-and-use

Run it in PowerShell opened AS ADMINISTRATOR (Developer Mode and the Dev Drive need it):

    irm https://raw.githubusercontent.com/SmurfCat1234/aurora-mbx-build-cache/main/install/windows.ps1 | iex

With options (see the param block below), for example a preview that changes nothing:

    & ([scriptblock]::Create((irm https://raw.githubusercontent.com/SmurfCat1234/aurora-mbx-build-cache/main/install/windows.ps1))) -DryRun

What it does. Every step checks first and is skipped when it is already done:
  1. Installs mbx: the official release from GitHub (SHA-256 checked against the release's
     SHA256SUMS) into %LOCALAPPDATA%\Programs\mbx. If this script installed an older release
     there before, it is updated. With -WithFixes it builds the official mbx main branch with
     cargo instead, at a fixed commit that has the unreleased fixes for #1306, #1307 and #1333.
  2. Turns on Developer Mode, so mbx can link each project's `target` folder to the Dev Drive.
  3. Creates a Dev Drive: a dynamically expanding VHDX (it takes space only as it fills),
     formatted ReFS, on the drive with the most free space, sized from that free space
     (half of it, 64 to 400 GB), plus a scheduled task that re-attaches it at every boot.
     An existing ReFS volume (Dev Drive) is used instead when there is one. If a Dev Drive
     cannot be made (old Windows, too little space), it warns and carries on without one.
  4. Writes mbx settings with `mbx settings set`: cache on the Dev Drive, cache inside a
     project's own rustc wrapper (Aurora's build gate), a size budget (80 % of the Dev Drive),
     and the Windows workaround for mbx #1306 (build scripts not cached; not needed with -WithFixes).
  5. Runs `mbx setup` and puts its Cargo shim first on your user PATH, so plain `cargo` goes
     through mbx, then `mbx doctor`.

It deletes nothing and touches nothing in your projects. Undo: run `mbx setup --uninstall`,
remove %LOCALAPPDATA%\mbx\bin and the mbx folder from your user PATH, and delete
%APPDATA%\mbx\config.toml. ONLY if this script created the Dev Drive: delete the task
"Mount mbx Dev Drive", detach the drive in Settings > System > Storage > Disks & volumes, and
delete mbx-devdrive.vhdx. If you already had a Dev Drive, keep it and delete only its mbx folder.
#>
[CmdletBinding()]
param(
    # Build official mbx main (a fixed commit with the unreleased Windows fixes) instead of using the release.
    [switch]$WithFixes,
    # Only print what would be done.
    [switch]$DryRun,
    # Maximum size of a new Dev Drive in GB. 0 = automatic (half the free space, 64 to 400 GB).
    [int]$SizeGB = 0,
    # Folder for a new Dev Drive file. Default: <drive with the most free space>:\DevDrive
    [string]$VhdFolder = "",
    # Drive letter for a new Dev Drive. Default: the first free one of R M X Y Z Q P O.
    [string]$DriveLetter = "",
    # Skip Developer Mode and the Dev Drive: the cache stays on C: (works, but every clone gets full copies).
    [switch]$NoDevDrive,
    # Where the release build of mbx goes.
    [string]$InstallDir = "$env:LOCALAPPDATA\Programs\mbx",
    # Test mode: install mbx to -InstallDir and write settings, but leave PATH, Developer Mode,
    # the Dev Drive and `mbx setup` alone.
    [switch]$NoSystemChanges
)

$script:oldPreference = $ErrorActionPreference
$ErrorActionPreference = "Stop"
try {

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

$source = "https://github.com/jdx/mr-boxington"
$fixRev = "a325ec1167e9d973e37fe70a087d1fe9eaf67237"   # official main, 23 Dec 2026: has #1320, #1327, #1333
$release = "https://github.com/jdx/mr-boxington/releases/latest/download"
$needAdmin = -not ($NoDevDrive -or $NoSystemChanges)
if ($needAdmin -and -not $DryRun -and -not (Test-Admin)) {
    throw "Please run PowerShell as Administrator (right-click > Run as administrator) for Developer Mode and the Dev Drive, or add -NoDevDrive."
}
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

# ---------------------------------------------------------------- 1. mbx itself
Say "Step 1 of 5: install mbx"
$mbx = $null
if ($WithFixes) {
    $cargo = Get-Command cargo -ErrorAction SilentlyContinue
    if (-not $cargo) { throw "-WithFixes builds mbx with cargo, and cargo was not found. Install Rust from https://rustup.rs first." }
    $cargoHome = if ($env:CARGO_HOME) { $env:CARGO_HOME } else { Join-Path $env:USERPROFILE ".cargo" }
    $mbx = Join-Path $cargoHome "bin\mbx.exe"
    # Not through the mbx shim: it would hold the mbx.exe that is being replaced.
    $realCargo = Join-Path $cargoHome "bin\cargo.exe"
    if (-not (Test-Path $realCargo)) { $realCargo = $cargo.Source }
    Note "Official mbx main at commit $($fixRev.Substring(0, 8)): not a release yet, and not timed with Aurora."
    Act "cargo install --git $source --rev $fixRev mbx --locked   (several minutes)" {
        $env:MBX_REQUIRE_BUILD_SCRIPT_LAUNCHER = "1"   # stop if the Windows helper cannot be built in
        try { & $realCargo install --git $source --rev $fixRev mbx --locked } finally { Remove-Item Env:MBX_REQUIRE_BUILD_SCRIPT_LAUNCHER }
        if ($LASTEXITCODE -ne 0) { throw "cargo install failed (exit $LASTEXITCODE)" }
    }
    $first = Get-Command mbx -ErrorAction SilentlyContinue
    if ($first -and $first.Source -ne $mbx) {
        $why = "Another mbx comes first on your PATH: $($first.Source). Cargo would use that one, without the fixes. Remove it (for example: scoop uninstall mr-boxington) or put $(Split-Path $mbx) before it, then run this again."
        if ($DryRun) { Write-Warning $why } else { throw $why }
    }
} else {
    $existing = Get-Command mbx -ErrorAction SilentlyContinue
    $keep = $false
    if ($existing -and -not $NoSystemChanges) {
        $mbx = $existing.Source
        $have = "$(& $mbx --version)" -replace "^\D*([\d.]+).*$", '$1'
        $latest = $null
        try { $latest = (Invoke-RestMethod "https://api.github.com/repos/jdx/mr-boxington/releases/latest" -UseBasicParsing).tag_name.TrimStart("v") } catch { }
        $old = $latest -and ([version]$latest -gt [version]$have)
        $keep = -not ($old -and (Split-Path $mbx) -eq $InstallDir)
        if ($keep) { Note "Already installed: $mbx ($have). Skipping the download." }
        else { Note "Updating mbx $have to $latest." }
        if ($old -and $keep) { Note "mbx $latest is out: update it the way you installed it (scoop update mr-boxington; or with Cargo, not through the mbx shim: & `"$env:USERPROFILE\.cargo\bin\cargo.exe`" install mbx --locked)." }
    }
    if (-not $keep) {
        $arch = if ($env:PROCESSOR_ARCHITECTURE -eq "ARM64") { "aarch64" } else { "x86_64" }
        $archive = "mbx-$arch-pc-windows-msvc.zip"
        $mbx = Join-Path $InstallDir "mbx.exe"
        Act "Download $archive from the latest official release, check its SHA-256, unpack to $InstallDir" {
            $tmp = Join-Path ([IO.Path]::GetTempPath()) ("mbx-setup-" + [guid]::NewGuid())
            New-Item -ItemType Directory $tmp | Out-Null
            try {
                Invoke-WebRequest "$release/$archive" -OutFile "$tmp\$archive" -UseBasicParsing
                Invoke-WebRequest "$release/SHA256SUMS" -OutFile "$tmp\SHA256SUMS" -UseBasicParsing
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
            $found = Get-ChildItem $InstallDir -Recurse -Filter mbx.exe | Select-Object -First 1
            if (-not $found) { throw "mbx.exe not found in $archive" }
            $mbx = $found.FullName
        }
        $dir = Split-Path $mbx
        $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
        if ($NoSystemChanges) {
            Note "Test mode: not adding $dir to PATH."
        } elseif (($userPath -split ";") -notcontains $dir) {
            Act "Add $dir to your user PATH" {
                [Environment]::SetEnvironmentVariable("Path", ($userPath.TrimEnd(";") + ";" + $dir), "User")
                Update-SessionPath
            }
        }
    }
}

# ---------------------------------------------------------------- 2. Developer Mode
Say "Step 2 of 5: Developer Mode"
if ($NoDevDrive -or $NoSystemChanges) {
    Note "Skipped (-NoDevDrive or test mode)."
} else {
    $key = "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\AppModelUnlock"
    $on = (Get-ItemProperty $key -Name AllowDevelopmentWithoutDevLicense -ErrorAction SilentlyContinue).AllowDevelopmentWithoutDevLicense -eq 1
    if ($on) { Note "Already on." } else {
        Act "Turn on Developer Mode (same as Settings > System > For developers)" {
            New-Item $key -Force | Out-Null
            Set-ItemProperty $key -Name AllowDevelopmentWithoutDevLicense -Value 1 -Type DWord
        }
    }
}

# ---------------------------------------------------------------- 3. Dev Drive
Say "Step 3 of 5: Dev Drive"
$cacheDir = $null
$devDriveGB = 0
if ($NoDevDrive -or $NoSystemChanges) {
    Note "Skipped: the cache stays in mbx's default folder on C:."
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
Say "Step 4 of 5: mbx settings ($env:APPDATA\mbx\config.toml)"
if ($devDriveGB -gt 0) { $budget = [math]::Max(20, [math]::Floor($devDriveGB * 0.8)) }
else {
    $cFree = [math]::Floor((Get-Volume -DriveLetter ($env:LOCALAPPDATA.Substring(0, 1))).SizeRemaining / 1GB)
    $budget = [math]::Max(20, [math]::Min(200, [math]::Floor($cFree * 0.3)))
}
$settings = [ordered]@{}
if ($cacheDir) { $settings["cache_dir"] = $cacheDir }
$settings["wrap_existing_wrapper"] = "true"                          # cache inside Aurora's build gate
# Releases before 2.6.0 can restore another clone's build-script output on Windows (#1306), so keep that off there.
$now = if (Test-Path $mbx) { "$(& $mbx --version)" -replace "^\D*([\d.]+).*$", '$1' } else { "0.0" }
$settings["build_script_execution"] = if ($WithFixes -or [version]$now -ge [version]"2.6.0") { "true" } else { "false" }
$settings["gc.max_total_size"] = "${budget}GiB"                      # cache + build output budget
$settings["target.max_age"] = "14d"                                  # drop a clone's build output after 14 idle days
# Run again later (for example to update): keep a cache folder, budget and age that are already set.
$config = "$(Get-Content "$env:APPDATA\mbx\config.toml" -Raw -ErrorAction SilentlyContinue)"
foreach ($k in "cache_dir", "gc.max_total_size", "target.max_age") {
    if ($settings.Contains($k) -and $config -match ("(?m)^\s*(\w+\.)?" + ($k -split "\.")[-1] + "\s*=")) { $settings.Remove($k); Note "$k is already set: keeping it." }
}
foreach ($k in $settings.Keys) {
    $v = $settings[$k]
    Act "mbx settings set $k $v" {
        & $mbx settings set $k $v | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "mbx settings set $k failed" }
    }
}
Note "Used mbx on this PC before? Run 'mbx clean' once in each existing clone, so no old build-script output stays behind."

# ---------------------------------------------------------------- 5. hook into cargo
Say "Step 5 of 5: make plain 'cargo' use mbx"
if ($NoSystemChanges) {
    Note "Test mode: not running 'mbx setup'."
} else {
    Act "mbx setup --yes   (installs the Cargo shim)" {
        & $mbx setup --yes
        if ($LASTEXITCODE -ne 0) { throw "mbx setup failed" }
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
Act "mbx doctor" { & $mbx doctor }

Say "Done. Open a NEW terminal and build as usual (cargo build, or Aurora's scripts)."
Note "After a build: 'mbx stats' and 'mbx explain --last' show what came from the cache."

} finally {
    $ErrorActionPreference = $script:oldPreference
}
