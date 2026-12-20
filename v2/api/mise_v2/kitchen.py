"""The kitchen agent: turns a night's locked dinners into a prep list and supplier orders,
checks them against stock, flags problems, and writes the chef a short brief. Nothing is
sent until the chef approves it on the kitchen screen.

The numbers (portions, quantities, packs, costs) are worked out by plain code, so they can
be checked to the gram (eval: kitchen_totals). Claude reads those numbers and the flags and
writes the brief, and can add flags of its own (an unusual night, a risky substitution).
"""

from __future__ import annotations

import math
from collections import defaultdict
from datetime import date, datetime, timedelta

from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import ai, rules
from .catalog import ALLERGENS
from .models import Dinner, Ingredient, KitchenRun, RecipeIngredient, Supplier

BUFFER = 0.05  # fresh goods: order 5% over, rounded up to whole packs


def orders_for(db: Session, day: date) -> list[Dinner]:
    """The dinners being cooked that night: locked (paid). Held dinners are waiting on care."""
    return list(db.scalars(select(Dinner).where(Dinner.dinner_date == day, Dinner.state == "locked")))


def build_numbers(db: Session, day: date) -> dict:
    """Prep list, ingredient totals, supplier orders and rule-based flags for one night."""
    dinners = orders_for(db, day)
    held = db.scalar(select(func.count()).select_from(Dinner).where(Dinner.dinner_date == day, Dinner.state == "held"))
    recipe_rows: dict[int, dict] = {}
    allergy_orders = []
    for d in dinners:
        r = d.recipe
        row = recipe_rows.setdefault(r.id, {"recipe_id": r.id, "name": r.name, "heat_serves": 0, "kit_serves": 0,
                                            "heat_dinners": 0, "kit_dinners": 0, "allergens": r.allergens})
        serves = rules.SERVES[d.plan]
        row[f"{d.format}_serves"] += serves
        row[f"{d.format}_dinners"] += 1
        if d.member.allergens:
            allergy_orders.append({"dinner_id": d.id, "order": d.order_number, "member": d.member.full_name,
                                   "allergies": [ALLERGENS[a] for a in d.member.allergens],
                                   "dinner": r.name, "format": rules.FORMATS[d.format], "serves": serves})

    # Ingredient totals across both formats (a kit carries the same ingredients as the cooked dinner).
    need: dict[str, float] = defaultdict(float)
    uses: dict[str, list[str]] = defaultdict(list)
    for row in recipe_rows.values():
        total_serves = row["heat_serves"] + row["kit_serves"]
        for ri in db.scalars(select(RecipeIngredient).where(RecipeIngredient.recipe_id == row["recipe_id"])):
            need[ri.ingredient_slug] += ri.amount_per_serve * total_serves
            uses[ri.ingredient_slug].append(row["name"])

    ingredients = {i.slug: i for i in db.scalars(select(Ingredient))}
    suppliers = {s.code: s for s in db.scalars(select(Supplier))}
    by_supplier: dict[str, list[dict]] = defaultdict(list)
    flags: list[dict] = []
    for slug, qty in sorted(need.items()):
        ing = ingredients[slug]
        if ing.perishable:
            to_order = qty * (1 + BUFFER)
        else:
            after = ing.stock_on_hand - qty
            to_order = max(0.0, ing.min_stock - after) if after < ing.min_stock else 0.0
            if ing.stock_on_hand < qty:
                flags.append({"level": "high", "kind": "stock",
                              "text": f"Not enough {ing.name} in stock for tonight: need {_q(qty, ing.unit)}, "
                                      f"have {_q(ing.stock_on_hand, ing.unit)}."})
            elif after < ing.min_stock:
                flags.append({"level": "medium", "kind": "stock",
                              "text": f"{ing.name} will drop below its reorder level ({_q(after, ing.unit)} left "
                                      f"after tonight, reorder at {_q(ing.min_stock, ing.unit)})."})
        packs = math.ceil(to_order / ing.pack_size - 1e-9) if to_order > 0 else 0
        line = {"slug": slug, "name": ing.name, "needed": round(qty, 1), "unit": ing.unit,
                "packs": packs, "pack_size": ing.pack_size, "cost_cents": packs * ing.pack_price_cents,
                "perishable": ing.perishable, "for": sorted(set(uses[slug]))}
        if packs:
            by_supplier[ing.supplier_code].append(line)

    supplier_orders = []
    for code, lines in sorted(by_supplier.items()):
        s = suppliers[code]
        total = sum(line["cost_cents"] for line in lines)
        supplier_orders.append({"supplier": code, "name": s.name, "lines": lines, "total_cents": total,
                                "min_order_cents": s.min_order_cents, "order_days": s.order_days,
                                "delivers": _delivery(s, day)})
        if total < s.min_order_cents:
            flags.append({"level": "medium", "kind": "supplier",
                          "text": f"{s.name} order is ${total / 100:.2f}, under their ${s.min_order_cents / 100:.0f} "
                                  "minimum. Top it up with tomorrow's needs or combine orders."})
    if allergy_orders:
        flags.append({"level": "info", "kind": "allergy",
                      "text": f"{len(allergy_orders)} {'dinner goes' if len(allergy_orders) == 1 else 'dinners go'} to members with allergies. Pack them apart and double-check labels."})
    if held:
        flags.append({"level": "medium", "kind": "held",
                      "text": f"{held} {'dinner is' if held == 1 else 'dinners are'} on hold: no dinner on the menu is safe for "
                              f"{'that member' if held == 1 else 'those members'}. "
                              "Care needs to call them before the kitchen starts."})

    heat = sum(r["heat_dinners"] for r in recipe_rows.values())
    kit = sum(r["kit_dinners"] for r in recipe_rows.values())
    return {
        "date": day.isoformat(),
        "dinners": len(dinners), "heat_dinners": heat, "kit_dinners": kit,
        "serves": sum(r["heat_serves"] + r["kit_serves"] for r in recipe_rows.values()),
        "recipes": sorted(recipe_rows.values(), key=lambda r: -(r["heat_serves"] + r["kit_serves"])),
        "allergy_orders": allergy_orders,
        "supplier_orders": supplier_orders,
        "order_total_cents": sum(o["total_cents"] for o in supplier_orders),
        "flags": flags,
    }


