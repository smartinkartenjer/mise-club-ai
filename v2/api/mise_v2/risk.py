"""Weekly cancel-risk score, 0 to 100, from simple rules anyone can read.

| Signal                    | Rule (last 4 weeks before the scoring Monday)                 | Points |
|---------------------------|---------------------------------------------------------------|--------|
| Skipping a lot            | skipped 30%+ of their scheduled nights (pauses don't count)   | 25     |
| Low ratings               | average rating under 3 stars (at least 3 ratings)             | 20     |
| Less activity             | logins + chat messages down by half against the 4 weeks before | 15     |
| Unhappy in chat           | a chat tagged with a complaint, or a complaint hand-off       | 20     |
| Looked at cancelling      | visited the cancel page                                       | 20     |

70+ is high risk, 40–69 worth watching, under 40 low. High-risk members get a win-back draft
(Claude Haiku) for a person to edit and send. Nothing is sent automatically.

The skip rule was "2+ skipped weeks in 4" for the old weekly box; with nightly dinners almost
everyone skips twice a month, so it's a share of scheduled nights instead (docs/business.md).
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import ai
from .config import SYD
from .models import ActivityEvent, Chat, ChatMessage, Dinner, Handoff, Member, Rating, RiskScore, TasteProfile

WINDOW = timedelta(days=28)
HIGH, WATCH = 70, 40


def level(score: int) -> str:
    return "high" if score >= HIGH else "watch" if score >= WATCH else "low"


def score_member(db: Session, member: Member, week_of: date) -> tuple[int, list[dict]]:
    """Score one member as of the morning of `week_of` (a Monday), using only earlier data."""
    end = datetime.combine(week_of, time(6), tzinfo=SYD)
    start, prior = end - WINDOW, end - 2 * WINDOW
    reasons: list[dict] = []

    rows = db.execute(select(Dinner.state, Dinner.skip_reason).where(
        Dinner.member_id == member.id, Dinner.dinner_date >= start.date(), Dinner.dinner_date < week_of)).all()
    counted = [(s, r) for s, r in rows if r != "paused"]
    skipped = sum(1 for s, _ in counted if s == "skipped")
    if counted and skipped / len(counted) >= 0.30:
        reasons.append({"signal": "skips", "points": 25,
                        "detail": f"skipped {skipped} of {len(counted)} nights ({skipped / len(counted):.0%})"})

    stars = db.scalars(select(Rating.stars).where(Rating.member_id == member.id,
                                                  Rating.created_at >= start, Rating.created_at < end)).all()
    if len(stars) >= 3 and sum(stars) / len(stars) < 3:
        reasons.append({"signal": "ratings", "points": 20,
                        "detail": f"average rating {sum(stars) / len(stars):.1f}★ from {len(stars)} ratings"})

    def activity(a: datetime, b: datetime) -> int:
        logins = db.scalar(select(func.count()).select_from(ActivityEvent).where(
            ActivityEvent.member_id == member.id, ActivityEvent.kind == "login", ActivityEvent.at >= a, ActivityEvent.at < b))
        msgs = db.scalar(select(func.count()).select_from(ChatMessage).join(Chat, Chat.id == ChatMessage.chat_id).where(
            Chat.member_id == member.id, ChatMessage.role == "user", ChatMessage.created_at >= a, ChatMessage.created_at < b))
        return logins + msgs

    recent, before = activity(start, end), activity(prior, start)
    if before >= 4 and recent <= before / 2:
        reasons.append({"signal": "activity", "points": 15,
                        "detail": f"{recent} logins and chat messages, down from {before} the 4 weeks before"})

    complaint_chats = db.scalars(select(Chat.complaint_tags).where(
        Chat.member_id == member.id, Chat.started_at >= start, Chat.started_at < end,
        func.cardinality(Chat.complaint_tags) > 0)).all()
    complaint_handoffs = db.scalar(select(func.count()).select_from(Handoff).where(
        Handoff.member_id == member.id, Handoff.category == "complaint", Handoff.created_at >= start, Handoff.created_at < end))
    if complaint_chats or complaint_handoffs:
        tags = sorted({t for tags in complaint_chats for t in tags})
        reasons.append({"signal": "complaint", "points": 20,
                        "detail": "complained in chat" + (f" about {', '.join(t.replace('_', ' ') for t in tags)}" if tags else "")})

    visits = db.scalar(select(func.count()).select_from(ActivityEvent).where(
        ActivityEvent.member_id == member.id, ActivityEvent.kind == "cancel_page_view",
        ActivityEvent.at >= start, ActivityEvent.at < end))
    if visits:
        reasons.append({"signal": "cancel_page", "points": 20,
                        "detail": f"visited the cancel page {visits} time{'s' if visits > 1 else ''}"})

    return min(100, sum(r["points"] for r in reasons)), reasons


def members_live_on(db: Session, week_of: date) -> list[Member]:
    """Members who had joined and not yet cancelled by that Monday."""
    end = datetime.combine(week_of, time(6), tzinfo=SYD)
    return list(db.scalars(select(Member).where(
        Member.joined_at < end, (Member.cancelled_at.is_(None)) | (Member.cancelled_at > end)).order_by(Member.id)))


def run_week(db: Session, week_of: date, now: datetime, drafts: bool = True) -> list[RiskScore]:
    """Score every live member for one week. Re-running replaces that week's scores."""
    scores = []
    for m in members_live_on(db, week_of):
        s, reasons = score_member(db, m, week_of)
        row = db.scalar(select(RiskScore).where(RiskScore.member_id == m.id, RiskScore.week_of == week_of))
        if row is None:
            row = RiskScore(member_id=m.id, week_of=week_of, draft_status="none")
            db.add(row)
        row.score, row.level, row.reasons, row.computed_at = s, level(s), reasons, now
        scores.append(row)
    db.flush()
    if drafts:
        for row in scores:
            if row.level == "high" and row.draft_status == "none":
                draft_winback(db, row)
    return scores


