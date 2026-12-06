CREATE TABLE users (
    id serial PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    credit_score credit_score,
    annual_income INTEGER,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE user_spending_category (
    id serial PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    category spending_category_info NOT NULL,
    user_spend INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE (user_id, category)
);

-- column order matters: authorized_user_repository._row_to_info reads SELECT * by position
CREATE TABLE authorized_user_info (
    id serial PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    bank_id INTEGER NOT NULL REFERENCES banks(id),
    add_after_age_eighteen BOOLEAN NOT NULL DEFAULT FALSE,
    since TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW()
);
