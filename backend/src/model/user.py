from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator
from .enums import SpendingCategoryType, OptimizationGoal, USER_SPENDING_CATEGORIES
from datetime import date, datetime
from typing import Annotated, Dict, List, Optional

class SpendingCategoryUser(BaseModel):
    id: Optional[int] = None
    user_id: int
    category: SpendingCategoryType
    user_spend: float
    created_at: Optional[datetime] = None

    def __eq__(self, other):
        return self.id == other.id and self.user_id == other.user_id and self.created_at == other.created_at

class AuthorizedUserInfo(BaseModel):
    id: Optional[int] = None
    user_id: int
    bank_id: int
    card_id: Optional[int] = None   # which card, if they know it; must be issued by bank_id
    add_after_age_eighteen: bool
    since: Optional[datetime] = None  # when they were added as an authorized user
    created_at: Optional[datetime] = None

    def __eq__(self, other):
        return self.id == other.id and self.user_id == other.user_id and self.created_at == other.created_at

class UserBankRelationship(BaseModel):
    """A bank the user already has an account with"""
    id: Optional[int] = None
    user_id: int
    bank_id: int
    created_at: Optional[datetime] = None

class UserCard(BaseModel):
    """A card the user currently holds"""
    id: Optional[int] = None
    user_id: int
    card_id: int
    opened_on: Optional[date] = None
    created_at: Optional[datetime] = None

class User(BaseModel):
    id: Optional[int] = None
    name: str
    email: EmailStr
    credit_score: Optional[int] = Field(None, ge=300, le=850)   # None = no score yet
    spending_categories: List[SpendingCategoryUser] = []
    annual_income: int
    # onboarding answers (migrations/006_user_onboarding.sql)
    optimizing_for: Optional[OptimizationGoal] = None
    onboarded_at: Optional[datetime] = None
    bank_relationships: List[UserBankRelationship] = []
    current_cards: List[UserCard] = []
    authorized_user_info: List[AuthorizedUserInfo] = []
    created_at: Optional[datetime] = None

    def __eq__(self, other):
        return self.id == other.id and self.name == other.name


PG_INT_MAX = 2_147_483_647   # INTEGER columns; bigger values are a 422, not a DB error

# --- Initial user form -------------------------------------------------------

class CurrentCardAnswer(BaseModel):
    card_id: int
    opened_on: Optional[date] = None

class AuthorizedUserAnswer(BaseModel):
    bank_id: int
    card_id: Optional[int] = None
    since: date                       # when they were added
    add_after_age_eighteen: bool = False

class OnboardingForm(BaseModel):
    """Answers to the initial user form. Saved with OnboardingRepository.save_onboarding."""
    # rough MONTHLY dollars per category; a missing key or 0 = no row
    monthly_spend: Dict[SpendingCategoryType, Annotated[int, Field(ge=0, le=PG_INT_MAX)]] = {}
    prior_bank_ids: List[int] = []               # banks they already have a relationship with
    current_cards: List[CurrentCardAnswer] = []
    annual_income: int = Field(ge=0, le=PG_INT_MAX)
    optimizing_for: OptimizationGoal
    authorized_user: List[AuthorizedUserAnswer] = []   # empty = never an authorized user

    @field_validator("monthly_spend")
    @classmethod
    def _user_facing_category(cls, v):
        for category in v:
            if category not in USER_SPENDING_CATEGORIES:
                raise ValueError(f"'{category.value}' is not a spending category a user can pick")
        return v

    @model_validator(mode="after")
    def _no_duplicates(self):
        if len(set(self.prior_bank_ids)) != len(self.prior_bank_ids):
            raise ValueError("prior_bank_ids has duplicates")
        card_ids = [c.card_id for c in self.current_cards]
        if len(set(card_ids)) != len(card_ids):
            raise ValueError("current_cards has duplicates")
        return self

class OnboardingRequest(OnboardingForm):
    """Body of POST /onboarding: who the user is, plus their answers."""
    name: str = Field(min_length=1, max_length=100)   # users.name is VARCHAR(100)
    email: EmailStr
    credit_score: Optional[int] = Field(None, ge=300, le=850)   # None = no score yet
