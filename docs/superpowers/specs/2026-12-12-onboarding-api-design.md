# Onboarding API — design

Date: 2026-12-12 · Branch: `onboarding-api` · First of two PRs (this one: API; next: Next.js onboarding screens)

## Intent

CreditCardRec is heading toward a published web app, with a mobile app maybe later. Before any UI exists, the backend gets an HTTP API. The request path is **client → API (controller) → service (business logic) → repository → Postgres**, so the Next.js screens in PR 2, and any later mobile app, call the same endpoints and never touch the database directly.

The first thing the API serves is user onboarding: a new user answers a handful of questions in one go, and the answers are stored so the recommender (which Jack writes himself and is out of scope here) can use them.

## What onboarding asks

| Question | Request field | Stored in |
|---|---|---|
| Name, email | `name`, `email` | `users` (already exists) |
| Credit score, as a **number** | `credit_score`: 300–850, or `null` for no score | `users.credit_score` (changed from a category to a number by 007) |
| Income | `annual_income` (≥ 0) | `users.annual_income` (already exists) |
| Spending, as rough **monthly dollars** per category | `monthly_spend`: `{category: dollars}` | `user_spending_category.user_spend` (already exists) |
| Prior relationship with a bank | `prior_bank_ids` | `user_bank_relationships` (PR #10) |
| Current cards | `current_cards` (`card_id`, optional `opened_on`) | `user_cards` (PR #10) |
| Optimizing for | `optimizing_for`: `travel`/`cashback` | `users.optimizing_for` (PR #10) |
| Authorized user: bank, when added | `authorized_user` (`bank_id`, optional `card_id`, `since`, `add_after_age_eighteen`) | `authorized_user_info` (PR #10 added `card_id`) |

Spending is monthly dollars, not a single "top category". The UI (PR 2) shows six everyday categories: groceries, dining, gas, online retail, travel, entertainment. A blank or $0 entry means no row.

## What already exists (PR #10, merged)

- Migration `006_user_onboarding.sql`: the `user_bank_relationships` and `user_cards` tables, `users.optimizing_for`, `users.onboarded_at`, and `users.top_spending_category`.
- `OnboardingForm` in `src/model/user.py`, which validates answers and rejects duplicates and categories a user can't pick (checked against `USER_SPENDING_CATEGORIES` in `enums.py`).
- `OnboardingRepository.save_onboarding(user_id, form)`, which writes all answers in **one transaction** and replaces any earlier answers. It raises `ValueError` when an authorized-user card isn't from the given bank, and `psycopg.errors.ForeignKeyViolation` for an unknown bank or card.
- `UserService.submit_onboarding(user_id, form)` and `get_user_data(user_id)`.
- `BankService.get_all_banks()` and `CardService.get_all_cards()`.

## Goals

1. A FastAPI app with three endpoints:
   - `GET /banks` returns all banks, for the "prior relationship" and "authorized user" pickers.
   - `GET /cards` returns all cards, for the "current cards" and "authorized user card" pickers.
   - `POST /onboarding` creates the user and saves all answers. It returns **201** with the full `User` (as `UserService.get_user_data` gives it).
2. Swap "top spending category" for monthly dollars:
   - `OnboardingForm`: remove `top_spending_category` and add `monthly_spend: Dict[SpendingCategoryType, int]`. Each value is ≥ 0, and each key must be in `USER_SPENDING_CATEGORIES`, reusing the existing validator's logic.
   - `save_onboarding`: in the same transaction, delete the user's `user_spending_category` rows and insert one row per non-zero entry. `user_spend` holds **monthly** dollars. Say so in a comment in the migration and in the README.
   - `monthly_spend` is optional and defaults to `{}`. A missing key and `0` both mean no row. *(Claude's call.)*
   - New migration `007_onboarding_api.sql` drops `users.top_spending_category`. Add a new migration rather than editing 006, because 006 is merged. Remove every remaining reference to it: the `User` model, `user_repository.py`, `test_seed_reload.py`, and the onboarding model and repository tests.
   - Applying 007 to an existing local DB: `db/init.sh` only runs on an empty volume, so the README tells people to run 007 by hand with `psql -f` against both `creditcardrec` and `creditcardrec_test`. It should **not** say `docker compose down -v`, because that wipes local user data. *(Claude's call.)*
   - Update the README "Initial user form" table.
3. Credit score becomes a number instead of a category:
   - In migration 007, change `users.credit_score` from the `credit_score` enum to `SMALLINT` with `CHECK (credit_score BETWEEN 300 AND 850)`, and drop the enum type. `NULL` means no score yet. This covers both "no credit history" and "don't know my score" for now. *(Claude's call.)* Existing local rows become `NULL`, because a category can't be turned back into a real number.
   - Model: change to `credit_score: Optional[int] = Field(None, ge=300, le=850)` and delete `CreditScoreRating` from `enums.py`.
   - Update the tests that use the old category values (`conftest.py`, `test_user_model.py`, `test_user_repository.py`, `test_au_repository.py`).
   - FICO and VantageScore both use 300–850, so one range covers both. If the recommender wants bands (fair, good...), it derives them from the number.
4. Tests for the endpoints (see Testing).
5. README: how to run the API.

## Non-goals

- The Next.js UI (PR 2). That includes CORS: PR 2 adds it, or proxies through Next.js rewrites.
- Auth, passwords, sessions. With no accounts, a user is identified by email.
- Editing answers after onboarding. `save_onboarding` already supports re-submitting, but there's no endpoint for it yet.
- `GET /users/{id}` and other user CRUD endpoints.
- The recommender (`reccomend_service.py`).
- Deployment.

## Anti-goals

- **A half-saved user.** If anything after creating the user fails, no trace of that user may remain, so the same email can retry.
- A second set of request models alongside the existing Pydantic ones. The request body is built from `OnboardingForm`.
- Business logic in controllers. Controllers turn HTTP into service calls and service errors into status codes, nothing else.

## Approaches considered

- **A. FastAPI over the existing services (chosen).** The models are already Pydantic, so FastAPI validates requests with them directly. You get free interactive docs at `/docs` for trying endpoints before the UI exists, and pytest tests with `TestClient`.
- B. Flask. No Pydantic integration, so you'd hand-write validation and serialization. More code for the same result.
- C. Next.js talking to Postgres directly. Rejected: it bypasses the service layer, duplicates the repositories in TypeScript, and breaks API-first for a later mobile app.

Jack chose A, with the whole form submitted in one request ("one big go"). The trade-off he accepted: someone who quits halfway loses their answers, because saving step by step needs a way to recognize a returning user, and there are no accounts yet.

## Design

**Layout** (the empty controller files already exist):

- `backend/src/main.py` creates the `FastAPI()` app and includes the routers. Run it with `venv/bin/uvicorn src.main:app --reload` from `backend/`.
- `backend/src/controller/UserController.py` holds the `APIRouter` with `POST /onboarding`.
- `backend/src/controller/CardController.py` holds the `APIRouter` with `GET /cards` and `GET /banks`.

**`POST /onboarding` request body:** a model `OnboardingRequest(OnboardingForm)` that adds `name: str`, `email: EmailStr` and `credit_score: Optional[int]` (300–850, `null` = no score). It lives in `src/model/user.py`. Example:

```json
{
  "name": "Sam", "email": "sam@example.com", "credit_score": null,
  "annual_income": 18000, "optimizing_for": "cashback",
  "monthly_spend": {"groceries": 200, "dining": 80, "gas": 60},
  "prior_bank_ids": [1], "current_cards": [],
  "authorized_user": [{"bank_id": 1, "since": "2023-06-01"}]
}
```

**Service:** `UserService.onboard(request) -> User`:

0. Lowercase the email (strip whitespace too) so that `Sam@x.com` and `sam@x.com` are the same user, because the unique constraint is case-sensitive. *(Claude's call.)*
1. Create the user (`name`, `email`, `credit_score`, `annual_income`) with `UserRepository.create_user`.
2. Call `OnboardingRepository.save_onboarding(user.id, form)`.
3. If step 2 raises, delete the user (`UserRepository.delete_user`; `ON DELETE CASCADE` removes the rest) and re-raise.
4. Return `get_user_data(user.id)`.

`# ponytail:` note on step 3: two transactions plus a compensating delete. If a crash between steps 1 and 3 ever matters, move the user insert into `save_onboarding`'s transaction.

**Error → status mapping** (in the controller):

| Cause | Status |
|---|---|
| Body fails validation (Pydantic) | 422 (FastAPI default) |
| Email already exists (`psycopg.errors.UniqueViolation`) | 409 |
| Unknown bank or card id (`ForeignKeyViolation`) | 422 |
| Authorized-user card not from that bank (`ValueError`) | 422 |

**Dependencies:** add `fastapi`, `uvicorn` and `httpx` (needed by `TestClient`) to `requirements.txt`, pinned like the existing entries.

## Testing

`backend/tests/test_api/` uses FastAPI's `TestClient` against `TEST_DB_URL` (services take `database_url`, so point them at the test DB). Cover:

- `POST /onboarding` happy path returns 201, and a follow-up `get_user_data` shows every answer, including spending rows holding monthly dollars.
- A duplicate email returns 409.
- An unknown card id returns 422, **and no user with that email remains** (this checks the anti-goal).
- An authorized-user card from the wrong bank returns 422, and no user remains.
- A non-user category in `monthly_spend` (e.g. `rotating`) returns 422.
- `credit_score` of 299 or 851 returns 422, and `null` is accepted.
- `GET /banks` and `GET /cards` return rows the test inserts itself. The test DB is never seeded, and `clean_db` truncates banks and cards before each test.
- A duplicate email that differs only in case returns 409.

Update the existing onboarding model and repository tests for `monthly_spend`.

## Left to the builder

- Exact dependency versions.
- How services get the test DB URL in API tests: a dependency override or an env var.
- Whether the test DB cleanup fixture moves up to `tests/conftest.py` so `test_api/` can share it. The `TRUNCATE users … CASCADE` there already clears the PR #10 tables.
- Response shape of `GET /banks` and `GET /cards`: return the existing `Bank` and `Card` models as they are.
