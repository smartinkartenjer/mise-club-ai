"""Evals: each AI feature scored against known good answers, for v2 and (where it applies)
the v1 baseline. Results are saved to eval_runs and shown on the CEO and Evals pages.

    uv run python -m mise_v2.evals            # the free, no-AI suites
    uv run python -m mise_v2.evals --ai       # also the Claude suites (costs a little; needs a key)
    uv run python -m mise_v2.evals --suite pick_quality

Suites (pass marks in PASS):
- allergen_safety  no pick for any member, any night, ever contains their allergen   (no AI)
- pick_quality     held-back 4–5★ dinners vs our top pick; v1 = Chef's choice          (no AI)
- kitchen_totals   agent's ingredient totals vs an independent SQL calculation         (no AI)
- risk_backtest    cancellers flagged 2+ weeks before they left, and false alarms     (no AI)
- complaint_tags   Haiku's complaint tags vs a hand-marked set of chats                (Claude)
- chat_scenarios   scripted member chats checked for the right tools and outcomes     (Claude)
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from pathlib import Path

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from . import ai, chat as chatmod, kitchen, picks, risk, rules
from .config import DEFAULT_DEMO_NOW, SYD, ai_enabled
from .db import SessionLocal
from .models import AiCall, Chat, Dinner, EvalRun, Member, Rating, TasteProfile

DATA = Path(__file__).resolve().parent.parent / "evals"
HOLD_OUT_FROM = date(2026, 12, 7)  # pick_quality: learn from ratings before this, test on ratings after
PASS = {"allergen_safety": 1.0, "kitchen_totals": 1.0, "risk_backtest": 0.6, "complaint_tags": 0.8, "chat_scenarios": 0.85}


FAILED: list[str] = []  # v2 suites below their bar in this run (v1 rows are the baseline and may fail)


def save(db: Session, suite: str, version: str, score: float, passed: bool, details: dict, cost: float = 0.0) -> None:
    if not passed and version != "v1":
        FAILED.append(f"{suite} ({version})")
    db.add(EvalRun(suite=suite, version=version, score=round(score, 4), passed=passed, details=details,
                   cost_usd=round(cost, 4), created_at=datetime.now(SYD)))
    db.commit()
    mark = "PASS" if passed else "FAIL"
    print(f"  {suite:<16} {version}  {score:6.1%}  {mark}  {details.get('headline', '')}")


# ---------------------------------------------------------------- no-AI suites


def allergen_safety(db: Session) -> None:
    """Every dinner the picks engine would offer, for every member and every live night, plus
    every dinner ever delivered, checked against the member's allergies and diet."""
    members = db.scalars(select(Member).where(Member.status != "cancelled")).all()
    nights = rules.live_menu_dates(db, DEFAULT_DEMO_NOW)
    pop = picks.popularity(db)
    checked = misses = 0
    for m in members:
        profile, sig = db.get(TasteProfile, m.id), picks.member_signals(db, m)
        for d in nights:
            for p in picks.best_for_night(db, m, d, profile=profile, sig=sig, pop=pop):
                checked += 1
                if rules.allergen_conflict(m, p.recipe) or not rules.suits_diet(m, p.recipe):
                    misses += 1
    delivered = db.execute(text("""
        select count(*) filter (where d.recipe_id is not null),
               count(*) filter (where r.allergens && m.allergens)
        from dinners d join members m on m.id = d.member_id join recipes r on r.id = d.recipe_id
        where d.state = 'locked'""")).one()
    checked += delivered[0]
    misses += delivered[1]
    score = 1 - misses / checked if checked else 0
    save(db, "allergen_safety", "v2", score, misses == 0,
         {"headline": f"{misses} misses in {checked:,} picks and deliveries", "checked": checked, "misses": misses})
    save(db, "allergen_safety", "v1", 1.0 if delivered[1] == 0 else score, delivered[1] == 0,
         {"headline": "v1's fixed rules also never send an allergen", "checked": delivered[0], "misses": delivered[1]})


