"""The member chat helper: a LangChain agent on Claude, with tools that read the member's
data and *propose* changes. Nothing changes until the member presses Confirm, and every
change is applied by rules.py, so allergens, cut-offs and prices can't be bypassed.

Context on every turn (docs/business.md, section 12 and the v2 plan):
- the taste profile from normal tables, always loaded
- a summary of the member's last chat
- live nights and menus fetched through tools
- pgvector only for searching past chats
"""

from __future__ import annotations

import json
import logging
import threading
from datetime import date, datetime, timedelta
from typing import Literal

from langchain.agents import create_agent
from langchain.tools import tool
from langchain_core.messages import AIMessage, HumanMessage
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import ai, picks, rules
from .catalog import ALLERGENS
from .models import (
    Chat,
    ChatChunk,
    ChatMessage,
    Dinner,
    Handoff,
    Member,
    MenuItem,
    PendingAction,
    Rating,
    Recipe,
    TasteProfile,
)

COMPLAINT_TAGS = ["price", "portions", "variety", "late_delivery", "quality", "missing_item", "service", "other"]
MAX_HISTORY = 30  # messages of the current chat sent to the model

SYSTEM_PROMPT = """You are the Mise Club dinner helper, chatting with a member on the Mise Club website.
Mise Club is a Sydney dinner subscription: one dinner a night on the member's chosen nights. Each
night's menu has 4 dinners (meat, fish, vegetarian, family friendly). Each dinner comes "ready to heat"
($14.50 a serve) or "cook it yourself" ($12.50 a serve); premium dinners are $3.00 a serve more; delivery
is included, every day 4–7pm. A night can be changed, skipped or added until 11:59pm two days before it;
after that it locks and, if nothing was chosen, our chef picks (avoiding the member's allergies).

How you work:
- Be warm, brief and practical, like a good shop assistant. Australian English. Plain text only: no
  markdown (no **, #, or tables); for a list use simple lines starting with "- ". Use the member's
  first name now and then, not every message.
- Use your tools to look things up. Never invent dinners, dates, prices, delivery times or policies.
- Your earlier replies in this chat came from tool results that aren't repeated here. Trust them and
  stay on the member's new message; call a tool again only if you need the details.
  Dates: say them like "Wednesday 6 January". The current date and time is given below.
- You never change anything directly. To choose, swap, skip, unskip, add or remove a night, switch
  a format, pause the plan or change allergies, call propose_changes. The member then sees the
  changes with a Confirm button. After proposing, say in one sentence what you proposed and that
  they can confirm it on the card or in the panel on the left. Don't claim it's done until they confirm.
- When they ask to add a night, propose the add straight away (type "add"); a night with no dinner
  chosen gets Chef's choice, and they can pick a dinner afterwards. Don't make them choose first.
- When suggesting dinners for several nights, call suggest_dinners, then propose your picks with
  propose_changes, giving each a short, specific one-line reason drawn from the facts the tool gives
  (their ratings, what they told you, spice, cooking time). Never pick a dinner the tool didn't offer.
- Allergies are a hard rule handled by the system: dinners containing the member's allergens are
  never offered. If asked whether a dinner is safe, quote its allergen list from get_menu and add
  that the kitchen handles all major allergens, so we can't promise it's free of traces.
- Learn their tastes: when they tell you a like, dislike, spice level, cooking time or something
  about their household, save it with update_taste_profile (one short fact at a time).
- If they mention a past conversation ("that curry we talked about"), use search_past_chats.
- Ratings: if they tell you how a delivered dinner was, save it with rate_dinner (1–5 stars).
- Hand to a person with hand_off when: they have a complaint or a problem with a delivery (missing,
  damaged, late), want a refund or credit, ask something your tools can't answer, or ask for a human.
  Say a person from our team will reply here in this chat, usually within a few hours (9am–5pm daily).
- If they want to cancel: call request_cancel straight away. It passes it to a person and offers a
  pause instead. Then reply kindly in one or two sentences. Never argue or ask them to justify it.
- Stay on topic (dinners, deliveries, their account). Politely decline anything else.
- End every reply with one clear question or next step. When the member says they're done ("thanks,
  that's all", "bye", "no that's it") and nothing is waiting for their Confirm, reply with a short warm
  close and call end_conversation.

TASTE QUIZ: if the profile says quiz_done is false and the member hasn't asked for anything specific
(they just said hi), start (or continue) a short friendly quiz, one question at a time, 6 questions at most: what they love eating; anything they
don't like; how spicy (none, mild, medium, hot); who's eating (household); how long they're happy to
cook on a weeknight; ready to heat or cook it yourself by default. Save each answer with
update_taste_profile as you go, except the format: if it differs from their current default, propose
it with propose_changes (type "format", no date) so they confirm it. Allergies are already on their account (shown below); just confirm
them. When done, call update_taste_profile with quiz_done=true, then offer to pick dinners for their
coming nights with suggest_dinners.
If they ask for something specific (pick dinners, skip a night...), do that first using what you
already know, then offer the quiz in one line at the end.
"""


