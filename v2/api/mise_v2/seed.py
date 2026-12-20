"""Builds the sample data described in docs/business.md section 10, plus v2's additions (seed_v2.py).

Run: uv run python -m mise_v2.seed   (wipes and rebuilds the database)

Everything is deterministic (fixed random seed), so every run gives the same members,
dinners, ratings and messages.
"""

from __future__ import annotations

import math
import random
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

from sqlalchemy import insert, text
from sqlalchemy.orm import Session

from .auth import hash_password
from .catalog import RECIPES, ZONES
from .config import DEFAULT_DEMO_NOW, DEMO_PASSWORD
from .db import engine
from .menu_planner import plan_menus
from .models import (
    ActivityEvent,
    CancelRequest,
    ContactMessage,
    DailyMenu,
    Dinner,
    Member,
    MenuItem,
    Rating,
    Recipe,
)
from .rules import (
    MIN_NIGHTS,
    at,
    chef_choice,
    cutoff_at,
    delivered_at,
    dinner_price,
    menu_live_at,
    schedule_dates,
)

HISTORY_START = date(2026, 7, 9)
MENUS_UNTIL = date(2027, 1, 24)
DEMO_NOW = DEFAULT_DEMO_NOW  # Monday 4 Jan 2027, 10am
SAM_EMAIL = "sam.taylor@example.com"

FIRST_NAMES = [
    "Olivia", "Liam", "Charlotte", "Noah", "Amelia", "Jack", "Isla", "William", "Mia", "Oliver",
    "Ava", "Leo", "Grace", "Henry", "Chloe", "Lucas", "Zoe", "Thomas", "Ruby", "James",
    "Emily", "Ethan", "Harper", "Mason", "Sienna", "Hugo", "Matilda", "Arlo", "Ivy", "Max",
    "Aisha", "Wei", "Hana", "Arjun", "Mei", "Rohan", "Yuki", "Diego", "Fatima", "Omar",
    "Lena", "Mateo", "Nina", "Kai", "Tara", "Felix", "Anika", "Sofia", "Daniel", "Jasmine",
]
LAST_NAMES = [
    "Nguyen", "Smith", "Williams", "Brown", "Wilson", "Jones", "Martin", "Lee", "Chen", "Kelly",
    "Patel", "Walker", "Wright", "Robinson", "Thompson", "White", "Hughes", "Edwards", "Green",
    "Hall", "Wood", "Harris", "Lewis", "Clarke", "Young", "King", "Mitchell", "Wang", "Singh",
    "Cooper", "Ryan", "Morris", "Kumar", "Tan", "Rossi", "Murphy", "Ward", "Bell", "Lim",
    "Russo", "Scott", "Baker", "Hill", "Kim", "Ahmed", "Costa", "Murray", "Novak", "Reid", "Fraser",
]
STREETS = [
    "Addison Rd", "Victoria Rd", "Enmore Rd", "Crown St", "Bourke St", "Oxford St", "Glebe Point Rd",
    "Miller St", "Alexander St", "Military Rd", "Botany Rd", "Princes Hwy", "Railway Pde",
    "Livingstone Rd", "Wardell Rd", "Norton St", "Avoca St", "Falcon St", "King St", "Bay St",
]
LEAVE_AT = ["Front door", "Front door", "Front door", "Side gate", "Building lobby", "Back porch"]

# (persona, outcome) counts. See docs/business.md section 10.
MIX = (
    [("steady", "active")] * 106 + [("busy", "active")] * 30 + [("picky", "active")] * 22
    + [("steady", "paused")] * 4 + [("busy", "paused")] * 6 + [("picky", "paused")] * 2
    + [("drifting", "cancelled")] * 20 + [("picky", "cancelled")] * 6 + [("busy", "cancelled")] * 4
)
assert len(MIX) == 200

