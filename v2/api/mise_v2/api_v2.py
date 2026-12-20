"""v2's routes: the member chat helper and profile page, and the staff screens
(kitchen agent, care inbox, at-risk list, CEO page, evals). Mounted by api.py."""

from __future__ import annotations

import copy
import json
import logging
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import ai, chat as chatmod, kitchen, risk, rules
from .api import Ctx, get_ctx
from .auth import verify_password
from .config import SYD, ai_enabled
from .db import get_db
from .models import (
    AiCall,
    Chat,
    ChatChunk,
    ChatMessage,
    Dinner,
    EvalRun,
    Handoff,
    KitchenRun,
    Member,
    PendingAction,
    RiskScore,
    StaffUser,
    TasteProfile,
)

log = logging.getLogger("mise.v2")
router = APIRouter()
CtxDep = Annotated[Ctx, Depends(get_ctx)]
REVIEW_LOG = Path(__file__).resolve().parents[2] / "ops" / "code-review-log.md"


def _msg(m: ChatMessage) -> dict:
    return {"id": m.id, "role": m.role, "text": m.text, "data": m.data, "at": m.created_at.isoformat()}


def _current_chat(ctx: Ctx) -> Chat:
    member = ctx.require_member()
    # Lock the member's row: the site can ask twice at once (e.g. right after logging in), and two
    # requests must not both start a chat, or messages and "End chat" land in different chats.
    ctx.db.scalar(select(Member).where(Member.id == member.id).with_for_update())
    chat = chatmod.open_chat(ctx.db, member)
    if chat is None:
        chat = chatmod.start_chat(ctx.db, member, ctx.now)
        ctx.db.commit()
    return chat


def _chat_payload(ctx: Ctx, chat: Chat) -> dict:
    msgs = ctx.db.scalars(select(ChatMessage).where(ChatMessage.chat_id == chat.id).order_by(ChatMessage.id)).all()
    pending = {a.id: a.status for a in ctx.db.scalars(select(PendingAction).where(PendingAction.chat_id == chat.id))}
    out = []
    for m in msgs:
        d = _msg(m)
        d["data"] = data = copy.deepcopy(m.data)  # adjusted below; the stored copy stays as it was
        for card in (data or {}).get("cards", []):  # keep proposal cards' status current
            if card.get("type") == "proposal":
                card["status"] = pending.get(card["action_id"], card.get("status"))
        sc = (data or {}).get("showcase")
        if sc and sc.get("action_id") and pending.get(sc["action_id"]) == "confirmed":
            sc["mode"], sc["title"] = "confirmed", "Locked in"
        out.append(d)
    return {"chat_id": chat.id, "messages": out, "ai_enabled": ai_enabled(), "handed_off": chat.handed_off,
            "ended": chat.ended_at is not None, "summary": chat.summary}


# ================================================================ member: chat


class ChatIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


@router.get("/api/chat")
def chat_get(ctx: CtxDep):
    return _chat_payload(ctx, _current_chat(ctx))


@router.post("/api/chat/message")
def chat_message(ctx: CtxDep, body: ChatIn):
    member = ctx.require_member()
    chat = _current_chat(ctx)
    ctx.log("chat_message", "/chat")
    try:
        chatmod.run_turn(ctx.db, member, chat, body.text.strip(), ctx.now)
        ctx.db.commit()
    except ai.AiUnavailable as e:
        ctx.db.rollback()
        _fallback(ctx, chat, body.text, str(e))
    except Exception:  # the model or a tool failed: never lose the member's message
        log.exception("chat turn failed")
        ctx.db.rollback()
        _fallback(ctx, chat, body.text, "Sorry, I had trouble just then.")
    return _chat_payload(ctx, chat)


def _fallback(ctx: Ctx, chat: Chat, text: str, why: str) -> None:
    chat = ctx.db.get(Chat, chat.id)
    ctx.db.add(ChatMessage(chat_id=chat.id, role="user", text=text, created_at=ctx.now))
    ctx.db.add(ChatMessage(chat_id=chat.id, role="assistant", created_at=ctx.now,
                           text=f"{why} You can still change your dinners on the My dinners page, or I can pass "
                                "your message to a person.",
                           data={"cards": [{"type": "offer_handoff"}]}))
    chat.last_message_at = ctx.now
    ctx.db.commit()