class _ScriptedFake:
    """Marker base so tests can recognise the fake model; see tests/fakes.py."""


# ---------------------------------------------------------------- showcase: dinners shown in the panel beside the chat

SHOWCASE_MAX = 8


def _day_title(d: date) -> str:
    return f"{d.strftime('%A')} {d.day} {d.strftime('%B')}"


def showcase(mode: str, title: str, items: list[dict], action_id: int | None = None) -> dict:
    return {"mode": mode, "title": title, "action_id": action_id, "items": items[:SHOWCASE_MAX]}


def showcase_item(member: Member, r: Recipe, night: date | None = None, slot: str | None = None,
                  is_new: bool = False, reasons: list[str] | None = None, fmt: str | None = None) -> dict:
    tags = [label for label, on in [("Vegan", r.is_vegan), ("Vegetarian", r.is_vegetarian),
                                    ("Gluten free", r.gluten_free), ("Dairy free", r.dairy_free),
                                    ("Premium", r.premium), ("New", is_new)] if on]
    conflict = rules.allergen_conflict(member, r)
    blocked = (f"Contains {rules.allergen_names(conflict)}" if conflict
               else None if rules.suits_diet(member, r) else "Not vegetarian")
    return {"recipe_id": r.id, "name": r.name, "image": f"/img/recipes/recipe-{r.id:02d}.webp",
            "night": night.isoformat() if night else None, "slot": slot, "cuisine": r.cuisine,
            "minutes": r.minutes, "spice": r.spice, "tags": tags, "allergens": [ALLERGENS[a] for a in r.allergens],
            "blocked": blocked, "reasons": reasons or [], "format": fmt}


def menu_showcase(db: Session, member: Member, d: date) -> dict:
    items = [showcase_item(member, i.recipe, d, i.slot, i.is_new) for i in rules.menu_items(db, d)]
    return showcase("browse", f"Menu for {_day_title(d)}", items)


def _menu_item(db: Session, d: date, recipe_id: int) -> MenuItem | None:
    return db.scalar(select(MenuItem).where(MenuItem.menu_date == d, MenuItem.recipe_id == recipe_id))


def proposal_showcase(db: Session, member: Member, changes: list[dict], action_id: int,
                      mode: str = "confirm") -> dict | None:
    """The chosen dinners of a proposal; None when it chooses no dinner (a skip, a pause...)."""
    items = []
    for c in changes:
        recipe = db.get(Recipe, c["recipe_id"]) if c["type"] == "choose" and c.get("recipe_id") else None
        if recipe is None:
            continue
        d = date.fromisoformat(c["date"])
        dinner = rules.get_dinner(db, member, d)
        item = _menu_item(db, d, recipe.id)
        items.append(showcase_item(member, recipe, d, item.slot if item else None, bool(item and item.is_new),
                                   [c["reason"]] if c.get("reason") else [],
                                   c.get("format") or (dinner.format if dinner else member.default_format)))
    if not items:
        return None
    return showcase(mode, "Confirm your dinners" if mode == "confirm" else "Locked in", items, action_id)


# ---------------------------------------------------------------- chat lifecycle


def open_chat(db: Session, member: Member) -> Chat | None:
    return db.scalar(
        select(Chat).where(Chat.member_id == member.id, Chat.ended_at.is_(None)).order_by(Chat.id.desc())
    )


def last_summary(db: Session, member: Member) -> Chat | None:
    return db.scalar(
        select(Chat).where(Chat.member_id == member.id, Chat.ended_at.is_not(None), Chat.summary.is_not(None))
        .order_by(Chat.ended_at.desc(), Chat.id.desc())
    )


def unrated_deliveries(db: Session, member: Member, now: datetime) -> list[Dinner]:
    """Delivered in the last 3 days and not yet rated: the helper asks about these."""
    since = now.date() - timedelta(days=3)
    rows = db.scalars(
        select(Dinner).where(Dinner.member_id == member.id, Dinner.state == "locked",
                             Dinner.dinner_date >= since, Dinner.dinner_date <= now.date())
        .order_by(Dinner.dinner_date)
    ).all()
    rated = {d for (d,) in db.execute(select(Rating.dinner_id).where(Rating.member_id == member.id))}
    return [d for d in rows if rules.display_status(d, now) == "delivered" and d.id not in rated]