SKIP_P = {"steady": 0.05, "busy": 0.25, "picky": 0.10, "drifting": 0.08}  # per night
SELF_PICK_P = {"steady": 0.75, "busy": 0.45, "picky": 0.9, "drifting": 0.6}
RATE_P = {"steady": 0.6, "busy": 0.3, "picky": 0.7, "drifting": 0.4}
LOGINS_PER_WEEK = {"steady": 2.5, "busy": 1.5, "picky": 3.0, "drifting": 2.5}
STAR_SHIFT = {"steady": 0.1, "busy": 0.0, "picky": -0.8, "drifting": -0.2}
CONTACTS_PER_WEEK = {"steady": 0.2, "busy": 0.25, "picky": 0.45, "drifting": 0.45}
HOLIDAYS = (date(2026, 12, 24), date(2027, 1, 3))

CUISINES = sorted({r["cuisine"] for r in RECIPES})

CONTACT_TOPICS = {
    "delivery": (0.25, [
        "Hi, what time will my dinner arrive on {day}? I need to know if someone will be home.",
        "My dinner hasn't arrived yet and it's nearly 7pm. Is it still coming?",
        "Can you tell me where my delivery is up to?",
    ]),
    "change_box": (0.20, [
        "I tried to change my dinner for {day} but couldn't find where to do it.",
        "How do I skip next week? I'm away.",
        "Can I add Saturday this week? It's not one of my usual nights.",
    ]),
    "missing_item": (0.15, [
        "The {meal} kit was missing the sauce sachet.",
        "My dinner ({meal}) didn't arrive on {day}.",
        "The ice packs had melted and the chicken didn't feel cold. Not happy.",
    ]),
    "allergen": (0.10, [
        "Does {meal} contain any nuts? My son is allergic.",
        "Is {meal} safe for someone who can't have gluten?",
        "Can you confirm what's in the sauce for {meal}? I have a sesame allergy.",
    ]),
    "billing": (0.10, [
        "I was charged for a night I thought I skipped. Can you check?",
        "Why was my dinner more expensive this week?",
        "Can I get a receipt for last month?",
    ]),
    "pause_cancel": (0.10, [
        "I'd like to cancel my subscription please.",
        "Can I pause for a month while we travel?",
        "Thinking of stopping, it's getting a bit pricey for us.",
    ]),
    "recipe": (0.10, [
        "Can I heat the {meal} in an air fryer?",
        "How long does the {meal} keep in the fridge?",
        "The recipe card for {meal} says 25 minutes but it took me 45. Any tips?",
    ]),
}
COMPLAINT_LINES = [
    "Honestly the portions have been too small for us lately.",
    "The menu feels like the same few dinners every week.",
    "It's getting expensive compared to just cooking ourselves.",
    "Two late deliveries in a row now. Pretty frustrating.",
    "The dinners have been a bit bland the last few weeks.",
]
CANCEL_REASONS = [
    ("Too expensive", 0.3), ("Not enough variety", 0.2), ("Portions too small", 0.12),
    ("Cooking takes too long", 0.12), ("Moving out of the delivery area", 0.1),
    ("Just taking a break", 0.16),
]
GOOD_COMMENTS = ["Loved this one.", "Would happily get this again.", "Kids ate every bite.", "Really fresh.", "Easy and tasty."]
MID_COMMENTS = ["Fine, nothing special.", "A bit too much prep for a weeknight.", "Good but needed more sauce."]
BAD_COMMENTS = ["Portion was small.", "Quite bland.", "Not for us.", "Veg was a bit tired.", "Didn't reheat well."]
SPICY_COMMENTS = ["Way too spicy for us.", "Too hot for the kids."]


@dataclass
class Sim:
    member: Member
    persona: str
    outcome: str
    affinity: dict[str, float]
    spice_tolerance: int
    cancel_on: date | None = None
    pause_from: date | None = None
    pause_until: date | None = None


def _poisson(rng: random.Random, lam: float) -> int:
    limit, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= limit:
            return k
        k += 1


def _rand_dt(rng: random.Random, start: datetime, end: datetime) -> datetime:
    return start + (end - start) * rng.random()


