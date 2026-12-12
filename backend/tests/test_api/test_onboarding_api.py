import os
import pytest
from src.model.card import Bank, Card
from src.model.enums import CardType, RewardStructure
from src.repository.bank_repository import BankRepository
from src.repository.card_repository import CardRepository

DB = os.getenv("TEST_DB_URL")

@pytest.fixture
def ids():
    """Chase (Freedom) and Citibank (Double Cash)"""
    banks, cards = BankRepository(DB), CardRepository(DB)
    chase = banks.create_bank(Bank(name="Chase", relationship_bank=True, reports_under_eighteen=False))
    citi = banks.create_bank(Bank(name="Citibank", relationship_bank=False, reports_under_eighteen=True))
    freedom = cards.create_card(Card(name="Freedom", bank_id=chase.id, card_type=CardType.GENERAL,
                                     reward_structure=RewardStructure.CASHBACK))
    double = cards.create_card(Card(name="Double Cash", bank_id=citi.id, card_type=CardType.GENERAL,
                                    reward_structure=RewardStructure.CASHBACK))
    return dict(chase=chase.id, citi=citi.id, freedom=freedom.id, double=double.id)

def _body(ids, **overrides):
    b = {"name": "Sam", "email": "sam@example.com", "credit_score": None,
         "annual_income": 18000, "optimizing_for": "cashback",
         "monthly_spend": {"groceries": 200, "dining": 80, "gas": 0},
         "prior_bank_ids": [ids["chase"]], "current_cards": [{"card_id": ids["freedom"]}],
         "authorized_user": [{"bank_id": ids["citi"], "card_id": ids["double"], "since": "2023-06-01"}]}
    b.update(overrides)
    return b

@pytest.fixture
def users_with(clean_db):
    def count(email="sam@example.com"):
        with clean_db.cursor() as cur:
            cur.execute("SELECT count(*) FROM users WHERE lower(email)=lower(%s)", (email,))
            n = cur.fetchone()[0]
        clean_db.commit()
        return n
    return count

def test_onboard_happy_path(client, ids):
    r = client.post("/onboarding", json=_body(ids))
    assert r.status_code == 201
    u = r.json()
    assert u["credit_score"] is None and u["onboarded_at"] is not None
    assert {s["category"]: s["user_spend"] for s in u["spending_categories"]} == {"groceries": 200, "dining": 80}
    assert [b["bank_id"] for b in u["bank_relationships"]] == [ids["chase"]]
    assert [c["card_id"] for c in u["current_cards"]] == [ids["freedom"]]
    [au] = u["authorized_user_info"]
    assert (au["bank_id"], au["card_id"]) == (ids["citi"], ids["double"])

def test_onboard_numeric_score(client, ids):
    r = client.post("/onboarding", json=_body(ids, credit_score=720))
    assert r.status_code == 201 and r.json()["credit_score"] == 720

def test_duplicate_email_409(client, ids, users_with):
    assert client.post("/onboarding", json=_body(ids)).status_code == 201
    assert client.post("/onboarding", json=_body(ids)).status_code == 409
    assert users_with() == 1

def test_duplicate_email_case_409(client, ids, users_with):
    assert client.post("/onboarding", json=_body(ids)).status_code == 201
    assert client.post("/onboarding", json=_body(ids, email=" Sam@Example.com ")).status_code == 409
    assert users_with() == 1

def test_email_stored_lowercase(client, ids):
    assert client.post("/onboarding", json=_body(ids, email="Sam@Example.com")).json()["email"] == "sam@example.com"

def test_unknown_card_422_no_user(client, ids, users_with):
    assert client.post("/onboarding", json=_body(ids, current_cards=[{"card_id": 99999}])).status_code == 422
    assert users_with() == 0

def test_unknown_bank_422_no_user(client, ids, users_with):
    assert client.post("/onboarding", json=_body(ids, prior_bank_ids=[99999])).status_code == 422
    assert users_with() == 0

def test_au_card_wrong_bank_422_no_user(client, ids, users_with):
    au = [{"bank_id": ids["chase"], "card_id": ids["double"], "since": "2023-06-01"}]
    assert client.post("/onboarding", json=_body(ids, authorized_user=au)).status_code == 422
    assert users_with() == 0

def test_empty_spend_ok(client, ids):
    r = client.post("/onboarding", json=_body(ids, monthly_spend={}))
    assert r.status_code == 201 and r.json()["spending_categories"] == []

@pytest.mark.parametrize("overrides", [
    {"credit_score": 299}, {"credit_score": 851},
    {"monthly_spend": {"rotating": 10}}, {"monthly_spend": {"dining": -5}},
    {"email": "not-an-email"},
    {"email": "a" * 250 + "@example.com"},          # users.email is VARCHAR(255)
    {"monthly_spend": {"dining": 10**10}},           # user_spend is INTEGER
    {"annual_income": 10**10},                       # annual_income is INTEGER
    {"name": "x" * 101},                             # users.name is VARCHAR(100)
    {"name": ""},
])
def test_invalid_body_422(client, ids, users_with, overrides):
    assert client.post("/onboarding", json=_body(ids, **overrides)).status_code == 422
    assert users_with() == 0

def test_missing_name_422(client, ids, users_with):
    body = _body(ids); del body["name"]
    assert client.post("/onboarding", json=body).status_code == 422
    assert users_with() == 0
