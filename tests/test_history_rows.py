"""An entity's history as one table a patch (owner 2026-12-24, variant C): builders/cards.py side_head / new_values,
site/css/26-history-rows.css."""
import re

from builders import cards
from builders.render import pct_words


def _new(i, label, value='10', path='m_mapAbilityProperties.P{}.m_strValue', **k):
    return {'op': 'add', 'cat': 'balance', 'path': path.format(i), 'key': f'abilities.vdata:a:{path.format(i)}', 'label': label,
            'old_s': None, 'new_s': value, 'dir': None, 'pct': None, 'status': 'documented', **k}


def test_a_percent_is_rounded_not_cut():
    """0.6s → 0.7s read "+16%" in the mockup: it is +17%."""
    assert [pct_words(p) for p in (16.667, -40.0, 3.5, 9.96, 12.5, -12.5, 540.2)] == ['+17%', '-40%', '+3.5%', '+10%', '+13%', '-13%', '+540%']


def test_many_new_values_are_one_block_the_gun_last():
    """Riposte's 37 NEW rows filled a screen (2026-11-26): one block of cells, its bullet's gun fields behind the fold; each
    cell stays a row the filters read."""
    gun = [_new(i, f'Gun {i}', path='m_mapWeaponInfos.primary.m_fl{}') for i in range(20)]
    own = [_new(i, f'Own {i}') for i in range(3)]
    html = cards.entity_rows(gun + own + [_new(99, 'Cooldown', op='change', old_s='5s', new_s='4s', dir='buff')])
    assert html.count('class="news"') == 1 and html.count('<span class="nw-t"><span class="tag new">') == 1
    shown, fold = html.split('<details class="fam more">')
    assert re.findall(r'class="tx">(Own|Gun) ', shown) == ['Own'] * 3 and '20 more values' in fold
    assert html.count('class="erow ') == 24 and html.index('class="news"') < html.index('Cooldown')
    # three new values are rows
    assert 'class="news"' not in cards.entity_rows(own)


def test_an_abilitys_name_stands_beside_its_rows():
    html = cards.side_head('Riposte', None, 'abilities', hidden=True)
    assert html.startswith('<div class="hg-h"><div class="esub has-hidden"><span class="ab-ic">') and '>Riposte</span>' in html


def test_every_arrow_of_a_history_stands_in_one_line(browser, tmp_path):
    """The numbers follow one another down the page whatever the ability and the length of a label."""
    from builders.common import page
    from builders.history_view import history_table
    from tests.helpers import open_page
    ch = lambda **k: _new(k.pop('i'), k.pop('label'), op='change', **k)         # noqa: E731
    rows = [ch(i=1, label='A', old_s='6.35m/s', new_s='3.81m/s', dir='nerf', pct=-40.0),
            ch(i=2, label='A much longer label of a parameter', old_s='1', new_s='1625.6m/s', dir='buff', pct=540.0, status='hidden'),
            _new(3, 'Gone', op='remove', old_s='35m', new_s=None)]
    r1 = {'id': 'p1', 'date': '2026-01-01', 'title': '01-01-2026 Update'}
    keys = [('heroes.vdata:h', 'Base stats', None), ('abilities.vdata:a', 'Alpha', None)]
    html = page('X', history_table(keys, ['X'], {'heroes.vdata:h': [(r1, rows)], 'abilities.vdata:a': [(r1, rows[:1])]}, {}, '../'),
                '../', cls='entity')
    ctx, pg, errors = open_page(browser, tmp_path, html, 1440)
    try:
        xs = pg.evaluate("[...document.querySelectorAll('.hblocks .vals .arrow')].map(a => Math.round(a.getBoundingClientRect().left))")
        assert len(xs) == 4 and len(set(xs)) == 1, xs
        gap = pg.evaluate("""(() => { const r = document.querySelector('.hblocks .erow'), t = document.createRange();
            t.selectNodeContents(r.querySelector('.tx'));
            return t.getBoundingClientRect().left - r.querySelector('.tag').getBoundingClientRect().right; })()""")
        assert gap >= 14                       # the square and the text never merge again
        assert not errors
    finally:
        ctx.close()