@router.post("/api/chat/handoff")
def chat_handoff(ctx: CtxDep):
    """The member asks for a person directly (used when the AI helper is unavailable)."""
    member = ctx.require_member()
    chat = _current_chat(ctx)
    last = ctx.db.scalar(select(ChatMessage).where(ChatMessage.chat_id == chat.id, ChatMessage.role == "user")
                         .order_by(ChatMessage.id.desc()))
    ctx.db.add(Handoff(member_id=member.id, chat_id=chat.id, category="question",
                       reason=last.text if last else "Asked for a person.", status="open", created_at=ctx.now))
    chat.handed_off = True
    ctx.db.add(ChatMessage(chat_id=chat.id, role="notice", created_at=ctx.now,
                           text="Passed to our care team. A person will reply here, usually within a few hours (9am–5pm daily)."))
    ctx.db.commit()
    return _chat_payload(ctx, chat)


@router.post("/api/chat/new")
def chat_new(ctx: CtxDep):
    member = ctx.require_member()
    chat = chatmod.open_chat(ctx.db, member)
    if chat is not None:
        chatmod.end_chat(ctx.db, chat, ctx.now)
    new = chatmod.start_chat(ctx.db, member, ctx.now)
    ctx.db.commit()
    return _chat_payload(ctx, new)


@router.post("/api/chat/end")
def chat_end(ctx: CtxDep):
    """The member closes the chat: save its summary and search index, and say goodbye. The next
    GET /api/chat starts a fresh one."""
    member = ctx.require_member()
    chat = chatmod.open_chat(ctx.db, member)
    if chat is None:  # already closed: show the latest ended chat
        chat = ctx.db.scalar(select(Chat).where(Chat.member_id == member.id).order_by(Chat.id.desc()))
        if chat is None:
            return {"chat_id": None, "messages": [], "ai_enabled": ai_enabled(), "handed_off": False,
                    "ended": True, "summary": None}
        return _chat_payload(ctx, chat)
    chatmod.end_chat(ctx.db, chat, ctx.now)
    for stray in ctx.db.scalars(select(Chat).where(Chat.member_id == member.id, Chat.ended_at.is_(None),
                                                    Chat.id != chat.id)):
        chatmod.end_chat(ctx.db, stray, ctx.now)  # never leave an older chat open
    ctx.db.add(ChatMessage(chat_id=chat.id, role="assistant", created_at=ctx.now,
                           text=f"Thanks, {member.first_name}. I've saved a note of this chat, so next time "
                                "I'll remember what we sorted out.",
                           data={"cards": [{"type": "concluded", "summary": chat.summary}]}))
    ctx.db.commit()
    return _chat_payload(ctx, chat)


def _all_set(action: PendingAction, results: list[dict]) -> str:
    """One short sentence on what a confirmed proposal changed (no AI)."""
    done = [c for c, r in zip(action.actions, results) if r["ok"]]
    chosen = [c for c in done if c["type"] == "choose"]
    if chosen and len(chosen) == len(done):
        if len(chosen) > 1:
            return f"Your {len(chosen)} dinners are chosen"
        d = date.fromisoformat(chosen[0]["date"])
        return f"Your dinner for {d.strftime('%A')} {d.day} {d.strftime('%B')} is chosen"
    return "I've made that change" if len(done) == 1 else f"I've made those {len(done)} changes"


