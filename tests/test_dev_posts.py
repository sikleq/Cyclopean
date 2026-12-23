"""The temporary "Valve replies" tab: data/dev_posts.json from tools/import_dev_posts.py and the page built from it."""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location('import_dev_posts', ROOT / 'tools' / 'import_dev_posts.py')
importer = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(importer)


def raw(**kw):
    """One post as the private reader gives it."""
    return {'post_id': 10, 'thread_id': 5, 'href': '/threads/a-bug.5/post-10', 'thread_title': 'A  bug',
            'user_id': 1, 'author': 'Yoshi', 'date': '2026-12-02T09:55:32-0800', 'forum': 'Bug Reports',
            'text': 'This should be\n fixed now', 'labels': [], 'from': 'daily', 'full': True, **kw}


def never(text):
    return ''


def test_a_post_keeps_what_the_page_needs_and_nothing_else():
    row = importer.collect([raw()], lambda t: 'fixed')[0]
    assert row == {'id': 10, 'thread': 5, 'href': '/threads/a-bug.5/post-10', 'title': 'A bug', 'author': 'Yoshi',
                   'date': '2026-12-02T09:55:32-0800', 'forum': 'Bug Reports', 'text': 'This should be fixed now',
                   'fix': 'fixed'}


def test_the_fix_mark_is_read_again_by_the_given_function():
    seen = []
    importer.collect([raw()], lambda t: seen.append(t) or 'coming')
    assert seen == ['This should be fixed now']


def test_newest_first_and_one_entry_per_post():
    rows = importer.collect([raw(post_id=1, date='2026-01-01T10:00:00-0800'),
                             raw(post_id=2, date='2026-03-01T10:00:00+0000'),
                             raw(post_id=1, date='2026-01-01T10:00:00-0800', text='newer copy')], never)
    assert [r['id'] for r in rows] == [2, 1]
    assert rows[1]['text'] == 'newer copy'


def test_dates_in_different_zones_sort_by_the_moment():
    rows = importer.collect([raw(post_id=1, date='2026-01-01T23:00:00-0800'),      # 07:00 UTC on the 2nd
                             raw(post_id=2, date='2026-01-02T05:00:00+0000')], never)
    assert [r['id'] for r in rows] == [1, 2]


def test_no_posts_is_an_error_not_an_empty_file():
    with pytest.raises(SystemExit):
        importer.collect([], never)


@pytest.mark.parametrize('bad', [{'href': 'https://evil.example/x'}, {'date': 'yesterday'}, {'text': '  '},
                                 {'author': ''}, {'post_id': None}])
def test_a_broken_post_stops_the_import(bad):
    with pytest.raises(ValueError):
        importer.collect([raw(**bad)], never)


def test_an_unknown_fix_mark_stops_the_import():
    with pytest.raises(ValueError):
        importer.collect([raw()], lambda t: 'maybe')


def test_the_file_is_written_whole(tmp_path):
    out = tmp_path / 'dev_posts.json'
    importer.write_all(out, '[]\n')
    assert out.read_text(encoding='utf-8') == '[]\n' and not list(tmp_path.glob('*.tmp'))


def test_the_committed_file_is_in_the_sites_shape():
    rows = json.loads((ROOT / 'data' / 'dev_posts.json').read_text(encoding='utf-8'))
    assert len(rows) >= 400
    assert all(set(r) == set(importer.FIELDS) for r in rows)
    assert all(r['fix'] in importer.FIX_KINDS and r['href'].startswith('/threads/') for r in rows)
    assert len({r['id'] for r in rows}) == len(rows)


# ---------- the page ----------

from builders import common, dev_posts_page as dp  # noqa: E402


def post(i, thread, date, fix='', author='Yoshi', text='Fixed in the next update', forum='Bug Reports'):
    return {'id': i, 'thread': thread, 'href': f'/threads/t.{thread}/post-{i}', 'title': f'Thread {thread}',
            'author': author, 'date': date, 'forum': forum, 'text': text, 'fix': fix}


def test_days_newest_first_a_thread_under_its_newest_post():
    posts = [post(1, 7, '2026-12-01T10:00:00-0800'), post(2, 8, '2026-12-03T10:00:00-0800'),
             post(3, 7, '2026-12-05T09:00:00-0800'), post(4, 9, '2026-12-05T11:00:00-0800')]
    got = [(day, [[p['id'] for p in ps] for ps in threads]) for day, threads in dp.bands(posts)]
    assert got == [('2026-12-05', [[4], [1, 3]]), ('2026-12-03', [[2]])]


