"""The JSON API, end to end, as the Next.js front end uses it."""

import pytest
from fastapi.testclient import TestClient

from mise_v1 import seed
from mise_v1.api import app
from mise_v1.db import SessionLocal

WED = "2027-01-06"


@pytest.fixture
def client(seeded):
    with TestClient(app) as c:
        yield c
    with SessionLocal() as db:  # these tests commit, so put the sample data back
        seed.run(db)


def login(c, email="sam.taylor@example.com"):
    r = c.post("/api/login", json={"email": email, "password": "mise-demo"})
    assert r.status_code == 200, r.text
    return r.json()["member"]


def test_public_endpoints(client):
    assert client.get("/api/session").json()["member"] is None
    ref = client.get("/api/reference").json()
    assert ref["formats"]["heat"]["price_per_serve"] == 1450 and ref["min_nights"] == 3
    home = client.get("/api/home").json()
    assert home["date"] == WED and len(home["featured"]) == 4
    menu = client.get("/api/menu").json()
    assert menu["date"] == WED and menu["total_items"] == 4 and menu["dinner"] is None
    assert [i["slot"] for i in menu["items"]] == ["meat", "fish", "veg", "family"]


def test_member_endpoints_need_login(client):
    for path in ["/api/dinners", "/api/orders", "/api/account"]:
        assert client.get(path).status_code == 401, path


def test_wrong_password(client):
    r = client.post("/api/login", json={"email": "sam.taylor@example.com", "password": "nope"})
    assert r.status_code == 400 and "don't match" in r.json()["detail"]


def test_search_is_exact_words_only(client):
    assert client.get("/api/menu", params={"q": "quick vegetarian dinner"}).json()["items"] == []


def test_a_night_end_to_end(client):
    me = login(client)
    assert me["allergens"] == ["T"] and me["delivery_days"] == [0, 1, 2, 3, 4]
    menu = client.get("/api/menu", params={"date": WED}).json()
    assert menu["dinner"]["status"] == "upcoming"
    blocked = [r for r in menu["items"] if r["blocked_reason"]]
    assert blocked and blocked[0]["blocked_reason"] == "Contains tree nuts"
    r = client.post(f"/api/dinners/{WED}/choose", json={"recipe_id": blocked[0]["id"]})
    assert r.status_code == 400 and "tree nuts" in r.json()["detail"]

    pick = next(r for r in menu["items"] if not r["blocked_reason"])
    r = client.post(f"/api/dinners/{WED}/choose", json={"recipe_id": pick["id"], "format": "kit"})
    assert r.status_code == 200
    dinner = r.json()["dinner"]
    assert dinner["status"] == "chosen" and dinner["format"] == "kit"
    assert dinner["price_cents"] == pick["dinner_price"]["kit"]
    r = client.post(f"/api/dinners/{WED}/format", json={"format": "heat"})
    assert r.json()["dinner"]["price_cents"] == pick["dinner_price"]["heat"]

    for t in ["2027-01-05T10:00", "2027-01-06T15:00"]:
        assert client.post("/api/demo/clock", json={"when": t}).status_code == 200
    assert client.post("/api/demo/clock", json={"when": "2027-01-04T10:00"}).status_code == 400
    orders = client.get("/api/orders").json()["orders"]
    tonight = next(o for o in orders if o["date"] == WED)
    assert tonight["status"] == "out_for_delivery" and tonight["recipe"]["id"] == pick["id"]
    detail = client.get(f"/api/orders/{tonight['id']}").json()
    assert [s["done"] for s in detail["steps"]] == [True, False, False]
    assert [s["current"] for s in detail["steps"]] == [False, True, False]


def test_skip_unskip_and_add_a_night(client):
    login(client)
    nights = client.get("/api/dinners").json()["nights"]
    assert len(nights) == 14
    saturday = next(n for n in nights if not n["regular"] and n["can_add"])
    r = client.post(f"/api/dinners/{saturday['date']}/add")
    assert r.status_code == 200 and r.json()["dinner"]["extra"] is True
    assert "Skipped" in client.post("/api/dinners/2027-01-08/skip").json()["message"]
    assert client.post("/api/dinners/2027-01-08/unskip").json()["dinner"]["status"] == "upcoming"


def test_signup_needs_three_nights_and_creates_dinners(client):
    base = {
        "first_name": "Test", "last_name": "Person", "email": "test.person@example.com",
        "password": "longenough", "plan": "solo", "default_format": "kit", "address_line": "1 Test St",
        "suburb": "Newtown", "diet": "vegetarian", "allergens": ["G"],
    }
    r = client.post("/api/signup", json={**base, "delivery_days": [0, 1]})
    assert r.status_code == 422 and "at least 3" in r.json()["errors"]["delivery_days"]
    r = client.post("/api/signup", json={**base, "delivery_days": [0, 2, 4]})
    assert r.status_code == 200 and "Welcome to Mise Club, Test" in r.json()["message"]
    nights = client.get("/api/dinners").json()["nights"]
    assert sum(1 for n in nights if n["dinner"]) >= 3


def test_adding_an_allergy_takes_out_a_chosen_dinner(client):
    login(client)
    thursday = next(n for n in client.get("/api/dinners").json()["nights"] if n["date"] == "2027-01-07")
    allergen = thursday["dinner"]["recipe"]["allergens"][0]
    me = client.get("/api/account").json()["member"]
    keep = {k: me[k] for k in ("plan", "default_format", "delivery_days", "diet", "leave_at")}
    r = client.put("/api/account", json={**keep, "allergens": me["allergens"] + [allergen]})
    assert "We took out" in r.json()["message"]


def test_pause_resume_and_cancel_request(client):
    login(client)
    assert client.post("/api/account/pause", json={"weeks": 2}).json()["member"]["status"] == "paused"
    assert client.post("/api/account/resume").json()["member"]["status"] == "active"
    assert client.get("/api/account/cancel").json()["pending"] is None
    r = client.post("/api/account/cancel", json={"reason": "Too expensive"})
    assert "within 1 business day" in r.json()["message"]
