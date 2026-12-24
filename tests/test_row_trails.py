"""builders/row_trails.py: a History row's number shows every step its field made."""
import json
import re

from builders.cards import change_row
from builders.row_trails import Trails, bare
from builders.value_steps import overall

PATH = 'm_mapAbilityProperties.AbilityCooldown.m_strValue'


def _c(old, new, side='buff', path=PATH):
    return {'key': f'abilities.vdata:a:{path}', 'file': 'abilities.vdata', 'id': 'a', 'path': path, 'op': 'change', 'cat': 'balance',
            'label': 'Cooldown', 'old_s': old, 'new_s': new, 'dir': side, 'pct': None, 'grad': 1, 'status': 'documented', 'builds': [1]}


def _rows(steps, name='Hook'):
    page = Trails()
    trail = page.of([({'date': f'2026-0{i}-01', 'id': str(i)}, [c]) for i, c in enumerate(steps, 1)], name)
    return page, [change_row({**c, 'trail': trail}, source=False) for c in steps]


def test_each_row_of_a_field_opens_the_same_steps():
    page, rows = _rows([_c('30s', '27s'), _c('27s', '29s', 'nerf')])
    assert all('data-f="0"' in r for r in rows)
    title, steps, unit, side = json.loads(re.search(r'>(.*)</script>', page.blob()).group(1))[0]
    assert (title, unit, side) == ('Hook, Cooldown', 's', 'buff')
    assert [s[1:5] for s in steps] == [['2026-01-01', 30, 27, 'buff'], ['2026-02-01', 27, 29, 'nerf']]


def test_a_field_that_moved_once_or_changed_its_unit_has_no_table():
    page, rows = _rows([_c('30s', '27s')])
    assert 'data-f' not in rows[0] and page.blob() == ''
    page, rows = _rows([_c('20%', '30%'), _c('30%', '5m')])
    assert not any('data-f' in r for r in rows)


def test_a_row_that_says_another_pair_than_the_field_has_no_table():
    page = Trails()
    trail = page.of([({'date': '2026-01-01'}, [_c('30s', '27s')]), ({'date': '2026-02-01'}, [_c('27s', '29s')])], 'Hook')
    assert trail.attr(_c('30s', '29s')) == ''


def test_members_that_read_the_same_still_merge():
    a, b = _rows([_c('30s', '27s'), _c('27s', '29s')])[1], _rows([_c('30s', '27s'), _c('27s', '28s')], 'Claw')[1]
    assert bare(a[0]) == bare(b[0]) and bare(a[1]) != bare(b[1])


def test_the_whole_way_of_a_cooldown_that_fell_is_a_buff():
    assert overall([[1, 'd', 30, 27, 'buff', 0], [2, 'd', 27, 29, 'nerf', 0]]) == 'buff'
    assert overall([[1, 'd', 30, 27, 'buff', 0], [2, 'd', 27, 33, 'nerf', 0]]) == 'nerf'
    assert overall([[1, 'd', None, 27, 'changed', 0], [2, 'd', 27, 33, 'nerf', 0]]) == 'changed'


def test_a_title_cannot_close_the_script():
    page, _ = _rows([_c('30s', '27s'), _c('27s', '29s')], '</script><b>')
    assert page.blob().count('</script>') == 1