def test_a_post_has_its_link_time_mark_and_whole_text():
    html = dp.posts_html([post(1, 7, '2026-12-05T09:30:00-0800', fix='coming', text='A ' * 400 + 'end')])
    assert 'href="https://forums.playdeadlock.com/threads/t.7/post-1"' in html
    assert 'href="https://forums.playdeadlock.com/threads/t.7/"' in html
    assert '2026-12-05 09:30' in html and 'class="dv-fix coming"' in html and 'A A A' in html and 'end</p>' in html


def test_the_fix_mark_is_on_the_post_only():
    html = dp.thread([post(1, 7, '2026-12-05T09:30:00-0800', fix='fixed')])
    assert html.count('class="dv-fix fixed"') == 1
    assert 'dv-fix' not in html.split('<div class="dv-rs">')[0]


def test_forum_text_is_escaped():
    html = dp.posts_html([post(1, 7, '2026-12-05T09:30:00-0800', text='<script>alert(1)</script>',
                               author='a"b')])
    assert '<script>alert' not in html and '&lt;script&gt;' in html and 'data-a="a&quot;b"' in html


def test_the_bar_counts_every_mark_and_lists_every_developer_and_board():
    posts = [post(1, 7, '2026-12-05T09:30:00-0800', fix='fixed'), post(2, 8, '2026-12-04T09:30:00-0800', fix='coming'),
             post(3, 9, '2026-12-03T09:30:00-0800', author='JasperP', forum='General')]
    bar = dp.toolbar(posts)
    assert '>All<span class="count">3<' in bar
    assert 'Fixed</span><span class="count">1<' in bar and 'Fix coming</span><span class="count">1<' in bar
    assert '<option value="JasperP">JasperP (1)</option>' in bar and '<option value="General">General (1)</option>' in bar
    assert '3 posts in 3 threads' in bar


def test_the_tab_shows_only_while_its_data_is_there(monkeypatch, tmp_path):
    assert ('valve', 'Valve replies', 'forum/valve.html') in common.nav_tabs()
    monkeypatch.setattr(common, 'DATA', tmp_path)
    assert all(key != 'valve' for key, _, _ in common.nav_tabs())
    monkeypatch.setattr(dp, 'DATA', tmp_path)
    assert dp.build_all() == 0


def test_the_filters_hide_posts_threads_and_days(browser):
    from tests.helpers import open_inline
    posts = [post(1, 7, '2026-12-05T09:30:00-0800', fix='fixed', text='Fixed now'),
             post(2, 7, '2026-12-05T08:30:00-0800', author='JasperP', text='Send a clip'),
             post(3, 8, '2026-12-04T09:30:00-0800', fix='coming', text='Fix is coming')]
    ctx, page, errors = open_inline(browser, dp.posts_html(posts))
    try:
        count = lambda: page.locator('.dv-count').inner_text()
        page.click('[data-dv-fix="fixed"]')
        assert count() == '1 post in 1 thread'
        assert page.locator('.dv-band:not(.hidden-el)').count() == 1
        assert page.locator('#d-2026-12-05 .dv-n').inner_text().lower() == '1 thread, 1 post'
        page.click('[data-dv-fix=""]')
        page.select_option('[data-dv-author]', 'JasperP')
        assert count() == '1 post in 1 thread'
        page.select_option('[data-dv-author]', '')
        page.fill('[data-dv-q]', 'nothing like this')
        page.wait_for_function("document.querySelector('.dv-count').textContent.startsWith('0')")
        assert page.locator('.dv-empty').is_visible()
        page.fill('[data-dv-q]', 'clip, coming')
        page.wait_for_function("document.querySelector('.dv-count').textContent.startsWith('2')")
        assert count() == '2 posts in 2 threads' and not page.locator('.dv-empty').is_visible()
        page.fill('[data-dv-q]', 'thread 8')                # the thread's title finds its posts
        page.wait_for_function("document.querySelector('.dv-count').textContent.startsWith('1')")
        assert not errors
    finally:
        ctx.close()
