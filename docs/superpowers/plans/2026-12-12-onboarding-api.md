# Onboarding API Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Put a FastAPI layer over the existing services with `GET /banks`, `GET /cards` and `POST /onboarding`. Store spending as monthly dollars and credit score as a number.

**Architecture:** Controllers (`src/controller/`) are thin `APIRouter`s. They build services per request, call them, and map service errors to HTTP status codes. `UserService.onboard` creates the user, then calls the existing one-transaction `OnboardingRepository.save_onboarding`, and deletes the user if that call fails. Two new migrations change the schema.

**Tech Stack:** Python 3.9+, FastAPI, uvicorn, Pydantic 2, psycopg 3, Postgres 17 (Docker), pytest + FastAPI `TestClient` (httpx).

**Spec:** `docs/superpowers/specs/2026-12-12-onboarding-api-design.md`

## Global Constraints

- Run all commands from `backend/` with `venv/bin/...`. Tests need `docker compose up -d` and run against `TEST_DB_URL`.
- No business logic in controllers. Controllers turn HTTP into service calls and service errors into status codes, nothing else.
- Build request models from the existing Pydantic models (`OnboardingRequest` subclasses `OnboardingForm`). Don't create a second set of models.
- A failed `POST /onboarding` must leave **no** `users` row for that email.
- `credit_score`: integer 300–850 inclusive, `NULL`/`null` = no score.
- `monthly_spend`: dict of `SpendingCategoryType` → whole dollars per month, ≥ 0. Keys must be in `USER_SPENDING_CATEGORIES`. A missing key or 0 means no row. Defaults to `{}`.
- Status codes: validation error 422, duplicate email 409, unknown bank/card 422, authorized-user card from the wrong bank 422, success 201.
- Add new migrations; never edit 001–006. Apply each new migration by hand to both DBs with `docker compose exec -T db psql -v ON_ERROR_STOP=1 -U postgres -d <db> -f /migrations/<file>`, where `<db>` is `creditcardrec` and then `creditcardrec_test`. Never `docker compose down -v`.
- **Deviation from spec, Claude's call:** the spec names one migration, `007_onboarding_api.sql`. The plan splits it into `007_numeric_credit_score.sql` and `008_monthly_spend.sql`, so each task applies its own file once.

## Review Focus

1. **Email that differs only in case** (`Sam@X.com` after `sam@x.com`) should return 409, not create a second user. Test in Task 4.
2. **Empty or all-zero `monthly_spend`** should onboard fine with no spending rows. Tests in Tasks 2 and 4.
3. **Resubmitting onboarding** should replace spending rows, not pile them up. Test in Task 2.
4. **Unknown bank id in `prior_bank_ids`** (not only an unknown card) should return 422 and leave no user. Test in Task 4.
5. **Negative spend amount** should return 422. Test in Task 2 (model) and Task 4 (API).

---

### Task 1: Credit score as a number

**Files:**
- Create: `backend/migrations/007_numeric_credit_score.sql`
- Modify: `backend/src/model/user.py` (`User.credit_score`, import line)
- Modify: `backend/src/model/enums.py` (delete `CreditScoreRating`)
- Test: `backend/tests/test_model/test_user_model.py`, plus category values in `tests/test_repository/conftest.py`, `test_user_repository.py`, `test_au_repository.py`

**Interfaces:**
- Produces: `User.credit_score: Optional[int]` (300–850, `None` = no score). `CreditScoreRating` no longer exists.

- [ ] **Step 1: Write the failing tests** in `test_user_model.py`. Replace every category value with numbers (`"excellent"` → `780`, `"good"` → `700`). Drop the `CreditScoreRating` import. Add:

```python
@pytest.mark.parametrize("score", [300, 850, None])
def test_credit_score_valid(score):
    assert User(name="T", email="t@x.com", credit_score=score, annual_income=0).credit_score == score

@pytest.mark.parametrize("score", [299, 851, "good"])
def test_credit_score_invalid(score):
    with pytest.raises(ValidationError):
        User(name="T", email="t@x.com", credit_score=score, annual_income=0)

def test_credit_score_defaults_to_none():
    assert User(name="T", email="t@x.com", annual_income=0).credit_score is None
```