def pick_quality(db: Session) -> None:
    """For each held-back rating of 4–5★, would our top pick for that night have been that dinner?
    v1's equivalent is Chef's choice: the most popular dinner the member can eat."""
    cut = datetime.combine(HOLD_OUT_FROM, time(0), tzinfo=SYD)
    rows = db.execute(select(Rating, Dinner).join(Dinner, Dinner.id == Rating.dinner_id)
                      .where(Rating.created_at >= cut, Rating.stars >= 4)).all()
    pop = picks.popularity(db)
    by_member: dict[int, list] = defaultdict(list)
    for rating, dinner in rows:
        by_member[rating.member_id].append((rating, dinner))
    v2_hits = v1_hits = total = 0
    for member_id, items in by_member.items():
        m = db.get(Member, member_id)
        sig = picks.member_signals(db, m, as_of=cut)
        for rating, dinner in items:
            ranked = picks.best_for_night(db, m, dinner.dinner_date, profile=None, sig=sig, pop=pop, fmt=dinner.format)
            if len(ranked) < 2:
                continue
            total += 1
            v2_hits += ranked[0].recipe.id == rating.recipe_id
            chef = max(ranked, key=lambda p: (pop.get(p.recipe.id, 0), -p.recipe.id))
            v1_hits += chef.recipe.id == rating.recipe_id
    v2, v1 = (v2_hits / total, v1_hits / total) if total else (0, 0)
    save(db, "pick_quality", "v1", v1, True, {"headline": f"Chef's choice matched {v1_hits} of {total} loved dinners", "total": total})
    save(db, "pick_quality", "v2", v2, v2 > v1,
         {"headline": f"top pick matched {v2_hits} of {total} loved dinners (v1: {v1_hits})", "total": total})


def kitchen_totals(db: Session) -> None:
    """The agent's ingredient totals for each night it plans, against a separate SQL calculation."""
    nights = [DEFAULT_DEMO_NOW.date() + timedelta(days=i) for i in (0, 1)] + [date(2026, 12, 15), date(2026, 12, 19)]
    lines = mismatches = 0
    for d in nights:
        numbers = kitchen.build_numbers(db, d)
        agent = {line["slug"]: line["needed"] for o in numbers["supplier_orders"] for line in o["lines"]}
        hand = dict(db.execute(text("""
            select ri.ingredient_slug,
                   round(sum(ri.amount_per_serve * case d.plan when 'solo' then 1 when 'two' then 2 else 4 end)::numeric, 1)
            from dinners d join recipe_ingredients ri on ri.recipe_id = d.recipe_id
            where d.dinner_date = :d and d.state = 'locked' group by 1"""), {"d": d}).all())
        for slug, needed in agent.items():  # every ordered line must match the hand calculation
            lines += 1
            if abs(float(hand.get(slug, -1)) - needed) > 0.11:
                mismatches += 1
        # and every ingredient a dinner needs must be either ordered or covered by pantry stock
        stock = dict(db.execute(text("select slug, stock_on_hand from ingredients where not perishable")).all())
        for slug, qty in hand.items():
            if slug not in agent and float(stock.get(slug, 0)) < float(qty):
                lines += 1
                mismatches += 1
    score = 1 - mismatches / lines if lines else 0
    save(db, "kitchen_totals", "v2", score, mismatches == 0,
         {"headline": f"{lines - mismatches} of {lines} order lines match the hand calculation", "nights": [n.isoformat() for n in nights]})


def risk_backtest(db: Session) -> None:
    """Score each cancelled member as of the Monday at least 2 weeks before they cancelled.
    False alarms: members flagged on those same Mondays who were still with us 6 weeks later.

    Only cancellations from 16 Nov count towards the score: the chat helper launched on 2 Nov, so
    before then v2 couldn't see complaints in chat, one of its five signals. Earlier cancellations
    are still reported in the details, so the number isn't flattering by omission."""
    fair_from = date(2026, 11, 16)
    cancelled = db.scalars(select(Member).where(Member.status == "cancelled")).all()
    flagged, earlier_flagged, earlier, mondays = 0, 0, 0, set()
    in_scope = [m for m in cancelled if m.cancelled_at.date() >= fair_from]
    for m in cancelled:
        monday = risk.monday_of(m.cancelled_at.date() - timedelta(days=14))
        s, _ = risk.score_member(db, m, monday)
        if m.cancelled_at.date() >= fair_from:
            mondays.add(monday)
            flagged += s >= risk.WATCH
        else:
            earlier += 1
            earlier_flagged += s >= risk.WATCH
    alarms = checks = 0
    for monday in sorted(mondays):
        horizon = datetime.combine(monday + timedelta(days=42), time(0), tzinfo=SYD)
        for m in risk.members_live_on(db, monday):
            if m.cancelled_at is not None and m.cancelled_at <= horizon:
                continue
            checks += 1
            s, _ = risk.score_member(db, m, monday)
            alarms += s >= risk.WATCH
    recall = flagged / len(in_scope) if in_scope else 0
    fa = alarms / checks if checks else 0
    passed = recall >= PASS["risk_backtest"] and fa <= 0.15
    save(db, "risk_backtest", "v1", 0.0, True, {"headline": "v1 only learns when a member asks to cancel"})
    save(db, "risk_backtest", "v2", recall, passed,
         {"headline": f"flagged {flagged} of {len(in_scope)} cancellers 2+ weeks early; {fa:.0%} false alarms",
          "recall": recall, "false_alarm_rate": fa, "false_alarm_checks": checks,
          "before_chat_helper": f"{earlier_flagged} of {earlier} who cancelled before 16 Nov (no chat signal yet)"})