@router.post("/api/chat/actions/{action_id}/{decision}")
def chat_action(ctx: CtxDep, action_id: int, decision: str):
    member = ctx.require_member()
    # Lock the row so a double-click can't apply the same proposal twice.
    action = ctx.db.scalar(select(PendingAction).where(PendingAction.id == action_id).with_for_update())
    if action is None or action.member_id != member.id:
        raise HTTPException(404, "We couldn't find that proposal.")
    if action.status != "pending":
        raise HTTPException(400, "This proposal has already been answered.")
    chat = ctx.db.get(Chat, action.chat_id)
    if decision == "cancel":
        action.status, action.resolved_at = "cancelled", ctx.now
        ctx.db.add(ChatMessage(chat_id=chat.id, role="notice", text="Not changed.", created_at=ctx.now))
        ctx.db.add(ChatMessage(chat_id=chat.id, role="assistant", created_at=ctx.now,
                               text="No problem, nothing has changed. Would you like me to suggest something else?"))
        ctx.db.commit()
        return _chat_payload(ctx, chat)
    if decision != "confirm":
        raise HTTPException(404, "Unknown decision.")
    results, done = [], []
    for change in action.actions:
        sp = ctx.db.begin_nested()
        try:
            done.append(chatmod.apply_change(ctx.db, member, change, ctx.now))
            results.append({"label": change["label"], "ok": True})
            sp.commit()
        except (rules.DinnerError, ValueError, KeyError, TypeError) as e:
            sp.rollback()
            error = str(e) if isinstance(e, rules.DinnerError) else "something about this change wasn't valid"
            results.append({"label": change["label"], "ok": False, "error": error})
    action.status, action.result, action.resolved_at = "confirmed", results, ctx.now
    failed = [r for r in results if not r["ok"]]
    text = "Done: " + "; ".join(done) + "." if done else "Nothing could be changed."
    if failed:
        text += " Couldn't do: " + "; ".join(f"{r['label']} ({r['error']})" for r in failed)
    ctx.db.add(ChatMessage(chat_id=chat.id, role="notice", text=text, created_at=ctx.now))
    if done:
        ok_changes = [c for c, r in zip(action.actions, results) if r["ok"]]
        sc = chatmod.proposal_showcase(ctx.db, member, ok_changes, action.id, mode="confirmed")
        ctx.db.add(ChatMessage(chat_id=chat.id, role="assistant", created_at=ctx.now, data={"showcase": sc} if sc else None,
                               text=f"All set. {_all_set(action, results)}. Anything else I can help with? If that's "
                                    "everything, just close the chat and I'll save a note of it."))
    else:
        ctx.db.add(ChatMessage(chat_id=chat.id, role="assistant", created_at=ctx.now,
                               text="Sorry, I couldn't make that change. Would you like me to suggest something else?"))
    ctx.log("chat_confirm", "/chat")
    ctx.db.commit()
    return _chat_payload(ctx, chat)


class RateIn(BaseModel):
    dinner_id: int
    stars: int = Field(ge=1, le=5)


@router.post("/api/chat/rate")
def chat_rate(ctx: CtxDep, body: RateIn):
    member = ctx.require_member()
    dinner = ctx.db.get(Dinner, body.dinner_id)
    if dinner is None or dinner.member_id != member.id or not dinner.recipe_id:
        raise HTTPException(404, "We couldn't find that dinner.")
    chatmod.save_rating(ctx.db, member, dinner, body.stars, None, ctx.now)
    ctx.db.commit()
    return {"ok": True, "message": f"Thanks! {body.stars}★ for {dinner.recipe.name}."}


# ================================================================ member: what we know about you


def _profile_json(ctx: Ctx, member: Member) -> dict:
    p = ctx.db.get(TasteProfile, member.id)
    chats = ctx.db.scalars(select(Chat).where(Chat.member_id == member.id, Chat.summary.is_not(None))
                           .order_by(Chat.started_at.desc()).limit(10)).all()
    return {
        "profile": None if p is None else {
            "likes": p.likes, "dislikes": p.dislikes, "spice_max": p.spice_max, "max_cook_minutes": p.max_cook_minutes,
            "household": p.household, "notes": p.notes, "quiz_done": p.quiz_done,
            "updated_at": p.updated_at.isoformat(), "updated_by": p.updated_by},
        "chat_summaries": [{"id": c.id, "date": c.started_at.isoformat(), "summary": c.summary} for c in chats],
        "searchable_chunks": ctx.db.scalar(select(func.count()).select_from(ChatChunk).where(ChatChunk.member_id == member.id)),
    }


