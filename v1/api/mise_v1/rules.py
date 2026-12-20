"""Business rules for the dinner subscription: the daily timeline, prices, and what a
member can do to each night's dinner.

All times are Sydney time. See docs/business.md sections 2, 3, 4 and 6.
"""

from __future__ import annotations

import re
from collections import Counter
from datetime import date, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from .catalog import ALLERGENS
from .config import DEFAULT_DEMO_NOW, SYD
from .models import DailyMenu, Dinner, Member, MenuItem, Recipe, Setting

SERVES = {"solo": 1, "two": 2, "family": 4}
PLAN_NAMES = {"solo": "Solo", "two": "Two", "family": "Family"}
FORMATS = {"heat": "Ready to heat", "kit": "Cook it yourself"}
PRICE_PER_SERVE = {"heat": 1450, "kit": 1250}  # cents
PREMIUM_EXTRA = 300  # cents per serve
MIN_NIGHTS = 3
SCHEDULE_DAYS = 14  # how far ahead a member's nights are shown
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

STATUS_LABELS = {
    "upcoming": "Choose your dinner",
    "chosen": "Dinner chosen",
    "skipped": "Skipped",
    "held": "On hold",
    "locked": "Being prepared",
    "packed": "Packed",
    "out_for_delivery": "Out for delivery",
    "delivered": "Delivered",
}


class DinnerError(Exception):
    """A change the rules don't allow. The message is shown to the member."""


# ---------------------------------------------------------------- the clock


def get_now(db: Session) -> datetime:
    setting = db.get(Setting, "demo_now")
    if setting is None:
        return DEFAULT_DEMO_NOW
    return datetime.fromisoformat(setting.value).astimezone(SYD)


def set_now(db: Session, when: datetime) -> None:
    setting = db.get(Setting, "demo_now")
    if setting is None:
        db.add(Setting(key="demo_now", value=when.isoformat()))
    else:
        setting.value = when.isoformat()


# ---------------------------------------------------------------- the daily timeline


def at(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime.combine(day, time(hour, minute), tzinfo=SYD)


def week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


def menu_live_at(day: date) -> datetime:
    """Wednesday 9am of the week before: menus go live a week at a time, Monday to Sunday."""
    return at(week_start(day) - timedelta(days=5), 9)


def cutoff_at(day: date) -> datetime:
    """11:59pm two days before the dinner."""
    return at(day - timedelta(days=2), 23, 59)


def packed_at(day: date) -> datetime:
    return at(day, 13)


def out_for_delivery_at(day: date) -> datetime:
    return at(day, 14)


def delivered_at(day: date) -> datetime:
    return at(day, 19)


def schedule_dates(now: datetime, days: int = SCHEDULE_DAYS) -> list[date]:
    """The next `days` nights, starting with tonight if tonight's delivery isn't finished."""
    first = now.date() if delivered_at(now.date()) > now else now.date() + timedelta(days=1)
    return [first + timedelta(days=i) for i in range(days)]


def is_editable(dinner: Dinner, now: datetime) -> bool:
    return now < cutoff_at(dinner.dinner_date) and dinner.state in ("upcoming", "chosen", "skipped")


def display_status(dinner: Dinner, now: datetime) -> str:
    if dinner.state in ("skipped", "held"):
        return dinner.state
    d = dinner.dinner_date
    if now < cutoff_at(d):
        return dinner.state  # upcoming or chosen
    if now < packed_at(d):
        return "locked"
    if now < out_for_delivery_at(d):
        return "packed"
    if now < delivered_at(d):
        return "out_for_delivery"
    return "delivered"


# ---------------------------------------------------------------- prices


def serve_price(fmt: str, recipe: Recipe) -> int:
    return PRICE_PER_SERVE[fmt] + (PREMIUM_EXTRA if recipe.premium else 0)


def dinner_price(plan: str, fmt: str, recipe: Recipe) -> int:
    return serve_price(fmt, recipe) * SERVES[plan]


# ---------------------------------------------------------------- menus


def menu_items(db: Session, day: date) -> list[MenuItem]:
    return list(
        db.scalars(select(MenuItem).where(MenuItem.menu_date == day).order_by(MenuItem.position))
    )


def menu_is_live(db: Session, day: date, now: datetime) -> bool:
    menu = db.get(DailyMenu, day)
    return menu is not None and menu.published_at <= now


def open_menu_dates(db: Session, now: datetime) -> list[date]:
    """Nights whose menu is out and whose cut-off hasn't passed."""
    dates = db.scalars(
        select(DailyMenu.menu_date).where(DailyMenu.published_at <= now).order_by(DailyMenu.menu_date)
    )
    return [d for d in dates if now < cutoff_at(d)]


def live_menu_dates(db: Session, now: datetime) -> list[date]:
    """Nights from tonight onwards whose menu is out (including ones past their cut-off)."""
    first = schedule_dates(now, 1)[0]
    return list(
        db.scalars(
            select(DailyMenu.menu_date)
            .where(DailyMenu.published_at <= now, DailyMenu.menu_date >= first)
            .order_by(DailyMenu.menu_date)
        )
    )


# ---------------------------------------------------------------- allergens and diet


def allergen_conflict(member: Member, recipe: Recipe) -> list[str]:
    return sorted(set(member.allergens) & set(recipe.allergens))


def allergen_names(codes: list[str]) -> str:
    names = [ALLERGENS[c].lower() for c in codes]
    if len(names) <= 1:
        return "".join(names)
    return ", ".join(names[:-1]) + " and " + names[-1]


def suits_diet(member: Member, recipe: Recipe) -> bool:
    if member.diet == "vegetarian":
        return recipe.is_vegetarian
    return True


# ---------------------------------------------------------------- search and filters

FILTERS: dict[str, str] = {
    "veg": "Vegetarian",
    "gf": "Gluten free",
    "family": "Family friendly",
    "quick": "Quick to cook",
    "premium": "Premium",
}


def _passes(recipe: Recipe, key: str) -> bool:
    return {
        "veg": recipe.is_vegetarian,
        "gf": recipe.gluten_free,
        "family": recipe.family_friendly,
        "quick": recipe.minutes <= 25,
        "premium": recipe.premium,
    }[key]


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z]+", text.lower())