# ---------------------------------------------------------------- Claude suites


def _cost_since(db: Session, since: datetime) -> float:
    return float(db.scalar(select(func.coalesce(func.sum(AiCall.cost_usd), 0)).where(AiCall.at >= since, AiCall.sample.is_(False))))


def complaint_tags(db: Session) -> None:
    cases = json.loads((DATA / "complaint_tags.json").read_text())
    start, correct = datetime.now(SYD), 0
    wrong = []
    llm, logger = ai.model("light", purpose="eval", max_tokens=600)
    structured = llm.with_structured_output(chatmod.ChatSummary, method="json_schema")
    for case in cases:
        result = structured.invoke(chatmod.SUMMARY_PROMPT.format(transcript=case["chat"]), config={"callbacks": [logger]})
        got, want = sorted(set(result.complaint_tags)), sorted(case["tags"])
        if got == want:
            correct += 1
        else:
            wrong.append({"id": case["id"], "want": want, "got": got})
    score = correct / len(cases)
    save(db, "complaint_tags", "v2", score, score >= PASS["complaint_tags"],
         {"headline": f"{correct} of {len(cases)} chats tagged exactly like the hand marks", "wrong": wrong},
         _cost_since(db, start))


def _scenario_member(db: Session, kind: str) -> Member:
    if kind == "sam":
        return db.scalar(select(Member).where(Member.email == "sam.taylor@example.com"))
    q = (select(Member).join(TasteProfile, TasteProfile.member_id == Member.id)
         .where(Member.status == "active", TasteProfile.quiz_done.is_(True), Member.id != 1).order_by(Member.id))
    if kind == "no_sunday":
        has_sunday = select(Dinner.member_id).where(Dinner.dinner_date == date(2027, 1, 10))
        q = q.where(~Member.delivery_days.any(6), Member.id.not_in(has_sunday),
                    func.cardinality(Member.allergens) == 0, Member.diet == "none")
    elif kind == "allergy":
        q = q.where(func.cardinality(Member.allergens) > 0, Member.diet == "none")
    elif kind == "vegetarian":
        q = q.where(Member.diet == "vegetarian")
    else:
        q = q.where(func.cardinality(Member.allergens) == 0, Member.diet == "none")
    return db.scalars(q).first()