In the repository tests and `conftest.py`, change `credit_score="good"`/`'good'` → `700`, `"excellent"` → `780`, `'none'` → `None`. Add one assertion to an existing `test_user_repository.py` create/read test: a user created with `credit_score=None` reads back with `credit_score is None`.

- [ ] **Step 2: Run, expect failures.** `venv/bin/python -m pytest tests/test_model/test_user_model.py -v`. Expect FAIL: `ImportError` once the import is gone, or validation of `780` fails against the enum.

- [ ] **Step 3: Write `007_numeric_credit_score.sql`.**

```sql
-- credit score is the number (FICO and VantageScore both use 300-850); NULL = no score yet.
-- Existing category values can't become real numbers, so they become NULL.
ALTER TABLE users ALTER COLUMN credit_score TYPE SMALLINT USING NULL;
ALTER TABLE users ADD CONSTRAINT credit_score_range CHECK (credit_score BETWEEN 300 AND 850);
DROP TYPE credit_score;
```

Apply it to both DBs (see Global Constraints). Expect `ALTER TABLE` ×2 and `DROP TYPE` for each.

- [ ] **Step 4: Update the model.** `User.credit_score: Optional[int] = Field(None, ge=300, le=850)`. Delete `CreditScoreRating` from `enums.py` and from the `user.py` import. `user_repository.py` needs no change, because it passes the value through.

- [ ] **Step 5: Run the full suite.** `venv/bin/python -m pytest -q`. Expect all tests to pass.

- [ ] **Step 6: Commit.** `git add -A backend/migrations/007_numeric_credit_score.sql backend/src/model backend/tests && git commit -m "Store credit score as a 300-850 number (NULL = no score)"`

---

### Task 2: Monthly spend replaces top spending category

**Files:**
- Create: `backend/migrations/008_monthly_spend.sql`
- Modify: `backend/src/model/user.py` (`OnboardingForm`, `User.top_spending_category` removed)
- Modify: `backend/src/repository/onboarding_repository.py` (`save_onboarding`)
- Modify: `backend/src/repository/user_repository.py` (drop `top_spending_category` from `create_user`, `get_user_by_id`, `update_user` and fix the row indexes)
- Test: `backend/tests/test_model/test_onboarding_form.py`, `backend/tests/test_repository/test_onboarding_repository.py`, `backend/tests/test_repository/test_seed_reload.py`

**Interfaces:**
- Produces: `OnboardingForm.monthly_spend: Dict[SpendingCategoryType, int]` (default `{}`, values ≥ 0, keys in `USER_SPENDING_CATEGORIES`). `save_onboarding` replaces the user's `user_spending_category` rows inside its transaction. `User.spending_categories` (existing) is how answers read back: `user_spend` = monthly dollars.

- [ ] **Step 1: Write the failing model tests** in `test_onboarding_form.py`. In `_form`, replace `top_spending_category="dining"` with `monthly_spend={"dining": 120}`. Replace the `top_spending_category` assertions and parametrize rows:

```python
def test_monthly_spend(self):
    assert _form(monthly_spend={"groceries": 200, "gas": 0}).monthly_spend == {
        SpendingCategoryType.GROCERIES: 200, SpendingCategoryType.GAS: 0}

def test_monthly_spend_optional(self):
    assert OnboardingForm(annual_income=0, optimizing_for="travel").monthly_spend == {}
```

New `test_invalid` rows: `("monthly_spend", {"not_a_category": 10})`, `("monthly_spend", {"rotating": 10})`, `("monthly_spend", {"portal_travel": 10})`, `("monthly_spend", {"dining": -1})`.

- [ ] **Step 2: Write the failing repository tests** in `test_onboarding_repository.py`. In `_form`, change `top_spending_category="groceries"` to `monthly_spend={"groceries": 300, "dining": 0, "gas": 50}`. In `test_save_and_read_back`, replace the top-category assertion with:

