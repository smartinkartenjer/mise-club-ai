"""Fixed business data for Mise Club: recipes, allergens, delivery zones.

Mirrors docs/business.md. tests/test_catalog.py checks the two stay in step.
"""

from datetime import date

ALLERGENS: dict[str, str] = {
    "G": "Gluten",
    "D": "Milk",
    "E": "Egg",
    "F": "Fish",
    "C": "Crustacea",
    "M": "Mollusc",
    "P": "Peanut",
    "T": "Tree nuts",
    "S": "Sesame",
    "Y": "Soy",
    "L": "Lupin",
}

ZONES: dict[str, list[tuple[str, str]]] = {
    "Inner West": [
        ("Marrickville", "2204"), ("Newtown", "2042"), ("Leichhardt", "2040"),
        ("Ashfield", "2131"), ("Dulwich Hill", "2203"), ("Petersham", "2049"),
    ],
    "City & East": [
        ("Surry Hills", "2010"), ("Paddington", "2021"), ("Bondi", "2026"),
        ("Randwick", "2031"), ("Redfern", "2016"), ("Darlinghurst", "2010"),
    ],
    "Lower North Shore": [
        ("North Sydney", "2060"), ("Crows Nest", "2065"), ("Mosman", "2088"),
        ("Chatswood", "2067"), ("Neutral Bay", "2089"),
    ],
    "Inner South": [
        ("Mascot", "2020"), ("Rockdale", "2216"), ("Kogarah", "2217"),
        ("Sydenham", "2044"), ("Arncliffe", "2205"),
    ],
}

SUBURBS: dict[str, tuple[str, str]] = {
    suburb: (postcode, zone) for zone, items in ZONES.items() for suburb, postcode in items
}
POSTCODES: set[str] = {postcode for postcode, _ in SUBURBS.values()}

_LAUNCH = date(2026, 2, 5)