def _days(first: date, last: date) -> list[date]:
    return [first + timedelta(days=i) for i in range((last - first).days + 1)]


def _weeks_until(d: date, target: date | None) -> float | None:
    return None if target is None else (target - d).days / 7


def _pick_nights(rng: random.Random) -> list[int]:
    count = rng.choices([3, 4, 5, 6, 7], weights=[25, 30, 30, 8, 7])[0]
    days = list(range(7))
    weights = [1.0, 1.0, 1.0, 1.0, 0.9, 0.5, 0.5]
    chosen: list[int] = []
    while len(chosen) < count:
        d = rng.choices(days, weights=weights)[0]
        i = days.index(d)
        days.pop(i)
        weights.pop(i)
        chosen.append(d)
    return sorted(chosen)


def _make_members(rng: random.Random, pw_hash: str) -> list[Sim]:
    names = [(f, l) for f in FIRST_NAMES for l in LAST_NAMES]
    rng.shuffle(names)
    names = [n for n in names if n != ("Sam", "Taylor")][:199]
    mix = list(MIX)
    mix.remove(("steady", "active"))
    rng.shuffle(mix)
    mix.insert(0, ("steady", "active"))
    names.insert(0, ("Sam", "Taylor"))
    suburbs = [(s, pc, zone) for zone, items in ZONES.items() for s, pc in items]

    sims: list[Sim] = []
    for i, ((first, last), (persona, outcome)) in enumerate(zip(names, mix)):
        if outcome == "cancelled":
            joined = date(2026, 2, 10) + timedelta(days=rng.randint(0, 210))
            earliest = max(joined + timedelta(days=42), date(2026, 8, 6))
            cancel_on = earliest + timedelta(days=rng.randint(0, max(0, (date(2026, 12, 28) - earliest).days)))
        else:
            cancel_on = None
            if rng.random() < 0.7:
                joined = date(2026, 2, 10) + timedelta(days=rng.randint(0, 149))
            else:
                joined = date(2026, 7, 9) + timedelta(days=rng.randint(0, 164))
        allergens: list[str] = []
        if rng.random() < 0.25:
            pool = ["G"] * 30 + ["D"] * 25 + ["P"] * 12 + ["T"] * 12 + ["F"] * 7 + ["C"] * 7 + ["E"] * 4 + ["S"] * 3
            allergens = sorted({rng.choice(pool) for _ in range(rng.choice([1, 1, 1, 2]))})
        diet = "vegetarian" if rng.random() < 0.15 else "none"
        suburb, postcode, zone = rng.choice(suburbs)
        member = Member(
            email=f"{first}.{last}@example.com".lower(),
            password_hash=pw_hash,
            first_name=first,
            last_name=last,
            phone=f"04{rng.randint(10, 99)} {rng.randint(100, 999)} {rng.randint(100, 999)}",
            plan=rng.choices(["solo", "two", "family"], weights=[20, 50, 30])[0],
            default_format="heat" if rng.random() < 0.6 else "kit",
            delivery_days=_pick_nights(rng),
            address_line=f"{rng.randint(1, 240)} {rng.choice(STREETS)}",
            suburb=suburb,
            postcode=postcode,
            zone=zone,
            leave_at=rng.choice(LEAVE_AT),
            allergens=allergens,
            diet=diet,
            status=outcome,
            joined_at=at(joined, rng.randint(7, 21), rng.randint(0, 59)),
            cancelled_at=at(cancel_on, rng.randint(9, 17), rng.randint(0, 59)) if cancel_on else None,
            sample_persona=persona,
        )
        sim = Sim(member=member, persona=persona, outcome=outcome,
                  affinity={c: rng.gauss(0, 0.6) for c in CUISINES},
                  spice_tolerance=rng.choice([0, 1, 1, 2, 2, 2, 3]), cancel_on=cancel_on)
        if outcome == "paused":
            sim.pause_from = rng.choice([date(2026, 12, 21), date(2026, 12, 28), date(2027, 1, 4)])
            sim.pause_until = rng.choice([date(2027, 1, 10), date(2027, 1, 17), date(2027, 1, 24), date(2027, 1, 31)])
            member.paused_until = sim.pause_until
        if i == 0:  # Sam Taylor, the demo login
            member.plan, member.default_format, member.delivery_days = "two", "heat", [0, 1, 2, 3, 4]
            member.suburb, member.postcode, member.zone = "Marrickville", "2204", "Inner West"
            member.address_line, member.allergens, member.diet = "18 Addison Rd", ["T"], "none"
            member.joined_at = at(date(2026, 3, 12), 19, 20)
            member.leave_at = "Front door"
            sim.affinity.update({"Japanese": 0.9, "Italian": 0.6, "Middle Eastern": 0.5})
            sim.spice_tolerance = 2
        assert len(member.delivery_days) >= MIN_NIGHTS
        sims.append(sim)
    return sims


