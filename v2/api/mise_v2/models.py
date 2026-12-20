"""Database tables for Mise Club v2: the v1 dinner subscription, plus the AI features.

Everything down to `Setting` is unchanged from v1. The v2 tables follow it.
"""

from __future__ import annotations

from datetime import date, datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from .config import EMBED_DIM

FISH = {"Salmon", "Barramundi", "Hake", "Prawns"}
MEAT = {"Chicken", "Beef", "Lamb", "Pork", "Duck"}


class Base(DeclarativeBase):
    pass


class Recipe(Base):
    __tablename__ = "recipes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text)
    cuisine: Mapped[str] = mapped_column(String(40))
    protein: Mapped[str] = mapped_column(String(40))
    diet: Mapped[str | None] = mapped_column(String(10))  # "veg", "vegan" or None
    allergens: Mapped[list[str]] = mapped_column(ARRAY(String(1)), default=list)
    minutes: Mapped[int] = mapped_column(SmallInteger)  # cook-it-yourself time
    spice: Mapped[int] = mapped_column(SmallInteger)
    premium: Mapped[bool] = mapped_column(Boolean, default=False)
    launched_on: Mapped[date] = mapped_column(Date)

    @property
    def is_vegetarian(self) -> bool:
        return self.diet in ("veg", "vegan")

    @property
    def is_vegan(self) -> bool:
        return self.diet == "vegan"

    @property
    def is_fish(self) -> bool:
        return self.protein in FISH

    @property
    def is_meat(self) -> bool:
        return self.protein in MEAT

    @property
    def gluten_free(self) -> bool:
        return "G" not in self.allergens

    @property
    def dairy_free(self) -> bool:
        return "D" not in self.allergens

    @property
    def family_friendly(self) -> bool:
        return self.spice <= 1

    @property
    def tags(self) -> list[str]:
        tags = []
        if self.is_vegan:
            tags.append("Vegan")
        elif self.is_vegetarian:
            tags.append("Vegetarian")
        if self.gluten_free:
            tags.append("Gluten free")
        if self.dairy_free and not self.is_vegan:
            tags.append("Dairy free")
        return tags


class Member(Base):
    __tablename__ = "members"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(200), unique=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    first_name: Mapped[str] = mapped_column(String(60))
    last_name: Mapped[str] = mapped_column(String(60))
    phone: Mapped[str | None] = mapped_column(String(20))
    plan: Mapped[str] = mapped_column(String(10))  # "solo", "two" or "family"
    default_format: Mapped[str] = mapped_column(String(6), default="heat")  # "heat" or "kit"
    # Regular nights, Monday=0 … Sunday=6. At least 3.
    delivery_days: Mapped[list[int]] = mapped_column(ARRAY(SmallInteger), default=list)
    address_line: Mapped[str] = mapped_column(String(200))
    suburb: Mapped[str] = mapped_column(String(60))
    postcode: Mapped[str] = mapped_column(String(4))
    zone: Mapped[str] = mapped_column(String(40))
    leave_at: Mapped[str] = mapped_column(String(60), default="Front door")
    allergens: Mapped[list[str]] = mapped_column(ARRAY(String(1)), default=list)
    diet: Mapped[str] = mapped_column(String(12), default="none")  # none or vegetarian
    status: Mapped[str] = mapped_column(String(12), default="active")  # active, paused, cancelled
    paused_until: Mapped[date | None] = mapped_column(Date)
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Sample-data only: which behaviour pattern generated this member. Never shown in the app.
    sample_persona: Mapped[str | None] = mapped_column(String(12))

    dinners: Mapped[list[Dinner]] = relationship(back_populates="member")

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"

    @property
    def initial(self) -> str:
        return self.first_name[:1].upper()


class DailyMenu(Base):
    __tablename__ = "daily_menus"

    menu_date: Mapped[date] = mapped_column(Date, primary_key=True)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    items: Mapped[list[MenuItem]] = relationship(order_by="MenuItem.position")


class MenuItem(Base):
    """One of the 4 dinners on a night's menu."""

    __tablename__ = "menu_items"
    __table_args__ = (UniqueConstraint("menu_date", "recipe_id"), UniqueConstraint("menu_date", "slot"))

    id: Mapped[int] = mapped_column(primary_key=True)
    menu_date: Mapped[date] = mapped_column(ForeignKey("daily_menus.menu_date"), index=True)
    recipe_id: Mapped[int] = mapped_column(ForeignKey("recipes.id"))
    slot: Mapped[str] = mapped_column(String(10))  # meat, fish, veg, family
    position: Mapped[int] = mapped_column(SmallInteger)
    is_new: Mapped[bool] = mapped_column(Boolean, default=False)

    recipe: Mapped[Recipe] = relationship(lazy="joined")