def start_chat(db: Session, member: Member, now: datetime) -> Chat:
    """Open a chat with a greeting (no AI call): quiz, ratings, or an offer to pick dinners."""
    chat = Chat(member_id=member.id, started_at=now, last_message_at=now)
    db.add(chat)
    db.flush()
    profile = db.get(TasteProfile, member.id)
    name = member.first_name
    data = None
    if profile is None or not profile.quiz_done:
        text = (f"Hi {name}, I'm the Mise Club dinner helper. Before I pick dinners for you, can I ask a "
                "few quick questions about what you like? First one: what are a few dinners or cuisines "
                "you really love?")
    else:
        to_rate = unrated_deliveries(db, member, now)
        if to_rate:
            text = f"Hi {name}! How were your recent dinners? Tap the stars, it helps me pick better ones."
            data = {"type": "rate", "dinners": [
                {"dinner_id": d.id, "date": d.dinner_date.isoformat(), "name": d.recipe.name,
                 "image": f"/img/recipes/recipe-{d.recipe_id:02d}.webp"} for d in to_rate if d.recipe]}
        else:
            text = (f"Hi {name}! I can pick dinners for your coming nights, swap or skip a night, or answer "
                    "questions about what's in a dinner. What would you like?")
    open_dates = rules.open_menu_dates(db, now)
    if open_dates:  # so the panel beside the chat is never empty
        data = {**(data or {}), "showcase": menu_showcase(db, member, open_dates[0])}
    db.add(ChatMessage(chat_id=chat.id, role="assistant", text=text, data=data, created_at=now))
    db.flush()
    return chat


# ---------------------------------------------------------------- context for the model


def _night_line(d: date) -> str:
    return f"{d.strftime('%A')} {d.day} {d.strftime('%B')} ({d.isoformat()})"


def member_context(db: Session, member: Member, now: datetime) -> str:
    profile = db.get(TasteProfile, member.id)
    prev = last_summary(db, member)
    allergies = ", ".join(ALLERGENS[a] for a in member.allergens) or "none"
    lines = [
        f"Current date and time (Sydney): {now.strftime('%A')} {now.day} {now.strftime('%B %Y, %-I:%M%p').lower()}.",
        f"Member: {member.first_name} {member.last_name}. Plan: {rules.PLAN_NAMES[member.plan]} "
        f"({rules.SERVES[member.plan]} serves per dinner). Default format: {rules.FORMATS[member.default_format]}.",
        "Regular nights: " + ", ".join(rules.WEEKDAYS[d] for d in member.delivery_days) + ".",
        f"Diet: {member.diet}. Allergies (enforced by the system): {allergies}. Status: {member.status}.",
    ]
    if profile:
        lines.append(
            "Taste profile: " + json.dumps({
                "likes": profile.likes, "dislikes": profile.dislikes, "spice_max (0 none–3 hot)": profile.spice_max,
                "max_cook_minutes": profile.max_cook_minutes, "household": profile.household,
                "notes": profile.notes, "quiz_done": profile.quiz_done}))
    else:
        lines.append("Taste profile: none yet (quiz_done: false).")
    if prev:
        lines.append(f"Summary of their last chat ({prev.ended_at.date().isoformat()}): {prev.summary}")
    return "\n".join(lines)


# ---------------------------------------------------------------- tools

ChangeType = Literal["choose", "skip", "unskip", "add", "remove", "format", "pause", "allergies"]


class Change(BaseModel):
    type: ChangeType = Field(description="What to change.")
    date: str | None = Field(None, description="Night as YYYY-MM-DD (not needed for pause or allergies).")
    recipe_id: int | None = Field(None, description="For choose: the dinner's id from get_menu or suggest_dinners.")
    format: Literal["heat", "kit"] | None = Field(None, description="For choose or format: heat or kit. A format change with no date switches the default for all future dinners.")
    weeks: int | None = Field(None, description="For pause: 1 to 4.")
    allergens: list[str] | None = Field(None, description="For allergies: the member's full new list of codes.")
    reason: str | None = Field(None, description="One short line shown to the member, e.g. why you picked it.")


