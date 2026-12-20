"""The recipe library matches docs/business.md section 4."""

from mise_v1.catalog import ALLERGENS, RECIPES


def test_forty_recipes_with_unique_ids_and_slugs():
    assert [r["id"] for r in RECIPES] == list(range(1, 41))
    assert len({r["slug"] for r in RECIPES}) == 40


def test_allergen_codes_are_known():
    for r in RECIPES:
        assert set(r["allergens"]) <= set(ALLERGENS), r["name"]


def test_library_counts_match_the_business_doc():
    veg = [r for r in RECIPES if r["diet"] in ("veg", "vegan")]
    assert len(veg) == 14
    assert sum(r["diet"] == "vegan" for r in RECIPES) == 6
    assert sum("G" not in r["allergens"] for r in RECIPES) == 16
    assert sum(r["minutes"] <= 25 for r in RECIPES) == 23
    assert sum(r["premium"] for r in RECIPES) == 5


def test_vegetarian_meals_have_no_meat_or_fish():
    meat = {"Salmon", "Lamb", "Chicken", "Beef", "Pork", "Prawns", "Barramundi", "Duck", "Hake"}
    for r in RECIPES:
        if r["diet"]:
            assert r["protein"] not in meat, r["name"]
            assert "F" not in r["allergens"] and "C" not in r["allergens"], r["name"]


def test_vegan_meals_have_no_milk_or_egg():
    for r in RECIPES:
        if r["diet"] == "vegan":
            assert not {"D", "E"} & set(r["allergens"]), r["name"]