# (id, name, description, cuisine, protein, diet, allergens, minutes, spice, premium, launched_on)
# diet: "veg" (vegetarian), "vegan", or None. GF/DF are derived from allergens, never stored.
_R = [
    (1, "Miso salmon with sesame greens and jasmine rice", "Miso-glazed salmon, bok choy and broccolini with toasted sesame, over jasmine rice.", "Japanese", "Salmon", None, "FYS", 25, 0, False, _LAUNCH),
    (2, "Lamb kofta flatbreads with tzatziki", "Spiced lamb kofta in warm flatbreads with cucumber tzatziki, pickled onion and mint.", "Middle Eastern", "Lamb", None, "GD", 25, 1, False, _LAUNCH),
    (3, "Pumpkin and sage risotto", "Creamy arborio with roast Kent pumpkin, crisp sage and parmesan.", "Italian", "None", "veg", "D", 35, 0, False, _LAUNCH),
    (4, "Chicken laksa", "Coconut curry broth with poached chicken, rice noodles, bean sprouts and lime.", "Malaysian", "Chicken", None, "CY", 30, 2, False, _LAUNCH),
    (5, "Black bean tacos with lime slaw", "Smoky black beans in corn tortillas with crunchy lime slaw and avocado.", "Mexican", "Beans", "vegan", "", 20, 1, False, _LAUNCH),
    (6, "Garlic lemon chicken with roast potatoes and broccolini", "Roast chicken thighs with garlic and lemon, crisp potatoes and charred broccolini.", "Modern Australian", "Chicken", None, "", 35, 0, False, _LAUNCH),
    (7, "Mushroom pappardelle", "Egg pappardelle with mixed mushrooms, thyme, garlic and parmesan.", "Italian", "None", "veg", "GED", 25, 0, False, _LAUNCH),
    (8, "Chipotle beef bowl", "Chipotle beef with rice, black beans, corn salsa and sour cream.", "Mexican", "Beef", None, "D", 25, 2, False, _LAUNCH),
    (9, "Halloumi and freekeh salad", "Grilled halloumi over freekeh with tomato, cucumber, herbs and lemon.", "Mediterranean", "Halloumi", "veg", "GD", 20, 0, False, _LAUNCH),
    (10, "Lemon herb salmon with pearl couscous", "Pan-fried salmon on herbed pearl couscous with roast tomatoes and yoghurt.", "Mediterranean", "Salmon", None, "FGD", 25, 0, False, _LAUNCH),
    (11, "Beef rump with roast potatoes and rocket", "Seared beef rump with herb butter, roast potatoes and a rocket salad.", "Modern Australian", "Beef", None, "D", 30, 0, True, _LAUNCH),
    (12, "Roast eggplant rigatoni", "Rigatoni with roast eggplant, tomato, basil and shaved parmesan.", "Italian", "None", "veg", "GD", 30, 1, False, _LAUNCH),
    (13, "Lemon chicken with broccolini and chickpeas", "Lemon chicken with crispy chickpeas, broccolini and garlic yoghurt.", "Mediterranean", "Chicken", None, "D", 25, 0, False, _LAUNCH),
    (14, "Slow-cooked beef ragu with pappardelle", "Rich beef and tomato ragu over egg pappardelle with parmesan and parsley.", "Italian", "Beef", None, "GED", 30, 0, False, _LAUNCH),
    (15, "Chickpea and roast vegetable curry with coconut rice", "Chickpeas and roast vegetables in a fragrant curry, with coconut rice.", "Indian", "Chickpeas", "vegan", "", 30, 2, False, _LAUNCH),
    (16, "Roast cauliflower dahl", "Red lentil dahl with roast cauliflower, spinach and coriander.", "Indian", "Lentils", "vegan", "", 30, 1, False, _LAUNCH),
    (17, "Teriyaki chicken rice bowl", "Teriyaki chicken over rice with edamame, cucumber and sesame.", "Japanese", "Chicken", None, "GYS", 20, 0, False, _LAUNCH),
    (18, "Thai basil pork stir-fry", "Pork mince with chilli, garlic and Thai basil, served with rice.", "Thai", "Pork", None, "GYF", 15, 3, False, _LAUNCH),
    (19, "Prawn and chorizo paella", "Saffron rice with prawns, chorizo, capsicum and peas.", "Spanish", "Prawns", None, "C", 35, 1, True, _LAUNCH),
    (20, "Barramundi with salsa verde and crushed potatoes", "Crisp-skin barramundi with salsa verde, crushed potatoes and greens.", "Modern Australian", "Barramundi", None, "F", 25, 0, True, _LAUNCH),
    (21, "Korean beef bulgogi with kimchi rice", "Sweet-savoury bulgogi beef with kimchi fried rice and spring onion.", "Korean", "Beef", None, "GYSF", 20, 2, False, _LAUNCH),
    (22, "Pork and fennel sausage orecchiette", "Orecchiette with pork and fennel sausage, broccoli and chilli.", "Italian", "Pork", None, "GD", 25, 1, False, _LAUNCH),
    (23, "Tofu katsu curry", "Panko-crumbed tofu with Japanese curry sauce, rice and pickles.", "Japanese", "Tofu", "vegan", "GY", 30, 1, False, _LAUNCH),
    (24, "Spiced lamb shoulder with freekeh and pomegranate", "Slow-roast spiced lamb with freekeh, pistachio, pomegranate and yoghurt.", "Middle Eastern", "Lamb", None, "GTD", 35, 1, True, _LAUNCH),
    (25, "Lemongrass chicken noodle salad", "Lemongrass chicken over vermicelli with herbs, pickled carrot and peanuts.", "Vietnamese", "Chicken", None, "FP", 20, 1, False, _LAUNCH),
    (26, "Hoisin duck pancakes", "Roast duck with hoisin, cucumber and spring onion in soft pancakes.", "Chinese", "Duck", None, "GYS", 25, 0, True, _LAUNCH),
    (27, "Potato gnocchi with burnt butter, peas and ricotta", "Pan-fried gnocchi with burnt butter, peas, lemon and ricotta.", "Italian", "None", "veg", "GED", 20, 0, False, _LAUNCH),
    (28, "Fish tacos with chipotle mayo", "Crumbed hake in flour tortillas with cabbage, chipotle mayo and lime.", "Mexican", "Hake", None, "FEG", 20, 2, False, _LAUNCH),
    (29, "Shakshuka with feta and flatbread", "Eggs baked in spiced tomato and capsicum with feta and warm flatbread.", "Middle Eastern", "Eggs", "veg", "EDG", 25, 2, False, _LAUNCH),
    (30, "Chicken souvlaki with Greek salad", "Oregano chicken skewers with Greek salad, tzatziki and pita.", "Greek", "Chicken", None, "DG", 25, 0, False, _LAUNCH),
    (31, "Satay tofu with greens and rice", "Crispy tofu in peanut satay sauce with Asian greens and rice.", "Indonesian", "Tofu", "vegan", "PYG", 20, 1, False, _LAUNCH),
    (32, "Moroccan beef tagine with couscous", "Slow-cooked beef with apricot, chickpeas and ras el hanout, over couscous.", "North African", "Beef", None, "G", 35, 1, False, _LAUNCH),
    (33, "Sri Lankan fish curry", "Hake in a coconut and curry-leaf sauce with rice and sambol.", "Sri Lankan", "Hake", None, "F", 30, 2, False, _LAUNCH),
    (34, "Butter chicken with naan", "Tender chicken in a mild tomato and cashew butter sauce, with naan.", "Indian", "Chicken", None, "DGT", 30, 1, False, _LAUNCH),
    (35, "Spinach and ricotta cannelloni", "Cannelloni filled with spinach and ricotta, baked in tomato sauce.", "Italian", "None", "veg", "GED", 40, 0, False, date(2026, 10, 8)),
    (36, "Pork gyoza noodle soup", "Pork gyoza and ramen noodles in a ginger soy broth with greens.", "Japanese", "Pork", None, "GYS", 20, 1, False, date(2026, 11, 5)),
    (37, "Mexican stuffed sweet potatoes", "Roast sweet potatoes filled with spiced beans, corn salsa and avocado.", "Mexican", "Beans", "vegan", "", 35, 1, False, date(2026, 12, 3)),
    (38, "Chicken pesto pasta with semi-dried tomatoes", "Penne with chicken, basil pesto, semi-dried tomatoes and rocket.", "Italian", "Chicken", None, "GDT", 20, 0, False, date(2026, 12, 24)),
    (39, "Salmon poke bowl", "Marinated salmon over sushi rice with edamame, avocado and sesame.", "Hawaiian", "Salmon", None, "FYSG", 15, 1, False, date(2027, 1, 7)),
    (40, "Mushroom and lentil cottage pie", "Mushroom and lentil filling under a golden mashed potato top.", "Modern Australian", "Lentils", "veg", "D", 40, 0, False, date(2027, 1, 7)),
]


def _slug(name: str) -> str:
    out = "".join(c.lower() if c.isalnum() else "-" for c in name)
    while "--" in out:
        out = out.replace("--", "-")
    return out.strip("-")


RECIPES: list[dict] = [
    {
        "id": rid,
        "slug": _slug(name),
        "name": name,
        "description": desc,
        "cuisine": cuisine,
        "protein": protein,
        "diet": diet,
        "allergens": list(allergens),
        "minutes": minutes,
        "spice": spice,
        "premium": premium,
        "launched_on": launched,
    }
    for (rid, name, desc, cuisine, protein, diet, allergens, minutes, spice, premium, launched) in _R
]
