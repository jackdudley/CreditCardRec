from fastapi import FastAPI
from src.controller import CardController, UserController

app = FastAPI(title="CreditCardRec API")
app.include_router(CardController.router)
app.include_router(UserController.router)
