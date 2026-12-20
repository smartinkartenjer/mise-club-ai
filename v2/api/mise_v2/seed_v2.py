"""The v2 additions to the sample data. Called by seed.run() after the v1 history is built.

Made-up history, as if the chat helper went live on Monday 2 November 2026:
- staff logins, the kitchen's suppliers / ingredients / recipe quantities
- taste profiles built from each member's behaviour pattern (most did the quiz)
- about nine weeks of chats, written from templates (no AI calls, no cost), with summaries,
  complaint tags, hand-offs and their sample AI cost, embedded for search like real chats
- weekly cancel-risk scores, and a kitchen run waiting for the chef

Deterministic: same random seed, same output.
"""

from __future__ import annotations

import random
from datetime import date, datetime, time, timedelta

from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from . import ai, kitchen, risk
from .auth import hash_password
from .chat import index_chat
from .config import DEFAULT_DEMO_NOW, DEMO_PASSWORD, MODEL_CHAT, MODEL_LIGHT, SYD
from .kitchen_data import INGREDIENTS, RECIPE_INGREDIENTS, SUPPLIERS
from .models import (
    AiCall,
    Chat,
    ChatMessage,
    Dinner,
    Handoff,
    Ingredient,
    KitchenRun,
    RecipeIngredient,
    StaffUser,
    Supplier,
    TasteProfile,
)

CHAT_LAUNCH = date(2026, 11, 2)
STAFF = [
    ("nadia", "Nadia", "ceo"), ("tom", "Tom", "chef"), ("ben", "Ben", "ops"),
    ("priya", "Priya", "care"), ("jordan", "Jordan", "care"), ("ana", "Ana", "marketing"),
]
DISLIKES = ["coriander", "mushroom", "olives", "eggplant", "chilli", "capsicum", "lamb", "pork", "duck", "tofu"]
CHAT_PER_WEEK = {"steady": 0.25, "busy": 0.3, "picky": 0.55, "drifting": 0.45}
COMPLAINTS = {
    "portions": "Honestly the portions have been a bit small for us lately.",
    "price": "It's getting pricey for us. Is there any way to make it cheaper?",
    "variety": "The menu feels like the same few dinners every week.",
    "late_delivery": "My dinner came after 8pm again last night.",
    "quality": "The {dish} was quite bland and the veg was tired.",
    "missing_item": "The {dish} arrived without its sauce.",
}


