-- credit score is the number (FICO and VantageScore both use 300-850); NULL = no score yet.
-- Existing category values can't become real numbers, so they become NULL.
ALTER TABLE users ALTER COLUMN credit_score TYPE SMALLINT USING NULL;
ALTER TABLE users ADD CONSTRAINT credit_score_range CHECK (credit_score BETWEEN 300 AND 850);
DROP TYPE credit_score;
