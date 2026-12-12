from typing import List
from fastapi import APIRouter
from src.model.card import Bank, Card
from src.repository.bank_repository import BankRepository
from src.repository.card_repository import CardRepository
from src.service.bank_service import BankService
from src.service.card_service import CardService

router = APIRouter()

@router.get("/banks", response_model=List[Bank])
def get_banks():
    return BankService(BankRepository()).get_all_banks()

@router.get("/cards", response_model=List[Card])
def get_cards():
    return CardService(CardRepository()).get_all_cards()
