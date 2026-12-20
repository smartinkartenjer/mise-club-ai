"""Database tables for Mise Club v1: a dinner subscription."""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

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