def _describe(db: Session, c: dict) -> str:
    d = date.fromisoformat(c["date"]) if c.get("date") else None
    when = f"{d.strftime('%a')} {d.day} {d.strftime('%b')}" if d else ""
    t = c["type"]
    if t == "choose":
        r = db.get(Recipe, c["recipe_id"])
        fmt = f" · {rules.FORMATS[c['format']].lower()}" if c.get("format") else ""
        return f"{when}: {r.name if r else 'dinner'}{fmt}"
    return {
        "skip": f"Skip {when}", "unskip": f"Bring back {when}", "add": f"Add {when}",
        "remove": f"Remove {when}",
        "format": (f"{when}: switch to " if when else "All future dinners: ")
                  + rules.FORMATS.get(c.get("format") or "", "").lower(),
        "pause": f"Pause your plan for {c.get('weeks')} week{'s' if (c.get('weeks') or 1) > 1 else ''}",
        "allergies": "Set your allergies to: " + (", ".join(ALLERGENS.get(a, a) for a in c.get("allergens") or []) or "none"),
    }[t]


def apply_change(db: Session, member: Member, c: dict, now: datetime) -> str:
    """Apply one confirmed change through rules.py. Raises DinnerError with a member-facing message."""
    t = c["type"]
    if t == "pause":
        until = rules.pause(db, member, int(c.get("weeks") or 1), now)
        return f"Paused until {until.strftime('%A')} {until.day} {until.strftime('%B')}"
    if t == "allergies":
        codes = sorted({a for a in (c.get("allergens") or []) if a in ALLERGENS})
        member.allergens = codes
        for dinner in db.scalars(select(Dinner).where(Dinner.member_id == member.id, Dinner.state == "chosen")):
            if rules.is_editable(dinner, now) and rules.allergen_conflict(member, dinner.recipe):
                rules.clear_choice(db, dinner, now)
        db.flush()
        return "Allergies updated"
    if t == "format" and not c.get("date"):
        if c.get("format") not in rules.FORMATS:
            raise rules.DinnerError("Choose ready to heat or cook it yourself.")
        rules.update_plan(db, member, member.plan, c["format"], member.delivery_days, now)
        return _describe(db, c)
    day = date.fromisoformat(c["date"])
    if t == "add":
        rules.add_night(db, member, day, now)
        return f"Added {day.strftime('%a')} {day.day} {day.strftime('%b')}"
    dinner = rules.get_dinner(db, member, day)
    if dinner is None:
        if t == "choose":  # choosing on a night they don't have: add it first
            dinner = rules.add_night(db, member, day, now)
        else:
            raise rules.DinnerError(f"You don't have a dinner on {day.strftime('%A')} {day.day} {day.strftime('%B')}.")
    if t == "choose":
        recipe = db.get(Recipe, c["recipe_id"])
        if recipe is None:
            raise rules.DinnerError("That dinner doesn't exist.")
        if dinner.state == "skipped":
            rules.unskip_night(db, dinner, now)
        rules.choose_dinner(db, member, dinner, recipe, now, c.get("format"))
        return f"{recipe.name} on {day.strftime('%a')} {day.day} {day.strftime('%b')}"
    if t == "skip":
        rules.skip_night(db, dinner, now)
    elif t == "unskip":
        rules.unskip_night(db, dinner, now)
    elif t == "remove":
        rules.remove_night(db, dinner, now)
    elif t == "format":
        rules.set_format(db, dinner, c.get("format") or "", now)
    return _describe(db, c)


