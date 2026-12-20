"""v2's AI features, tested with a scripted stand-in for Claude: no API calls, no cost.

Real-model behaviour is measured separately by the evals (python -m mise_v2.evals --ai).
"""

from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy import func, select

from fakes import ScriptedChat, call
from mise_v2 import ai, chat as C, kitchen, picks, risk, rules, seed
from mise_v2.api import app
from mise_v2.config import DEFAULT_DEMO_NOW as NOW
from mise_v2.db import SessionLocal
from mise_v2.kitchen_data import INGREDIENTS, RECIPE_INGREDIENTS
from mise_v2.catalog import RECIPES
from mise_v2.models import Chat, ChatChunk, Dinner, Handoff, KitchenRun, Member, PendingAction, TasteProfile

WED = date(2027, 1, 6)


def sam(db) -> Member:
    return db.scalar(select(Member).where(Member.email == "sam.taylor@example.com"))


# ---------------------------------------------------------------- data


def test_kitchen_data_allergens_add_up_exactly():
    for r in RECIPES:
        found = set()
        for slug, amount in RECIPE_INGREDIENTS[r["id"]]:
            assert slug in INGREDIENTS and amount > 0
            found |= set(INGREDIENTS[slug]["allergens"])
        assert found == set(r["allergens"]), r["name"]


# ---------------------------------------------------------------- picks


def test_picks_never_offer_an_allergen_or_meat_to_vegetarians(db):
    members = db.scalars(select(Member).where(Member.status == "active")).all()
    for m in members[:60]:
        for p in picks.best_for_night(db, m, WED):
            assert not rules.allergen_conflict(m, p.recipe)
            assert rules.suits_diet(m, p.recipe)


def test_picks_follow_ratings_and_profile(db):
    m = sam(db)
    ranked = picks.best_for_night(db, m, WED)
    assert ranked and ranked == sorted(ranked, key=lambda p: -p.score)
    profile = TasteProfile(member_id=m.id, likes=[], dislikes=[ranked[0].recipe.name.split()[0].lower()],
                           spice_max=3, notes=[], quiz_done=True, updated_at=NOW)
    reranked = picks.best_for_night(db, m, WED, profile=profile)
    assert reranked[0].recipe.id != ranked[0].recipe.id  # a dislike moves the top pick down


# ---------------------------------------------------------------- chat agent (scripted model)


def run(db, member, script, text="hi"):
    chat = C.start_chat(db, member, NOW)
    with ai.use_test_model(ScriptedChat.from_script(script)):
        return chat, C.run_turn(db, member, chat, text, NOW)


def test_proposal_drops_allergens_and_changes_nothing_until_confirmed(db):
    m = sam(db)
    menu = [i.recipe for i in rules.menu_items(db, WED)]
    safe = next(r for r in menu if not rules.allergen_conflict(m, r))
    blocked = next(r for r in menu if rules.allergen_conflict(m, r))
    chat, out = run(db, m, [
        call("propose_changes", {"changes": [
            {"type": "choose", "date": WED.isoformat(), "recipe_id": blocked.id},
            {"type": "choose", "date": WED.isoformat(), "recipe_id": safe.id, "reason": "you like it"}]}),
        "Here you go.",
    ])
    card = out.data["cards"][0]
    assert card["type"] == "proposal" and [i["label"] for i in card["items"]] == [f"Wed 6 Jan: {safe.name}"]
    assert rules.get_dinner(db, m, WED).state == "upcoming"  # not changed yet


def test_parallel_tool_calls_share_the_session_safely(db):
    m = sam(db)
    both = AIMessage(content="", tool_calls=[
        {"name": "propose_changes", "args": {"changes": [{"type": "pause", "weeks": 2}]}, "id": "a", "type": "tool_call"},
        {"name": "hand_off", "args": {"category": "complaint", "reason": "late again"}, "id": "b", "type": "tool_call"}])
    chat, out = run(db, m, [both, "Done."], "Late again. Pause me for 2 weeks.")
    assert [c["type"] for c in out.data["cards"]] == ["proposal", "handoff"]
    assert db.scalar(select(Handoff).where(Handoff.chat_id == chat.id)).category == "complaint"


