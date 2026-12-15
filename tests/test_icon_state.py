"""CI must not go red while a new hero's art has not reached the maintainer's PC yet (Nurse Harrow, 2026-10-21),
but must still catch art that is really lost."""
from __future__ import annotations

from datetime import date

from pipeline import icon_state


def _state(tmp_path, build, day):
    p = tmp_path / 'build.json'
    icon_state.write(build, date.fromisoformat(day), p)
    return p


def test_data_newer_than_the_pictures_is_excused_for_a_few_days(tmp_path):
    p = _state(tmp_path, 6909, '2026-12-11')
    assert icon_state.lagging(6913, '2026-12-12T04:30:53Z', p)


def test_pictures_as_new_as_the_data_are_strict(tmp_path):
    p = _state(tmp_path, 6913, '2026-12-12')
    assert not icon_state.lagging(6913, '2026-12-12T04:30:53Z', p)


def test_a_lag_longer_than_the_grace_is_red_again(tmp_path):
    p = _state(tmp_path, 6909, '2026-12-01')
    assert not icon_state.lagging(6913, '2026-12-12T04:30:53Z', p)


def test_no_record_means_strict(tmp_path):
    assert not icon_state.lagging(6913, '2026-12-12T04:30:53Z', tmp_path / 'none.json')