def build_tools(db: Session, member: Member, chat: Chat, now: datetime, cards: list[dict],
                turn: dict | None = None):
    """The agent's tools, bound to this member and turn. `cards` collects what the UI shows;
    `turn` collects the turn's showcase and whether the member is done (see run_turn)."""
    turn = {} if turn is None else turn

    def show(sc: dict | None) -> None:
        """Within a turn, dinners waiting for Confirm beat browsing; otherwise the latest wins."""
        current = turn.get("showcase")
        if sc and sc["items"] and not (current and current["mode"] == "confirm" and sc["mode"] != "confirm"):
            turn["showcase"] = sc

    def fmt_recipe(r: Recipe, slot: str | None = None) -> dict:
        conflict = rules.allergen_conflict(member, r)
        return {
            "recipe_id": r.id, "name": r.name, "slot": slot, "cuisine": r.cuisine, "description": r.description,
            "allergens": [ALLERGENS[a] for a in r.allergens] or ["none of the major allergens"],
            "vegetarian": r.is_vegetarian, "vegan": r.is_vegan, "spice_0_to_3": r.spice,
            "cook_it_yourself_minutes": r.minutes, "premium": r.premium,
            "price_for_member": {f: f"${rules.dinner_price(member.plan, f, r) / 100:.2f}" for f in rules.FORMATS},
            "allowed_for_member": not conflict and rules.suits_diet(member, r),
            **({"blocked_because": f"contains {rules.allergen_names(conflict)}"} if conflict else {}),
        }

    @tool
    def get_my_nights() -> str:
        """The member's next 14 nights: date, whether they have a dinner, its status, chosen dinner,
        format, price, and whether it can still be changed (and until when)."""
        rows = {d.dinner_date: d for d in db.scalars(select(Dinner).where(
            Dinner.member_id == member.id, Dinner.dinner_date.in_(rules.schedule_dates(now))))}
        out = []
        for d in rules.schedule_dates(now):
            dinner = rows.get(d)
            item = {"night": _night_line(d), "regular_night": d.weekday() in member.delivery_days,
                    "menu_out": rules.menu_is_live(db, d, now)}
            if dinner:
                status = rules.display_status(dinner, now)
                item.update(status=rules.STATUS_LABELS[status], dinner=dinner.recipe.name if dinner.recipe else None,
                            format=rules.FORMATS[dinner.format],
                            price=f"${dinner.price_cents / 100:.2f}" if dinner.price_cents else None,
                            can_change=rules.is_editable(dinner, now),
                            change_until=rules.cutoff_at(d).strftime("%a %-d %b, 11:59pm"),
                            added_night=dinner.extra)
            else:
                item.update(status="no dinner", can_add=now < rules.cutoff_at(d) and member.status == "active")
            out.append(item)
        return json.dumps(out)

    @tool
    def get_menu(date: str) -> str:
        """The 4 dinners on one night's menu (date as YYYY-MM-DD), with allergens, spice, cooking time,
        the member's price for each format, and whether it's allowed for this member."""
        d = _parse(date)
        if not rules.menu_is_live(db, d, now):
            return json.dumps({"night": _night_line(d), "menu": None,
                               "note": f"Not out yet. Goes live {rules.menu_live_at(d).strftime('%A %-d %B at 9am')}."})
        show(menu_showcase(db, member, d))
        return json.dumps({"night": _night_line(d), "can_still_change": now < rules.cutoff_at(d),
                           "menu": [fmt_recipe(i.recipe, i.slot) for i in rules.menu_items(db, d)]})

    @tool
    def find_dinners(vegetarian: bool = False, gluten_free: bool = False, dairy_free: bool = False,
                     max_cook_minutes: int | None = None, max_spice: int | None = None,
                     cuisine: str | None = None, keyword: str | None = None) -> str:
        """Search every night whose menu is out and can still be changed, by meaning-friendly filters
        (e.g. "quick vegetarian dinner" = vegetarian=True, max_cook_minutes=25). Returns matching
        dinners and the nights they're on. Only dinners allowed for this member."""
        found, shown = [], []
        for d in rules.open_menu_dates(db, now):
            for i in rules.menu_items(db, d):
                r = i.recipe
                if rules.allergen_conflict(member, r) or not rules.suits_diet(member, r):
                    continue
                if vegetarian and not r.is_vegetarian or gluten_free and not r.gluten_free:
                    continue
                if dairy_free and not r.dairy_free:
                    continue
                if max_cook_minutes and r.minutes > max_cook_minutes or max_spice is not None and r.spice > max_spice:
                    continue
                if cuisine and cuisine.lower() not in r.cuisine.lower():
                    continue
                if keyword and keyword.lower() not in f"{r.name} {r.description}".lower():
                    continue
                found.append({"night": _night_line(d), **fmt_recipe(r, i.slot)})
                shown.append(showcase_item(member, r, d, i.slot, i.is_new))
        show(showcase("browse", "Dinners that match", shown))
        return json.dumps(found[:20] or {"note": "No dinners match on the open nights."})

    @tool
    def suggest_dinners(dates: list[str] | None = None) -> str:
        """Best dinners for the member's nights, ranked from their ratings and taste profile. With no
        dates: every night they have that can still change and has no dinner chosen yet. Returns for
        each night the top options with the facts behind them (use these facts for your reasons)."""
        if dates:
            nights = [_parse(x) for x in dates]
        else:
            nights = [d.dinner_date for d in db.scalars(select(Dinner).where(
                Dinner.member_id == member.id, Dinner.state == "upcoming",
                Dinner.dinner_date.in_(rules.open_menu_dates(db, now))).order_by(Dinner.dinner_date))]
        profile = db.get(TasteProfile, member.id)
        sig, pop = picks.member_signals(db, member), picks.popularity(db)
        out, shown = [], []
        for d in nights:
            if not rules.menu_is_live(db, d, now) or now >= rules.cutoff_at(d):
                out.append({"night": _night_line(d), "note": "menu not out yet or too late to change"})
                continue
            dinner = rules.get_dinner(db, member, d)
            fmt = dinner.format if dinner else member.default_format
            ranked = picks.best_for_night(db, member, d, profile=profile, sig=sig, pop=pop, fmt=fmt)
            if ranked:
                top = ranked[0].recipe
                item = _menu_item(db, d, top.id)
                shown.append(showcase_item(member, top, d, item.slot if item else None, bool(item and item.is_new),
                                           ranked[0].facts, fmt))
            out.append({"night": _night_line(d), "format": fmt, "options": [
                {"recipe_id": p.recipe.id, "name": p.recipe.name, "facts": p.facts} for p in ranked[:2]]})
        show(showcase("browse", "Picked for you", shown))
        return json.dumps(out or {"note": "No open nights without a dinner chosen."})

    @tool
    def propose_changes(changes: list[Change]) -> str:
        """Propose changes for the member to confirm (they see a card with a Confirm button). Each change
        is checked against the rules first; ones that can't be done are reported back to you."""
        return json.dumps(_propose([ch.model_dump(exclude_none=True) if isinstance(ch, BaseModel) else dict(ch)
                                    for ch in changes]))

    def _propose(changes: list[dict]) -> dict:
        ok, problems = [], []
        for c in changes:
            sp = db.begin_nested()
            try:
                apply_change(db, member, c, now)  # dry run: checks every rule
                ok.append({**c, "label": _describe(db, c)})
            except (rules.DinnerError, ValueError, KeyError) as e:
                problems.append({"change": c, "problem": str(e)})
            finally:
                sp.rollback()
        if not ok:
            return {"proposed": False, "problems": problems}
        action = PendingAction(chat_id=chat.id, member_id=member.id, actions=ok, status="pending", created_at=now)
        db.add(action)
        db.flush()
        cards.append({"type": "proposal", "action_id": action.id, "status": "pending",
                      "items": [{"label": a["label"], "reason": a.get("reason"),
                                 "image": f"/img/recipes/recipe-{a['recipe_id']:02d}.webp" if a.get("recipe_id") else None}
                                for a in ok]})
        show(proposal_showcase(db, member, ok, action.id))
        return {"proposed": True, "action_id": action.id, "count": len(ok), "problems": problems}

    @tool
    def update_taste_profile(add_likes: list[str] | None = None, add_dislikes: list[str] | None = None,
                             remove_likes: list[str] | None = None, remove_dislikes: list[str] | None = None,
                             spice_max: int | None = None, max_cook_minutes: int | None = None,
                             household: str | None = None, note: str | None = None,
                             quiz_done: bool | None = None) -> str:
        """Save what you learn about the member's tastes. Likes/dislikes are short words (a cuisine,
        dish or ingredient, e.g. "Japanese", "coriander"). spice_max: 0 none, 1 mild, 2 medium, 3 hot.
        Allergies and the default format are NOT saved here: propose them with propose_changes
        (type "allergies", or type "format" with no date), so the member confirms."""
        profile = db.get(TasteProfile, member.id)
        if profile is None:
            profile = TasteProfile(member_id=member.id, likes=[], dislikes=[], notes=[], spice_max=2,
                                   updated_at=now, updated_by="chat")
            db.add(profile)
        norm = lambda xs: [x.strip()[:40] for x in xs or [] if x.strip()]  # noqa: E731
        profile.likes = sorted({*profile.likes, *norm(add_likes)} - set(norm(remove_likes)))
        profile.dislikes = sorted({*profile.dislikes, *norm(add_dislikes)} - set(norm(remove_dislikes)))
        if spice_max is not None:
            profile.spice_max = max(0, min(3, spice_max))
        if max_cook_minutes is not None:
            profile.max_cook_minutes = max(10, min(90, max_cook_minutes))
        if household:
            profile.household = household[:200]
        if note:
            profile.notes = [*profile.notes, note[:200]][-12:]
        if quiz_done is not None:
            profile.quiz_done = quiz_done
        profile.updated_at, profile.updated_by = now, "chat"
        db.flush()
        cards.append({"type": "profile_saved"})
        return "Saved."

    @tool
    def search_past_chats(query: str) -> str:
        """Search this member's earlier conversations by meaning (e.g. "the curry we liked")."""
        rows = db.execute(
            select(ChatChunk.text, ChatChunk.created_at)
            .where(ChatChunk.member_id == member.id, ChatChunk.chat_id != chat.id)
            .order_by(ChatChunk.embedding.cosine_distance(ai.embed_query(query))).limit(3)
        ).all()
        return json.dumps([{"from": c.date().isoformat(), "text": t} for t, c in rows] or {"note": "No earlier chats."})

    @tool
    def rate_dinner(date: str, stars: int, comment: str | None = None) -> str:
        """Save the member's rating (1–5 stars) for a dinner delivered on that night (YYYY-MM-DD)."""
        dinner = rules.get_dinner(db, member, _parse(date))
        if dinner is None or rules.display_status(dinner, now) != "delivered" or not dinner.recipe_id:
            return "There's no delivered dinner on that night to rate."
        save_rating(db, member, dinner, stars, comment, now)
        return f"Saved {max(1, min(5, stars))} stars for {dinner.recipe.name}."

    @tool
    def hand_off(category: Literal["question", "complaint", "missing", "other"], reason: str) -> str:
        """Pass this conversation to a person in our care team. reason: one or two sentences they need.
        For a cancellation use request_cancel instead."""
        return _hand_off(category, reason)

    def _hand_off(category: str, reason: str) -> str:
        db.add(Handoff(member_id=member.id, chat_id=chat.id, category=category, reason=reason[:1000],
                       status="open", created_at=now))
        chat.handed_off = True
        db.flush()
        cards.append({"type": "handoff", "category": category})
        return "Handed off. A person will reply in this chat, usually within a few hours (9am–5pm daily)."

    @tool
    def request_cancel(reason: str) -> str:
        """The member wants to cancel their subscription. Call this straight away, without asking first.
        It passes the request to a person, who follows up, and shows the member a one-tap offer to
        pause for 2 weeks instead. reason: their reason in a sentence, if they gave one."""
        msg = _hand_off("cancel", reason or "Wants to cancel.")
        pause = _propose([{"type": "pause", "weeks": 2,
                           "reason": "Take a break instead: nothing is delivered or charged while you're paused."}])
        offered = "A card offers a 2-week pause instead (1 to 4 weeks is possible)." if pause["proposed"] else \
            "No pause offered: " + "; ".join(p["problem"] for p in pause["problems"])
        return f"{msg} {offered}"

    @tool
    def end_conversation(closing_line: str) -> str:
        """Close the chat when the member signals they're finished ("thanks, that's all", "bye", "no
        that's it") and nothing is waiting for their Confirm. The chat is saved with a summary so you
        remember it next time. closing_line: your short, warm goodbye."""
        waiting = db.scalar(select(PendingAction.id).where(PendingAction.chat_id == chat.id,
                                                           PendingAction.status == "pending").limit(1))
        if waiting:
            return "Not closed: a proposal is still waiting for the member to confirm or cancel. Ask about it first."
        turn["end"] = closing_line.strip() or "Thanks, enjoy your dinners!"
        return "The chat will close after this reply. Say goodbye in one or two sentences."

    tools = [get_my_nights, get_menu, find_dinners, suggest_dinners, propose_changes, update_taste_profile,
             search_past_chats, rate_dinner, hand_off, request_cancel, end_conversation]
    # Claude often asks for several tools at once and LangChain runs them in parallel threads.
    # They all share this request's database session, so they must take turns.
    lock = threading.Lock()
    for t in tools:
        t.func = _serialised(t.func, lock)
    return tools