def _at(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime.combine(day, time(hour, minute), tzinfo=SYD)


def seed_extras(db: Session, sims: list, recipes: dict, rng: random.Random) -> dict[str, int]:
    _kitchen_reference(db)
    _staff(db)
    profiles = _profiles(db, sims, rng)
    n_chats, n_handoffs = _chats(db, sims, recipes, rng)
    _slipping_members(db, sims, recipes, rng)
    n_scores = _risk_history(db)
    _kitchen_runs(db)
    db.commit()
    return {"taste profiles": profiles, "chats": n_chats, "hand-offs": n_handoffs, "risk scores": n_scores}


def _kitchen_reference(db: Session) -> None:
    db.execute(insert(Supplier), [{"code": c, "name": s["name"], "category": s["category"], "order_days": s["order_days"],
                                   "lead_days": s["lead_days"], "min_order_cents": s["min_order_cents"]}
                                  for c, s in SUPPLIERS.items()])
    db.execute(insert(Ingredient), [{"slug": slug, "name": i["name"], "supplier_code": i["supplier"], "unit": i["unit"],
                                     "pack_size": i["pack_size"], "pack_price_cents": i["pack_price_cents"],
                                     "allergens": i["allergens"], "perishable": i["perishable"],
                                     "stock_on_hand": i["stock_on_hand"], "min_stock": i["min_stock"]}
                                    for slug, i in INGREDIENTS.items()])
    db.execute(insert(RecipeIngredient), [{"recipe_id": rid, "ingredient_slug": slug, "amount_per_serve": amt}
                                          for rid, items in RECIPE_INGREDIENTS.items() for slug, amt in items])
    db.flush()


def _staff(db: Session) -> None:
    pw = hash_password(DEMO_PASSWORD, salt="mise-sample-staff")
    for slug, name, role in STAFF:
        db.add(StaffUser(email=f"{slug}@staff.example.com", name=name, role=role, password_hash=pw))
    db.flush()


def _profiles(db: Session, sims: list, rng: random.Random) -> int:
    n = 0
    for i, sim in enumerate(sims):
        m = sim.member
        if m.status == "cancelled" and rng.random() < 0.5:
            continue
        likes = [c for c, a in sorted(sim.affinity.items(), key=lambda kv: -kv[1]) if a > 0.45][:3]
        dislikes = sorted(set(rng.sample(DISLIKES, rng.choice([0, 1, 1, 2]))))
        if m.diet == "vegetarian":
            dislikes = [d for d in dislikes if d not in ("lamb", "pork", "duck")]
        quiz = i != 0 and rng.random() < 0.8  # Sam (i == 0) hasn't done the quiz: the demo starts with it
        db.add(TasteProfile(
            member_id=m.id, likes=likes if quiz else [], dislikes=dislikes if quiz else [],
            spice_max=sim.spice_tolerance if quiz else 2,
            max_cook_minutes=rng.choice([20, 25, 30, 40, None]) if quiz else None,
            household=rng.choice([None, "two adults", "a family of four", "just me", "two adults and a toddler"]) if quiz else None,
            notes=[], quiz_done=quiz, updated_at=_at(CHAT_LAUNCH, 9) if quiz else m.joined_at,
            updated_by="chat" if quiz else "seed"))
        n += 1
    db.flush()
    return n


def _chat_script(sim, rng: random.Random, day: date, recipes: dict, weeks_to_cancel: float | None):
    """One templated conversation: (intent, [(role, text)], summary, complaint_tags, handoff)."""
    name = sim.member.first_name
    dish = rng.choice(list(recipes.values())).name
    drifting_end = sim.persona == "drifting" and weeks_to_cancel is not None and weeks_to_cancel <= 3
    if drifting_end and rng.random() < 0.5:
        lines = [("user", "I think I want to cancel."),
                 ("assistant", f"Sorry to hear that, {name}. Before you go, would a pause for a couple of weeks help? "
                               "I've also passed this to our team so a person can follow up with you."),
                 ("user", "Maybe. It's just not working for us right now.")]
        return "cancel", lines, f"{name} said they want to cancel; offered a pause and handed to care.", ["other"], ("cancel", "Wants to cancel. Offered a pause.")
    complain_p = {"picky": 0.45, "drifting": 0.55 if weeks_to_cancel is not None and weeks_to_cancel <= 6 else 0.2,
                  "busy": 0.1, "steady": 0.06}[sim.persona]
    if rng.random() < complain_p:
        tag = rng.choice(list(COMPLAINTS))
        text = COMPLAINTS[tag].format(dish=dish)
        handoff = ("missing" if tag == "missing_item" else "complaint", text) if tag in ("missing_item", "quality", "late_delivery") else None
        reply = ("I'm sorry about that. I've passed it to our care team, who'll sort out a credit and reply here."
                 if handoff else "Thanks for telling me. I'll keep that in mind when I pick your dinners, and I've noted it for the team.")
        return "complaint", [("user", text), ("assistant", reply)], f"{name} was unhappy: {text.lower()}", [tag], handoff
    intent = rng.choice(["pick", "pick", "skip", "swap", "allergen", "delivery", "format"])
    when = (day + timedelta(days=rng.randint(2, 5))).strftime("%A")
    if intent == "pick":
        lines = [("user", "Can you pick my dinners for next week?"),
                 ("assistant", "Here are my picks, each with a reason. Confirm them and they're set."),
                 ("user", "Looks good, thanks!")]
        summary = f"Picked {name}'s dinners for the coming nights; they confirmed."
    elif intent == "skip":
        lines = [("user", f"Please skip {when}, we're out."), ("assistant", f"Done once you confirm: skipping {when}.")]
        summary = f"Skipped {when} at {name}'s request."
    elif intent == "swap":
        lines = [("user", f"Can I swap {when} for something lighter?"),
                 ("assistant", f"How about the {dish}? It's lighter. Confirm and I'll switch it."), ("user", "Perfect.")]
        summary = f"Swapped {when}'s dinner for the {dish}."
    elif intent == "allergen":
        lines = [("user", f"Does the {dish} have nuts in it?"),
                 ("assistant", f"I've checked the {dish}'s allergen list for you. Our kitchen handles all major allergens, so we can't promise it's free of traces.")]
        summary = f"Asked about allergens in the {dish}."
    elif intent == "delivery":
        lines = [("user", "What time is tonight's dinner coming?"),
                 ("assistant", "It's out for delivery and should arrive between 4 and 7pm.")]
        summary = "Asked when tonight's dinner would arrive."
    else:
        lines = [("user", f"Can {when} be cook it yourself instead?"),
                 ("assistant", f"Sure, switching {when} to cook it yourself once you confirm.")]
        summary = f"Switched {when} to cook it yourself."
    return intent, lines, summary, [], None


def _chats(db: Session, sims: list, recipes: dict, rng: random.Random) -> tuple[int, int]:
    n_chats = n_handoffs = 0
    calls: list[dict] = []
    demo_day = DEFAULT_DEMO_NOW.date()
    to_index: list[tuple[Chat, list[str]]] = []
    week = CHAT_LAUNCH
    while week < demo_day:
        for sim in sims:
            m = sim.member
            if m.joined_at.date() > week or (sim.cancel_on and sim.cancel_on <= week):
                continue
            wtc = (sim.cancel_on - week).days / 7 if sim.cancel_on else None
            p = CHAT_PER_WEEK[sim.persona]
            if sim.persona == "drifting" and wtc is not None and wtc <= 4:
                p = 0.6
            if m.id == sims[0].member.id or rng.random() > p:
                continue
            day = week + timedelta(days=rng.randint(0, 6))
            if day >= demo_day:
                continue
            start = _at(day, rng.randint(8, 21), rng.randint(0, 59))
            intent, lines, summary, tags, handoff = _chat_script(sim, rng, day, recipes, wtc)
            chat = Chat(member_id=m.id, started_at=start, last_message_at=start + timedelta(minutes=3),
                        ended_at=start + timedelta(minutes=20), summary=summary, complaint_tags=tags,
                        handed_off=handoff is not None, turns=sum(1 for r, _ in lines if r == "user"))
            db.add(chat)
            db.flush()
            for k, (role, text) in enumerate(lines):
                db.add(ChatMessage(chat_id=chat.id, role=role, text=text, created_at=start + timedelta(seconds=40 * k)))
            if handoff:
                category, reason = handoff
                answered = day < demo_day - timedelta(days=4)  # the last few days are still open
                db.add(Handoff(member_id=m.id, chat_id=chat.id, category=category, reason=reason,
                               status="answered" if answered else "open",
                               staff_reply="Thanks for letting us know. We've added a credit to your account." if answered else None,
                               answered_by=rng.choice(["Priya", "Jordan"]) if answered else None,
                               created_at=start + timedelta(minutes=2),
                               answered_at=start + timedelta(hours=rng.randint(1, 5)) if answered else None))
                n_handoffs += 1
            # Sample AI cost, sized like a real chat turn (Haiku) plus a Haiku summary.
            for _ in range(chat.turns):
                tin, tout = rng.randint(5200, 7800), rng.randint(180, 420)
                calls.append({"at": start, "purpose": "chat", "model": MODEL_CHAT, "input_tokens": tin, "output_tokens": tout,
                              "cost_usd": ai.cost_usd(MODEL_CHAT, tin, tout), "chat_id": chat.id, "ok": True, "sample": True})
            tin, tout = rng.randint(500, 1200), rng.randint(60, 120)
            calls.append({"at": chat.ended_at, "purpose": "summary", "model": MODEL_LIGHT, "input_tokens": tin,
                          "output_tokens": tout, "cost_usd": ai.cost_usd(MODEL_LIGHT, tin, tout), "chat_id": chat.id,
                          "ok": True, "sample": True})
            to_index.append((chat, [f"{'Member' if r == 'user' else 'Helper'}: {t}" for r, t in lines]))
            n_chats += 1
        week += timedelta(days=7)
    db.flush()
    for chat, lines in to_index:
        index_chat(db, chat, lines)
    if calls:
        db.execute(insert(AiCall), calls)
    db.flush()
    return n_chats, n_handoffs


def _slipping_members(db: Session, sims: list, recipes: dict, rng: random.Random) -> None:
    """Seven active members starting to slip in the last 4 weeks, so this week's at-risk list has
    real cases: four likely to leave (high) and three worth watching."""
    from .models import ActivityEvent, Rating

    window_start, window_end = date(2026, 12, 7), date(2027, 1, 3)
    pool = [s for s in sims[1:] if s.outcome == "active" and s.persona in ("picky", "busy")]
    chosen = rng.sample(pool, 7)
    for k, sim in enumerate(chosen):
        m, high = sim.member, k < 4
        rows = db.scalars(select(Dinner).where(Dinner.member_id == m.id, Dinner.state == "locked",
                                               Dinner.dinner_date >= window_start, Dinner.dinner_date <= window_end)).all()
        for d in rows:
            if rng.random() < (0.45 if high else 0.35):
                db.execute(Rating.__table__.delete().where(Rating.dinner_id == d.id))
                d.state, d.skip_reason, d.recipe_id, d.price_cents, d.chef_choice = "skipped", "member", None, None, False
            elif high:
                for r in db.scalars(select(Rating).where(Rating.dinner_id == d.id)):
                    r.stars = rng.choice([1, 2, 2, 3])
        day = window_start + timedelta(days=rng.randint(8, 24))
        tag = rng.choice(["portions", "price", "variety", "quality"])
        text = COMPLAINTS[tag].format(dish=rng.choice(list(recipes.values())).name)
        start = _at(day, rng.randint(18, 21), rng.randint(0, 59))
        chat = Chat(member_id=m.id, started_at=start, last_message_at=start, ended_at=start + timedelta(minutes=15),
                    summary=f"{m.first_name} was unhappy: {text.lower()}", complaint_tags=[tag], handed_off=False, turns=1)
        db.add(chat)
        db.flush()
        db.add(ChatMessage(chat_id=chat.id, role="user", text=text, created_at=start))
        db.add(ChatMessage(chat_id=chat.id, role="assistant", created_at=start,
                           text="Thanks for telling me. I'll keep that in mind when I pick your dinners."))
        index_chat(db, chat, [f"Member: {text}"])
        if high or k == 4:
            db.add(ActivityEvent(member_id=m.id, kind="cancel_page_view", path="/account/cancel",
                                 at=_at(window_end - timedelta(days=rng.randint(1, 9)), 21)))
    db.flush()


def _risk_history(db: Session) -> int:
    """Weekly scores from the chat launch to the demo Monday. Drafts only for the current week."""
    n, week = 0, CHAT_LAUNCH
    demo_monday = risk.monday_of(DEFAULT_DEMO_NOW.date())
    current = []
    while week <= demo_monday:
        current = risk.run_week(db, week, _at(week, 6), drafts=False)
        n += len(current)
        week += timedelta(days=7)
    for row in current:
        if row.level == "high":
            risk.draft_winback(db, row)  # Claude if a key is set, otherwise a plain template
    return n


def _kitchen_runs(db: Session) -> None:
    """Monday's dinners went out this morning; Tuesday's run is drafted, waiting for the chef."""
    mon, tue = DEFAULT_DEMO_NOW.date(), DEFAULT_DEMO_NOW.date() + timedelta(days=1)
    numbers = kitchen.build_numbers(db, mon)
    db.add(KitchenRun(run_date=mon, status="sent", prep={k: numbers[k] for k in ("dinners", "heat_dinners", "kit_dinners", "serves", "recipes", "allergy_orders")},
                      supplier_orders=numbers["supplier_orders"], flags=numbers["flags"],
                      brief="Approved yesterday morning.", ai_used=False, created_at=_at(mon - timedelta(days=1), 6),
                      approved_by="Tom", approved_at=_at(mon - timedelta(days=1), 9, 40)))
    numbers = kitchen.build_numbers(db, tue)
    db.add(KitchenRun(run_date=tue, status="draft", prep={k: numbers[k] for k in ("dinners", "heat_dinners", "kit_dinners", "serves", "recipes", "allergy_orders")},
                      supplier_orders=numbers["supplier_orders"], flags=numbers["flags"],
                      brief=None, ai_used=False, created_at=_at(mon, 6)))
    db.flush()
