from fastapi import FastAPI
from src.controller import CardController

app = FastAPI(title="CreditCardRec API")
app.include_router(CardController.router)
