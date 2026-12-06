-- Every spending category a card can earn on. Keep in sync with SpendingCategoryType in src/model/enums.py.
-- Categories overlap on purpose (travel ⊇ airfare/hotels/car_rentals, general ⊇ everything):
-- the recommender decides which rate applies to a user's spend.

-- everyday
ALTER TYPE spending_category_info ADD VALUE 'drugstores';
ALTER TYPE spending_category_info ADD VALUE 'streaming';
ALTER TYPE spending_category_info ADD VALUE 'wholesale_clubs';
ALTER TYPE spending_category_info ADD VALUE 'home_improvement';
ALTER TYPE spending_category_info ADD VALUE 'utilities';
ALTER TYPE spending_category_info ADD VALUE 'phone';
ALTER TYPE spending_category_info ADD VALUE 'internet_cable';
ALTER TYPE spending_category_info ADD VALUE 'fitness';
ALTER TYPE spending_category_info ADD VALUE 'rent';
ALTER TYPE spending_category_info ADD VALUE 'ev_charging';
-- travel
ALTER TYPE spending_category_info ADD VALUE 'airfare';
ALTER TYPE spending_category_info ADD VALUE 'hotels';
ALTER TYPE spending_category_info ADD VALUE 'car_rentals';
ALTER TYPE spending_category_info ADD VALUE 'portal_travel';              -- anything booked via the issuer's travel site
ALTER TYPE spending_category_info ADD VALUE 'portal_flights';
ALTER TYPE spending_category_info ADD VALUE 'portal_hotels_car_rentals';
-- business
ALTER TYPE spending_category_info ADD VALUE 'office_supplies';
ALTER TYPE spending_category_info ADD VALUE 'shipping';
ALTER TYPE spending_category_info ADD VALUE 'advertising';
-- earning mechanisms rather than merchant types
ALTER TYPE spending_category_info ADD VALUE 'rotating';                   -- quarterly rotating bonus (Discover it, Freedom Flex)
ALTER TYPE spending_category_info ADD VALUE 'top_spend_category';         -- auto-picks your top category (Custom Cash)
ALTER TYPE spending_category_info ADD VALUE 'choice_category';            -- you pick the category (Customized Cash)
ALTER TYPE spending_category_info ADD VALUE 'cobrand_merchant';           -- the card's partner brand (Amazon, Delta, Target...)

CREATE TYPE cap_period AS ENUM ('monthly', 'quarterly', 'annual');

-- rate is reward units per $1: 5 = 5% cash back or 5x points. 10x needs 4 digits.
ALTER TABLE card_spending_category ALTER COLUMN rate TYPE DECIMAL(4,2);
ALTER TABLE card_spending_category ALTER COLUMN rate SET NOT NULL;
ALTER TABLE card_spending_category ADD COLUMN cap_period cap_period;
-- a cap means nothing without its period
ALTER TABLE card_spending_category ADD CONSTRAINT cap_has_period CHECK ((cap IS NULL) = (cap_period IS NULL));
-- 'rotating' is now a category, so the flag is redundant
ALTER TABLE card_spending_category DROP COLUMN quarterly_rotating;

-- sign-up bonus. sub_max_value is in the card's reward units (points, or dollars for cashback).
ALTER TABLE credit_cards ADD COLUMN sub_max_value INTEGER;
ALTER TABLE credit_cards ADD COLUMN sub_min_spend INTEGER;   -- dollars you must spend to earn it
ALTER TABLE credit_cards ADD COLUMN sub_months INTEGER;      -- ...within this many months of opening
ALTER TABLE credit_cards ADD COLUMN sub_description TEXT;
