from typing import Optional
from src.model.user import User, OnboardingForm, OnboardingRequest
from src.repository.user_repository import UserRepository
from src.repository.onboarding_repository import OnboardingRepository

class UserService():
    def __init__(self, database_url=None):
        self.user_repo = UserRepository(database_url)
        self.onboarding_repo = OnboardingRepository(database_url)

    def get_user_data(self, user_id: int) -> Optional[User]:
        return self.user_repo.get_user_by_id(user_id)

    def submit_onboarding(self, user_id: int, form: OnboardingForm) -> Optional[User]:
        """Save the initial user form. Returns the updated user, or None if the user doesn't exist."""
        if not self.onboarding_repo.save_onboarding(user_id, form):
            return None
        return self.user_repo.get_user_by_id(user_id)

    def onboard(self, request: OnboardingRequest) -> User:
        """Create the user and save their answers. On failure nothing is left behind, so the email can retry.
        Raises psycopg.errors.UniqueViolation for a taken email, plus whatever save_onboarding raises."""
        email = request.email.strip().lower()   # the unique constraint is case-sensitive
        user = self.user_repo.create_user(User(name=request.name, email=email,
                                               credit_score=request.credit_score,
                                               annual_income=request.annual_income))
        try:
            self.onboarding_repo.save_onboarding(user.id, request)
        except Exception:
            # ponytail: two transactions + compensating delete; a crash between them leaves a user with
            # onboarded_at NULL. Move the INSERT into save_onboarding's transaction if that ever matters.
            self.user_repo.delete_user(user.id)
            raise
        return self.get_user_data(user.id)
