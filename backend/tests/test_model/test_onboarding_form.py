import pytest
from datetime import date
from pydantic import ValidationError
from src.model.user import OnboardingForm
from src.model.enums import SpendingCategoryType, OptimizationGoal

def _form(**overrides):
    data = dict(monthly_spend={"dining": 120}, annual_income=40000, optimizing_for="travel")
    data.update(overrides)
    return OnboardingForm(**data)

class TestOnboardingForm():
    def test_minimal_form(self):
        form = _form()
        assert form.monthly_spend == {SpendingCategoryType.DINING: 120}
        assert form.optimizing_for == OptimizationGoal.TRAVEL
        assert form.prior_bank_ids == [] and form.current_cards == [] and form.authorized_user == []

    def test_full_form(self):
        form = _form(prior_bank_ids=[1, 2],
                     current_cards=[{"card_id": 3, "opened_on": "2025-01-15"}, {"card_id": 4}],
                     authorized_user=[{"bank_id": 1, "card_id": 3, "since": "2019-06-01"}])
        assert form.current_cards[0].opened_on == date(2025, 1, 15)
        assert form.current_cards[1].opened_on is None
        assert form.authorized_user[0].since == date(2019, 6, 1)
        assert form.authorized_user[0].add_after_age_eighteen is False

    def test_monthly_spend(self):
        assert _form(monthly_spend={"groceries": 200, "gas": 0}).monthly_spend == {
            SpendingCategoryType.GROCERIES: 200, SpendingCategoryType.GAS: 0}

    def test_monthly_spend_optional(self):
        assert OnboardingForm(annual_income=0, optimizing_for="travel").monthly_spend == {}

    def test_cashback_goal(self):
        assert _form(optimizing_for="cashback").optimizing_for == OptimizationGoal.CASHBACK

    @pytest.mark.parametrize("field,value", [
        ("optimizing_for", "points"),
        ("monthly_spend", {"not_a_category": 10}),
        ("monthly_spend", {"rotating": 10}),          # how a card earns, not where a person spends
        ("monthly_spend", {"portal_travel": 10}),
        ("monthly_spend", {"dining": -1}),
        ("annual_income", -1),
        ("prior_bank_ids", [1, 1]),
        ("current_cards", [{"card_id": 2}, {"card_id": 2}]),
    ])
    def test_invalid(self, field, value):
        with pytest.raises(ValidationError):
            _form(**{field: value})

    def test_authorized_user_needs_date(self):
        with pytest.raises(ValidationError):
            _form(authorized_user=[{"bank_id": 1}])