class Dinner(Base):
    """One member's dinner for one night."""

    __tablename__ = "dinners"
    __table_args__ = (UniqueConstraint("member_id", "dinner_date"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"), index=True)
    dinner_date: Mapped[date] = mapped_column(Date, index=True)
    # upcoming, chosen, skipped (before cut-off); locked or held (after cut-off).
    # Packed / out for delivery / delivered are worked out from the clock, see rules.display_status.
    state: Mapped[str] = mapped_column(String(10), default="upcoming")
    skip_reason: Mapped[str | None] = mapped_column(String(10))  # "member" or "paused"
    extra: Mapped[bool] = mapped_column(Boolean, default=False)  # added on a non-regular night
    recipe_id: Mapped[int | None] = mapped_column(ForeignKey("recipes.id"))
    format: Mapped[str] = mapped_column(String(6), default="heat")  # heat or kit
    plan: Mapped[str] = mapped_column(String(10))
    chef_choice: Mapped[bool] = mapped_column(Boolean, default=False)
    price_cents: Mapped[int | None] = mapped_column(Integer)
    chosen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    member: Mapped[Member] = relationship(back_populates="dinners")
    recipe: Mapped[Recipe | None] = relationship(lazy="joined")

    @property
    def order_number(self) -> str:
        return f"MC-{30000 + self.id}"


class Rating(Base):
    """Star ratings. v1 has no screen for these; they are sample history for v2."""

    __tablename__ = "ratings"

    id: Mapped[int] = mapped_column(primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"), index=True)
    dinner_id: Mapped[int] = mapped_column(ForeignKey("dinners.id"), index=True)
    recipe_id: Mapped[int] = mapped_column(ForeignKey("recipes.id"))
    stars: Mapped[int] = mapped_column(SmallInteger)
    comment: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ActivityEvent(Base):
    """Logins and page views. v2's cancel-risk score reads these."""

    __tablename__ = "activity_events"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"), index=True)
    kind: Mapped[str] = mapped_column(String(30))  # login, page_view, cancel_page_view, …
    path: Mapped[str | None] = mapped_column(String(200))
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class ContactMessage(Base):
    __tablename__ = "contact_messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    member_id: Mapped[int | None] = mapped_column(ForeignKey("members.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(200))
    topic: Mapped[str] = mapped_column(String(30))
    message: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(12), default="new")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class CancelRequest(Base):
    __tablename__ = "cancel_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"), index=True)
    reason: Mapped[str] = mapped_column(String(40))
    details: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(12), default="open")  # open, done
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class WaitlistEntry(Base):
    __tablename__ = "waitlist"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(200))
    postcode: Mapped[str] = mapped_column(String(4))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Setting(Base):
    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(40), primary_key=True)
    value: Mapped[str] = mapped_column(String(200))


# ================================================================ v2: AI features


class StaffUser(Base):
    """The team's logins for the staff screens (kitchen, care inbox, at-risk list, CEO page)."""

    __tablename__ = "staff_users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(200), unique=True)
    name: Mapped[str] = mapped_column(String(60))
    role: Mapped[str] = mapped_column(String(20))  # ceo, chef, ops, care, marketing
    password_hash: Mapped[str] = mapped_column(String(200))


class TasteProfile(Base):
    """What Mise Club knows about a member's tastes. Exact facts in normal columns, always
    loaded into the chat. Allergies and diet stay on Member and are enforced by rules.py."""

    __tablename__ = "taste_profiles"

    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"), primary_key=True)
    likes: Mapped[list[str]] = mapped_column(ARRAY(String(40)), default=list)  # cuisines or dishes
    dislikes: Mapped[list[str]] = mapped_column(ARRAY(String(60)), default=list)  # ingredients or styles
    spice_max: Mapped[int] = mapped_column(SmallInteger, default=2)  # 0 none … 3 hot
    max_cook_minutes: Mapped[int | None] = mapped_column(SmallInteger)
    household: Mapped[str | None] = mapped_column(String(200))  # e.g. "two adults, one fussy 8-year-old"
    notes: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)  # other facts the member shared
    quiz_done: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_by: Mapped[str] = mapped_column(String(10), default="seed")  # member, chat, seed


