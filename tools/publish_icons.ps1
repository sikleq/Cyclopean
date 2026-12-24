# Commit and push icons/ for watch_tracker.ps1 (dot-sourced there and by tests/test_publish_icons.py).
# Every git call writes to $GitLog: under `conhost --headless` (how the task runs) the secret scanner in the pre-commit
# hook panics when its output is that console, so the commit failed, and the task, which did not look at the exit code,
# logged "committed and pushed" (2026-12-20, 2026-12-24).

function Undo-IconEdits([string]$Root, [string]$GitLog) {
    # Tracked files go back to HEAD, or the task would wait for its own leftovers for ever ("edits: True"). A file the
    # extractor added stays, untracked: it blocks nothing, and it may be somebody's.
    $ErrorActionPreference = 'Continue'
    git -C $Root reset -q -- icons *>> $GitLog
    git -C $Root checkout -q -- icons *>> $GitLog
}

function Publish-Icons([string]$Root, [string]$Version, [string]$GitLog) {
    # 'pushed', 'commit failed' (icons/ is put back) or 'push failed' (the commit stays)
    $ErrorActionPreference = 'Continue'         # git and the hooks write to stderr; only exit codes matter
    $before = git -C $Root rev-parse HEAD 2>> $GitLog
    git -C $Root commit -q -m "data: icons build $Version" -- icons *>> $GitLog
    $code = $LASTEXITCODE
    $after = git -C $Root rev-parse HEAD 2>> $GitLog
    if ($code -ne 0 -or $after -eq $before) {
        Undo-IconEdits $Root $GitLog
        return 'commit failed'
    }
    git -C $Root push -q origin main *>> $GitLog
    if ($LASTEXITCODE -ne 0) { return 'push failed' }
    return 'pushed'
}
