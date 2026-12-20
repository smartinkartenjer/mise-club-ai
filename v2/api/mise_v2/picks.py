"""Choosing a dinner for each of a member's nights.

Plain, explainable scoring, not AI: it learns from the member's star ratings and taste
profile, never picks an allergen or (for vegetarians) meat or fish, and returns the facts
behind each pick. The chat helper turns those facts into a one-line reason.

`as_of` lets the evals score picks using only ratings made before a date (held-back test).
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import rules
from .models import Dinner, Member, Rating, Recipe, TasteProfile


@dataclass
class Signals:
    by_recipe: dict[int, float] = field(default_factory=dict)  # average stars per recipe
    by_cuisine: dict[str, float] = field(default_factory=dict)
    by_protein: dict[str, float] = field(default_factory=dict)
    count: int = 0


@dataclass
class Pick:
    recipe: Recipe
    score: float
    facts: list[str]


def member_signals(db: Session, member: Member, as_of: datetime | None = None) -> Signals:
    q = select(Rating.recipe_id, Rating.stars).where(Rating.member_id == member.id)
    if as_of is not None:
        q = q.where(Rating.created_at < as_of)
    rows = db.execute(q).all()
    recipes = {r.id: r for r in db.scalars(select(Recipe))}
    per_recipe: dict[int, list[int]] = defaultdict(list)
    per_cuisine: dict[str, list[int]] = defaultdict(list)
    per_protein: dict[str, list[int]] = defaultdict(list)
    for rid, stars in rows:
        per_recipe[rid].append(stars)
        per_cuisine[recipes[rid].cuisine].append(stars)
        per_protein[recipes[rid].protein].append(stars)
    avg = lambda d: {k: sum(v) / len(v) for k, v in d.items()}  # noqa: E731
    return Signals(avg(per_recipe), avg(per_cuisine), avg(per_protein), len(rows))


def popularity(db: Session) -> dict[int, float]:
    """Share of all locked dinners that were each recipe: Chef's choice's measure (the v1 baseline)."""
    rows = dict(db.execute(select(Dinner.recipe_id, func.count()).where(Dinner.state == "locked")
                           .group_by(Dinner.recipe_id)).all())
    total = sum(rows.values()) or 1
    return {rid: n / total for rid, n in rows.items() if rid}


def score(member: Member, profile: TasteProfile | None, recipe: Recipe, sig: Signals,
          pop: dict[int, float], fmt: str = "heat") -> tuple[float, list[str]]:
    """Higher is better. Returns the score and the plain facts behind it."""
    facts: list[str] = []
    s = 3.0 + 10 * pop.get(recipe.id, 0)  # a gentle nudge towards dishes most members enjoy

    if recipe.id in sig.by_recipe:
        stars = sig.by_recipe[recipe.id]
        s += (stars - 3.2) * 1.6
        if stars >= 4:  # only positive facts become reasons; a lukewarm rating just lowers the score
            facts.append(f"you rated it {stars:.0f}★ before")
    if recipe.cuisine in sig.by_cuisine:
        c = sig.by_cuisine[recipe.cuisine]
        s += (c - 3.4) * 1.2
        if c >= 4:
            facts.append(f"you rate {recipe.cuisine} dinners {c:.1f}★ on average")
    if recipe.protein in sig.by_protein:
        s += (sig.by_protein[recipe.protein] - 3.4) * 0.6

    if profile:
        likes = {x.lower() for x in profile.likes}
        dislikes = {x.lower() for x in profile.dislikes}
        text = f"{recipe.name} {recipe.description}".lower()
        if recipe.cuisine.lower() in likes:
            s += 1.0
            facts.append(f"you told us you like {recipe.cuisine} food")
        hit = next((d for d in dislikes if d and d in text), None)
        if hit:
            s -= 3.0
            facts.append(f"contains {hit}, which you don't like")
        if recipe.spice > profile.spice_max:
            s -= 1.5 * (recipe.spice - profile.spice_max)
            facts.append("spicier than you usually like")
        elif recipe.spice <= profile.spice_max and profile.spice_max <= 1:
            facts.append("mild, the way you like it")
        if fmt == "kit" and profile.max_cook_minutes and recipe.minutes > profile.max_cook_minutes:
            s -= 1.0
            facts.append(f"takes {recipe.minutes} min to cook, longer than you like")
        elif fmt == "kit" and recipe.minutes <= 20:
            facts.append(f"only {recipe.minutes} min to cook")
    return s, facts


def best_for_night(db: Session, member: Member, day: date, *, profile: TasteProfile | None = None,
                   sig: Signals | None = None, pop: dict[int, float] | None = None,
                   fmt: str | None = None) -> list[Pick]:
    """The night's dinners this member can have, best first. Allergens and diet are hard rules."""
    profile = profile if profile is not None else db.get(TasteProfile, member.id)
    sig = sig if sig is not None else member_signals(db, member)
    pop = pop if pop is not None else popularity(db)
    fmt = fmt or member.default_format
    picks = []
    for item in rules.menu_items(db, day):
        r = item.recipe
        if rules.allergen_conflict(member, r) or not rules.suits_diet(member, r):
            continue
        s, facts = score(member, profile, r, sig, pop, fmt)
        if item.is_new:
            facts.append("new on the menu")
        picks.append(Pick(r, s, facts))
    picks.sort(key=lambda p: (-p.score, p.recipe.id))
    return picks