def search_and_filter(recipes: list[Recipe], filters: list[str], query: str) -> list[Recipe]:
    """Plain v1 search: every word typed must appear, exactly, in the dinner's name,
    cuisine, protein or tags. No synonyms, no meaning. "quick vegetarian dinner" finds nothing."""
    wanted = _words(query)
    result = []
    for r in recipes:
        if not all(_passes(r, f) for f in filters if f in FILTERS):
            continue
        if wanted:
            haystack = set(_words(" ".join([r.name, r.cuisine, r.protein, *r.tags])))
            if not all(w in haystack for w in wanted):
                continue
        result.append(r)
    return result


# ---------------------------------------------------------------- a member's nights


def get_dinner(db: Session, member: Member, day: date) -> Dinner | None:
    return db.scalar(select(Dinner).where(Dinner.member_id == member.id, Dinner.dinner_date == day))


def _first_editable(now: datetime) -> date:
    return next(d for d in schedule_dates(now, 7) if now < cutoff_at(d))


def ensure_dinners(db: Session, member: Member, now: datetime) -> None:
    """Make sure every regular night in the next 14 days has a dinner row (while it can
    still change). Rows already locked or added by hand are left as they are."""
    if member.status == "cancelled":
        return
    if member.status == "paused" and member.paused_until and member.paused_until < _first_editable(now):
        member.status, member.paused_until = "active", None
    dates = schedule_dates(now)
    existing = {
        d.dinner_date
        for d in db.scalars(select(Dinner).where(Dinner.member_id == member.id, Dinner.dinner_date.in_(dates)))
    }
    rows = []
    for d in dates:
        if d in existing or d.weekday() not in member.delivery_days or now >= cutoff_at(d):
            continue
        paused = member.status == "paused" and member.paused_until and d <= member.paused_until
        rows.append({
            "member_id": member.id, "dinner_date": d, "plan": member.plan, "format": member.default_format,
            "state": "skipped" if paused else "upcoming", "skip_reason": "paused" if paused else None,
            "extra": False, "chef_choice": False,
        })
    if rows:
        # Two requests can arrive at once for the same member; the second insert is a no-op.
        db.execute(pg_insert(Dinner).values(rows).on_conflict_do_nothing(index_elements=["member_id", "dinner_date"]))
    db.flush()


