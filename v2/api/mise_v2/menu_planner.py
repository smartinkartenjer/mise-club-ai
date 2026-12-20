"""Builds each night's 4-dinner menu from the 40-recipe library.

Rules (docs/business.md section 4):
- one dinner per slot: meat, fish, vegetarian, family (spice 0 or 1, any protein)
- at least 1 of the 4 is gluten-free
- only recipes already launched; a recipe launching that night must be on it (marked New)
- a recipe can't come back within 3 nights of its last appearance
"""

from __future__ import annotations

import random
from datetime import date, timedelta

from .models import FISH, MEAT

SLOTS = ["meat", "fish", "veg", "family"]
GAP_NIGHTS = 3


class _R:
    """Light view over a catalogue dict, so the planner doesn't need the database."""

    def __init__(self, d: dict):
        self.id = d["id"]
        self.protein = d["protein"]
        self.diet = d["diet"]
        self.allergens = d["allergens"]
        self.spice = d["spice"]
        self.launched_on = d["launched_on"]


def slot_of(r) -> str | None:
    """The natural slot for a recipe (family is decided by spice, not protein)."""
    if r.diet in ("veg", "vegan"):
        return "veg"
    if r.protein in FISH:
        return "fish"
    if r.protein in MEAT:
        return "meat"
    return None


def fits(r, slot: str) -> bool:
    return r.spice <= 1 if slot == "family" else slot_of(r) == slot


def check_menu(menu: dict[str, _R]) -> list[str]:
    """Return the rules this night's menu breaks (empty list if it's valid)."""
    problems = []
    if sorted(menu) != sorted(SLOTS):
        problems.append(f"slots {sorted(menu)}")
    for slot, r in menu.items():
        if not fits(r, slot):
            problems.append(f"recipe {r.id} doesn't fit {slot}")
    if len({r.id for r in menu.values()}) != len(menu):
        problems.append("a recipe appears twice")
    if not any("G" not in r.allergens for r in menu.values()):
        problems.append("no gluten-free dinner")
    return problems


def plan_menus(
    catalogue: list[dict], first: date, last: date, rng: random.Random
) -> dict[date, list[tuple[str, int, bool]]]:
    """Plan every night from `first` to `last`. Returns {date: [(slot, recipe_id, is_new), ...]}."""
    recipes = [_R(d) for d in catalogue]
    menus: dict[date, list[tuple[str, int, bool]]] = {}
    last_seen: dict[int, date] = {}
    day = first
    while day <= last:
        launched = [r for r in recipes if r.launched_on <= day]
        recent = {rid for rid, seen in last_seen.items() if (day - seen).days <= GAP_NIGHTS}
        mandatory = [r for r in launched if r.launched_on == day]

        def weight(r: _R) -> float:
            seen = last_seen.get(r.id)
            return 1.0 + (10 if seen is None else min(10, (day - seen).days))

        for _ in range(5000):
            menu: dict[str, _R] = {}
            for r in mandatory:
                slot = slot_of(r) if slot_of(r) not in menu else "family"
                menu[slot] = r
            for slot in SLOTS:
                if slot in menu:
                    continue
                used = {r.id for r in menu.values()}
                options = [r for r in launched if fits(r, slot) and r.id not in recent and r.id not in used]
                if not options:
                    break
                menu[slot] = rng.choices(options, weights=[weight(r) for r in options])[0]
            if len(menu) == len(SLOTS) and not check_menu(menu):
                break
        else:
            raise RuntimeError(f"Could not plan a valid menu for {day}")

        menus[day] = [(slot, menu[slot].id, menu[slot].launched_on == day) for slot in SLOTS]
        for r in menu.values():
            last_seen[r.id] = day
        day += timedelta(days=1)
    return menus
