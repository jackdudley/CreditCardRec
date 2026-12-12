-- Onboarding asks for rough monthly dollars per category (user_spending_category.user_spend
-- holds MONTHLY dollars), replacing the single top category from 006.
ALTER TABLE users DROP COLUMN top_spending_category;
