"""Runs seeds/001_load_csv.sql the way db/reseed.sh does, without needing psql:
SQL between \\copy lines is executed as-is and each \\copy becomes COPY ... FROM STDIN."""
import os, re, shutil
from datetime import date
from pathlib import Path
import psycopg
import pytest
from src.model.user import OnboardingForm, User
from src.repository.user_repository import UserRepository
from src.service.user_service import UserService

DB = os.getenv("TEST_DB_URL")
SEEDS = Path(__file__).resolve().parents[2] / "seeds"
COPY = re.compile(r"^\\copy (.+?) FROM '/seeds/([\w.]+)' WITH (.+)$")

def load_seeds(seed_dir: Path):
    with psycopg.connect(DB) as conn, conn.cursor() as cur:   # one transaction, like --single-transaction
        sql = []
        for line in (SEEDS / "001_load_csv.sql").read_text().splitlines():
            m = COPY.match(line)
            if not m:
                sql.append(line)
                continue
            if "".join(sql).strip():
                cur.execute("\n".join(sql))
            sql = []
            target, filename, options = m.groups()
            with cur.copy(f"COPY {target} FROM STDIN WITH {options}") as copy:
                copy.write((seed_dir / filename).read_bytes())
        if "".join(sql).strip():
            cur.execute("\n".join(sql))

def card_id(cur, name):
    cur.execute("SELECT id FROM credit_cards WHERE name=%s", (name,))
    return cur.fetchone()[0]

def bank_id(cur, name):
    cur.execute("SELECT id FROM banks WHERE name=%s", (name,))
    return cur.fetchone()[0]

@pytest.fixture
def seed_dir(tmp_path):
    for f in ("banks.csv", "cards.csv", "card_categories.csv"):
        shutil.copy(SEEDS / f, tmp_path / f)
    return tmp_path

@pytest.fixture
def onboarded_user(seed_dir, user_repo, sample_user, clean_db):
    load_seeds(seed_dir)
    with clean_db.cursor() as cur:
        chase, citi = bank_id(cur, "Chase"), bank_id(cur, "Citibank")
        sapphire, double = card_id(cur, "Chase Sapphire Preferred"), card_id(cur, "Citi Double Cash Card")
    clean_db.commit()   # end the read transaction so later reloads aren't blocked by its locks
    user = user_repo.create_user(sample_user)
    UserService(DB).submit_onboarding(user.id, OnboardingForm(
        top_spending_category="dining", annual_income=50000, optimizing_for="travel",
        prior_bank_ids=[chase], current_cards=[{"card_id": sapphire}],
        authorized_user=[{"bank_id": citi, "card_id": double, "since": date(2017, 1, 1)}]))
    return user.id, chase, citi, sapphire, double

def _rewrite(path: Path, old: str, new: str):
    text = path.read_text()
    assert old in text
    path.write_text(text.replace(old, new))

class TestSeedReload():
    def test_reload_keeps_onboarding_data(self, seed_dir, onboarded_user, user_repo):
        user_id, chase, citi, sapphire, double = onboarded_user
        load_seeds(seed_dir)

        user = user_repo.get_user_by_id(user_id)
        assert [r.bank_id for r in user.bank_relationships] == [chase]
        assert [c.card_id for c in user.current_cards] == [sapphire]
        [au] = user.authorized_user_info
        assert (au.bank_id, au.card_id) == (citi, double)

    def test_reload_updates_cards_in_place(self, seed_dir, onboarded_user, clean_db):
        user_id, chase, citi, sapphire, double = onboarded_user
        lines = (seed_dir / "cards.csv").read_text().splitlines()
        [row] = [l for l in lines if l.startswith("Chase Sapphire Preferred,")]
        fields = row.split(",")
        fields[3] = "123"   # annual_fee
        _rewrite(seed_dir / "cards.csv", row, ",".join(fields))
        load_seeds(seed_dir)

        with clean_db.cursor() as cur:
            cur.execute("SELECT id, annual_fee FROM credit_cards WHERE name='Chase Sapphire Preferred'")
            assert cur.fetchone() == (sapphire, 123)
            cur.execute("SELECT count(*) FROM card_spending_category WHERE card_id=%s", (sapphire,))
            assert cur.fetchone()[0] > 0
        clean_db.commit()

    def test_removed_card_is_deleted_with_user_links(self, seed_dir, onboarded_user, user_repo, clean_db):
        user_id, chase, citi, sapphire, double = onboarded_user
        for f in ("cards.csv", "card_categories.csv"):
            path = seed_dir / f
            path.write_text("\n".join(l for l in path.read_text().splitlines()
                                      if not l.startswith("Citi Double Cash Card,")) + "\n")
        load_seeds(seed_dir)

        user = user_repo.get_user_by_id(user_id)
        [au] = user.authorized_user_info
        assert (au.bank_id, au.card_id) == (citi, None)   # history kept, card link cleared
        assert [c.card_id for c in user.current_cards] == [sapphire]

    def test_dropping_a_bank_in_au_history_fails(self, seed_dir, onboarded_user, user_repo):
        user_id = onboarded_user[0]
        for f, prefix in (("banks.csv", "Citibank,"), ("cards.csv", None), ("card_categories.csv", None)):
            path = seed_dir / f
            lines = path.read_text().splitlines()
            if prefix:
                lines = [l for l in lines if not l.startswith(prefix)]
            else:
                citi_cards = {l.split(",")[0] for l in (SEEDS / "cards.csv").read_text().splitlines()
                              if ",Citibank," in l}
                lines = [l for l in lines if l.split(",")[0] not in citi_cards]
            path.write_text("\n".join(lines) + "\n")

        with pytest.raises(psycopg.errors.RaiseException, match="Citibank"):
            load_seeds(seed_dir)
        assert len(user_repo.get_user_by_id(user_id).current_cards) == 1   # nothing changed