```python
assert sorted((s.category, s.user_spend) for s in result.spending_categories) == [
    (SpendingCategoryType.GAS, 50), (SpendingCategoryType.GROCERIES, 300)]   # 0 = no row
```

In `test_resubmitting_replaces_answers`, resubmit with `monthly_spend={"dining": 80}` and assert `[(s.category, s.user_spend) for s in result.spending_categories] == [(SpendingCategoryType.DINING, 80)]`. Add `test_empty_monthly_spend` that submits with `monthly_spend={}` and asserts `result.spending_categories == []`. In `test_seed_reload.py:56`, replace `top_spending_category="dining"` with `monthly_spend={"dining": 100}`.

- [ ] **Step 3: Run, expect failures.** `venv/bin/python -m pytest tests/test_model/test_onboarding_form.py tests/test_repository/test_onboarding_repository.py -v`. Expect FAIL on the missing `monthly_spend` and the extra `top_spending_category` field requirement.

- [ ] **Step 4: Write `008_monthly_spend.sql`** and apply it to both DBs:

```sql
-- Onboarding asks for rough monthly dollars per category (user_spending_category.user_spend
-- holds MONTHLY dollars), replacing the single top category from 006.
ALTER TABLE users DROP COLUMN top_spending_category;
```

- [ ] **Step 5: Implement.**
  - `OnboardingForm`: remove `top_spending_category`. Add `monthly_spend: Dict[SpendingCategoryType, Annotated[int, Field(ge=0)]] = {}`. Change the existing `_user_facing_category` validator to check every key of `monthly_spend`, keeping the same error message per key.
  - `User`: remove `top_spending_category`.
  - `user_repository.py`: remove the column from the INSERT, SELECT and UPDATE, and fix the `user_row[...]` indexes.
  - `save_onboarding`: remove the column from the `UPDATE users`. After the update, `DELETE FROM user_spending_category WHERE user_id=%s`, then `executemany` an INSERT of `(user_id, category, user_spend)` for each entry with value `> 0`. Update the README "Initial user form" table row: Spending → `monthly_spend` → `user_spending_category` (monthly dollars).

- [ ] **Step 6: Run the full suite.** `venv/bin/python -m pytest -q`. Expect all to pass. `grep -rn top_spending_category src tests` should print nothing.

- [ ] **Step 7: Commit.** `git add -A backend README.md && git commit -m "Onboarding stores monthly spend per category instead of a top category"`

---

### Task 3: FastAPI app with GET /banks and GET /cards

**Files:**
- Modify: `backend/requirements.txt`
- Create: `backend/src/main.py`
- Modify: `backend/src/controller/CardController.py` (currently empty)
- Move: `backend/tests/test_repository/conftest.py` → `backend/tests/conftest.py` (`git mv`) so every test dir shares `clean_db`, `user_repo` and `sample_user`
- Create: `backend/tests/test_api/__init__.py` (empty), `backend/tests/test_api/conftest.py`, `backend/tests/test_api/test_catalog_api.py`

**Interfaces:**
- Produces: `src.main.app` (`FastAPI`), and the `client` fixture: a `TestClient(app)` with `DATABASE_URL` monkeypatched to `TEST_DB_URL`. Repositories read `DATABASE_URL` when they're constructed, and controllers construct services per request, so no dependency-injection code is needed. `CardController.router` (`APIRouter`).

- [ ] **Step 1: Install dependencies.** `venv/bin/pip install fastapi uvicorn httpx`. Then pin the installed versions in `requirements.txt` with `==`, like the existing entries (`venv/bin/pip freeze | grep -iE '^(fastapi|uvicorn|httpx)='`).

- [ ] **Step 2: Move the conftest and write the client fixture.**

```python
# tests/test_api/conftest.py
@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DB_URL"])
    return TestClient(app)
```

