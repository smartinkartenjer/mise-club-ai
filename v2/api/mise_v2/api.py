"""Mise Club v2 JSON API (v1's routes, plus api_v2.py for the AI features). The Next.js front end (../web) is the only client.

All business rules live in rules.py; these routes only translate HTTP to rule calls.
Errors from the rules come back as 400 {"detail": "<message for the member>"}.
"""

from __future__ import annotations

import os
from datetime import date, datetime
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.middleware.sessions import SessionMiddleware

from . import rules
from .auth import hash_password, verify_password
from .catalog import ALLERGENS, SUBURBS, ZONES
from .config import SECRET_KEY, SYD
from .db import get_db
from .models import (
    ActivityEvent,
    CancelRequest,
    ContactMessage,
    Dinner,
    Member,
    Recipe,
    WaitlistEntry,
)

app = FastAPI(title="Mise Club v2 API", docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None)
# Behind HTTPS in production (MISE_SECURE_COOKIES=1) the login cookie is never sent over plain HTTP.
app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY, session_cookie="mise_v2", same_site="lax",
                   https_only=os.environ.get("MISE_SECURE_COOKIES") == "1")

CONTACT_TOPICS = {
    "delivery": "Where's my dinner / delivery time",
    "change_box": "Help choosing, changing or skipping nights",
    "missing_item": "Missing or damaged dinner",
    "allergen": "Allergen or ingredient question",
    "billing": "Billing or charges",
    "pause_cancel": "Pause or cancel",
    "recipe": "Heating or cooking question",
    "feedback": "Feedback",
}
CANCEL_REASONS = [
    "Too expensive", "Not enough variety", "Portions too small", "Cooking takes too long",
    "Moving out of the delivery area", "Just taking a break", "Something else",
]
# The moments that show each step of one night's cycle, for Wednesday 6 Jan 2027.
CLOCK_PRESETS = [
    {"value": "2027-01-04T10:00", "label": "Mon 4 Jan, 10am: Wednesday's cut-off is tonight"},
    {"value": "2027-01-05T10:00", "label": "Tue 5 Jan, 10am: Wednesday's dinners locked"},
    {"value": "2027-01-06T13:30", "label": "Wed 6 Jan, 1:30pm: packed"},
    {"value": "2027-01-06T15:00", "label": "Wed 6 Jan, 3pm: out for delivery"},
    {"value": "2027-01-06T20:00", "label": "Wed 6 Jan, 8pm: delivered, next week's menus out"},
]
SLOT_LABELS = {"meat": "Meat", "fish": "Fish", "veg": "Vegetarian", "family": "Family friendly"}


@app.exception_handler(rules.DinnerError)
async def dinner_error(request: Request, exc: rules.DinnerError):
    return JSONResponse({"detail": str(exc)}, status_code=400)


# ---------------------------------------------------------------- request context


class Ctx:
    """The database, the demo clock and the signed-in member, for every request."""

    def __init__(self, request: Request, db: Session):
        self.request = request
        self.db = db
        self.now = rules.get_now(db)
        rules.lock_due_dinners(db, self.now)
        member_id = request.session.get("member_id")
        self.member = db.get(Member, member_id) if member_id else None
        if self.member and self.member.status == "cancelled":
            request.session.clear()
            self.member = None
        if self.member:
            rules.ensure_dinners(db, self.member, self.now)
        db.commit()

    def require_member(self) -> Member:
        if self.member is None:
            raise HTTPException(401, "Please log in first.")
        return self.member

    def log(self, kind: str, path: str | None = None) -> None:
        if self.member:
            self.db.add(ActivityEvent(member_id=self.member.id, kind=kind, path=path, at=self.now))


def get_ctx(request: Request, db: Annotated[Session, Depends(get_db)]) -> Ctx:
    return Ctx(request, db)


CtxDep = Annotated[Ctx, Depends(get_ctx)]


