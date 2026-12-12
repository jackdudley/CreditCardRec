import os
import pytest
from src.model.card import Bank, Card
from src.model.enums import CardType, RewardStructure
from src.repository.bank_repository import BankRepository
from src.repository.card_repository import CardRepository

DB = os.getenv("TEST_DB_URL")

@pytest.fixture
def chase():
    banks = BankRepository(DB)
    chase = banks.create_bank(Bank(name="Chase", relationship_bank=True, reports_under_eighteen=False))
    banks.create_bank(Bank(name="Citibank", relationship_bank=False, reports_under_eighteen=True))
    CardRepository(DB).create_card(Card(name="Freedom", bank_id=chase.id, card_type=CardType.GENERAL,
                                        reward_structure=RewardStructure.CASHBACK))
    return chase

def test_get_banks(client, chase):
    r = client.get("/banks")
    assert r.status_code == 200
    assert sorted(b["name"] for b in r.json()) == ["Chase", "Citibank"]

def test_get_cards(client, chase):
    r = client.get("/cards")
    assert r.status_code == 200
    [card] = r.json()
    assert card["name"] == "Freedom" and card["bank_id"] == chase.id

def test_empty_lists(client):
    assert client.get("/banks").json() == [] and client.get("/cards").json() == []
