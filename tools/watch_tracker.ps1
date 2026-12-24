# Fallback for update-data.yml's cron (GitHub skips most */15 schedules): run from the
# Windows Task Scheduler every 20 minutes. Compares the tracker's HEAD with the commit the
# site last processed (data/tracker_head.txt on GitHub) and, if the tracker moved and no
# update is already queued or running, dispatches update-data.yml. Needs git + an authed gh.
# First it keeps the local copy current: a clean main behind GitHub is pulled (fast-forward
# only) and dist/ rebuilt, so localhost:8791 shows the bot's data (owner 2026-12-12).
#
#   register:  powershell -ExecutionPolicy Bypass -File tools\watch_tracker.ps1 -Register
#   remove:    Unregister-ScheduledTask -TaskName CyclopeanTrackerWatch -Confirm:$false
#   local part only (no GitHub dispatch): -LocalOnly
param([switch]$Register, [switch]$LocalOnly)

$ErrorActionPreference = 'Stop'
$Tracker = 'https://github.com/SteamTracking/GameTracking-Deadlock.git'
$Repo = 'sikleq/Cyclopean'
$TaskName = 'CyclopeanTrackerWatch'
$LogDir = Join-Path $env:LOCALAPPDATA 'cyclopean'
$Log = Join-Path $LogDir 'watch_tracker.log'
. (Join-Path $PSScriptRoot 'publish_icons.ps1')

function Write-Log([string]$msg) {
    New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
    "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $msg" | Out-File -FilePath $Log -Append -Encoding utf8
    # keep the log small
    $lines = Get-Content $Log -ErrorAction SilentlyContinue
    if ($lines.Count -gt 500) { $lines | Select-Object -Last 300 | Set-Content $Log -Encoding utf8 }
}