@router.get("/api/profile")
def profile_get(ctx: CtxDep):
    member = ctx.require_member()
    ctx.log("page_view", "/profile")
    ctx.db.commit()
    return _profile_json(ctx, member)


class ProfileIn(BaseModel):
    likes: list[str] = []
    dislikes: list[str] = []
    spice_max: int = Field(2, ge=0, le=3)
    max_cook_minutes: int | None = Field(None, ge=10, le=90)
    household: str | None = None
    notes: list[str] = []


@router.put("/api/profile")
def profile_put(ctx: CtxDep, body: ProfileIn):
    member = ctx.require_member()
    p = ctx.db.get(TasteProfile, member.id)
    if p is None:
        p = TasteProfile(member_id=member.id, quiz_done=True, updated_at=ctx.now)
        ctx.db.add(p)
    clean = lambda xs: sorted({x.strip()[:40] for x in xs if x.strip()})  # noqa: E731
    p.likes, p.dislikes, p.spice_max, p.max_cook_minutes = clean(body.likes), clean(body.dislikes), body.spice_max, body.max_cook_minutes
    p.household = (body.household or "").strip()[:200] or None
    p.notes = [n.strip()[:200] for n in body.notes if n.strip()]
    p.updated_at, p.updated_by = ctx.now, "member"
    ctx.db.commit()
    return {**_profile_json(ctx, member), "message": "Saved. The helper will use this from your next message."}


@router.delete("/api/profile/chats")
def profile_forget_chats(ctx: CtxDep):
    """Forget past chats: delete their summaries and the search index. Ratings and dinners stay."""
    member = ctx.require_member()
    ctx.db.execute(ChatChunk.__table__.delete().where(ChatChunk.member_id == member.id))
    for c in ctx.db.scalars(select(Chat).where(Chat.member_id == member.id, Chat.ended_at.is_not(None))):
        c.summary = None
    ctx.db.commit()
    return {**_profile_json(ctx, member), "message": "Done. The helper no longer remembers your past chats."}


@router.delete("/api/profile")
def profile_reset(ctx: CtxDep):
    """Clear the taste profile: the helper starts again with the quiz."""
    member = ctx.require_member()
    p = ctx.db.get(TasteProfile, member.id)
    if p is not None:
        ctx.db.delete(p)
    ctx.db.commit()
    return {**_profile_json(ctx, member), "message": "Cleared. The helper will ask about your tastes again."}


# ================================================================ staff: login


class StaffCtx:
    def __init__(self, ctx: Ctx):
        staff_id = ctx.request.session.get("staff_id")
        self.ctx = ctx
        self.staff = ctx.db.get(StaffUser, staff_id) if staff_id else None
        if self.staff is None:
            raise HTTPException(401, "Please log in as staff.")


def get_staff(ctx: CtxDep) -> StaffCtx:
    return StaffCtx(ctx)


StaffDep = Annotated[StaffCtx, Depends(get_staff)]


class StaffLoginIn(BaseModel):
    email: str
    password: str


@router.post("/api/staff/login")
def staff_login(ctx: CtxDep, body: StaffLoginIn):
    s = ctx.db.scalar(select(StaffUser).where(StaffUser.email == body.email.strip().lower()))
    if s is None or not verify_password(body.password, s.password_hash):
        raise HTTPException(400, "That email and password don't match.")
    ctx.request.session["staff_id"] = s.id
    return {"staff": {"name": s.name, "role": s.role}}


@router.post("/api/staff/logout")
def staff_logout(request: Request):
    request.session.pop("staff_id", None)
    return {"ok": True}


