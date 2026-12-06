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
Those init scripts only run on an empty volume, so after changing a migration or a seed file, rebuild:

```sh
docker compose down -v && docker compose up -d
```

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

It replaces all banks/cards/categories with what's in the CSVs, in one transaction: if any row is bad, nothing changes and the error names the file and line.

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
