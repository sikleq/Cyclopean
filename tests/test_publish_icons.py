"""The icon task's commit (tools/publish_icons.ps1): it says what happened, and a failure leaves no edits behind."""
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
SCRIPT = ROOT / 'tools' / 'publish_icons.ps1'
windows = pytest.mark.skipif(not shutil.which('powershell.exe'), reason='a Windows task')


def git(repo, *args):
    return subprocess.run(['git', '-C', str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture
def repo(tmp_path):
    subprocess.run(['git', 'init', '-q', '--bare', '-b', 'main', str(tmp_path / 'remote')], check=True)
    r = tmp_path / 'repo'
    subprocess.run(['git', 'init', '-q', '-b', 'main', str(r)], check=True)
    (r / 'hooks').mkdir()
    for k, v in (('user.name', 't'), ('user.email', 't@example.com'), ('core.hooksPath', (r / 'hooks').as_posix()),
                 ('core.autocrlf', 'false')):
        git(r, 'config', k, v)
    (r / 'icons').mkdir()
    (r / 'icons' / 'build.json').write_text('1')
    git(r, 'add', 'icons')
    git(r, 'commit', '-q', '-m', 'init')
    git(r, 'remote', 'add', 'origin', str(tmp_path / 'remote'))
    git(r, 'push', '-q', 'origin', 'main')
    (r / 'icons' / 'build.json').write_text('2')
    (r / 'icons' / 'new.webp').write_text('x')
    git(r, 'add', '-A', 'icons')
    return r


def publish(repo):
    """Run the way the task does, without a console window."""
    out = repo.parent / 'result.txt'
    run = repo.parent / 'run.ps1'
    run.write_text(f". '{SCRIPT}'\nPublish-Icons '{repo}' '2' '{repo.parent / 'git.log'}' | Out-File '{out}' -Encoding ascii\n")
    subprocess.run(['conhost.exe', '--headless', 'powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(run)],
                   creationflags=subprocess.CREATE_NEW_CONSOLE, timeout=60, check=False)
    return out.read_text('ascii').strip()


@windows
def test_icons_are_committed_and_pushed_without_a_console(repo):
    # a hook that writes, like the global gitleaks one
    (repo / 'hooks' / 'pre-commit').write_text('#!/bin/sh\necho scanning >&2\nexit 0\n', newline='\n')
    assert publish(repo) == 'pushed'
    assert git(repo, 'log', '-1', '--format=%s', 'origin/main') == 'data: icons build 2'
    assert git(repo, 'status', '--porcelain') == '?? hooks/'


@windows
def test_a_commit_that_fails_is_said_and_leaves_no_edits(repo):
    (repo / 'hooks' / 'pre-commit').write_text('#!/bin/sh\nexit 1\n', newline='\n')
    assert publish(repo) == 'commit failed'
    assert git(repo, 'log', '-1', '--format=%s') == 'init'
    assert git(repo, 'status', '--porcelain', '--untracked-files=no') == ''
    assert (repo / 'icons' / 'build.json').read_text() == '1' and (repo / 'icons' / 'new.webp').exists()


@windows
def test_a_push_that_fails_is_said(repo):
    git(repo, 'remote', 'set-url', 'origin', str(repo.parent / 'nowhere'))
    assert publish(repo) == 'push failed'
    assert git(repo, 'log', '-1', '--format=%s') == 'data: icons build 2'


def test_the_task_uses_it():
    task = (ROOT / 'tools' / 'watch_tracker.ps1').read_text('utf-8')
    assert 'publish_icons.ps1' in task and 'Publish-Icons' in task and 'git commit' not in task


def test_every_git_call_writes_to_the_log():
    # the bug of 2026-12-20 and 2026-12-24: gitleaks panics in the pre-commit hook when its output is a headless console
    calls = [ln.strip() for ln in SCRIPT.read_text('utf-8').splitlines() if 'git -C' in ln]
    assert len(calls) == 6 and all(ln.endswith('>> $GitLog') for ln in calls), calls