class Chat(Base):
    __tablename__ = "chats"

    id: Mapped[int] = mapped_column(primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"), index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_message_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    summary: Mapped[str | None] = mapped_column(Text)
    complaint_tags: Mapped[list[str]] = mapped_column(ARRAY(String(30)), default=list)
    handed_off: Mapped[bool] = mapped_column(Boolean, default=False)
    turns: Mapped[int] = mapped_column(SmallInteger, default=0)

    messages: Mapped[list[ChatMessage]] = relationship(order_by="ChatMessage.id", lazy="selectin")


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    chat_id: Mapped[int] = mapped_column(ForeignKey("chats.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(12))  # user, assistant, staff, notice
    text: Mapped[str] = mapped_column(Text)
    data: Mapped[dict | None] = mapped_column(JSONB)  # cards: proposal, picks, hand-off
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ChatChunk(Base):
    """Past chats, embedded for search by meaning. The only pgvector table."""

    __tablename__ = "chat_chunks"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    chat_id: Mapped[int] = mapped_column(ForeignKey("chats.id", ondelete="CASCADE"), index=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"), index=True)
    text: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBED_DIM))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class PendingAction(Base):
    """Changes the chat helper proposed. Nothing changes until the member confirms."""

    __tablename__ = "pending_actions"

    id: Mapped[int] = mapped_column(primary_key=True)
    chat_id: Mapped[int] = mapped_column(ForeignKey("chats.id", ondelete="CASCADE"), index=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"), index=True)
    actions: Mapped[list[dict]] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(10), default="pending")  # pending, confirmed, cancelled
    result: Mapped[list[dict] | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Handoff(Base):
    """A conversation passed to a person in customer care."""

    __tablename__ = "handoffs"

    id: Mapped[int] = mapped_column(primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"), index=True)
    chat_id: Mapped[int | None] = mapped_column(ForeignKey("chats.id"))
    category: Mapped[str] = mapped_column(String(12))  # question, complaint, cancel, missing, other
    reason: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(10), default="open")  # open, answered
    staff_reply: Mapped[str | None] = mapped_column(Text)
    answered_by: Mapped[str | None] = mapped_column(String(60))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    member: Mapped[Member] = relationship()


class AiCall(Base):
    """Every model call, with its tokens and cost: the spending cap and the CEO page read this."""

    __tablename__ = "ai_calls"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)  # real time
    purpose: Mapped[str] = mapped_column(String(30))  # chat, summary, kitchen, winback, eval, review
    model: Mapped[str] = mapped_column(String(40))
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    chat_id: Mapped[int | None] = mapped_column(Integer)
    ok: Mapped[bool] = mapped_column(Boolean, default=True)
    error: Mapped[str | None] = mapped_column(Text)
    sample: Mapped[bool] = mapped_column(Boolean, default=False)  # made-up history: not real spend


class RiskScore(Base):
    """Weekly cancel-risk score, 0 to 100, with the reasons behind it."""

    __tablename__ = "risk_scores"
    __table_args__ = (UniqueConstraint("member_id", "week_of"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"), index=True)
    week_of: Mapped[date] = mapped_column(Date, index=True)  # the Monday the score was taken
    score: Mapped[int] = mapped_column(SmallInteger)
    level: Mapped[str] = mapped_column(String(8))  # low, watch, high
    reasons: Mapped[list[dict]] = mapped_column(JSONB)
    winback_draft: Mapped[str | None] = mapped_column(Text)
    draft_status: Mapped[str] = mapped_column(String(10), default="none")  # none, drafted, sent, dismissed
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    member: Mapped[Member] = relationship()


class Supplier(Base):
    __tablename__ = "suppliers"

    code: Mapped[str] = mapped_column(String(20), primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    category: Mapped[str] = mapped_column(String(120))
    order_days: Mapped[list[str]] = mapped_column(ARRAY(String(10)))
    lead_days: Mapped[int] = mapped_column(SmallInteger)
    min_order_cents: Mapped[int] = mapped_column(Integer)


class Ingredient(Base):
    __tablename__ = "ingredients"

    slug: Mapped[str] = mapped_column(String(60), primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    supplier_code: Mapped[str] = mapped_column(ForeignKey("suppliers.code"))
    unit: Mapped[str] = mapped_column(String(6))  # g, ml, each
    pack_size: Mapped[float] = mapped_column(Float)
    pack_price_cents: Mapped[int] = mapped_column(Integer)
    allergens: Mapped[list[str]] = mapped_column(ARRAY(String(1)), default=list)
    perishable: Mapped[bool] = mapped_column(Boolean)
    stock_on_hand: Mapped[float] = mapped_column(Float, default=0)
    min_stock: Mapped[float] = mapped_column(Float, default=0)


class RecipeIngredient(Base):
    __tablename__ = "recipe_ingredients"

    recipe_id: Mapped[int] = mapped_column(ForeignKey("recipes.id"), primary_key=True)
    ingredient_slug: Mapped[str] = mapped_column(ForeignKey("ingredients.slug"), primary_key=True)
    amount_per_serve: Mapped[float] = mapped_column(Float)

    ingredient: Mapped[Ingredient] = relationship(lazy="joined")


class KitchenRun(Base):
    """One night's prep list and supplier order, drafted by the kitchen agent, approved by the chef."""

    __tablename__ = "kitchen_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_date: Mapped[date] = mapped_column(Date, index=True)  # the night being cooked
    status: Mapped[str] = mapped_column(String(10), default="draft")  # draft, approved, sent
    prep: Mapped[dict] = mapped_column(JSONB)  # dinners by recipe and format, allergy orders
    supplier_orders: Mapped[list[dict]] = mapped_column(JSONB)
    flags: Mapped[list[dict]] = mapped_column(JSONB)
    brief: Mapped[str | None] = mapped_column(Text)  # the agent's note to the chef
    ai_used: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    approved_by: Mapped[str | None] = mapped_column(String(60))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class EvalRun(Base):
    __tablename__ = "eval_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    suite: Mapped[str] = mapped_column(String(40), index=True)
    version: Mapped[str] = mapped_column(String(4), default="v2")  # v1 baseline or v2
    score: Mapped[float] = mapped_column(Float)  # 0–1
    passed: Mapped[bool] = mapped_column(Boolean)
    details: Mapped[dict] = mapped_column(JSONB)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
