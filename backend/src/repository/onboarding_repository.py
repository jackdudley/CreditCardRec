import psycopg, os
from dotenv import load_dotenv
from src.model.user import OnboardingForm

load_dotenv()

class OnboardingRepository():
    """Saves the initial user form in one transaction: all answers land, or none do."""

    def __init__(self, database_url=None):
        self.database_url = database_url or os.getenv("DATABASE_URL")

    def save_onboarding(self, user_id: int, form: OnboardingForm) -> bool:
        """Store the user's answers, replacing any earlier ones. Returns False if the user doesn't exist.
        Raises ValueError if an authorized-user card isn't issued by the bank given with it,
        and psycopg.errors.ForeignKeyViolation for an unknown bank or card id."""
        with psycopg.connect(self.database_url) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    UPDATE users SET annual_income=%s, optimizing_for=%s, onboarded_at=NOW()
                    WHERE id=%s
                    """, (form.annual_income, form.optimizing_for, user_id))
                if cur.rowcount == 0:
                    conn.rollback()
                    return False

                # user_spend holds MONTHLY dollars; 0 = no row
                cur.execute("DELETE FROM user_spending_category WHERE user_id=%s", (user_id,))
                cur.executemany(
                    "INSERT INTO user_spending_category (user_id, category, user_spend) VALUES (%s, %s, %s)",
                    [(user_id, category, dollars) for category, dollars in form.monthly_spend.items() if dollars > 0])

                cur.execute("DELETE FROM user_bank_relationships WHERE user_id=%s", (user_id,))
                cur.executemany(
                    "INSERT INTO user_bank_relationships (user_id, bank_id) VALUES (%s, %s)",
                    [(user_id, bank_id) for bank_id in form.prior_bank_ids])

                cur.execute("DELETE FROM user_cards WHERE user_id=%s", (user_id,))
                cur.executemany(
                    "INSERT INTO user_cards (user_id, card_id, opened_on) VALUES (%s, %s, %s)",
                    [(user_id, c.card_id, c.opened_on) for c in form.current_cards])

                cur.execute("DELETE FROM authorized_user_info WHERE user_id=%s", (user_id,))
                for au in form.authorized_user:
                    if au.card_id is not None:
                        cur.execute("SELECT bank_id FROM credit_cards WHERE id=%s", (au.card_id,))
                        row = cur.fetchone()
                        if row is not None and row[0] != au.bank_id:
                            conn.rollback()
                            raise ValueError(f"card {au.card_id} is not issued by bank {au.bank_id}")
                    cur.execute("""
                        INSERT INTO authorized_user_info (user_id, bank_id, card_id, add_after_age_eighteen, since)
                        VALUES (%s, %s, %s, %s, %s)
                        """, (user_id, au.bank_id, au.card_id, au.add_after_age_eighteen, au.since))

                conn.commit()
                return True