def _eligible(sim: Sim, menu: list[Recipe]) -> list[Recipe]:
    m = sim.member
    return [r for r in menu if not set(r.allergens) & set(m.allergens)
            and (m.diet == "none" or r.is_vegetarian)]


def _pick(rng: random.Random, sim: Sim, menu: list[Recipe]) -> Recipe | None:
    ok = _eligible(sim, menu)
    if not ok:
        return None
    weights = [math.exp(2 * sim.affinity[r.cuisine]) * (0.4 if r.spice > sim.spice_tolerance else 1.0) for r in ok]
    return rng.choices(ok, weights=weights)[0]


def _stars(rng: random.Random, sim: Sim, recipe: Recipe, d: date) -> int:
    base = 3.9 + sim.affinity[recipe.cuisine] + STAR_SHIFT[sim.persona]
    w = _weeks_until(d, sim.cancel_on)
    if sim.persona == "drifting" and w is not None and w <= 6:
        base -= 1.0
    if recipe.spice > sim.spice_tolerance:
        base -= 0.9
    return max(1, min(5, round(base + rng.gauss(0, 0.6))))


def migrate(conn) -> None:
    from alembic import command
    from alembic.config import Config

    cfg = Config(str(Path(__file__).resolve().parent.parent / "alembic.ini"))
    cfg.set_main_option("script_location", str(Path(__file__).resolve().parent.parent / "migrations"))
    cfg.attributes["connection"] = conn
    command.upgrade(cfg, "head")