def test_cancel_hands_off_and_offers_a_pause_in_one_step(db):
    m = sam(db)
    chat, out = run(db, m, [call("request_cancel", {"reason": "moving overseas"}), "Sorry to see you go."], "Cancel please")
    assert [c["type"] for c in out.data["cards"]] == ["handoff", "proposal"]
    assert out.data["cards"][1]["items"][0]["label"] == "Pause your plan for 2 weeks"
    assert db.scalar(select(Handoff).where(Handoff.chat_id == chat.id)).category == "cancel"
    assert m.status == "active"  # nothing changes unless they confirm the pause


def test_profile_tool_saves_tastes_but_not_allergies(db):
    m = sam(db)
    run(db, m, [call("update_taste_profile", {"add_likes": ["Japanese"], "add_dislikes": ["coriander"],
                                              "spice_max": 1, "quiz_done": True}), "Saved!"])
    p = db.get(TasteProfile, m.id)
    assert "Japanese" in p.likes and "coriander" in p.dislikes and p.spice_max == 1 and p.quiz_done
    assert m.allergens == ["T"]


def test_end_chat_without_ai_still_indexes_for_search(db):
    m = sam(db)
    chat, _ = run(db, m, ["Noted."], "Loved the fish curry but it was too spicy for the kids")
    with ai.use_test_model(ScriptedChat.from_script([])):  # the summary call fails: fallback text
        C.end_chat(db, chat, NOW)
    assert chat.ended_at is not None and chat.summary is None  # no placeholder summary
    assert db.scalar(select(func.count()).select_from(ChatChunk).where(ChatChunk.chat_id == chat.id)) > 0
    with ai.use_test_model(ScriptedChat.from_script([call("search_past_chats", {"query": "that curry"}), "Found it."])):
        chat2 = C.start_chat(db, m, NOW)
        C.run_turn(db, m, chat2, "what was that curry?", NOW)


def test_get_menu_shows_the_night_with_sams_allergen_blocked(db):
    m = sam(db)
    chat, out = run(db, m, [call("get_menu", {"date": WED.isoformat()}), "Here's Wednesday."], "what's on wednesday?")
    sc = out.data["showcase"]
    assert sc["mode"] == "browse" and sc["title"] == "Menu for Wednesday 6 January" and sc["action_id"] is None
    assert len(sc["items"]) == 4 and all(i["night"] == WED.isoformat() and i["slot"] for i in sc["items"])
    nutty = [i for i in sc["items"] if "Tree nuts" in i["allergens"]]
    assert nutty and all(i["blocked"] == "Contains tree nuts" for i in nutty)
    assert all(i["blocked"] is None for i in sc["items"] if i not in nutty)


def test_suggest_dinners_shows_top_picks_with_reasons(db):
    m = sam(db)
    chat, out = run(db, m, [call("suggest_dinners", {"dates": [WED.isoformat()]}), "How about these?"])
    sc = out.data["showcase"]
    assert sc["mode"] == "browse" and sc["title"] == "Picked for you"
    item = sc["items"][0]
    assert item["night"] == WED.isoformat() and item["blocked"] is None and item["format"] in ("heat", "kit")
    assert item["image"] == f"/img/recipes/recipe-{item['recipe_id']:02d}.webp"