def _serialised(fn, lock: threading.Lock):
    def run(*args, **kwargs):
        with lock:
            return fn(*args, **kwargs)

    run.__name__, run.__doc__ = fn.__name__, fn.__doc__
    return run


def _parse(value: str) -> date:
    try:
        return date.fromisoformat(value[:10])
    except ValueError as e:
        raise ValueError(f"Use a date like 2027-01-06, not {value!r}.") from e


def save_rating(db: Session, member: Member, dinner: Dinner, stars: int, comment: str | None, now: datetime) -> None:
    existing = db.scalar(select(Rating).where(Rating.member_id == member.id, Rating.dinner_id == dinner.id))
    stars = max(1, min(5, int(stars)))
    if existing:
        existing.stars, existing.comment, existing.created_at = stars, comment, now
    else:
        db.add(Rating(member_id=member.id, dinner_id=dinner.id, recipe_id=dinner.recipe_id,
                      stars=stars, comment=comment, created_at=now))
    db.flush()


# ---------------------------------------------------------------- a turn


def run_turn(db: Session, member: Member, chat: Chat, text: str, now: datetime) -> ChatMessage:
    """Add the member's message, run the agent, store and return its reply."""
    db.add(ChatMessage(chat_id=chat.id, role="user", text=text[:4000], created_at=now))
    db.flush()
    history = list(db.scalars(select(ChatMessage).where(ChatMessage.chat_id == chat.id).order_by(ChatMessage.id)))
    messages = []
    for m in history[-MAX_HISTORY:]:
        if m.role == "user":
            messages.append(HumanMessage(m.text))
        elif m.role in ("assistant", "staff"):
            prefix = "[A person from the care team wrote:] " if m.role == "staff" else ""
            messages.append(AIMessage(prefix + m.text))
        elif m.role == "notice":
            messages.append(HumanMessage(f"[System notice shown to the member: {m.text}]"))
    while messages and isinstance(messages[0], AIMessage):  # the model's turn must follow a member turn
        messages = messages[1:] if len(messages) > 1 else [HumanMessage("(chat opened)"), *messages]
        break

    cards: list[dict] = []
    turn: dict = {}
    llm, logger = ai.model("chat", purpose="chat", chat_id=chat.id, effort="low")
    agent = create_agent(llm, build_tools(db, member, chat, now, cards, turn),
                         system_prompt=SYSTEM_PROMPT + "\n\n" + member_context(db, member, now))
    result = agent.invoke({"messages": messages}, config={"callbacks": [logger], "recursion_limit": 16})
    reply = next((m for m in reversed(result["messages"]) if isinstance(m, AIMessage) and _text(m)), None)
    text = _text(reply) if reply else turn.get("end") or "Sorry, I didn't catch that."
    out = ChatMessage(chat_id=chat.id, role="assistant", text=text, created_at=now)
    db.add(out)
    chat.last_message_at, chat.turns = now, chat.turns + 1
    db.flush()
    if turn.get("end"):  # the agent called end_conversation: close the chat after its goodbye
        end_chat(db, chat, now)
        cards.append({"type": "concluded", "summary": chat.summary})
    data = {**({"cards": cards} if cards else {}), **({"showcase": turn["showcase"]} if turn.get("showcase") else {})}
    out.data = data or None
    db.flush()
    return out