def run(db: Session) -> dict[str, int]:
    rng = random.Random(20260709)
    # Start from an empty schema, so tables from an older model don't linger.
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public;"))
        migrate(conn)  # the tables come from the Alembic migrations, the same way production gets them

    recipes = {d["id"]: Recipe(**d) for d in RECIPES}
    db.add_all(recipes.values())
    db.flush()

    plans = plan_menus(RECIPES, HISTORY_START, MENUS_UNTIL, random.Random(7))
    menus: dict[date, list[Recipe]] = {}
    for d, items in plans.items():
        db.add(DailyMenu(menu_date=d, published_at=menu_live_at(d)))
        menus[d] = [recipes[rid] for _, rid, _ in items]
    db.flush()
    db.execute(insert(MenuItem), [
        {"menu_date": d, "recipe_id": rid, "slot": slot, "position": pos, "is_new": new}
        for d, items in plans.items() for pos, (slot, rid, new) in enumerate(items)
    ])

    sims = _make_members(rng, hash_password(DEMO_PASSWORD, salt="mise-sample-data"))
    db.add_all(s.member for s in sims)
    db.flush()
    sam = sims[0]

    counts: Counter[int] = Counter()
    events: list[dict] = []
    ratings: list[dict] = []
    contacts: list[dict] = []
    n_dinners = 0
    schedule = schedule_dates(DEMO_NOW)  # 4–17 Jan: the nights members see on the demo clock

    for d in _days(HISTORY_START, schedule[-1]):
        cutoff = cutoff_at(d)
        locked = cutoff <= DEMO_NOW
        live = menu_live_at(d) <= DEMO_NOW
        menu = menus[d]
        day_dinners: list[tuple[Sim, Dinner]] = []
        for sim in sims:
            m = sim.member
            if m.joined_at >= cutoff or (sim.cancel_on and at(sim.cancel_on, 0) <= cutoff):
                continue
            w = _weeks_until(d, sim.cancel_on)
            paused = sim.pause_from is not None and sim.pause_from <= d <= sim.pause_until

            # Activity on past days: logins, page views, contact messages, cancel-page visits.
            if d < DEMO_NOW.date():
                lam = LOGINS_PER_WEEK[sim.persona] / 7
                if sim.persona == "drifting" and w is not None and w < 8:
                    lam *= max(0.1, w / 8)
                if paused:
                    lam = 0.05
                for _ in range(_poisson(rng, lam)):
                    t = _rand_dt(rng, at(d, 7), at(d, 22))
                    events.append({"member_id": m.id, "kind": "login", "path": "/login", "at": t})
                    for path in rng.sample(["/menu", "/dinners", "/orders", "/account"], rng.randint(1, 3)):
                        events.append({"member_id": m.id, "kind": "page_view", "path": path, "at": t + timedelta(minutes=rng.randint(1, 15))})
                if sim.cancel_on and w is not None and 0 < w <= 3 and sim.persona == "drifting" and rng.random() < 0.07:
                    events.append({"member_id": m.id, "kind": "cancel_page_view", "path": "/account/cancel",
                                   "at": _rand_dt(rng, at(d, 8), at(d, 22))})
                if not paused and rng.random() < CONTACTS_PER_WEEK[sim.persona] / 7:
                    topic = rng.choices(list(CONTACT_TOPICS), weights=[v[0] for v in CONTACT_TOPICS.values()])[0]
                    msg = rng.choice(CONTACT_TOPICS[topic][1]).format(
                        meal=rng.choice(menu).name, day=f"{d.strftime('%A')} {d.day} {d.strftime('%b')}")
                    if sim.persona in ("picky", "drifting") and rng.random() < 0.4:
                        topic, msg = "feedback", rng.choice(COMPLAINT_LINES)
                    contacts.append({"member_id": m.id, "name": m.full_name, "email": m.email, "topic": topic,
                                     "message": msg, "status": "closed",
                                     "created_at": _rand_dt(rng, at(d, 8), at(d, 21))})

            # Is there a dinner tonight? Regular nights, plus the odd extra night.
            regular = d.weekday() in m.delivery_days
            extra = not regular and sim.outcome == "active" and rng.random() < 0.02
            if not (regular or extra):
                continue
            if d > schedule[-1] or (not locked and sim.outcome == "cancelled"):
                continue
            dinner = Dinner(member_id=m.id, dinner_date=d, plan=m.plan, format=m.default_format, extra=extra)
            if rng.random() < 0.1:
                dinner.format = "kit" if dinner.format == "heat" else "heat"

            if paused:
                dinner.state, dinner.skip_reason = "skipped", "paused"
            else:
                p_skip = SKIP_P[sim.persona]
                if sim.persona == "drifting" and w is not None and w <= 6:
                    p_skip = 0.08 + (6 - w) / 6 * 0.55
                if HOLIDAYS[0] <= d <= HOLIDAYS[1]:
                    p_skip += 0.15
                if not live:
                    p_skip = 0.05  # menu not out yet: only a few skip this far ahead
                if sim is sam and not locked:
                    p_skip = 0.0
                if rng.random() < p_skip:
                    dinner.state, dinner.skip_reason = "skipped", "member"
                elif locked:
                    # Past the cut-off as of the demo clock: chosen or Chef's choice, then locked.
                    recipe = _pick(rng, sim, menu) if rng.random() < SELF_PICK_P[sim.persona] else None
                    if recipe is None:
                        recipe = chef_choice(m, menu, counts)
                        dinner.chef_choice = recipe is not None
                    if recipe is None:
                        dinner.state = "held"
                    else:
                        dinner.recipe_id, dinner.state = recipe.id, "locked"
                        dinner.price_cents = dinner_price(m.plan, dinner.format, recipe)
                        counts[recipe.id] += 1
                    dinner.locked_at = cutoff
                elif live:
                    # Before the cut-off with the menu out: some have chosen already.
                    p_choose = 0.55 if d == DEMO_NOW.date() + timedelta(days=2) else 0.35
                    if sim is sam:
                        p_choose = 0.0 if d.weekday() == 2 else (1.0 if d.weekday() == 3 else 0.0)
                    recipe = _pick(rng, sim, menu) if rng.random() < p_choose else None
                    if recipe is not None:
                        dinner.recipe_id, dinner.state = recipe.id, "chosen"
                        dinner.price_cents = dinner_price(m.plan, dinner.format, recipe)
                        dinner.chosen_at = _rand_dt(rng, menu_live_at(d), DEMO_NOW)
            db.add(dinner)
            day_dinners.append((sim, dinner))
            n_dinners += 1
        db.flush()

        # Ratings for delivered dinners, a day or two later.
        if delivered_at(d) < DEMO_NOW:
            for sim, dinner in day_dinners:
                if dinner.state != "locked":
                    continue
                p = RATE_P[sim.persona]
                w = _weeks_until(d, sim.cancel_on)
                if sim.persona == "drifting" and w is not None and w <= 6:
                    p *= 0.5
                if rng.random() > p:
                    continue
                recipe = recipes[dinner.recipe_id]
                stars = _stars(rng, sim, recipe, d)
                comment = None
                if rng.random() < 0.25:
                    if stars <= 2 and recipe.spice > sim.spice_tolerance:
                        comment = rng.choice(SPICY_COMMENTS)
                    else:
                        comment = rng.choice(GOOD_COMMENTS if stars >= 4 else MID_COMMENTS if stars == 3 else BAD_COMMENTS)
                when = min(delivered_at(d) + timedelta(hours=rng.randint(14, 60)), DEMO_NOW - timedelta(hours=1))
                ratings.append({"member_id": sim.member.id, "dinner_id": dinner.id, "recipe_id": recipe.id,
                                "stars": stars, "comment": comment, "created_at": when})

    # Cancellations: each cancelled member asked through the cancel form first.
    for sim in sims:
        if sim.cancel_on is None:
            continue
        m = sim.member
        visit = m.cancelled_at - timedelta(days=rng.randint(1, 3), hours=rng.randint(0, 8))
        events.append({"member_id": m.id, "kind": "cancel_page_view", "path": "/account/cancel", "at": visit})
        reason = rng.choices([r for r, _ in CANCEL_REASONS], weights=[w for _, w in CANCEL_REASONS])[0]
        db.add(CancelRequest(member_id=m.id, reason=reason, details=None, status="done", created_at=visit))

    # A few active members looked at the cancel page and stayed.
    for sim in sims[1:]:
        if sim.outcome == "active" and rng.random() < 0.04:
            d = HISTORY_START + timedelta(days=rng.randint(0, 170))
            events.append({"member_id": sim.member.id, "kind": "cancel_page_view", "path": "/account/cancel", "at": at(d, 20)})

    for rows, table in [(events, ActivityEvent), (ratings, Rating), (contacts, ContactMessage)]:
        if rows:
            db.execute(insert(table), rows)
    db.commit()

    from .seed_v2 import seed_extras  # v2: kitchen data, staff, taste profiles, chats, risk scores

    extras = seed_extras(db, sims, recipes, random.Random(20261102))
    return {
        **extras,
        "recipes": len(recipes),
        "daily menus": len(plans),
        "members": len(sims),
        "dinners": n_dinners,
        "ratings": len(ratings),
        "events": len(events),
        "contact messages": len(contacts),
    }


def main() -> None:
    from .db import SessionLocal

    with SessionLocal() as db:
        summary = run(db)
    for k, v in summary.items():
        print(f"{k:>18}: {v}")


if __name__ == "__main__":
    main()
