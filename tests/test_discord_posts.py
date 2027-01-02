"""Developers' Discord messages in the Valve replies tab: the local copy, the site's file and the page's rows."""
import importlib.util
import json
from pathlib import Path

import pytest

from builders import dev_posts_page as dp

ROOT = Path(__file__).resolve().parent.parent


def tool(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'tools' / f'{name}.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fetcher, importer = tool('fetch_discord_archive'), tool('import_discord_posts')


def raw(i=1, text='Will have a fix for it in the next build', **kw):
    return {'id': str(i), 'name': 'Yoshi', 'time': 1798484985804, 'channel': 'deadlock-chat',
            'thread': None, 'text': text, 'url': f'https://discord.com/channels/1/5/{i}', **kw}


def archive(ids, size=2):
    """A stand-in for the site: newest first, pages of `size`, the cursor is the last id of a page."""
    def ask(cursor):
        left = [i for i in sorted(ids, reverse=True) if not cursor or i < int(cursor)]
        return {'messages': [raw(i) for i in left[:size]], 'next': str(left[size - 1]) if len(left) > size else None}
    return ask


def test_the_first_run_takes_every_page_and_a_later_one_only_the_new():
    state, asked = fetcher.load(Path('no such file')), []
    assert fetcher.walk(state, archive(range(1, 8)), lambda: None, 0) == 7 and state['whole']
    newer = archive(range(1, 10))
    assert fetcher.walk(state, lambda c: asked.append(c) or newer(c), lambda: None, 0) == 2
    assert len(asked) == 2 and len(state['messages']) == 9


def test_a_run_that_stopped_goes_on_and_loses_nothing():
    state, pages = fetcher.load(Path('no such file')), archive(range(1, 12))
    calls = []

    def breaks(cursor):
        calls.append(cursor)
        if len(calls) == 3:
            raise OSError('down')
        return pages(cursor)
    with pytest.raises(OSError):
        fetcher.walk(state, breaks, lambda: None, 0)
    assert not state['whole'] and len(state['messages']) == 4
    fetcher.walk(state, pages, lambda: None, 0)
    assert state['whole'] and len(state['messages']) == 11


@pytest.mark.parametrize('answer', [{}, {'messages': []}, {'error': 'unavailable'}, {'messages': [{'id': '1'}]}])
def test_an_answer_without_messages_is_an_error(answer):
    with pytest.raises(ValueError):
        fetcher.page_of(answer)


@pytest.mark.parametrize('text', ['Client updated with some broker bug fixes', '50%, will add to tooltip', 'fixed now',
                                  'this is unrelated to it, just temporary seasonal ones for now'])
def test_words_about_the_game_are_kept(text):
    assert importer.says_something(importer.plain(text))


@pytest.mark.parametrize('text', ['ah', 'yeah', '👍', '', 'asbestos', 'Merry Christmas!', '<:yoshi:123456>', '<@123456> hi',
                                  'https://tenor.com/view/cat-123', 'it 100% is not',
                                  '@everyone https://store.steampowered.com/news/app/1422450/view/1'])
def test_chatter_is_left_out(text):
    assert not importer.says_something(importer.plain(text))


def test_a_message_keeps_its_link_and_valves_time_and_loses_the_markup():
    row = importer.collect([raw(thread='**Voices**', text='<@1> Fixed in  the next build')], lambda t: 'fixed')[0]
    assert row == {'id': '1', 'channel': 'deadlock-chat', 'channel_id': '5', 'topic': 'Voices',
                   'href': 'https://discord.com/channels/1/5/1', 'author': 'Yoshi', 'date': '2026-12-28T11:09:45-0800',
                   'text': 'Fixed in the next build', 'fix': 'fixed'}


@pytest.mark.parametrize('text, shown', [
    ('at midnight NYC time (<t:1798779600:F>, <t:1798779600:R>), visible',
     'at midnight NYC time (2027-01-01 05:00 UTC), visible'),
    ('coming today at <t:1769464800:t>!', 'coming today at 2026-01-26 22:00 UTC!'),
    ('from <t:1769464800> to <t:1798779600:R>', 'from 2026-01-26 22:00 UTC to 2027-01-01 05:00 UTC')])
def test_discords_time_marks_are_shown_as_dates(text, shown):
    assert importer.plain(text) == shown


@pytest.mark.parametrize('bad', [{'url': 'https://evil.example/x'}, {'name': ''}, {'time': None}])
def test_a_broken_message_stops_the_import(bad):
    with pytest.raises(ValueError):
        importer.collect([raw(**bad)], lambda t: '')


def test_only_chatter_is_an_error_not_an_empty_file():
    with pytest.raises(SystemExit):
        importer.collect([raw(text='ah')], lambda t: '')


def test_the_committed_file_is_in_the_sites_shape():
    rows = json.loads((ROOT / 'data' / 'discord_posts.json').read_text(encoding='utf-8'))
    assert len(rows) >= 500 and len({r['id'] for r in rows}) == len(rows)
    assert all(set(r) == set(importer.FIELDS) and importer.LINK.fullmatch(r['href']) for r in rows)
    assert not [r['id'] for r in rows if '<t:' in r['text'] + r['topic']]


# ---------- the page ----------

FORUM_POST = {'id': 1, 'thread': 7, 'href': '/threads/t.7/post-1', 'title': 'Thread 7', 'author': 'MortenP',
              'date': '2026-12-28T09:00:00-0800', 'forum': 'Bug Reports', 'text': 'Fixed', 'fix': 'fixed'}


def chat(i, hour, **kw):
    row = importer.collect([raw(i, **kw)], lambda t: '')[0]
    return dp.from_discord({**row, 'date': f'2026-12-28T{hour}:00:00-0800'})


def test_a_channels_day_is_one_row_that_opens_its_first_message():
    posts = [chat(2, 12), chat(1, 10), FORUM_POST]
    (day, rows), = dp.bands(posts)
    assert day == '2026-12-28' and [[p['id'] for p in ps] for ps in rows] == [[1, 2], [1]]
    html = dp.thread(rows[0])
    assert 'class="tt" href="https://discord.com/channels/1/5/1"' in html and '#deadlock-chat</a>' in html
    assert '>Discord</div>' in html and html.count('message ↗') == 2 and 'forums.playdeadlock' not in html


def test_the_archive_is_credited_only_when_its_messages_are_shown():
    assert dp.ARCHIVE in dp.posts_html([chat(1, 10), FORUM_POST])
    assert dp.ARCHIVE not in dp.posts_html([FORUM_POST])


def test_the_list_of_places_filters_by_source(browser):
    from tests.helpers import open_inline
    ctx, page, errors = open_inline(browser, dp.posts_html([chat(1, 10), chat(2, 12), FORUM_POST]))
    try:
        count = lambda: page.locator('.dv-count').inner_text()
        page.select_option('[data-dv-forum]', 'src:discord')
        assert count() == '2 posts in 1 thread'
        page.select_option('[data-dv-forum]', 'src:forum')
        assert count() == '1 post in 1 thread'
        page.select_option('[data-dv-forum]', '#deadlock-chat')
        assert count() == '2 posts in 1 thread' and not errors
    finally:
        ctx.close()
