
from fastapi import FastAPI
from app.models import ExpenseCreate
from app.services import save_expense

app = FastAPI(title="Expense Tracker API")


@app.get("/")
def home():
    return {"message": "Expense Tracker is running"}


@app.post("/expenses")
def create_expenses(expense: ExpenseCreate):
    return {
        "message": "Expense received",
        "expense": expense
    }

