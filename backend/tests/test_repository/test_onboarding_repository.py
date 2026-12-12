import os
import pytest
import psycopg
from datetime import date, datetime
from src.model.card import Bank, Card
from src.model.enums import CardType, RewardStructure, SpendingCategoryType, OptimizationGoal
from src.model.user import OnboardingForm, User
from src.repository.bank_repository import BankRepository
from src.repository.card_repository import CardRepository
from src.repository.onboarding_repository import OnboardingRepository
from src.service.user_service import UserService

DB = os.getenv("TEST_DB_URL")

@pytest.fixture
def setup(user_repo, sample_user):
    """A user, two banks, and one card at each bank"""
    banks, cards = BankRepository(DB), CardRepository(DB)
    chase = banks.create_bank(Bank(name="Chase", relationship_bank=True, reports_under_eighteen=False))
    citi = banks.create_bank(Bank(name="Citibank", relationship_bank=False, reports_under_eighteen=True))
    freedom = cards.create_card(Card(name="Freedom", bank_id=chase.id, card_type=CardType.GENERAL,
                                     reward_structure=RewardStructure.CASHBACK))
    double = cards.create_card(Card(name="Double Cash", bank_id=citi.id, card_type=CardType.GENERAL,
                                    reward_structure=RewardStructure.CASHBACK))
    user = user_repo.create_user(sample_user)
    return user, chase, citi, freedom, double

def _form(chase, citi, freedom, double, **overrides):
    data = dict(
        monthly_spend={"groceries": 300, "dining": 0, "gas": 50},
        prior_bank_ids=[chase.id],
        current_cards=[{"card_id": freedom.id, "opened_on": date(2024, 3, 1)}],
        annual_income=65000,
        optimizing_for="cashback",
        authorized_user=[{"bank_id": citi.id, "card_id": double.id, "since": date(2018, 5, 20)}],
    )
    data.update(overrides)
    return OnboardingForm(**data)

class TestOnboardingRepository():
    def test_save_and_read_back(self, setup):
        user, chase, citi, freedom, double = setup
        result = UserService(DB).submit_onboarding(user.id, _form(chase, citi, freedom, double))

        assert sorted((s.category, s.user_spend) for s in result.spending_categories) == [
            (SpendingCategoryType.GAS, 50), (SpendingCategoryType.GROCERIES, 300)]   # 0 = no row
        assert result.optimizing_for == OptimizationGoal.CASHBACK
        assert result.annual_income == 65000
        assert isinstance(result.onboarded_at, datetime)
        assert [r.bank_id for r in result.bank_relationships] == [chase.id]
        assert [(c.card_id, c.opened_on) for c in result.current_cards] == [(freedom.id, date(2024, 3, 1))]
        [au] = result.authorized_user_info
        assert (au.bank_id, au.card_id, au.since) == (citi.id, double.id, datetime(2018, 5, 20))

    def test_resubmitting_replaces_answers(self, setup):
        user, chase, citi, freedom, double = setup
        service = UserService(DB)
        service.submit_onboarding(user.id, _form(chase, citi, freedom, double))
        result = service.submit_onboarding(user.id, _form(
            chase, citi, freedom, double, optimizing_for="travel", prior_bank_ids=[citi.id],
            current_cards=[{"card_id": double.id}], authorized_user=[], monthly_spend={"dining": 80}))

        assert result.optimizing_for == OptimizationGoal.TRAVEL
        assert [r.bank_id for r in result.bank_relationships] == [citi.id]
        assert [c.card_id for c in result.current_cards] == [double.id]
        assert result.authorized_user_info == []
        assert [(s.category, s.user_spend) for s in result.spending_categories] == [(SpendingCategoryType.DINING, 80)]

    def test_empty_monthly_spend(self, setup):
        user, chase, citi, freedom, double = setup
        result = UserService(DB).submit_onboarding(user.id, _form(chase, citi, freedom, double, monthly_spend={}))
        assert result.spending_categories == []

    def test_au_without_card(self, setup):
        user, chase, citi, freedom, double = setup
        form = _form(chase, citi, freedom, double,
                     authorized_user=[{"bank_id": chase.id, "since": date(2020, 1, 1), "add_after_age_eighteen": True}])
        [au] = UserService(DB).submit_onboarding(user.id, form).authorized_user_info
        assert au.card_id is None and au.bank_id == chase.id and au.add_after_age_eighteen

    def test_au_card_from_wrong_bank_saves_nothing(self, setup, user_repo):
        user, chase, citi, freedom, double = setup
        form = _form(chase, citi, freedom, double,
                     authorized_user=[{"bank_id": chase.id, "card_id": double.id, "since": date(2020, 1, 1)}])
        with pytest.raises(ValueError):
            OnboardingRepository(DB).save_onboarding(user.id, form)
        saved = user_repo.get_user_by_id(user.id)
        assert saved.onboarded_at is None and saved.current_cards == [] and saved.bank_relationships == []

    def test_unknown_card_saves_nothing(self, setup, user_repo):
        user, chase, citi, freedom, double = setup
        form = _form(chase, citi, freedom, double, current_cards=[{"card_id": 99999}])
        with pytest.raises(psycopg.errors.ForeignKeyViolation):
            OnboardingRepository(DB).save_onboarding(user.id, form)
        assert user_repo.get_user_by_id(user.id).onboarded_at is None

    def test_unknown_user(self, setup):
        user, chase, citi, freedom, double = setup
        assert UserService(DB).submit_onboarding(99999, _form(chase, citi, freedom, double)) is None

    def test_deleting_user_removes_answers(self, setup, user_repo, clean_db):
        user, chase, citi, freedom, double = setup
        UserService(DB).submit_onboarding(user.id, _form(chase, citi, freedom, double))
        user_repo.delete_user(user.id)
        with clean_db.cursor() as cur:
            cur.execute("SELECT (SELECT count(*) FROM user_cards) + (SELECT count(*) FROM user_bank_relationships)"
                        " + (SELECT count(*) FROM authorized_user_info)")
            assert cur.fetchone()[0] == 0

    def test_new_user_has_no_answers(self, setup, user_repo):
        user = setup[0]
        saved = user_repo.get_user_by_id(user.id)
        assert saved.spending_categories == [] and saved.optimizing_for is None and saved.onboarded_at is None
