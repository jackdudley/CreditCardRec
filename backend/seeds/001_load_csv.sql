-- Loads seeds/banks.csv, cards.csv, card_categories.csv into the app DB.
-- Replaces all existing banks/cards/categories. Via CASCADE this also wipes every user's
-- onboarding links to them: authorized_user_info, user_cards, user_bank_relationships.
-- Run with db/reseed.sh; it uses one transaction, so a bad row leaves the old data intact.
-- Staging tables use the real types, so bad values fail with the CSV line number,
-- and HEADER MATCH fails if a CSV's header row doesn't match these column names.

SET client_min_messages = warning;

TRUNCATE banks, credit_cards, card_spending_category RESTART IDENTITY CASCADE;

-- banks.csv -----------------------------------------------------------------
\copy banks (name, relationship_bank, transfer_points_value_cents, reports_under_eighteen) FROM '/seeds/banks.csv' WITH (FORMAT csv, HEADER MATCH)

-- cards.csv -----------------------------------------------------------------
CREATE TEMP TABLE cards (
    name VARCHAR(100) NOT NULL,
    bank VARCHAR(100) NOT NULL,
    card_type card_type NOT NULL,
    annual_fee INTEGER,
    foreign_transaction_fee DECIMAL(5,3),
    reward_structure reward_structure NOT NULL,
    sub_max_value INTEGER,
    sub_min_spend INTEGER,
    sub_months INTEGER,
    sub_description TEXT,
    last_verified DATE NOT NULL   -- YYYY-MM-DD
);
\copy cards FROM '/seeds/cards.csv' WITH (FORMAT csv, HEADER MATCH)

DO $$
DECLARE missing TEXT;
BEGIN
    SELECT string_agg(DISTINCT bank, ', ') INTO missing
    FROM cards WHERE bank NOT IN (SELECT name FROM banks);
    IF missing IS NOT NULL THEN
        RAISE EXCEPTION 'cards.csv names bank(s) missing from banks.csv: %', missing;
    END IF;
END $$;

INSERT INTO credit_cards (name, bank_id, card_type, annual_fee, foreign_transaction_fee, reward_structure,
                          sub_max_value, sub_min_spend, sub_months, sub_description, last_verified)
SELECT c.name, b.id, c.card_type, COALESCE(c.annual_fee, 0), COALESCE(c.foreign_transaction_fee, 0), c.reward_structure,
       c.sub_max_value, c.sub_min_spend, c.sub_months, c.sub_description, c.last_verified
FROM cards c JOIN banks b ON b.name = c.bank;

-- card_categories.csv -------------------------------------------------------
CREATE TEMP TABLE card_categories (
    card VARCHAR(100) NOT NULL,
    category spending_category_info NOT NULL,
    rate DECIMAL(4,2) NOT NULL,
    cap INTEGER,
    cap_period cap_period,
    -- same rules as the real table, checked here so errors report the CSV line
    CHECK ((cap IS NULL) = (cap_period IS NULL)),
    UNIQUE (card, category)
);
\copy card_categories FROM '/seeds/card_categories.csv' WITH (FORMAT csv, HEADER MATCH)

DO $$
DECLARE missing TEXT;
BEGIN
    SELECT string_agg(DISTINCT card, ', ') INTO missing
    FROM card_categories WHERE card NOT IN (SELECT name FROM credit_cards);
    IF missing IS NOT NULL THEN
        RAISE EXCEPTION 'card_categories.csv names card(s) missing from cards.csv: %', missing;
    END IF;
END $$;

INSERT INTO card_spending_category (card_id, category, rate, cap, cap_period)
SELECT cc.id, s.category, s.rate, s.cap, s.cap_period
FROM card_categories s JOIN credit_cards cc ON cc.name = s.card;

SELECT (SELECT count(*) FROM banks) AS banks,
       (SELECT count(*) FROM credit_cards) AS cards,
       (SELECT count(*) FROM card_spending_category) AS categories;