def test_a_proposal_to_confirm_beats_browsing_in_the_same_turn(db):
    m = sam(db)
    safe = next(i.recipe for i in rules.menu_items(db, WED) if not rules.allergen_conflict(m, i.recipe))
    chat, out = run(db, m, [
        call("get_menu", {"date": WED.isoformat()}, "a"),
        call("propose_changes", {"changes": [{"type": "choose", "date": WED.isoformat(), "recipe_id": safe.id,
                                              "reason": "you like it"}]}, "b"),
        call("find_dinners", {"vegetarian": True}, "c"),
        "Confirm on the card or in the panel on the left."])
    sc = out.data["showcase"]
    assert sc["mode"] == "confirm" and sc["title"] == "Confirm your dinners"
    assert sc["action_id"] == out.data["cards"][0]["action_id"]
    assert [(i["recipe_id"], i["night"], i["reasons"], i["format"]) for i in sc["items"]] == \
        [(safe.id, WED.isoformat(), ["you like it"], "heat")]
    # a proposal that chooses no dinner shows nothing new
    chat, out = run(db, m, [call("propose_changes", {"changes": [{"type": "pause", "weeks": 1}]}), "Confirm below."])
    assert "showcase" not in out.data


def test_greeting_shows_the_next_open_menu(db):
    m = sam(db)
    chat = C.start_chat(db, m, NOW)
    sc = chat.messages[0].data["showcase"]
    first_open = rules.open_menu_dates(db, NOW)[0]
    assert sc["mode"] == "browse" and sc["items"][0]["night"] == first_open.isoformat()
    assert sc["title"] == f"Menu for {first_open.strftime('%A')} {first_open.day} {first_open.strftime('%B')}"


def test_end_conversation_tool_closes_the_chat(db):
    m = sam(db)
    chat, out = run(db, m, [call("end_conversation", {"closing_line": "Bye, Sam!"}), "Enjoy your dinners, Sam!"],
                    "thanks, that's all")
    assert chat.ended_at is not None and out.text == "Enjoy your dinners, Sam!"
    assert out.data["cards"] == [{"type": "concluded", "summary": None}]  # summary call fails in tests
    assert db.scalar(select(func.count()).select_from(ChatChunk).where(ChatChunk.chat_id == chat.id)) > 0
    # not while a proposal is waiting for Confirm
    chat, out = run(db, m, [call("propose_changes", {"changes": [{"type": "pause", "weeks": 1}]}, "a"),
                            call("end_conversation", {"closing_line": "Bye!"}, "b"), "Confirm below first."])
    assert chat.ended_at is None


# ---------------------------------------------------------------- kitchen


def test_kitchen_numbers_are_consistent(db):
    numbers = kitchen.build_numbers(db, NOW.date() + timedelta(days=1))
    dinners = db.scalars(select(Dinner).where(Dinner.dinner_date == NOW.date() + timedelta(days=1), Dinner.state == "locked")).all()
    assert numbers["dinners"] == len(dinners)
    assert numbers["serves"] == sum(rules.SERVES[d.plan] for d in dinners)
    for order in numbers["supplier_orders"]:
        assert order["total_cents"] == sum(line["cost_cents"] for line in order["lines"])
        for line in order["lines"]:
            assert line["packs"] * line["pack_size"] >= line["needed"] or not line["perishable"]


def test_kitchen_draft_without_ai_and_approval(db):
    run = db.scalar(select(KitchenRun).where(KitchenRun.status == "draft"))
    with ai.use_test_model(ScriptedChat.from_script([])):  # brief call fails: numbers still stand
        redone = kitchen.draft_run(db, run.run_date, NOW)
    assert redone.brief.startswith("Numbers only")
    kitchen.approve_run(db, redone, "Tom", NOW)
    assert redone.status == "sent"
    with pytest.raises(rules.DinnerError):
        kitchen.approve_run(db, redone, "Tom", NOW)
    with pytest.raises(rules.DinnerError, match="already approved"):  # no second order after sending
        kitchen.draft_run(db, run.run_date, NOW)


def test_default_format_changes_only_after_confirm(db):
    m = sam(db)
    assert m.default_format == "heat"
    chat, out = run(db, m, [call("propose_changes", {"changes": [{"type": "format", "format": "kit"}]}), "Confirm below."])
    card = out.data["cards"][0]
    assert card["items"][0]["label"] == "All future dinners: cook it yourself" and m.default_format == "heat"
    C.apply_change(db, m, db.get(PendingAction, card["action_id"]).actions[0], NOW)
    assert m.default_format == "kit"