@router.get("/api/staff/session")
def staff_session(ctx: CtxDep):
    staff_id = ctx.request.session.get("staff_id")
    s = ctx.db.get(StaffUser, staff_id) if staff_id else None
    open_handoffs = ctx.db.scalar(select(func.count()).select_from(Handoff).where(Handoff.status == "open"))
    return {"staff": {"name": s.name, "role": s.role} if s else None, "now": ctx.now.isoformat(),
            "open_handoffs": open_handoffs, "ai_enabled": ai_enabled()}


# ================================================================ staff: kitchen


def _run_json(run: KitchenRun) -> dict:
    return {"id": run.id, "date": run.run_date.isoformat(), "status": run.status, "prep": run.prep,
            "supplier_orders": run.supplier_orders, "flags": run.flags, "brief": run.brief, "ai_used": run.ai_used,
            "created_at": run.created_at.isoformat(), "approved_by": run.approved_by,
            "approved_at": run.approved_at.isoformat() if run.approved_at else None,
            "order_total_cents": sum(o["total_cents"] for o in run.supplier_orders)}


@router.get("/api/staff/kitchen")
def kitchen_get(sc: StaffDep):
    db, now = sc.ctx.db, sc.ctx.now
    runs = db.scalars(select(KitchenRun).where(KitchenRun.run_date >= now.date() - timedelta(days=1))
                      .order_by(KitchenRun.run_date, KitchenRun.id)).all()
    # Nights whose orders are locked (cut-off passed) but have no run yet: ready for the agent.
    ready = [d for d in (now.date() + timedelta(days=i) for i in range(0, 3))
             if rules.cutoff_at(d) <= now and not any(r.run_date == d for r in runs)]
    return {"runs": [_run_json(r) for r in runs], "ready_dates": [d.isoformat() for d in ready]}


@router.post("/api/staff/kitchen/{day}/draft")
def kitchen_draft(sc: StaffDep, day: str):
    d = date.fromisoformat(day)
    if rules.cutoff_at(d) > sc.ctx.now:
        raise HTTPException(400, "Orders for that night aren't locked yet (cut-off is 11:59pm two days before).")
    run = kitchen.draft_run(sc.ctx.db, d, sc.ctx.now)
    sc.ctx.db.commit()
    return _run_json(run)


@router.post("/api/staff/kitchen/runs/{run_id}/approve")
def kitchen_approve(sc: StaffDep, run_id: int):
    if sc.staff.role not in ("chef", "ceo"):
        raise HTTPException(403, "Only the head chef can approve supplier orders.")
    run = sc.ctx.db.get(KitchenRun, run_id)
    if run is None:
        raise HTTPException(404, "No such run.")
    try:
        kitchen.approve_run(sc.ctx.db, run, sc.staff.name, sc.ctx.now)
    except rules.DinnerError as e:
        raise HTTPException(400, str(e)) from None
    sc.ctx.db.commit()
    return _run_json(run)


# ================================================================ staff: care inbox


@router.get("/api/staff/inbox")
def inbox(sc: StaffDep):
    db = sc.ctx.db
    rows = db.scalars(select(Handoff).order_by((Handoff.status == "answered").asc(), Handoff.created_at.desc()).limit(40)).all()
    out = []
    for h in rows:
        msgs = []
        if h.chat_id:
            msgs = [_msg(m) for m in db.scalars(select(ChatMessage).where(ChatMessage.chat_id == h.chat_id).order_by(ChatMessage.id))]
        out.append({"id": h.id, "category": h.category, "reason": h.reason, "status": h.status,
                    "created_at": h.created_at.isoformat(), "staff_reply": h.staff_reply, "answered_by": h.answered_by,
                    "member": {"id": h.member.id, "name": h.member.full_name, "email": h.member.email,
                               "plan": h.member.plan, "allergies": h.member.allergens}, "messages": msgs})
    return {"handoffs": out}


class ReplyIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