if ($Register) {
    # conhost --headless: no console window flashes every 20 minutes
    $taskArgs = "--headless powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`""
    $action = New-ScheduledTaskAction -Execute 'conhost.exe' -Argument $taskArgs
    $trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) `
        -RepetitionInterval (New-TimeSpan -Minutes 20)
    $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -DontStopIfGoingOnBatteries `
        -AllowStartIfOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 15) -MultipleInstances IgnoreNew
    Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Settings $settings `
        -Description 'Cyclopean: pull new site data and rebuild the local site; dispatch update-data when the Deadlock tracker has a new build' -Force | Out-Null
    Write-Host "registered $TaskName (every 20 min); log: $Log"
    exit 0
}

function Sync-LocalCopy {
    # The owner browses the LOCAL site (dist/ on localhost:8791). The bot commits new data on GitHub,
    # so pull it and rebuild dist/. Never merges: only main that is strictly behind moves (fast-forward).
    # Local edits do not stop it (owner 2026-12-20: the daily task leaves data/dev_posts.json unsaved): git itself
    # refuses the fast-forward when the bot's commits touch an edited file, and nothing local is lost.
    $root = Split-Path -Parent $PSScriptRoot
    git -C $root fetch -q origin 2>$null
    if ($LASTEXITCODE -ne 0) { Write-Log 'local: fetch failed'; return }
    $behind = [int](git -C $root rev-list --count 'HEAD..origin/main')
    if ($behind -eq 0) { return }                          # up to date: stay silent
    $branch = (git -C $root rev-parse --abbrev-ref HEAD).Trim()
    $ahead = [int](git -C $root rev-list --count 'origin/main..HEAD')
    if ($branch -ne 'main' -or $ahead -gt 0) {
        Write-Log "local: $behind behind GitHub, not pulled (branch $branch, ahead $ahead)"
        return
    }
    # a rebuild loads the CPU for about a minute: wait while a game runs
    if (Get-Process -Name deadlock, project8, dota2 -ErrorAction SilentlyContinue) {
        Write-Log "local: $behind behind GitHub, a game is running: next run"
        return
    }
    git -C $root pull -q --ff-only origin main
    if ($LASTEXITCODE -ne 0) { Write-Log 'local: pull failed (an edited file is in the bot commits?)'; return }
    Push-Location $root
    try {
        New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
        $py = (Get-Command python).Source
        & $py build_site.py *> (Join-Path $LogDir 'build_site.log')
        Write-Log "local: pulled $behind commit(s), build_site exit $LASTEXITCODE"
    } finally { Pop-Location }
}

function Update-Icons {
    # Game pictures come from the INSTALLED game (extract_icons.py), so nothing on GitHub can make them.
    # Run it once per (installed build, tracker HEAD); commit and push only icons/ when pytest is green
    # (owner 2026-12-15: "with automatic push"). A failed run is not repeated until a build changes.
    $ErrorActionPreference = 'Continue'     # python/git write progress to stderr; only exit codes matter here
    $root = Split-Path -Parent $PSScriptRoot
    $game = if ($env:CYCLOPEAN_GAME) { $env:CYCLOPEAN_GAME } else { 'C:\Program Files (x86)\Steam\steamapps\common\Deadlock' }
    $inf = Join-Path $game 'game\citadel\steam.inf'
    if (-not (Test-Path -LiteralPath $inf)) { return }
    $ver = ((Select-String -LiteralPath $inf -Pattern '^ClientVersion=(\d+)').Matches.Groups[1].Value)
    $manifest = Join-Path (Split-Path -Parent (Split-Path -Parent $game)) 'appmanifest_1422450.acf'
    if ((Test-Path -LiteralPath $manifest) -and -not (Select-String -LiteralPath $manifest -Pattern '"StateFlags"\s+"4"' -Quiet)) { return }  # Steam is mid-update
    $head = ((git ls-remote $Tracker HEAD) -split "`t")[0]
    if (-not $head) { return }
    $key = "$ver $head"
    $stamp = Join-Path $LogDir 'icons_stamp.txt'
    $failed = Join-Path $LogDir 'icons_failed.txt'
    foreach ($f in $stamp, $failed) { if ((Test-Path $f) -and ((Get-Content $f -Raw).Trim() -eq $key)) { return } }
    if (Get-Process -Name deadlock, project8, dota2 -ErrorAction SilentlyContinue) { return }
    $branch = (git -C $root rev-parse --abbrev-ref HEAD).Trim()
    $behind = [int](git -C $root rev-list --count 'HEAD..origin/main')
    $ahead = [int](git -C $root rev-list --count 'origin/main..HEAD')
    $dirty = (git -C $root status --porcelain --untracked-files=no | Out-String).Trim()
    if ($branch -ne 'main' -or $behind -gt 0 -or $ahead -gt 0 -or $dirty) {
        Write-Log "icons: build $ver waits (branch $branch, behind $behind, ahead $ahead, edits: $([bool]$dirty))"
        return
    }
    New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
    $py = (Get-Command python).Source
    $gitLog = Join-Path $LogDir 'icons_git.log'
    '' | Set-Content $gitLog
    $extractLog = Join-Path $LogDir 'extract_icons.log'   # not $log: names are case-insensitive and Write-Log reads $Log
    Push-Location $root
    try {
        & $py tools/extract_icons.py *> $extractLog
        # exit 1 with its summary line = some art is not in the installed game yet (Steam lags the tracker): keep
        # what exists, icons/build.json says which build it is, and pytest decides. No summary = a real crash.
        if ($LASTEXITCODE -ne 0 -and -not (Select-String -LiteralPath $extractLog -Pattern '^icons: \d+ stored' -Quiet)) {
            Write-Log "icons: extract_icons crashed ($LASTEXITCODE) for $key (see extract_icons.log), icons/ put back"
            Undo-IconEdits $root $gitLog; $key | Set-Content $failed; return
        }
        git add -A icons
        if (-not (git status --porcelain icons | Out-String).Trim()) { Write-Log "icons: build $ver, nothing changed"; $key | Set-Content $stamp; return }
        & $py -m pytest -q *> (Join-Path $LogDir 'icons_pytest.log')
        if ($LASTEXITCODE -ne 0) {
            Undo-IconEdits $root $gitLog
            Write-Log "icons: pytest red after extract for $key, nothing committed (icons_pytest.log), icons/ put back"
            $key | Set-Content $failed; return
        }
        $done = Publish-Icons $root $ver $gitLog
        if ($done -ne 'pushed') { Write-Log "icons: $done for $key (see icons_git.log)"; $key | Set-Content $failed; return }
        Write-Log "icons: build $ver committed and pushed"
        $key | Set-Content $stamp
        & $py build_site.py *> (Join-Path $LogDir 'build_site.log')
    } finally { Pop-Location }
}

try { Sync-LocalCopy } catch { Write-Log "local error: $($_.Exception.Message)" }
try { Update-Icons } catch { Write-Log "icons error: $($_.Exception.Message)" }
if ($LocalOnly) { exit 0 }

try {
    $head = ((git ls-remote $Tracker HEAD) -split "`t")[0]
    if (-not $head) { Write-Log 'ls-remote returned nothing'; exit 1 }
    $last = (gh api "repos/$Repo/contents/data/tracker_head.txt" -H 'Accept: application/vnd.github.raw' | Out-String).Trim()
    if ($head -eq $last) { exit 0 }                       # nothing new: stay silent
    $busy = gh run list --repo $Repo --workflow update-data.yml --limit 5 --json status `
        -q '[.[] | select(.status != "completed")] | length'
    if ([int]$busy -gt 0) { Write-Log "tracker $($head.Substring(0,8)) new; update already running"; exit 0 }
    gh workflow run update-data.yml --repo $Repo | Out-Null
    Write-Log "tracker moved $($last.Substring(0, [Math]::Min(8, $last.Length))) -> $($head.Substring(0,8)): dispatched update-data"
} catch {
    Write-Log "error: $($_.Exception.Message)"
    exit 1
}