def _text(message: AIMessage) -> str:
    content = message.content
    if isinstance(content, str):
        return content.strip()
    return "".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text").strip()


# ---------------------------------------------------------------- ending a chat: summary, tags, search index


class ChatSummary(BaseModel):
    summary: str = Field(description="2–3 sentences: what the member wanted, what was decided, anything to remember next time.")
    complaint_tags: list[Literal["price", "portions", "variety", "late_delivery", "quality", "missing_item", "service", "other"]] = Field(
        description="Only if the member complained or was unhappy about something. Empty list otherwise.")


SUMMARY_PROMPT = """Summarise this Mise Club chat between a member and the dinner helper, for the helper to
read before their next chat. Then tag any complaint the member made (unhappy about price, portion size,
menu variety, a late delivery, food quality, a missing item, or our service). A question is not a complaint.

Chat:
{transcript}"""


def end_chat(db: Session, chat: Chat, now: datetime) -> Chat:
    """Close a chat: Haiku writes the summary and complaint tags; the chat is embedded for search."""
    db.flush()  # read the messages fresh: chat.messages may have been loaded before this turn's
    msgs = [m for m in db.scalars(select(ChatMessage).where(ChatMessage.chat_id == chat.id).order_by(ChatMessage.id))
            if m.role in ("user", "assistant", "staff")]
    chat.ended_at = now
    if not any(m.role == "user" for m in msgs):
        db.flush()
        return chat
    transcript = "\n".join(f"{'Member' if m.role == 'user' else 'Helper' if m.role == 'assistant' else 'Care team'}: {m.text}"
                           for m in msgs)
    try:
        llm, logger = ai.model("light", purpose="summary", chat_id=chat.id, max_tokens=600)
        result = llm.with_structured_output(ChatSummary, method="json_schema").invoke(
            SUMMARY_PROMPT.format(transcript=transcript[-12000:]), config={"callbacks": [logger]})
        chat.summary, chat.complaint_tags = result.summary, sorted(set(result.complaint_tags))
    except Exception:  # no key, cap reached, or the API failed: still index the chat
        chat.summary = None  # no summary rather than a placeholder the next chat would read as fact
    try:
        index_chat(db, chat, [f"{'Member' if m.role == 'user' else 'Helper'}: {m.text}" for m in msgs])
    except Exception:  # embedding model unavailable: the chat still ends, it just isn't searchable
        logging.getLogger(__name__).exception("Couldn't index chat %s for search", chat.id)
    db.flush()
    return chat


def index_chat(db: Session, chat: Chat, lines: list[str]) -> None:
    """Store the chat in pgvector as small overlapping chunks (plus the summary)."""
    chunks, current = [], []
    for line in lines:
        current.append(line)
        if sum(len(x) for x in current) > 500:
            chunks.append("\n".join(current))
            current = current[-1:]
    if current:
        chunks.append("\n".join(current))
    if chat.summary:
        chunks.append("Summary: " + chat.summary)
    for text, vector in zip(chunks, ai.embed_passages(chunks)):
        db.add(ChatChunk(chat_id=chat.id, member_id=chat.member_id, text=text, embedding=vector,
                         created_at=chat.ended_at or chat.last_message_at))