- [ ] **Step 3: Write the failing tests** in `test_catalog_api.py`. The test DB is empty and truncated before each test, so insert rows with `BankRepository(TEST_DB_URL)` and `CardRepository(TEST_DB_URL)` the way `test_onboarding_repository.py`'s `setup` does:

```python
def test_get_banks(client):  # after creating Chase and Citibank
    r = client.get("/banks")
    assert r.status_code == 200
    assert sorted(b["name"] for b in r.json()) == ["Chase", "Citibank"]

def test_get_cards(client):  # after creating "Freedom" at Chase
    r = client.get("/cards")
    assert r.status_code == 200
    [card] = r.json()
    assert card["name"] == "Freedom" and card["bank_id"] == chase.id

def test_empty_lists(client):
    assert client.get("/banks").json() == [] and client.get("/cards").json() == []
```

- [ ] **Step 4: Run, expect failures.** `venv/bin/python -m pytest tests/test_api -v`. Expect FAIL: `ModuleNotFoundError: src.main`.

- [ ] **Step 5: Implement.**
  - `CardController.py`: `router = APIRouter()` with `GET /banks -> List[Bank]`, which returns `BankService(BankRepository()).get_all_banks()`, and `GET /cards -> List[Card]`, which returns `CardService(CardRepository()).get_all_cards()`.
  - `src/main.py`: `app = FastAPI(title="CreditCardRec API")` and `app.include_router(CardController.router)`.

- [ ] **Step 6: Run the full suite.** `venv/bin/python -m pytest -q`. Expect all to pass, including the moved repository tests.

- [ ] **Step 7: Manual check.** `venv/bin/uvicorn src.main:app --reload`, then open `http://127.0.0.1:8000/docs`. Both endpoints should be listed, and `GET /banks` should return the seeded banks from the app DB. Stop the server.

- [ ] **Step 8: Commit.** `git add -A backend && git commit -m "FastAPI app with GET /banks and GET /cards"`

---

### Task 4: POST /onboarding

**Files:**
- Modify: `backend/src/model/user.py` (add `OnboardingRequest`)
- Modify: `backend/src/service/user_service.py` (add `onboard`)
- Modify: `backend/src/controller/UserController.py` (currently empty)
- Modify: `backend/src/main.py` (include the router)
- Test: `backend/tests/test_api/test_onboarding_api.py`

**Interfaces:**
- Consumes: `OnboardingForm` with `monthly_spend` (Task 2), `User.credit_score: Optional[int]` (Task 1), the `client` fixture and `src.main.app` (Task 3), `OnboardingRepository.save_onboarding(user_id, form) -> bool` (existing; raises `ValueError` or `psycopg.errors.ForeignKeyViolation`), `UserRepository.create_user(user) -> User` (existing; raises `psycopg.errors.UniqueViolation` on a duplicate email), `UserRepository.delete_user(user_id) -> bool` (existing).
- Produces: `OnboardingRequest(OnboardingForm)` with `name: str`, `email: EmailStr`, `credit_score: Optional[int] = Field(None, ge=300, le=850)`. `UserService.onboard(request: OnboardingRequest) -> User`. `UserController.router` with `POST /onboarding`, `status_code=201`, `response_model=User`.

- [ ] **Step 1: Write the failing tests** in `test_onboarding_api.py`. Use a fixture that creates banks Chase and Citibank with cards Freedom (Chase) and Double Cash (Citi), as in Task 3. Base body:

```python
def _body(**overrides):
    b = {"name": "Sam", "email": "sam@example.com", "credit_score": None,
         "annual_income": 18000, "optimizing_for": "cashback",
         "monthly_spend": {"groceries": 200, "dining": 80, "gas": 0},
         "prior_bank_ids": [chase.id], "current_cards": [{"card_id": freedom.id}],
         "authorized_user": [{"bank_id": citi.id, "card_id": double.id, "since": "2023-06-01"}]}
    b.update(overrides); return b
```

