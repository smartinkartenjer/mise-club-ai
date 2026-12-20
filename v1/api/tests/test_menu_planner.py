import random
from datetime import date, timedelta

from mise_v1.catalog import RECIPES
from mise_v1.menu_planner import GAP_NIGHTS, SLOTS, _R, check_menu, plan_menus

BY_ID = {r["id"]: r for r in RECIPES}


def _plan():
    return plan_menus(RECIPES, date(2026, 7, 9), date(2027, 1, 24), random.Random(7))


def test_every_night_follows_the_menu_rules():
    for day, items in _plan().items():
        menu = {slot: _R(BY_ID[rid]) for slot, rid, _ in items}
        assert check_menu(menu) == [], day
        assert [slot for slot, _, _ in items] == SLOTS


def test_no_recipe_back_within_three_nights():
    menus = _plan()
    last: dict[int, date] = {}
    for day in sorted(menus):
        for _, rid, _ in menus[day]:
            if rid in last:
                assert (day - last[rid]).days > GAP_NIGHTS, (rid, day)
            last[rid] = day


def test_launches_appear_as_new_on_their_launch_night_only():
    for day, items in _plan().items():
        launched = {r["id"] for r in RECIPES if r["launched_on"] == day}
        assert launched <= {rid for _, rid, _ in items}, day
        assert {rid for _, rid, new in items if new} == launched, day


def test_only_launched_recipes_are_used():
    for day, items in _plan().items():
        for _, rid, _ in items:
            assert BY_ID[rid]["launched_on"] <= day


def test_a_menu_every_night():
    menus = _plan()
    days = sorted(menus)
    assert all(b - a == timedelta(days=1) for a, b in zip(days, days[1:]))
