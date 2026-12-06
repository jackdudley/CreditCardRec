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

Add SQL files to `backend/seeds/` (they run in filename order). `seeds/001_cards.sql` has a commented template. Look up ids by name so rows don't depend on insert order.
Inspect the data with `docker compose exec db psql -U postgres -d creditcardrec`.
