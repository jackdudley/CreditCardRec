# CreditCardRec
An app used to recommend credit cards for those looking to get involved in building credit for the future but don't know where to start.

## Setup

Requires Docker and Python 3.9+. Everything runs from `backend/`.

```sh
cd backend
python3 -m venv venv && venv/bin/pip install -r requirements.txt
cp .env.example .env
docker compose up -d          # Postgres on :5432 with creditcardrec + creditcardrec_test
venv/bin/python -m pytest     # runs against creditcardrec_test
```

On first start the container applies every file in `migrations/` to both databases, then loads `seeds/*.sql` into the app database only.
Those init scripts only run on an empty volume. To apply a **new** migration to an existing DB without losing data, run it against both databases:

```sh
for f in 007_numeric_credit_score.sql 008_monthly_spend.sql; do   # each migration you haven't applied yet, in order
  for db in creditcardrec creditcardrec_test; do
    docker compose exec -T db psql -v ON_ERROR_STOP=1 -U postgres -d $db -f /migrations/$f
  done
done
```

`docker compose down -v && docker compose up -d` rebuilds everything from scratch, but it **wipes all local data**, users included.

### Running the API

```sh
venv/bin/uvicorn src.main:app --reload
```

Then open http://127.0.0.1:8000/docs to try the endpoints:

- `GET /banks`: all banks (for the bank pickers)
- `GET /cards`: all cards (for the card pickers)
- `POST /onboarding`: create a user with their onboarding answers. Returns 201 with the user, 409 if the email is taken, 422 for invalid answers or unknown bank/card ids. Nothing is saved on an error.

### Seeding card data

Card data lives in three CSVs in `backend/seeds/`, linked by name:

| File | Columns |
|---|---|
| `banks.csv` | `name, relationship_bank, transfer_points_value_cents, reports_under_eighteen` |
| `cards.csv` | `name, bank, card_type, annual_fee, foreign_transaction_fee, reward_structure, sub_max_value, sub_min_spend, sub_months, sub_description, last_verified` |
| `card_categories.csv` | `card, category, rate, cap, cap_period` |
| `card_sources.csv` | `card, sources, as_of, notes`: where each card's data came from and caveats. Not loaded into the DB. |

After editing, load them into the running DB (no rebuild needed):

```sh
./db/reseed.sh
```

It makes the DB match the CSVs in one transaction: if any row is bad, nothing changes and the error names the file and line.

Banks and cards are matched by **name** and updated in place, so their ids don't change and users' onboarding answers (current cards, bank relationships, authorized-user history) survive a reseed. What that means when you edit the CSVs:
- Changing a card's fees, rewards, etc. is safe.
- Removing a card deletes it, and it disappears from users' current cards; authorized-user entries keep the bank but lose the card.
- **Renaming** a card counts as removing it and adding a new one, so users who held it lose it.
- Removing a bank fails if any user lists it in their authorized-user history; keep it in `banks.csv`.

Conventions:
- **rate** is reward units per $1: `5` = 5% cash back or 5x points. Max `99.99`.
- **cap** is in dollars and needs a **cap_period** (`monthly`, `quarterly`, `annual`). Leave both empty for no cap.
- **sub_max_value** is in the card's reward units (points, or dollars for cashback). `sub_min_spend` dollars within `sub_months` months.
- **last_verified** (required) is the date you last checked the card's terms on the issuer's site, `YYYY-MM-DD`. Update it whenever you re-check a card.
- **foreign_transaction_fee** is a percent: `3` = 3%, `0` = none.
- Empty cell = NULL. Empty `annual_fee` / `foreign_transaction_fee` = 0. Quote cells that contain commas.
- **category** is one of the values in `migrations/001_create_enums.sql` and `004_card_details.sql`, e.g. `dining`, `groceries`, `general`, `rotating` (quarterly rotating bonus), `top_spend_category`, `choice_category`, `portal_travel`, `cobrand_merchant`.
- One row per (card, category). Categories overlap on purpose (`travel` vs `airfare`); the recommender decides which applies.

Example rows (fictional):

```csv
# banks.csv
Example Bank,true,1.25,true

# cards.csv
Example Student Card,Example Bank,student,,,cashback,200,500,3,"$200 after $500, in 3 months",2026-12-06

# card_categories.csv
Example Student Card,rotating,5,1500,quarterly
Example Student Card,general,1,,
```

Inspect the data with `docker compose exec db psql -U postgres -d creditcardrec`.

## Initial user form

New users onboard with `POST /onboarding` (`UserService.onboard`). The body is an `OnboardingRequest` (`src/model/user.py`): name, email, and credit score, plus the `OnboardingForm` answers. Emails are stored lowercase. `UserService.submit_onboarding(user_id, form)` re-saves answers for an existing user in one transaction, replacing the earlier ones.

| Question | Field | Stored in |
|---|---|---|
| Name, email | `name`, `email` | `users` |
| Credit score | `credit_score`: 300–850, or `null` for no score | `users.credit_score` |
| Spending, rough monthly dollars per category | `monthly_spend` (`{category: dollars}`; 0 or missing = no row) | `user_spending_category.user_spend` (monthly dollars) |
| Prior relationship with bank | `prior_bank_ids` | `user_bank_relationships` |
| Current cards | `current_cards` (`card_id`, optional `opened_on`) | `user_cards` |
| Income | `annual_income` | `users.annual_income` |
| Optimizing for | `optimizing_for`: `travel` or `cashback` | `users.optimizing_for` |
| Authorized user history | `authorized_user` (`bank_id`, optional `card_id`, `since`, `add_after_age_eighteen`) | `authorized_user_info` |

`users.onboarded_at` is set when the form is submitted. An empty `authorized_user` list means they were never an authorized user.