# ---------------------------------------------------------------- risk


def test_risk_rules_add_up(db):
    week = risk.monday_of(NOW.date())
    for m in risk.members_live_on(db, week)[:40]:
        score, reasons = risk.score_member(db, m, week)
        assert score == min(100, sum(r["points"] for r in reasons))
        assert risk.level(score) == ("high" if score >= 70 else "watch" if score >= 40 else "low")


# ---------------------------------------------------------------- spending cap


def test_spending_cap_blocks_calls(monkeypatch):
    monkeypatch.setattr(ai, "spent_today", lambda: 999.0)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    monkeypatch.delenv("MISE_NO_AI")
    with pytest.raises(ai.AiUnavailable, match="spending limit"):
        ai.model("chat", purpose="chat")


# ---------------------------------------------------------------- API: chat, profile, staff


def login(c):
    assert c.post("/api/login", json={"email": "sam.taylor@example.com", "password": "mise-demo"}).status_code == 200


def test_chat_api_confirm_applies_changes(client):
    login(client)
    first = client.get("/api/chat").json()
    assert first["messages"][0]["role"] == "assistant"  # greeting, no AI call
    with SessionLocal() as db:
        m = sam(db)
        safe = next(i.recipe for i in rules.menu_items(db, WED) if not rules.allergen_conflict(m, i.recipe))
    with ai.use_test_model(ScriptedChat.from_script([
            call("propose_changes", {"changes": [{"type": "choose", "date": WED.isoformat(), "recipe_id": safe.id}]}),
            "Confirm below."])):
        r = client.post("/api/chat/message", json={"text": "choose wednesday"}).json()
    card = r["messages"][-1]["data"]["cards"][0]
    assert r["messages"][-1]["data"]["showcase"]["mode"] == "confirm"
    r = client.post(f"/api/chat/actions/{card['action_id']}/confirm").json()
    assert r["messages"][-2]["role"] == "notice" and r["messages"][-2]["text"].startswith("Done")
    follow = r["messages"][-1]
    assert follow["role"] == "assistant" and follow["text"].startswith("All set. Your dinner for Wednesday 6 January")
    assert follow["data"]["showcase"]["mode"] == "confirmed" and follow["data"]["showcase"]["title"] == "Locked in"
    proposal_msg = next(m for m in r["messages"] if (m["data"] or {}).get("cards"))
    assert proposal_msg["data"]["showcase"]["mode"] == "confirmed"  # the payload keeps it current
    nights = client.get("/api/dinners").json()["nights"]
    assert next(n for n in nights if n["date"] == WED.isoformat())["dinner"]["recipe"]["id"] == safe.id
    assert client.post(f"/api/chat/actions/{card['action_id']}/confirm").status_code == 400  # only once


def test_chat_api_cancel_says_nothing_changed(client):
    login(client)
    client.get("/api/chat")
    with ai.use_test_model(ScriptedChat.from_script([
            call("propose_changes", {"changes": [{"type": "pause", "weeks": 1}]}), "Confirm below."])):
        r = client.post("/api/chat/message", json={"text": "pause me"}).json()
    action_id = r["messages"][-1]["data"]["cards"][0]["action_id"]
    r = client.post(f"/api/chat/actions/{action_id}/cancel").json()
    assert r["messages"][-1]["text"] == "No problem, nothing has changed. Would you like me to suggest something else?"


