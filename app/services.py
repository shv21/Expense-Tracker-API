
import pandas as pd
from pathlib import Path

CSV_FILE = Path(__file__).parent.parent / "data" / "expenses.csv"


def save_expense(expense: dict) -> dict:
    # Create the data directory if it doesn't exist
    CSV_FILE.parent.mkdir(parents=True, exist_ok=True)

    # Convert the expense data into a DataFrame
    new_expense = pd.DataFrame([expense])

    # Add the header if the CSV is new; otherwise, append
    new_expense.to_csv(
        CSV_FILE,
        mode="a",
        header=not CSV_FILE.exists() or CSV_FILE.stat().st_size == 0,
        index=False
    )

    return expense
