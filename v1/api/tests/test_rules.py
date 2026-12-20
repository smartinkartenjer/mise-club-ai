"""Dinner rules against the seeded test database. Each test's changes are rolled back."""

from collections import Counter
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import select

from mise_v1 import rules
from mise_v1.config import DEFAULT_DEMO_NOW as NOW
from mise_v1.models import Dinner, Member, Recipe

WED = date(2027, 1, 6)  # cut-off is tonight on the demo clock
THU = date(2027, 1, 7)
NEXT_MON = date(2027, 1, 11)  # menu not out yet


def sam(db) -> Member:
    return db.scalar(select(Member).where(Member.email == "sam.taylor@example.com"))


def menu(db, day=WED) -> list[Recipe]:
    return [i.recipe for i in rules.menu_items(db, day)]


def safe(db, member, day=WED) -> list[Recipe]:
    return [r for r in menu(db, day) if not rules.allergen_conflict(member, r)]


def when(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=NOW.tzinfo)


# ---------------------------------------------------------------- timeline


def test_daily_timeline_for_wednesday_6_january():
    assert rules.menu_live_at(WED).isoformat() == "2026-12-30T09:00:00+11:00"
    assert rules.cutoff_at(WED).isoformat() == "2027-01-04T23:59:00+11:00"
    assert rules.packed_at(WED).isoformat() == "2027-01-06T13:00:00+11:00"
    assert rules.out_for_delivery_at(WED).isoformat() == "2027-01-06T14:00:00+11:00"
    assert rules.delivered_at(WED).isoformat() == "2027-01-06T19:00:00+11:00"


def test_next_weeks_menus_go_live_wednesday():
    assert rules.menu_live_at(NEXT_MON) == when("2027-01-06T09:00")
    assert rules.menu_live_at(date(2027, 1, 17)) == when("2027-01-06T09:00")


def test_schedule_is_the_next_14_nights():
    dates = rules.schedule_dates(NOW)
    assert dates[0] == date(2027, 1, 4) and len(dates) == 14
    assert rules.schedule_dates(when("2027-01-04T20:00"))[0] == date(2027, 1, 5)


@pytest.mark.parametrize(
    "at,status",
    [
        ("2027-01-04T10:00", "chosen"),
        ("2027-01-05T10:00", "locked"),
        ("2027-01-06T13:30", "packed"),
        ("2027-01-06T15:00", "out_for_delivery"),
        ("2027-01-06T20:00", "delivered"),
    ],
)
def test_display_status_follows_the_clock(at, status):
    dinner = Dinner(dinner_date=WED, state="chosen", plan="two")
    assert rules.display_status(dinner, when(at)) == status


# ---------------------------------------------------------------- prices


def test_prices_match_the_business_doc(db):
    plain = next(r for r in menu(db) if not r.premium)
    assert rules.dinner_price("two", "heat", plain) == 2900
    assert rules.dinner_price("two", "kit", plain) == 2500
    assert rules.dinner_price("solo", "heat", plain) == 1450
    assert rules.dinner_price("family", "kit", plain) == 5000
    premium = db.get(Recipe, 11)
    assert rules.dinner_price("two", "heat", premium) == (1450 + 300) * 2


# ---------------------------------------------------------------- one night's dinner


def test_cannot_choose_a_dinner_with_the_members_allergen(db):
    m = sam(db)
    dinner = rules.get_dinner(db, m, WED)
    blocked = [r for r in menu(db) if rules.allergen_conflict(m, r)]
    assert blocked, "the demo needs at least one blocked dinner for Sam on cut-off day"
    with pytest.raises(rules.DinnerError, match="tree nuts"):
        rules.choose_dinner(db, m, dinner, blocked[0], NOW)


def test_choose_switch_format_and_clear(db):
    m = sam(db)
    dinner = rules.get_dinner(db, m, WED)
    pick = safe(db, m)[0]
    rules.choose_dinner(db, m, dinner, pick, NOW)
    assert dinner.state == "chosen" and dinner.format == "heat"
    assert dinner.price_cents == rules.dinner_price("two", "heat", pick)
    rules.set_format(db, dinner, "kit", NOW)
    assert dinner.price_cents == rules.dinner_price("two", "kit", pick)
    rules.clear_choice(db, dinner, NOW)
    assert dinner.state == "upcoming" and dinner.recipe_id is None


def test_only_tonights_menu_can_be_chosen(db):
    m = sam(db)
    dinner = rules.get_dinner(db, m, WED)
    elsewhere = next(r for r in safe(db, m, THU) if r.id not in {x.id for x in menu(db)})
    with pytest.raises(rules.DinnerError, match="isn't on the menu"):
        rules.choose_dinner(db, m, dinner, elsewhere, NOW)


def test_skip_and_unskip(db):
    m = sam(db)
    dinner = rules.get_dinner(db, m, THU)
    rules.skip_night(db, dinner, NOW)
    assert dinner.state == "skipped"
    with pytest.raises(rules.DinnerError, match="Unskip"):
        rules.choose_dinner(db, m, dinner, safe(db, m, THU)[0], NOW)
    rules.unskip_night(db, dinner, NOW)
    assert dinner.state == "chosen"  # Sam had already chosen Thursday's dinner


