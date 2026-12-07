-- Answers to the initial user (onboarding) form.
--   Spending category (most)       -> users.top_spending_category
--   Prior relationship with bank   -> user_bank_relationships
--   Current cards                  -> user_cards
--   Income                         -> users.annual_income (already exists)
--   Optimizing for                 -> users.optimizing_for
--   Authorized user history        -> authorized_user_info (bank_id + since already exist; card_id added here)
-- Keep optimization_goal in sync with OptimizationGoal in src/model/enums.py.

CREATE TYPE optimization_goal AS ENUM ('travel', 'cashback');

ALTER TABLE users ADD COLUMN top_spending_category spending_category_info;
ALTER TABLE users ADD COLUMN optimizing_for optimization_goal;
-- set when the user submits the onboarding form; NULL = not onboarded yet
ALTER TABLE users ADD COLUMN onboarded_at TIMESTAMP;
ALTER TABLE users ADD CONSTRAINT annual_income_not_negative CHECK (annual_income >= 0);

-- banks the user already has an account with (checking, savings, an old card...)
CREATE TABLE user_bank_relationships (
    id serial PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    bank_id INTEGER NOT NULL REFERENCES banks(id) ON DELETE CASCADE,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE (user_id, bank_id)
);

-- cards the user holds now, as primary cardholder
CREATE TABLE user_cards (
    id serial PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    card_id INTEGER NOT NULL REFERENCES credit_cards(id) ON DELETE CASCADE,
    opened_on DATE,          -- optional; lets the recommender count recent accounts (e.g. Chase 5/24)
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE (user_id, card_id)
);

-- which card they were an authorized user on. Optional: people often know the bank but not the card.
-- Added last so SELECT * column positions 0-5 stay as they were.
ALTER TABLE authorized_user_info ADD COLUMN card_id INTEGER REFERENCES credit_cards(id) ON DELETE SET NULL;