@router.post("/api/staff/inbox/{handoff_id}/reply")
def inbox_reply(sc: StaffDep, handoff_id: int, body: ReplyIn):
    db, now = sc.ctx.db, sc.ctx.now
    h = db.get(Handoff, handoff_id)
    if h is None:
        raise HTTPException(404, "No such hand-off.")
    h.status, h.staff_reply, h.answered_by, h.answered_at = "answered", body.text.strip(), sc.staff.name, now
    if h.chat_id:
        chat = db.get(Chat, h.chat_id)
        db.add(ChatMessage(chat_id=h.chat_id, role="staff", text=f"{body.text.strip()}\n– {sc.staff.name}, Mise Club",
                           created_at=now))
        if chat.ended_at is not None:  # reopen so the member sees it in their chat
            chat.ended_at = None
    db.commit()
    return {"ok": True}


# ================================================================ staff: at-risk list


@router.get("/api/staff/risk")
def risk_list(sc: StaffDep):
    db, now = sc.ctx.db, sc.ctx.now
    week = risk.monday_of(now.date())
    latest = db.scalar(select(func.max(RiskScore.week_of)).where(RiskScore.week_of <= week))
    rows = db.scalars(select(RiskScore).where(RiskScore.week_of == latest, RiskScore.level != "low")
                      .order_by(RiskScore.score.desc())).all() if latest else []
    prev = {r.member_id: r.score for r in db.scalars(select(RiskScore).where(RiskScore.week_of == latest - timedelta(days=7)))} if latest else {}
    return {"week_of": latest.isoformat() if latest else None, "members": [{
        "id": r.id, "score": r.score, "level": r.level, "reasons": r.reasons, "last_week": prev.get(r.member_id),
        "winback_draft": r.winback_draft, "draft_status": r.draft_status,
        "member": {"id": r.member.id, "name": r.member.full_name, "email": r.member.email, "plan": r.member.plan,
                   "nights": len(r.member.delivery_days), "status": r.member.status}} for r in rows]}


@router.post("/api/staff/risk/run")
def risk_run(sc: StaffDep):
    week = risk.monday_of(sc.ctx.now.date())
    rows = risk.run_week(sc.ctx.db, week, sc.ctx.now, drafts=True)
    sc.ctx.db.commit()
    return {"scored": len(rows), "high": sum(r.level == "high" for r in rows)}


class RiskUpdateIn(BaseModel):
    winback_draft: str | None = None
    draft_status: str | None = None  # drafted, sent, dismissed


@router.put("/api/staff/risk/{score_id}")
def risk_update(sc: StaffDep, score_id: int, body: RiskUpdateIn):
    row = sc.ctx.db.get(RiskScore, score_id)
    if row is None:
        raise HTTPException(404, "No such score.")
    if body.winback_draft is not None:
        row.winback_draft = body.winback_draft.strip()
    if body.draft_status in ("drafted", "sent", "dismissed"):
        row.draft_status = body.draft_status
    sc.ctx.db.commit()
    return {"ok": True}


@router.post("/api/staff/risk/{score_id}/draft")
def risk_redraft(sc: StaffDep, score_id: int):
    row = sc.ctx.db.get(RiskScore, score_id)
    if row is None:
        raise HTTPException(404, "No such score.")
    row.draft_status = "none"
    risk.draft_winback(sc.ctx.db, row)
    sc.ctx.db.commit()
    return {"winback_draft": row.winback_draft}


# ================================================================ staff: CEO page

CARE_MINUTES_PER_CONTACT = 6
KITCHEN_MINUTES_SAVED_PER_RUN = 45 + 10 - 10  # Ben's 45 min spreadsheet + Tom's 10 min check, less 10 min review