def test_no_changes_after_cutoff(db):
    m = sam(db)
    dinner = rules.get_dinner(db, m, WED)
    with pytest.raises(rules.DinnerError, match="cut-off"):
        rules.skip_night(db, dinner, rules.cutoff_at(WED) + timedelta(minutes=1))


def test_menu_not_out_yet(db):
    m = sam(db)
    dinner = rules.get_dinner(db, m, NEXT_MON)
    with pytest.raises(rules.DinnerError, match="isn't out yet"):
        rules.choose_dinner(db, m, dinner, menu(db, NEXT_MON)[0], NOW)


def test_add_a_night_that_isnt_regular(db):
    m = sam(db)  # Monday to Friday
    saturday = date(2027, 1, 9)
    assert rules.get_dinner(db, m, saturday) is None
    dinner = rules.add_night(db, m, saturday, NOW)
    assert dinner.extra and dinner.state == "upcoming"
    with pytest.raises(rules.DinnerError, match="already"):
        rules.add_night(db, m, saturday, NOW)
    with pytest.raises(rules.DinnerError, match="too late"):
        rules.add_night(db, m, date(2027, 1, 5), NOW)
    rules.remove_night(db, dinner, NOW)
    assert rules.get_dinner(db, m, saturday) is None
    with pytest.raises(rules.DinnerError, match="Skip it instead"):
        rules.remove_night(db, rules.get_dinner(db, m, WED), NOW)


def test_changing_regular_nights(db):
    m = sam(db)
    with pytest.raises(rules.DinnerError, match="at least 3"):
        rules.update_plan(db, m, "two", "heat", [0, 1], NOW)
    rules.update_plan(db, m, "family", "kit", [0, 2, 4], NOW)  # Mon, Wed, Fri
    assert rules.get_dinner(db, m, date(2027, 1, 12)) is None  # a Tuesday, no longer regular
    wed = rules.get_dinner(db, m, WED)
    assert wed.plan == "family" and wed.format == "kit"
    assert rules.get_dinner(db, m, date(2027, 1, 5)).state == "locked"  # already locked: unchanged


def test_pause_skips_nights_and_resume_brings_them_back(db):
    m = sam(db)
    until = rules.pause(db, m, 1, NOW)
    assert until == WED + timedelta(days=6)
    assert m.status == "paused"
    assert rules.get_dinner(db, m, WED).skip_reason == "paused"
    with pytest.raises(rules.DinnerError, match="pause"):
        rules.unskip_night(db, rules.get_dinner(db, m, WED), NOW)
    rules.resume(db, m, NOW)
    assert m.status == "active" and rules.get_dinner(db, m, WED).state == "upcoming"


# ---------------------------------------------------------------- cut-off and Chef's choice


def test_chef_choice_avoids_allergens_and_respects_vegetarian(db):
    meals = menu(db)
    m = Member(allergens=["G"], diet="vegetarian")
    pick = rules.chef_choice(m, meals, Counter())
    if pick is not None:
        assert "G" not in pick.allergens and pick.is_vegetarian
    # Allergic to everything: only an allergen-free dinner can qualify, and if there's none, nothing does.
    everything = Member(allergens=list("GDEFCMPTSYL"), diet="none")
    pick = rules.chef_choice(everything, meals, Counter())
    assert pick is None or pick.allergens == []
    with_allergens = [r for r in meals if r.allergens]
    assert rules.chef_choice(everything, with_allergens, Counter()) is None


def test_chef_choice_prefers_popular_dinners(db):
    meals = menu(db)
    m = Member(allergens=[], diet="none")
    assert rules.chef_choice(m, meals, Counter({meals[-1].id: 999})).id == meals[-1].id


def test_lock_fills_unchosen_dinners_and_never_breaks_allergies(db):
    rules.lock_due_dinners(db, rules.cutoff_at(WED) + timedelta(hours=1))
    rows = db.scalars(select(Dinner).where(Dinner.dinner_date == WED)).all()
    assert rows and not [d for d in rows if d.state in ("upcoming", "chosen")]
    for d in rows:
        if d.state == "locked":
            assert d.recipe_id and not rules.allergen_conflict(d.member, d.recipe)
            assert d.price_cents == rules.dinner_price(d.plan, d.format, d.recipe)


def test_history_never_sent_a_member_their_allergen(db):
    for d in db.scalars(select(Dinner).where(Dinner.state == "locked")).all():
        assert not rules.allergen_conflict(d.member, d.recipe), (d.id, d.recipe.name)


# ---------------------------------------------------------------- search


def test_v1_search_only_matches_exact_words(db):
    allrecipes = list(db.scalars(select(Recipe)))
    assert rules.search_and_filter(allrecipes, [], "quick vegetarian dinner") == []
    salmon = rules.search_and_filter(allrecipes, [], "Salmon")
    assert salmon and all("salmon" in r.name.lower() for r in salmon)


def test_filters_combine(db):
    allrecipes = list(db.scalars(select(Recipe)))
    for r in rules.search_and_filter(allrecipes, ["veg", "gf"], ""):
        assert r.is_vegetarian and r.gluten_free
