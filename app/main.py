
from fastapi import FastAPI
from app.models import ExpenseCreate
from app.services import save_expense

app = FastAPI(title="Expense Tracker API")


@app.get("/")
def home():
    return {"message": "Expense Tracker is running"}


@app.post("/expenses")
def create_expense(expense: ExpenseCreate):
    saved_expense = save_expense(expense.model_dump())

    return {
        "message": "Expense saved successfully",
        "expense": saved_expense
    }