@router.get("/api/staff/ceo")
def ceo(sc: StaffDep):
    db, now = sc.ctx.db, sc.ctx.now
    since = now - timedelta(days=28)
    chats = db.scalars(select(Chat).where(Chat.started_at >= since, Chat.started_at < now)).all()
    member_chats = [c for c in chats if c.turns > 0]
    handed = sum(c.handed_off for c in member_chats)
    resolved = len(member_chats) - handed
    calls = db.execute(select(AiCall.purpose, func.sum(AiCall.cost_usd), func.count())
                       .where(AiCall.at >= since).group_by(AiCall.purpose)).all()
    cost = {p: float(c) for p, c, _ in calls}
    chat_cost = cost.get("chat", 0) + cost.get("summary", 0)
    runs = db.scalar(select(func.count()).select_from(KitchenRun).where(KitchenRun.status == "sent",
                                                                        KitchenRun.created_at >= since))
    care_hours = resolved * CARE_MINUTES_PER_CONTACT / 60
    kitchen_hours = runs * KITCHEN_MINUTES_SAVED_PER_RUN / 60
    week = risk.monday_of(now.date())
    latest = db.scalar(select(func.max(RiskScore.week_of)).where(RiskScore.week_of <= week))
    levels, reasons, trend = {}, {}, []
    if latest:
        for lvl, n in db.execute(select(RiskScore.level, func.count()).where(RiskScore.week_of == latest).group_by(RiskScore.level)):
            levels[lvl] = n
        for r in db.scalars(select(RiskScore).where(RiskScore.week_of == latest, RiskScore.level != "low")):
            for reason in r.reasons:
                reasons[reason["signal"]] = reasons.get(reason["signal"], 0) + 1
        for wk, high, watch in db.execute(
            select(RiskScore.week_of, func.count().filter(RiskScore.level == "high"), func.count().filter(RiskScore.level == "watch"))
            .group_by(RiskScore.week_of).order_by(RiskScore.week_of)):
            trend.append({"week_of": wk.isoformat(), "high": high, "watch": watch})
    evals = {}
    for e in db.scalars(select(EvalRun).order_by(EvalRun.created_at)):
        evals.setdefault(e.suite, {})[e.version] = {"score": e.score, "passed": e.passed, "at": e.created_at.isoformat(),
                                                    "details": e.details.get("headline") if e.details else None}
    weekly = []
    for i in range(8, 0, -1):
        a, b = now - timedelta(days=7 * i), now - timedelta(days=7 * (i - 1))
        n = db.scalar(select(func.count()).select_from(Chat).where(Chat.started_at >= a, Chat.started_at < b, Chat.turns > 0))
        h = db.scalar(select(func.count()).select_from(Chat).where(Chat.started_at >= a, Chat.started_at < b, Chat.turns > 0, Chat.handed_off))
        weekly.append({"week_ending": b.date().isoformat(), "chats": n, "handed_off": h})
    return {
        "period": {"from": since.date().isoformat(), "to": now.date().isoformat()},
        "chats": {"handled": len(member_chats), "resolved_by_ai": resolved, "handed_off": handed,
                  "resolution_rate": resolved / len(member_chats) if member_chats else 0, "weekly": weekly},
        "hours_saved": {"care": round(care_hours, 1), "kitchen": round(kitchen_hours, 1),
                        "total": round(care_hours + kitchen_hours, 1), "per_week": round((care_hours + kitchen_hours) / 4, 1),
                        "assumptions": f"{CARE_MINUTES_PER_CONTACT} min per care contact; "
                                       f"{KITCHEN_MINUTES_SAVED_PER_RUN} min saved per kitchen run"},
        "cost": {"total_usd": round(sum(cost.values()), 2), "by_purpose": {k: round(v, 2) for k, v in cost.items()},
                 "per_chat_usd": round(chat_cost / len(member_chats), 4) if member_chats else 0,
                 "includes_sample_history": True},
        "risk": {"week_of": latest.isoformat() if latest else None, "levels": levels, "reasons": reasons, "trend": trend},
        "evals": evals,
    }


# ================================================================ staff: evals and the nightly code review


@router.get("/api/staff/evals")
def evals(sc: StaffDep):
    rows = sc.ctx.db.scalars(select(EvalRun).order_by(EvalRun.created_at.desc()).limit(60)).all()
    review = REVIEW_LOG.read_text() if REVIEW_LOG.exists() else ""
    return {"runs": [{"suite": e.suite, "version": e.version, "score": e.score, "passed": e.passed,
                      "details": e.details, "cost_usd": e.cost_usd, "at": e.created_at.isoformat()} for e in rows],
            "review_log": review[-20000:]}
