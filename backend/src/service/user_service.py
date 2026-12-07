from typing import Optional
from src.model.user import User, OnboardingForm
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
