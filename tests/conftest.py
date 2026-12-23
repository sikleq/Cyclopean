"""Shared fixtures. `browser`: headless Chromium for the tests of site/js and styles.css. On a developer's
machine without Playwright or its Chromium those tests skip; in CI (the `CI` variable GitHub Actions sets) a missing
browser is a failure — the 22 browser tests had skipped there for good, so 1,700 lines of scripts.js went untested
(review 2026-10-05)."""
import os

import pytest

from builders import common

# WIDE_FONT=1: the pages of the browser tests in a font as wide as the one CI falls back to (DejaVu Sans: a page set
# from a string has no folder to read our font from). Two pushes of 2026-12-23 went red there on widths that fit here; run it before a push that touches the look
if os.environ.get('WIDE_FONT'):
    _source = common.site_source
    PLEX = b'url("fonts/plex.woff2") format("woff2")'
    if PLEX not in _source('styles.css'):
        raise RuntimeError('WIDE_FONT: the font is named another way now, update PLEX in tests/conftest.py')
    # site_text reads through it too; the family keeps its name, only its letters are the wide ones
    common.site_source = lambda name: _source(name).replace(PLEX, b'local("Verdana"), local("DejaVu Sans")')


def _sync_api():
    if os.environ.get('CI'):
        from playwright import sync_api        # CI installs it (.github/workflows/build.yml): never a silent skip
        return sync_api
    return pytest.importorskip('playwright.sync_api')


@pytest.fixture(scope='module')
def browser():
    sync_api = _sync_api()
    with sync_api.sync_playwright() as p:
        try:
            b = p.chromium.launch(headless=True)
        except Exception as e:                  # no browser downloaded: not this test's business, except in CI
            if os.environ.get('CI'):
                raise
            pytest.skip(f'no Chromium for Playwright: {e}')
        yield b
        b.close()