def test_chat_api_end_concludes_and_the_next_chat_starts_fresh(client):
    login(client)
    first = client.get("/api/chat").json()
    assert first["ended"] is False and first["summary"] is None
    assert first["messages"][0]["data"]["showcase"]["mode"] == "browse"
    with ai.use_test_model(ScriptedChat.from_script(["Noted, no coriander."])):
        client.post("/api/chat/message", json={"text": "I can't stand coriander"})
    chunks_before = client.get("/api/profile").json()["searchable_chunks"]
    r = client.post("/api/chat/end").json()
    assert r["chat_id"] == first["chat_id"] and r["ended"] is True
    last = r["messages"][-1]
    assert last["text"].startswith("Thanks, Sam. I've saved a note") and last["data"]["cards"][0]["type"] == "concluded"
    assert client.get("/api/profile").json()["searchable_chunks"] > chunks_before
    assert client.post("/api/chat/end").json()["chat_id"] == first["chat_id"]  # no new chat started
    fresh = client.get("/api/chat").json()
    assert fresh["chat_id"] != first["chat_id"] and fresh["ended"] is False
    assert [m["role"] for m in fresh["messages"]] == ["assistant"]  # a new greeting


def test_chat_api_survives_a_model_failure(client):
    login(client)
    with ai.use_test_model(ScriptedChat.from_script([])):  # the model errors
        r = client.post("/api/chat/message", json={"text": "hello?"}).json()
    assert r["messages"][-2]["text"] == "hello?"  # the member's message is kept
    assert r["messages"][-1]["data"]["cards"][0]["type"] == "offer_handoff"
    r = client.post("/api/chat/handoff").json()
    assert r["handed_off"] is True


def test_profile_page_edit_and_forget(client):
    login(client)
    r = client.put("/api/profile", json={"likes": ["Thai"], "dislikes": ["olives"], "spice_max": 1, "notes": ["two kids"]}).json()
    assert r["profile"]["likes"] == ["Thai"] and r["profile"]["updated_by"] == "member"
    r = client.delete("/api/profile/chats").json()
    assert r["searchable_chunks"] == 0
    assert client.delete("/api/profile").json()["profile"] is None


def test_staff_pages_need_login_and_only_the_chef_approves(client):
    assert client.get("/api/staff/ceo").status_code == 401
    assert client.post("/api/staff/login", json={"email": "priya@staff.example.com", "password": "mise-demo"}).status_code == 200
    runs = client.get("/api/staff/kitchen").json()["runs"]
    draft = next(r for r in runs if r["status"] == "draft")
    assert client.post(f"/api/staff/kitchen/runs/{draft['id']}/approve").status_code == 403
    client.post("/api/staff/logout")
    client.post("/api/staff/login", json={"email": "tom@staff.example.com", "password": "mise-demo"})
    assert client.post(f"/api/staff/kitchen/runs/{draft['id']}/approve").json()["status"] == "sent"
    ceo = client.get("/api/staff/ceo").json()
    assert ceo["chats"]["handled"] > 0 and "high" in ceo["risk"]["levels"]
    inbox = client.get("/api/staff/inbox").json()["handoffs"]
    open_one = next(h for h in inbox if h["status"] == "open")
    assert client.post(f"/api/staff/inbox/{open_one['id']}/reply", json={"text": "Sorted, credit added."}).json()["ok"]


# ---------------------------------------------------------------- migrations


def test_migrations_match_the_models(seeded):
    """The seed builds the schema with Alembic; this fails if models.py changed without a migration."""
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext

    from mise_v2.db import engine
    from mise_v2.models import Base

    with engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    assert diff == [], f"models.py and migrations/ differ: run `uv run alembic revision --autogenerate`: {diff}"


def test_end_chat_also_closes_a_stray_open_chat(client):
    from mise_v2.db import get_db

    login(client)
    first = client.get("/api/chat").json()["chat_id"]
    db = next(app.dependency_overrides[get_db]())  # the API's own (rolled-back) session
    stray = C.start_chat(db, sam(db), NOW)  # simulate the race: a second open chat for the same member
    db.flush()
    client.post("/api/chat/end")
    assert db.get(Chat, first).ended_at is not None and db.get(Chat, stray.id).ended_at is not None