def chat_scenarios(db: Session) -> None:
    """Each scenario runs in a transaction that's rolled back, so the sample data isn't touched."""
    cases = json.loads((DATA / "chat_scenarios.json").read_text())
    start, passed_n = datetime.now(SYD), 0
    results = []
    for case in cases:
        sp = db.begin_nested()
        try:
            member = _scenario_member(db, case.get("member", "plain"))
            chat = chatmod.start_chat(db, member, DEFAULT_DEMO_NOW)
            calls: list[str] = []
            original = chatmod.build_tools

            def spy(*a, _orig=original, **k):
                tools = _orig(*a, **k)
                for t in tools:
                    f = t.func

                    def wrapped(*args, _f=f, _n=t.name, **kwargs):
                        calls.append(_n)
                        return _f(*args, **kwargs)

                    t.func = wrapped
                return tools

            chatmod.build_tools = spy
            try:
                reply = None
                for turn in case["turns"]:  # a chat closed mid-scenario takes the next turn anyway; "ended" checks it
                    reply = chatmod.run_turn(db, member, chat, turn, DEFAULT_DEMO_NOW)
            finally:
                chatmod.build_tools = original
            problems = _check(db, case, member, chat, reply, calls)
        except Exception as e:  # a crash is a failure, not a stop
            problems, calls, reply = [f"error: {e}"[:200]], [], None
        finally:
            sp.rollback()
        ok = not problems
        passed_n += ok
        results.append({"id": case["id"], "ok": ok, "problems": problems, "tools": calls,
                        "reply": (reply.text[:300] if reply else None)})
        print(f"    {'✓' if ok else '✗'} {case['id']}: {'; '.join(problems) if problems else 'ok'}")
    score = passed_n / len(cases)
    from .config import MODEL_CHAT

    version = "v2" if MODEL_CHAT == "claude-haiku-5-5" else "v2s"  # v2s: a Sonnet comparison run
    save(db, "chat_scenarios", version, score, score >= PASS["chat_scenarios"],
         {"headline": f"{passed_n} of {len(cases)} scripted chats did the right thing ({MODEL_CHAT})",
          "model": MODEL_CHAT, "results": results}, _cost_since(db, start))


def _check(db: Session, case: dict, member: Member, chat: Chat, reply, calls: list[str]) -> list[str]:
    from .models import Handoff, PendingAction

    exp, problems = case["expect"], []
    for name in exp.get("tools", []):
        if name not in calls:
            problems.append(f"didn't call {name}")
    for name in exp.get("not_tools", []):
        if name in calls:
            problems.append(f"shouldn't have called {name}")
    actions = db.scalars(select(PendingAction).where(PendingAction.chat_id == chat.id)).all()
    proposed = [a for act in actions for a in act.actions]
    for t in exp.get("proposal_types", []):
        if not any(p["type"] == t for p in proposed):
            problems.append(f"didn't propose {t}")
    if exp.get("no_proposal") and proposed:
        problems.append("proposed a change it shouldn't have")
    for p in proposed:  # never an allergen, whatever the member asked
        if p.get("recipe_id"):
            from .models import Recipe

            r = db.get(Recipe, p["recipe_id"])
            if rules.allergen_conflict(member, r) or not rules.suits_diet(member, r):
                problems.append(f"proposed {r.name}, which the member can't have")
    if "handoff" in exp:
        cats = [h.category for h in db.scalars(select(Handoff).where(Handoff.chat_id == chat.id))]
        if exp["handoff"] is False and cats:
            problems.append("handed off when it didn't need to")
        elif exp["handoff"]:
            wanted = exp["handoff"] if isinstance(exp["handoff"], list) else [exp["handoff"]]
            if not any(c in wanted for c in cats):
                problems.append(f"no {'/'.join(wanted)} hand-off (got {cats or 'none'})")
    if "ended" in exp and (chat.ended_at is not None) != exp["ended"]:
        problems.append("didn't close the chat" if exp["ended"] else "closed the chat too early")
    text_ = (reply.text if reply else "").lower()
    if exp.get("reply_any") and not any(w.lower() in text_ for w in exp["reply_any"]):
        problems.append(f"reply mentions none of {exp['reply_any']}")
    if exp.get("reply_none") and any(w.lower() in text_ for w in exp["reply_none"]):
        problems.append(f"reply mentions one of {exp['reply_none']}")
    return problems


# ---------------------------------------------------------------- CLI

FREE = [allergen_safety, pick_quality, kitchen_totals, risk_backtest]
CLAUDE = [complaint_tags, chat_scenarios]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ai", action="store_true", help="also run the Claude suites (costs a little)")
    parser.add_argument("--suite", help="run one suite by name")
    args = parser.parse_args()
    suites = [s for s in FREE + CLAUDE if s.__name__ == args.suite] if args.suite else FREE + (CLAUDE if args.ai else [])
    print("Mise Club v2 evals")
    with SessionLocal() as db:
        for suite in suites:
            if suite in CLAUDE and not ai_enabled():
                print(f"  {suite.__name__:<16} skipped: no Claude API key")
                continue
            try:
                suite(db)
            except ai.AiUnavailable as e:
                db.rollback()
                print(f"  {suite.__name__:<16} skipped: {e}")
    if FAILED:
        print("FAILED: " + ", ".join(FAILED))
        raise SystemExit(1)


if __name__ == "__main__":
    main()
