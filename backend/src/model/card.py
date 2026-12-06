from .enums import RewardStructure, SpendingCategoryType, CardType, CapPeriod
from typing import Optional
from datetime import date, datetime
from pydantic import BaseModel
from typing import List

class CardSpendingCategory(BaseModel):
    id: Optional[int] = None
    category: SpendingCategoryType
    rate: float
    cap: Optional[float] = None
    cap_period: Optional[CapPeriod] = None
    def __eq__(self, other):
        if isinstance(other, CardSpendingCategory):
            return self.category == other.category and self.rate == other.rate
        return False

class Bank(BaseModel):
    id: Optional[int] = None
    name: str
    relationship_bank: bool
    transfer_points_value_cents: Optional[float] = None
    reports_under_eighteen: bool
    created_at: Optional[datetime] = None

class Card(BaseModel):
    id: Optional[int] = None
    name: str
    bank_id: int
    card_type: CardType
    annual_fee: int = 0
    foreign_transaction_fee: Optional[float] = 0
    reward_structure: RewardStructure
    sub_max_value: Optional[int] = None
    sub_min_spend: Optional[int] = None
    sub_months: Optional[int] = None
    sub_description: Optional[str] = None
    last_verified: Optional[date] = None
    spending_categories: List[CardSpendingCategory] = []
    created_at: Optional[datetime] = None