def _check_editable(dinner: Dinner, now: datetime) -> None:
    if now >= cutoff_at(dinner.dinner_date):
        cut = cutoff_at(dinner.dinner_date)
        raise DinnerError(
            f"Changes for this dinner closed at the cut-off, {cut.strftime('%A')} 11:59pm."
        )
    if dinner.state not in ("upcoming", "chosen", "skipped"):
        raise DinnerError("This dinner can't be changed any more.")


def _reprice(dinner: Dinner) -> None:
    dinner.price_cents = dinner_price(dinner.plan, dinner.format, dinner.recipe) if dinner.recipe else None


def choose_dinner(db: Session, member: Member, dinner: Dinner, recipe: Recipe, now: datetime,
                  fmt: str | None = None) -> None:
    _check_editable(dinner, now)
    if dinner.state == "skipped":
        raise DinnerError("You've skipped this night. Unskip it first to choose a dinner.")
    if not menu_is_live(db, dinner.dinner_date, now):
        raise DinnerError("The menu for this night isn't out yet.")
    if recipe.id not in {i.recipe_id for i in menu_items(db, dinner.dinner_date)}:
        raise DinnerError(f"{recipe.name} isn't on the menu that night.")
    conflict = allergen_conflict(member, recipe)
    if conflict:
        raise DinnerError(
            f"{recipe.name} contains {allergen_names(conflict)}, which you've told us you're "
            "allergic to, so we can't send it to you."
        )
    if fmt is not None and fmt not in FORMATS:
        raise DinnerError("Choose ready to heat or cook it yourself.")
    dinner.recipe_id, dinner.recipe = recipe.id, recipe
    dinner.format = fmt or dinner.format
    dinner.plan = member.plan
    dinner.state, dinner.chef_choice, dinner.chosen_at = "chosen", False, now
    _reprice(dinner)
    db.flush()


def set_format(db: Session, dinner: Dinner, fmt: str, now: datetime) -> None:
    _check_editable(dinner, now)
    if fmt not in FORMATS:
        raise DinnerError("Choose ready to heat or cook it yourself.")
    dinner.format = fmt
    _reprice(dinner)
    db.flush()


def clear_choice(db: Session, dinner: Dinner, now: datetime) -> None:
    _check_editable(dinner, now)
    if dinner.state != "chosen":
        raise DinnerError("No dinner is chosen for this night.")
    dinner.recipe_id, dinner.recipe, dinner.price_cents = None, None, None
    dinner.state, dinner.chosen_at = "upcoming", None
    db.flush()


def skip_night(db: Session, dinner: Dinner, now: datetime) -> None:
    _check_editable(dinner, now)
    if dinner.state == "skipped":
        raise DinnerError("This night is already skipped.")
    dinner.state, dinner.skip_reason = "skipped", "member"
    db.flush()


def unskip_night(db: Session, dinner: Dinner, now: datetime) -> None:
    _check_editable(dinner, now)
    if dinner.state != "skipped":
        raise DinnerError("This night isn't skipped.")
    if dinner.skip_reason == "paused":
        raise DinnerError("This night is part of your pause. Resume your plan to get it back.")
    dinner.state = "chosen" if dinner.recipe_id else "upcoming"
    dinner.skip_reason = None
    db.flush()


def add_night(db: Session, member: Member, day: date, now: datetime) -> Dinner:
    """Add a dinner on a night that isn't one of the member's regular nights."""
    if member.status != "active":
        raise DinnerError("Resume your plan to add nights.")
    if day not in schedule_dates(now):
        raise DinnerError("You can add nights up to two weeks ahead.")
    if now >= cutoff_at(day):
        raise DinnerError("It's too late to add that night. Dinners lock 2 days before, at 11:59pm.")
    dinner = get_dinner(db, member, day)
    if dinner is not None:
        if dinner.state == "skipped" and dinner.skip_reason == "member":
            unskip_night(db, dinner, now)
            return dinner
        raise DinnerError("You already have a dinner that night.")
    dinner = Dinner(member_id=member.id, dinner_date=day, plan=member.plan,
                    format=member.default_format, extra=True)
    db.add(dinner)
    db.flush()
    return dinner


def remove_night(db: Session, dinner: Dinner, now: datetime) -> None:
    """Take away a night the member added. Regular nights are skipped, not removed."""
    _check_editable(dinner, now)
    if not dinner.extra:
        raise DinnerError("This is one of your regular nights. Skip it instead.")
    db.delete(dinner)
    db.flush()