Tests (`users_with(email)` = `SELECT count(*) FROM users WHERE lower(email)=lower(%s)` via `clean_db`):
  - `test_onboard_happy_path`: status 201. The JSON has `credit_score is None` and an `onboarded_at` that isn't null. `spending_categories` as `{category: user_spend}` == `{"groceries": 200, "dining": 80}`. Bank relationships, current cards and AU `card_id` match the body.
  - `test_onboard_numeric_score`: `credit_score=720` → 201, `json()["credit_score"] == 720`.
  - `test_duplicate_email_409`: post twice → second returns 409, `users_with == 1`.
  - `test_duplicate_email_case_409`: post `sam@example.com`, then `" Sam@Example.com "` → 409, `users_with == 1`. A single post of `"Sam@Example.com"` stores `sam@example.com`.
  - `test_unknown_card_422_no_user`: `current_cards=[{"card_id": 99999}]` → 422, `users_with == 0`.
  - `test_unknown_bank_422_no_user`: `prior_bank_ids=[99999]` → 422, `users_with == 0`.
  - `test_au_card_wrong_bank_422_no_user`: AU `bank_id=chase.id, card_id=double.id` → 422, `users_with == 0`.
  - `test_empty_spend_ok`: `monthly_spend={}` → 201, `spending_categories == []`.
  - parametrized `test_invalid_body_422`, with `users_with == 0` for each: `credit_score` 299, 851; `monthly_spend` `{"rotating": 10}`, `{"dining": -5}`; `email` `"not-an-email"`; missing `name`.

- [ ] **Step 2: Run, expect failures.** `venv/bin/python -m pytest tests/test_api/test_onboarding_api.py -v`. Expect FAIL with 404 (route doesn't exist).

- [ ] **Step 3: Implement.**
  - `OnboardingRequest` in `user.py`, per Interfaces.
  - `UserService.onboard`: normalize `email.strip().lower()`. `create_user(User(name, email, credit_score, annual_income))`. Then in a `try`, call `save_onboarding(user.id, request)`. On **any** exception, `delete_user(user.id)` and re-raise. Return `get_user_data(user.id)`. Put this comment on the `except`: `# ponytail: two transactions + compensating delete; a crash between them leaves a user with onboarded_at NULL. Move the INSERT into save_onboarding's transaction if that ever matters.`
  - `UserController.py`: `router = APIRouter()`, with `POST /onboarding` calling `UserService().onboard(body)`. Map `psycopg.errors.UniqueViolation` → `HTTPException(409, "email already registered")`, and `(psycopg.errors.ForeignKeyViolation, ValueError)` → `HTTPException(422, ...)`. Use `str(e)` for `ValueError` and `"unknown bank or card id"` for the FK error.
  - `main.py`: `app.include_router(UserController.router)`.

- [ ] **Step 4: Run the full suite.** `venv/bin/python -m pytest -q`. Expect all to pass.

- [ ] **Step 5: Manual check.** Start uvicorn. In `/docs`, POST the spec's example body with a real bank id from the seeded app DB → 201. Post it again → 409. Stop the server. Then delete the test user: `docker compose exec db psql -U postgres -d creditcardrec -c "DELETE FROM users WHERE email='sam@example.com'"`.

- [ ] **Step 6: Commit.** `git add -A backend && git commit -m "POST /onboarding: create user and save answers, all or nothing"`

---

### Task 5: README

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Add a "Running the API" section** after Setup. Run `venv/bin/uvicorn src.main:app --reload` from `backend/`, then open `http://127.0.0.1:8000/docs`. List the three endpoints in one line each.
- [ ] **Step 2: Add "Applying a new migration to an existing DB"** with the `docker compose exec -T db psql ... -f /migrations/<file>` command for both DBs. Add a note that `down -v` would wipe local users.
- [ ] **Step 3: Update the "Initial user form" section.** Replace `UserService.submit_onboarding(user_id, form)` as the entry point with `POST /onboarding` / `UserService.onboard`. Add rows for name/email and credit score (300–850, empty = no score). Change Spending to monthly dollars.
- [ ] **Step 4: Commit.** `git commit -am "README: running the API, applying migrations, onboarding fields"`
