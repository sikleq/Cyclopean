"""extract_icons must not rewrite an icon whose picture did not change: a new libwebp encodes the same art to
other bytes, and 662 files of noise buried the real icons in the commit (2026-12-15)."""
from __future__ import annotations

import io
import sys

from PIL import Image

from tests.helpers import ROOT

sys.path.insert(0, str(ROOT / 'tools'))
import extract_icons  # noqa: E402


def _webp(colour, quality=92) -> bytes:
    buf = io.BytesIO()
    Image.new('RGBA', (16, 16), colour).save(buf, 'WEBP', quality=quality)
    return buf.getvalue()


def test_same_art_with_other_bytes_is_the_same_picture(tmp_path):
    dst = tmp_path / 'a.webp'
    dst.write_bytes(_webp((200, 50, 50, 255), quality=60))
    assert extract_icons._same_pixels(dst, _webp((200, 50, 50, 255), quality=92))


def test_real_change_is_not_the_same_picture(tmp_path):
    dst = tmp_path / 'a.webp'
    dst.write_bytes(_webp((200, 50, 50, 255)))
    assert not extract_icons._same_pixels(dst, _webp((50, 200, 50, 255)))


def test_unreadable_old_file_is_rewritten(tmp_path):
    dst = tmp_path / 'a.webp'
    dst.write_bytes(b'not a picture')
    assert not extract_icons._same_pixels(dst, _webp((1, 2, 3, 255)))