def _q(value: float, unit: str) -> str:
    if unit == "g":
        return f"{value / 1000:.1f} kg" if value >= 1000 else f"{value:.0f} g"
    if unit == "ml":
        return f"{value / 1000:.1f} L" if value >= 1000 else f"{value:.0f} ml"
    return f"{value:.0f}"


def _delivery(s: Supplier, day: date) -> str:
    if "daily" in s.order_days:
        return f"{(day - timedelta(days=0)).strftime('%a %-d %b')} morning"
    return "from stock (next pantry delivery " + "/".join(s.order_days) + ")"


class Brief(BaseModel):
    brief: str = Field(description="3–5 short sentences for the chef: the night at a glance, what needs a decision, anything unusual.")
    extra_flags: list[str] = Field(default_factory=list, description="Problems you spotted that the rule-based flags missed. Empty if none.")


BRIEF_PROMPT = """You are the kitchen planning agent for Mise Club, a Sydney dinner subscription. Here are the
numbers for the night of {day}: dinners by recipe and format (ready to heat dinners are cooked here;
cook-it-yourself kits are portioned), allergy orders, supplier orders worked out from recipe quantities
plus a 5% buffer, and rule-based flags.

Write a short brief for the head chef, who must approve the supplier orders before they go. Lead with
what needs their decision. Don't repeat every number. Then list any extra problems the rules missed
(for example a recipe with unusually high volume, a heavy prep load for one dish, or a stock issue that
affects a popular dinner). Don't invent facts that aren't in the data.

Data:
{data}"""


def draft_run(db: Session, day: date, now: datetime) -> KitchenRun:
    """Create (or redo) the draft run for a night. Uses Claude for the brief when available."""
    if db.scalar(select(KitchenRun).where(KitchenRun.run_date == day, KitchenRun.status == "sent")):
        raise rules.DinnerError("That night's orders were already approved and sent.")
    numbers = build_numbers(db, day)
    brief, ai_used, flags = None, False, list(numbers["flags"])
    try:
        import json

        llm, logger = ai.model("main", purpose="kitchen", max_tokens=1500, effort="low")
        compact = {k: numbers[k] for k in ("dinners", "heat_dinners", "kit_dinners", "serves", "flags")}
        compact["recipes"] = [{k: r[k] for k in ("name", "heat_serves", "kit_serves")} for r in numbers["recipes"]]
        compact["allergy_orders"] = len(numbers["allergy_orders"])
        compact["supplier_orders"] = [{"supplier": o["name"], "total": f"${o['total_cents'] / 100:.2f}",
                                       "lines": len(o["lines"])} for o in numbers["supplier_orders"]]
        result = llm.with_structured_output(Brief, method="json_schema").invoke(
            BRIEF_PROMPT.format(day=day.strftime("%A %-d %B"), data=json.dumps(compact)), config={"callbacks": [logger]})
        brief, ai_used = result.brief, True
        flags += [{"level": "medium", "kind": "agent", "text": t} for t in result.extra_flags]
    except Exception as e:  # no key, cap reached, or the API failed: the numbers still stand
        brief = f"Numbers only (the planning agent couldn't run: {str(e)[:120]})."
    existing = db.scalar(select(KitchenRun).where(KitchenRun.run_date == day, KitchenRun.status == "draft"))
    run = existing or KitchenRun(run_date=day, status="draft", created_at=now)
    run.prep = {k: numbers[k] for k in ("dinners", "heat_dinners", "kit_dinners", "serves", "recipes", "allergy_orders")}
    run.supplier_orders, run.flags, run.brief, run.ai_used, run.created_at = numbers["supplier_orders"], flags, brief, ai_used, now
    if existing is None:
        db.add(run)
    db.flush()
    return run


def approve_run(db: Session, run: KitchenRun, staff_name: str, now: datetime) -> KitchenRun:
    """The chef approves: supplier orders are marked sent and pantry stock is reserved."""
    if run.status != "draft":
        raise rules.DinnerError("This run has already been approved.")
    run.status, run.approved_by, run.approved_at = "sent", staff_name, now
    ingredients = {i.slug: i for i in db.scalars(select(Ingredient))}
    for recipe in run.prep["recipes"]:
        serves = recipe["heat_serves"] + recipe["kit_serves"]
        for ri in db.scalars(select(RecipeIngredient).where(RecipeIngredient.recipe_id == recipe["recipe_id"])):
            ing = ingredients[ri.ingredient_slug]
            if not ing.perishable:
                ing.stock_on_hand = max(0.0, ing.stock_on_hand - ri.amount_per_serve * serves)
    for order in run.supplier_orders:
        for line in order["lines"]:
            ing = ingredients[line["slug"]]
            if not ing.perishable:
                ing.stock_on_hand += line["packs"] * ing.pack_size  # arrives with the pantry delivery
    db.flush()
    return run
