import psycopg
from fastapi import APIRouter, HTTPException
from src.model.user import OnboardingRequest, User
from src.service.user_service import UserService

router = APIRouter()

@router.post("/onboarding", status_code=201, response_model=User)
def onboard(body: OnboardingRequest):
    try:
        return UserService().onboard(body)
    except psycopg.errors.UniqueViolation:
        raise HTTPException(409, "email already registered")
    except psycopg.errors.ForeignKeyViolation:
        raise HTTPException(422, "unknown bank or card id")
    except ValueError as e:
        raise HTTPException(422, str(e))
