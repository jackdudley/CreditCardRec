from enum import Enum
from pydantic import BaseModel, EmailStr, validator

class CreditScoreRating(str, Enum):
    EXCELLENT = "excellent"
    GOOD = "good"
    FAIR = "fair"
    POOR = "poor"
    NONE = "none"

class SpendingCategoryType(str, Enum):
    GAS = "gas"
    GROCERIES = "groceries"
    DINING = "dining"
    ONLINE_RETAIL = "online_retail"
    TRAVEL = "travel"
    GENERAL = "general"
    RIDESHARE = "rideshare"
    PUBLIC_TRANSIT = "public_transit"
    ENTERTAINMENT = "entertainment"
    # added in migrations/004_card_details.sql
    DRUGSTORES = "drugstores"
    STREAMING = "streaming"
    WHOLESALE_CLUBS = "wholesale_clubs"
    HOME_IMPROVEMENT = "home_improvement"
    UTILITIES = "utilities"
    PHONE = "phone"
    INTERNET_CABLE = "internet_cable"
    FITNESS = "fitness"
    RENT = "rent"
    EV_CHARGING = "ev_charging"
    AIRFARE = "airfare"
    HOTELS = "hotels"
    CAR_RENTALS = "car_rentals"
    PORTAL_TRAVEL = "portal_travel"
    PORTAL_FLIGHTS = "portal_flights"
    PORTAL_HOTELS_CAR_RENTALS = "portal_hotels_car_rentals"
    OFFICE_SUPPLIES = "office_supplies"
    SHIPPING = "shipping"
    ADVERTISING = "advertising"
    ROTATING = "rotating"
    TOP_SPEND_CATEGORY = "top_spend_category"
    CHOICE_CATEGORY = "choice_category"
    COBRAND_MERCHANT = "cobrand_merchant"

# Categories a person can name as where they spend most. The rest of SpendingCategoryType
# describes how a card earns (rotating, portal_*, cobrand_merchant...) or is business-only.
USER_SPENDING_CATEGORIES = frozenset({
    SpendingCategoryType.GAS, SpendingCategoryType.GROCERIES, SpendingCategoryType.DINING,
    SpendingCategoryType.ONLINE_RETAIL, SpendingCategoryType.TRAVEL, SpendingCategoryType.GENERAL,
    SpendingCategoryType.RIDESHARE, SpendingCategoryType.PUBLIC_TRANSIT, SpendingCategoryType.ENTERTAINMENT,
    SpendingCategoryType.DRUGSTORES, SpendingCategoryType.STREAMING, SpendingCategoryType.WHOLESALE_CLUBS,
    SpendingCategoryType.HOME_IMPROVEMENT, SpendingCategoryType.UTILITIES, SpendingCategoryType.PHONE,
    SpendingCategoryType.INTERNET_CABLE, SpendingCategoryType.FITNESS, SpendingCategoryType.RENT,
    SpendingCategoryType.EV_CHARGING, SpendingCategoryType.AIRFARE, SpendingCategoryType.HOTELS,
    SpendingCategoryType.CAR_RENTALS,
})

class OptimizationGoal(str, Enum):
    """What the user wants their cards to earn. Added in migrations/006_user_onboarding.sql"""
    TRAVEL = "travel"
    CASHBACK = "cashback"

class CapPeriod(str, Enum):
    MONTHLY = "monthly"
    QUARTERLY = "quarterly"
    ANNUAL = "annual"

class RewardStructure(str, Enum):
    POINTS = "points"
    CASHBACK = "cashback"
    NONE = "none"

class CardType(str, Enum):
    STUDENT = "student"
    SECURED = "secured"
    BUSINESS = "business"
    GENERAL = "general"