def update_plan(db: Session, member: Member, plan: str, default_format: str,
                delivery_days: list[int], now: datetime) -> None:
    """Change plan size, default format or regular nights. Applies to nights that can still change."""
    days = sorted({d for d in delivery_days if 0 <= d <= 6})
    if len(days) < MIN_NIGHTS:
        raise DinnerError(f"Choose at least {MIN_NIGHTS} regular nights.")
    if plan not in SERVES:
        raise DinnerError("Choose a plan size.")
    if default_format not in FORMATS:
        raise DinnerError("Choose a default format.")
    member.plan, member.default_format, member.delivery_days = plan, default_format, days
    for dinner in db.scalars(select(Dinner).where(Dinner.member_id == member.id, Dinner.dinner_date >= now.date())):
        if not is_editable(dinner, now):
            continue
        if not dinner.extra and dinner.dinner_date.weekday() not in days and dinner.skip_reason != "paused":
            db.delete(dinner)  # no longer a regular night
            continue
        dinner.plan = plan
        if dinner.state == "upcoming":
            dinner.format = default_format
        _reprice(dinner)
    db.flush()
    ensure_dinners(db, member, now)


def pause(db: Session, member: Member, weeks: int, now: datetime) -> date:
    if member.status != "active":
        raise DinnerError("Only an active plan can be paused.")
    if not 1 <= weeks <= 4:
        raise DinnerError("You can pause for 1 to 4 weeks.")
    start = _first_editable(now)
    until = start + timedelta(days=7 * weeks - 1)
    member.status, member.paused_until = "paused", until
    for dinner in db.scalars(select(Dinner).where(Dinner.member_id == member.id, Dinner.dinner_date >= start)):
        if dinner.dinner_date <= until and is_editable(dinner, now):
            dinner.state, dinner.skip_reason = "skipped", "paused"
    db.flush()
    ensure_dinners(db, member, now)
    return until


def resume(db: Session, member: Member, now: datetime) -> None:
    if member.status != "paused":
        raise DinnerError("Your plan isn't paused.")
    member.status, member.paused_until = "active", None
    for dinner in db.scalars(select(Dinner).where(Dinner.member_id == member.id, Dinner.skip_reason == "paused")):
        if now < cutoff_at(dinner.dinner_date):
            dinner.state = "chosen" if dinner.recipe_id else "upcoming"
            dinner.skip_reason = None
    db.flush()


# ---------------------------------------------------------------- cut-off and Chef's choice


def popularity(db: Session) -> Counter[int]:
    rows = db.execute(
        select(Dinner.recipe_id, func.count()).where(Dinner.recipe_id.is_not(None)).group_by(Dinner.recipe_id)
    )
    return Counter({rid: n for rid, n in rows})


def chef_choice(member: Member, menu: list[Recipe], counts: Counter[int]) -> Recipe | None:
    """The most popular dinner on the night's menu that avoids the member's allergens and
    fits their diet, or None if none of the 4 qualify."""
    ok = [r for r in menu if not allergen_conflict(member, r) and suits_diet(member, r)]
    ok.sort(key=lambda r: (-counts[r.id], r.id))
    return ok[0] if ok else None


def lock_due_dinners(db: Session, now: datetime) -> int:
    """Lock every dinner whose cut-off has passed, using Chef's choice where nothing was chosen.
    Safe to call on every request: it only touches dinners that still need locking."""
    dinners = [
        d
        for d in db.scalars(
            select(Dinner).where(
                Dinner.state.in_(("upcoming", "chosen")),
                Dinner.dinner_date <= now.date() + timedelta(days=2),
            )
        )
        if cutoff_at(d.dinner_date) <= now
    ]
    if not dinners:
        return 0
    counts = popularity(db)
    menus: dict[date, list[Recipe]] = {}
    for dinner in dinners:
        day = dinner.dinner_date
        if day not in menus:
            menus[day] = [i.recipe for i in menu_items(db, day)]
        dinner.locked_at = now
        if dinner.recipe_id is None:
            pick = chef_choice(dinner.member, menus[day], counts)
            if pick is None:
                dinner.state = "held"  # customer care calls the member
                continue
            dinner.recipe_id, dinner.recipe, dinner.chef_choice = pick.id, pick, True
        dinner.plan = dinner.member.plan
        _reprice(dinner)
        dinner.state = "locked"
    db.flush()
    return len(dinners)
