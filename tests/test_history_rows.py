"""An entity's history as one table a patch (owner 2026-12-24, variant C): builders/cards.py side_head / new_values,
site/css/26-history-rows.css."""
import re

from builders import cards
from builders.render import pct_words
from tests.helpers import ch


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


def test_the_block_of_new_values_has_whole_lines():
    """Owner 2026-12-28 (Riposte): "one cell sticks out": four values stood three and one, 31 more folded below. The folded ones fill
    the line; with none left, empty cells do."""
    def block(own, gun=0):
        rows = [ch(label=f'Value {i}', op='add', path=f'm_mapAbilityProperties.V{i}', key=f'v{i}', new_s=str(i + 1), old_s=None, status='hidden') for i in range(own)]
        rows += [ch(label=f'Gun {i}', op='add', path=f'{cards.GUN_PATH}.G{i}', key=f'g{i}', new_s=str(i + 1), old_s=None, status='hidden') for i in range(gun)]
        lines = cards.new_values(rows).split('class="nw-g">')[1:]
        return [(x.count('class="erow'), len(re.findall(r'nw-x[^"]* ?x3', x)), len(re.findall(r'nw-x[^"]* ?x2', x))) for x in lines]
    assert block(4, 10) == [(6, 0, 0), (8, 1, 0)]
    assert block(4) == [(4, 2, 0)] and block(5) == [(5, 1, 1)] and block(6) == [(6, 0, 0)]


def test_a_list_of_values_is_a_table_under_its_rows_name(monkeypatch):
    """Owner 2026-12-28 ("looks awful"): "Cast Delay 0.5s, Cooldown 12s, Air Drag 2, …" was a centred paragraph in the values'
    column, on 720 rows. No value is lost, whatever its words."""
    monkeypatch.setattr(cards, 'in_band', lambda: True)
    came = 'Cast Delay 0.5s, Headshot Multiplier (far) 1.65, Air Speed Max 1.78m/s, Melee Resist −25%, Can be parried'
    html = cards.change_row(ch(op='add', path='@add', label='Added to the game files', came_with=came, status='described'))
    assert 'class="vals' not in html and ' cells"' in html and html.count('class="erow') == 1
    cell = re.findall(r'<span class="nv"><span>([^<]+)</span>(?: <b>([^<]+)</b>)?</span>', html)
    assert ', '.join(' '.join(filter(None, x)) for x in cell) == came and cell[1] == ('Headshot Multiplier (far)', '1.65')
    tier = cards.change_row(ch(op='rework', label='T2 upgrade', old_s='Melee Resist -25%, Stun Duration 0.7s', new_s='Damage 100, Slow Duration 1s', status='documented'))
    was, now = tier.split('class="nv-l now"')
    assert 'Stun Duration' in was and 'Slow Duration' in now and 'Slow Duration' not in was
    # one for one the same; a row outside an entity's history keeps its line
    assert 'class="nv-ab"' in cards.change_row(ch(op='rework', label='T1 upgrade', old_s='Cooldown -15s', new_s='Damage 50', status='documented'))
    monkeypatch.setattr(cards, 'in_band', lambda: False)
    assert ' cells"' not in cards.change_row(ch(op='add', path='@add', label='Added to the game files', came_with=came, status='described'))


def test_cells_say_a_thing_once_and_count_in_order(monkeypatch):
    """Drifter's T3 read "Incoming Healing -40%" twice; Basketball's thresholds stood 1, 10, 11, 2 (seen 2026-12-28)."""
    monkeypatch.setattr(cards, 'in_band', lambda: True)
    tier = cards.change_row(ch(op='rework', label='T3 upgrade', old_s='Charges 2', new_s='Incoming Healing -40%, Incoming Healing -40%', status='documented'))
    assert tier.count('Incoming Healing') == 1
    rows = [ch(label=f'Threshold #{i}', op='add', path=f'm_x.V{i}', key=f'v{i}', new_s=str(i), old_s=None, status='hidden') for i in (1, 10, 11, 2, 3)]
    assert re.findall(r'Threshold #(\d+)', cards.new_values(rows)) == ['1', '2', '3', '10', '11']