class WinBack(BaseModel):
    message: str = Field(description="The message, 60–110 words, ready for a person to edit and send.")


WINBACK_PROMPT = """Write a short, warm win-back message from Mise Club's customer care team to a member
who may be about to cancel their dinner subscription. A person will review and edit it before sending.

Member: {name}. Plan: {plan}, {nights} nights a week, mostly {fmt}.
Why we think they might leave: {reasons}
What we know they like: {likes}. Dislikes: {dislikes}.

Address the likely reason directly and offer ONE concrete thing we can actually do: a pause of 1–4 weeks,
fewer nights a week, switching to cook it yourself (cheaper, $12.50 a serve instead of $14.50), help
picking dinners they'll like, or a $15 credit as an apology if they complained. No discounts beyond that,
no pressure, no guilt. Australian English. Sign off as "The Mise Club team". Plain text, no subject line."""


def draft_winback(db: Session, row: RiskScore) -> None:
    m = row.member
    profile = db.get(TasteProfile, m.id)
    reasons = "; ".join(r["detail"] for r in row.reasons)
    try:
        llm, logger = ai.model("light", purpose="winback", max_tokens=400)
        result = llm.with_structured_output(WinBack, method="json_schema").invoke(WINBACK_PROMPT.format(
            name=m.first_name, plan={"solo": "Solo", "two": "Two", "family": "Family"}[m.plan], nights=len(m.delivery_days),
            fmt="ready to heat" if m.default_format == "heat" else "cook it yourself", reasons=reasons,
            likes=", ".join(profile.likes) if profile and profile.likes else "unknown",
            dislikes=", ".join(profile.dislikes) if profile and profile.dislikes else "unknown"),
            config={"callbacks": [logger]})
        row.winback_draft, row.draft_status = result.message, "drafted"
    except Exception:  # no key, cap reached, or the API failed: fall back to a plain template
        row.winback_draft = (f"Hi {m.first_name}, we noticed things haven't felt quite right lately ({reasons}). "
                             "Would a short pause or fewer nights a week help? Just reply and we'll sort it out. "
                             "The Mise Club team")
        row.draft_status = "drafted"
    db.flush()


def monday_of(day: date) -> date:
    return day - timedelta(days=day.weekday())