def parse_day(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise HTTPException(404, "We couldn't find that night.") from None


def long_day(d: date) -> str:
    return f"{d.strftime('%A')} {d.day} {d.strftime('%B')}"


# ---------------------------------------------------------------- JSON shapes


def recipe_json(r: Recipe, plan: str = "two") -> dict:
    return {
        "id": r.id,
        "slug": r.slug,
        "name": r.name,
        "description": r.description,
        "cuisine": r.cuisine,
        "protein": r.protein,
        "minutes": r.minutes,
        "spice": r.spice,
        "premium": r.premium,
        "allergens": r.allergens,
        "tags": r.tags,
        "image": f"/img/recipes/recipe-{r.id:02d}.webp",
        "price_per_serve": {fmt: rules.serve_price(fmt, r) for fmt in rules.FORMATS},
        "dinner_price": {fmt: rules.dinner_price(plan, fmt, r) for fmt in rules.FORMATS},
    }


def member_json(m: Member) -> dict:
    return {
        "id": m.id,
        "first_name": m.first_name,
        "last_name": m.last_name,
        "email": m.email,
        "initial": m.initial,
        "plan": m.plan,
        "serves": rules.SERVES[m.plan],
        "default_format": m.default_format,
        "delivery_days": m.delivery_days,
        "address_line": m.address_line,
        "suburb": m.suburb,
        "postcode": m.postcode,
        "zone": m.zone,
        "leave_at": m.leave_at,
        "allergens": m.allergens,
        "diet": m.diet,
        "status": m.status,
        "paused_until": m.paused_until.isoformat() if m.paused_until else None,
    }


def dinner_json(ctx: Ctx, dinner: Dinner) -> dict:
    status = rules.display_status(dinner, ctx.now)
    return {
        "id": dinner.id,
        "order_number": dinner.order_number,
        "date": dinner.dinner_date.isoformat(),
        "state": dinner.state,
        "status": status,
        "status_label": rules.STATUS_LABELS[status],
        "skip_reason": dinner.skip_reason,
        "extra": dinner.extra,
        "chef_choice": dinner.chef_choice,
        "editable": rules.is_editable(dinner, ctx.now),
        "format": dinner.format,
        "format_label": rules.FORMATS[dinner.format],
        "plan": dinner.plan,
        "serves": rules.SERVES[dinner.plan],
        "recipe": recipe_json(dinner.recipe, dinner.plan) if dinner.recipe else None,
        "price_cents": dinner.price_cents,
        "cutoff": rules.cutoff_at(dinner.dinner_date).isoformat(),
    }


def get_member_dinner(ctx: Ctx, day: str) -> Dinner:
    member = ctx.require_member()
    dinner = rules.get_dinner(ctx.db, member, parse_day(day))
    if dinner is None:
        raise HTTPException(404, "You don't have a dinner that night.")
    return dinner


def dinner_response(ctx: Ctx, dinner: Dinner, message: str | None = None) -> dict:
    ctx.db.commit()
    ctx.db.refresh(dinner)
    out: dict = {"dinner": dinner_json(ctx, dinner)}
    if message:
        out["message"] = message
    return out


# ---------------------------------------------------------------- session and reference data


@app.get("/api/session")
def session(ctx: CtxDep):
    return {
        "member": member_json(ctx.member) if ctx.member else None,
        "now": ctx.now.isoformat(),
        "clock_presets": CLOCK_PRESETS,
    }


@app.get("/api/reference")
def reference():
    return {
        "allergens": ALLERGENS,
        "zones": {zone: [{"suburb": s, "postcode": pc} for s, pc in items] for zone, items in ZONES.items()},
        "plans": {key: {"name": rules.PLAN_NAMES[key], "serves": rules.SERVES[key]} for key in rules.SERVES},
        "formats": {
            key: {"name": name, "price_per_serve": rules.PRICE_PER_SERVE[key]} for key, name in rules.FORMATS.items()
        },
        "premium_extra": rules.PREMIUM_EXTRA,
        "min_nights": rules.MIN_NIGHTS,
        "weekdays": rules.WEEKDAYS,
        "slots": SLOT_LABELS,
        "filters": rules.FILTERS,
        "contact_topics": CONTACT_TOPICS,
        "cancel_reasons": CANCEL_REASONS,
    }


class LoginIn(BaseModel):
    email: str
    password: str


@app.post("/api/login")
def login(ctx: CtxDep, body: LoginIn):
    member = ctx.db.scalar(select(Member).where(Member.email == body.email.strip().lower()))
    if member is None or not verify_password(body.password, member.password_hash):
        raise HTTPException(400, "That email and password don't match.")
    if member.status == "cancelled":
        raise HTTPException(400, "This plan was cancelled. Sign up again any time.")
    ctx.request.session["member_id"] = member.id
    ctx.member = member
    rules.ensure_dinners(ctx.db, member, ctx.now)
    ctx.log("login", "/login")
    ctx.db.commit()
    return {"member": member_json(member)}


@app.post("/api/logout")
def logout(request: Request):
    request.session.clear()
    return {"ok": True}


class SignupIn(BaseModel):
    first_name: str = ""
    last_name: str = ""
    email: str = ""
    password: str = ""
    plan: str = "two"
    default_format: str = "heat"
    delivery_days: list[int] = Field(default_factory=list)
    address_line: str = ""
    suburb: str = ""
    leave_at: str = "Front door"
    diet: str = "none"
    allergens: list[str] = Field(default_factory=list)


@app.post("/api/signup")
def signup(ctx: CtxDep, body: SignupIn):
    email = body.email.strip().lower()
    errors: dict[str, str] = {}
    for key, label in [("first_name", "First name"), ("last_name", "Last name"), ("address_line", "Street address")]:
        if not getattr(body, key).strip():
            errors[key] = f"{label} is required."
    if "@" not in email:
        errors["email"] = "Enter a valid email."
    elif ctx.db.scalar(select(Member).where(Member.email == email)):
        errors["email"] = "There's already an account with this email. Log in instead."
    if len(body.password) < 8:
        errors["password"] = "Use at least 8 characters."
    if body.plan not in rules.SERVES:
        errors["plan"] = "Choose a plan size."
    if body.default_format not in rules.FORMATS:
        errors["default_format"] = "Choose how you'd like your dinners."
    days = sorted({d for d in body.delivery_days if 0 <= d <= 6})
    if len(days) < rules.MIN_NIGHTS:
        errors["delivery_days"] = f"Choose at least {rules.MIN_NIGHTS} nights."
    if body.suburb not in SUBURBS:
        errors["suburb"] = "Choose your suburb."
    if body.diet not in ("none", "vegetarian"):
        errors["diet"] = "Choose a diet."
    if errors:
        return JSONResponse({"detail": "Please fix the highlighted fields.", "errors": errors}, status_code=422)
    postcode, zone = SUBURBS[body.suburb]
    member = Member(
        email=email, password_hash=hash_password(body.password),
        first_name=body.first_name.strip(), last_name=body.last_name.strip(),
        plan=body.plan, default_format=body.default_format, delivery_days=days,
        address_line=body.address_line.strip(), suburb=body.suburb, postcode=postcode, zone=zone,
        leave_at=body.leave_at.strip()[:60] or "Front door",
        allergens=sorted(a for a in set(body.allergens) if a in ALLERGENS),
        diet=body.diet, status="active", joined_at=ctx.now,
    )
    ctx.db.add(member)
    ctx.db.flush()
    rules.ensure_dinners(ctx.db, member, ctx.now)
    ctx.request.session["member_id"] = member.id
    ctx.member = member
    ctx.log("login", "/signup")
    ctx.db.commit()
    return {"member": member_json(member),
            "message": f"Welcome to Mise Club, {member.first_name}. Choose a dinner for your first nights."}


class WaitlistIn(BaseModel):
    email: str
    postcode: str


@app.post("/api/waitlist")
def waitlist(ctx: CtxDep, body: WaitlistIn):
    if "@" not in body.email:
        raise HTTPException(400, "Enter a valid email.")
    ctx.db.add(WaitlistEntry(email=body.email.strip().lower(), postcode=body.postcode.strip()[:4], created_at=ctx.now))
    ctx.db.commit()
    return {"message": "Thanks. We'll email you when we deliver to your area."}


class ClockIn(BaseModel):
    when: str


@app.post("/api/demo/clock")
def demo_clock(ctx: CtxDep, body: ClockIn):
    try:
        new = datetime.fromisoformat(body.when).replace(tzinfo=SYD)
    except ValueError:
        raise HTTPException(400, "That isn't a valid time.") from None
    if new < ctx.now:
        raise HTTPException(400, "The demo clock only moves forward. Run `make seed` to start the story again.")
    rules.set_now(ctx.db, new)
    rules.lock_due_dinners(ctx.db, new)
    ctx.db.commit()
    return {"now": new.isoformat()}


# ---------------------------------------------------------------- menu


@app.get("/api/home")
def home(ctx: CtxDep):
    dates = rules.open_menu_dates(ctx.db, ctx.now) or rules.live_menu_dates(ctx.db, ctx.now)
    featured = [i.recipe for i in rules.menu_items(ctx.db, dates[0])] if dates else []
    return {"date": dates[0].isoformat() if dates else None, "featured": [recipe_json(r) for r in featured]}


@app.get("/api/menu")
def menu(ctx: CtxDep, date_: Annotated[str | None, Query(alias="date")] = None,
         f: Annotated[list[str], Query()] = [], q: str = ""):
    live = rules.live_menu_dates(ctx.db, ctx.now)
    open_dates = set(rules.open_menu_dates(ctx.db, ctx.now))
    day = None
    if date_:
        try:
            day = date.fromisoformat(date_)
        except ValueError:
            day = None
    if day not in live:
        day = min(open_dates) if open_dates else (live[0] if live else None)
    if day is None:
        return {"date": None, "dates": [], "items": [], "total_items": 0, "dinner": None, "can_add": False}

    member = ctx.member
    plan = member.plan if member else "two"
    items = rules.menu_items(ctx.db, day)
    shown = {r.id for r in rules.search_and_filter([i.recipe for i in items], f, q)}
    mine = {}
    if member:
        for d in ctx.db.scalars(select(Dinner).where(Dinner.member_id == member.id, Dinner.dinner_date.in_(live))):
            mine[d.dinner_date] = rules.display_status(d, ctx.now)
    dinner = rules.get_dinner(ctx.db, member, day) if member else None
    out_items = []
    for i in items:
        if i.recipe.id not in shown:
            continue
        conflict = rules.allergen_conflict(member, i.recipe) if member else []
        out_items.append({
            **recipe_json(i.recipe, plan),
            "slot": i.slot,
            "slot_label": SLOT_LABELS[i.slot],
            "is_new": i.is_new,
            "blocked_reason": f"Contains {rules.allergen_names(conflict)}" if conflict else None,
        })
    if member:
        ctx.log("page_view", "/menu")
        ctx.db.commit()
    return {
        "date": day.isoformat(),
        "is_open": day in open_dates,
        "cutoff": rules.cutoff_at(day).isoformat(),
        "dates": [{"date": d.isoformat(), "is_open": d in open_dates, "mine": mine.get(d)} for d in live],
        "items": out_items,
        "total_items": len(items),
        "dinner": dinner_json(ctx, dinner) if dinner else None,
        "can_add": bool(member and dinner is None and day in open_dates and member.status == "active"),
    }


# ---------------------------------------------------------------- a member's nights


class ChooseIn(BaseModel):
    recipe_id: int
    format: str | None = None


class FormatIn(BaseModel):
    format: str


@app.get("/api/dinners")
def dinners(ctx: CtxDep):
    """The member's next 14 nights: their dinners, and the nights they could add."""
    member = ctx.require_member()
    dates = rules.schedule_dates(ctx.now)
    rows = {d.dinner_date: d for d in ctx.db.scalars(
        select(Dinner).where(Dinner.member_id == member.id, Dinner.dinner_date.in_(dates)))}
    nights = []
    for d in dates:
        dinner = rows.get(d)
        nights.append({
            "date": d.isoformat(),
            "regular": d.weekday() in member.delivery_days,
            "dinner": dinner_json(ctx, dinner) if dinner else None,
            "can_add": dinner is None and ctx.now < rules.cutoff_at(d) and member.status == "active",
            "menu_live": rules.menu_is_live(ctx.db, d, ctx.now),
            "menu_live_at": rules.menu_live_at(d).isoformat(),
            "cutoff": rules.cutoff_at(d).isoformat(),
        })
    ctx.log("page_view", "/dinners")
    ctx.db.commit()
    return {"nights": nights}


@app.post("/api/dinners/{day}/choose")
def dinner_choose(ctx: CtxDep, day: str, body: ChooseIn):
    dinner = get_member_dinner(ctx, day)
    recipe = ctx.db.get(Recipe, body.recipe_id)
    if recipe is None:
        raise rules.DinnerError("That dinner doesn't exist.")
    rules.choose_dinner(ctx.db, ctx.member, dinner, recipe, ctx.now, body.format)
    return dinner_response(ctx, dinner, f"{recipe.name} for {long_day(dinner.dinner_date)}, "
                                        f"{rules.FORMATS[dinner.format].lower()}.")


@app.post("/api/dinners/{day}/format")
def dinner_format(ctx: CtxDep, day: str, body: FormatIn):
    dinner = get_member_dinner(ctx, day)
    rules.set_format(ctx.db, dinner, body.format, ctx.now)
    return dinner_response(ctx, dinner, f"Switched to {rules.FORMATS[dinner.format].lower()}.")


@app.post("/api/dinners/{day}/clear")
def dinner_clear(ctx: CtxDep, day: str):
    dinner = get_member_dinner(ctx, day)
    rules.clear_choice(ctx.db, dinner, ctx.now)
    return dinner_response(ctx, dinner)


@app.post("/api/dinners/{day}/skip")
def dinner_skip(ctx: CtxDep, day: str):
    dinner = get_member_dinner(ctx, day)
    rules.skip_night(ctx.db, dinner, ctx.now)
    ctx.log("skip", f"/dinners/{day}")
    return dinner_response(ctx, dinner, f"Skipped {long_day(dinner.dinner_date)}. You won't be charged for it.")


@app.post("/api/dinners/{day}/unskip")
def dinner_unskip(ctx: CtxDep, day: str):
    dinner = get_member_dinner(ctx, day)
    rules.unskip_night(ctx.db, dinner, ctx.now)
    ctx.log("unskip", f"/dinners/{day}")
    return dinner_response(ctx, dinner, f"{long_day(dinner.dinner_date)} is back on.")


@app.post("/api/dinners/{day}/add")
def dinner_add(ctx: CtxDep, day: str):
    member = ctx.require_member()
    dinner = rules.add_night(ctx.db, member, parse_day(day), ctx.now)
    ctx.log("add_night", f"/dinners/{day}")
    return dinner_response(ctx, dinner, f"Added {long_day(dinner.dinner_date)}. Choose a dinner for it.")


@app.post("/api/dinners/{day}/remove")
def dinner_remove(ctx: CtxDep, day: str):
    dinner = get_member_dinner(ctx, day)
    rules.remove_night(ctx.db, dinner, ctx.now)
    ctx.log("remove_night", f"/dinners/{day}")
    ctx.db.commit()
    return {"dinner": None, "message": f"Removed {long_day(parse_day(day))}. You won't be charged for it."}


# ---------------------------------------------------------------- orders


@app.get("/api/orders")
def orders(ctx: CtxDep):
    member = ctx.require_member()
    rows = ctx.db.scalars(
        select(Dinner)
        .where(Dinner.member_id == member.id, Dinner.state.in_(("locked", "held")))
        .order_by(Dinner.dinner_date.desc())
        .limit(40)
    ).all()
    ctx.log("page_view", "/orders")
    ctx.db.commit()
    return {"orders": [dinner_json(ctx, d) for d in rows]}


@app.get("/api/orders/{dinner_id}")
def order_detail(ctx: CtxDep, dinner_id: int):
    member = ctx.require_member()
    dinner = ctx.db.get(Dinner, dinner_id)
    if dinner is None or dinner.member_id != member.id or dinner.state not in ("locked", "held"):
        raise HTTPException(404, "We couldn't find that order.")
    d = dinner.dinner_date
    status = rules.display_status(dinner, ctx.now)
    order = ["locked", "packed", "out_for_delivery", "delivered"]
    reached = order.index(status) if status in order else -1
    steps = []
    for idx, (label, when) in enumerate(
        [("Packed", rules.packed_at(d)), ("Out for delivery", rules.out_for_delivery_at(d)),
         ("Delivered", rules.delivered_at(d))], start=1):
        done = reached > idx or (idx == 3 and reached == 3)
        steps.append({"label": label, "at": when.isoformat(), "done": done, "current": reached == idx and idx < 3})
    ctx.log("page_view", f"/orders/{dinner_id}")
    ctx.db.commit()
    return {"dinner": dinner_json(ctx, dinner), "steps": steps, "is_today": ctx.now.date() == d,
            "member": member_json(member)}


# ---------------------------------------------------------------- account


class AccountIn(BaseModel):
    plan: str
    default_format: str
    delivery_days: list[int]
    diet: str
    leave_at: str = "Front door"
    allergens: list[str] = Field(default_factory=list)


@app.get("/api/account")
def account(ctx: CtxDep):
    member = ctx.require_member()
    ctx.log("page_view", "/account")
    ctx.db.commit()
    return {"member": member_json(member)}


@app.put("/api/account")
def account_save(ctx: CtxDep, body: AccountIn):
    m = ctx.require_member()
    rules.update_plan(ctx.db, m, body.plan, body.default_format, body.delivery_days, ctx.now)
    if body.diet in ("none", "vegetarian"):
        m.diet = body.diet
    m.leave_at = body.leave_at.strip()[:60] or "Front door"
    m.allergens = sorted(a for a in set(body.allergens) if a in ALLERGENS)
    # Take out chosen dinners that now clash with the member's allergies.
    removed = []
    for dinner in ctx.db.scalars(select(Dinner).where(Dinner.member_id == m.id, Dinner.state == "chosen")):
        if rules.is_editable(dinner, ctx.now) and rules.allergen_conflict(m, dinner.recipe):
            removed.append(dinner.recipe.name)
            rules.clear_choice(ctx.db, dinner, ctx.now)
    ctx.db.commit()
    msg = "Saved."
    if removed:
        msg += " We took out " + ", ".join(sorted(set(removed))) + " because of the allergies you added."
    return {"member": member_json(m), "message": msg}


class PauseIn(BaseModel):
    weeks: int


@app.post("/api/account/pause")
def account_pause(ctx: CtxDep, body: PauseIn):
    m = ctx.require_member()
    until = rules.pause(ctx.db, m, body.weeks, ctx.now)
    ctx.log("pause", "/account")
    ctx.db.commit()
    return {"member": member_json(m), "message": f"Paused. No dinners until after {long_day(until)}."}


@app.post("/api/account/resume")
def account_resume(ctx: CtxDep):
    m = ctx.require_member()
    rules.resume(ctx.db, m, ctx.now)
    rules.ensure_dinners(ctx.db, m, ctx.now)
    ctx.db.commit()
    return {"member": member_json(m), "message": "Welcome back. Your dinners are on again."}


@app.get("/api/account/cancel")
def cancel_page(ctx: CtxDep):
    """The cancel page. Every visit is logged: v2's cancel-risk score reads it."""
    m = ctx.require_member()
    ctx.log("cancel_page_view", "/account/cancel")
    ctx.db.commit()
    pending = ctx.db.scalar(
        select(CancelRequest).where(CancelRequest.member_id == m.id, CancelRequest.status == "open")
    )
    return {"pending": {"created_at": pending.created_at.isoformat()} if pending else None}


class CancelIn(BaseModel):
    reason: str
    details: str = ""


@app.post("/api/account/cancel")
def cancel_request(ctx: CtxDep, body: CancelIn):
    m = ctx.require_member()
    if body.reason not in CANCEL_REASONS:
        raise HTTPException(400, "Please choose a reason.")
    req = CancelRequest(member_id=m.id, reason=body.reason, details=body.details.strip() or None, created_at=ctx.now)
    ctx.db.add(req)
    ctx.db.commit()
    return {"pending": {"created_at": req.created_at.isoformat()},
            "message": "Thanks. Someone from our team will contact you within 1 business day to finish cancelling."}


# ---------------------------------------------------------------- contact


class ContactIn(BaseModel):
    topic: str
    message: str
    name: str = ""
    email: str = ""


@app.post("/api/contact")
def contact(ctx: CtxDep, body: ContactIn):
    name, email = (ctx.member.full_name, ctx.member.email) if ctx.member else (body.name.strip(), body.email.strip())
    if not body.message.strip() or "@" not in email or body.topic not in CONTACT_TOPICS or not name:
        raise HTTPException(400, "Please fill in every field.")
    ctx.db.add(ContactMessage(member_id=ctx.member.id if ctx.member else None, name=name, email=email,
                              topic=body.topic, message=body.message.strip(), created_at=ctx.now))
    ctx.db.commit()
    return {"message": "Thanks, we've got your message. We reply within 1 business day (every day, 9am–5pm)."}


# v2: chat helper, profile page and staff screens (imported last: it uses Ctx from this module)
from .api_v2 import router as _v2_router  # noqa: E402

app.include_router(_v2_router)
