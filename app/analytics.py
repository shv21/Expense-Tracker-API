from datetime import datetime, date
from typing import List, Dict, Any, Optional
import pandas as pd
import numpy as np

from app.models import (
    MonthlyReportItem,
    CategoryReportItem,
    HighestExpenseDetail,
    StatisticsResponse,
)


def _records_to_dataframe(records: List[Dict[str, Any]]) -> pd.DataFrame:
    """Helper to convert records into a typed Pandas DataFrame."""
    if not records:
        return pd.DataFrame(columns=["id", "title", "amount", "category", "date", "notes"])

    df = pd.DataFrame(records)
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce").fillna(0.0)
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["date"])
    return df


def calculate_statistics(records: List[Dict[str, Any]]) -> StatisticsResponse:
    """
    Calculate summary statistics using Pandas and NumPy.
    Gracefully handles empty datasets.

    Definitions:
      - Average transaction amount: Mean spending across all individual transactions.
      - Average daily spending: Total spending divided by the number of active spending days.
    """
    if not records:
        return StatisticsResponse(
            total_spending=0.0,
            expense_count=0,
            average_expense=0.0,
            highest_expense=None,
            average_daily_spending=0.0,
            first_expense_date=None,
            last_expense_date=None,
            active_days_count=0,
        )

    df = _records_to_dataframe(records)
    if df.empty:
        return StatisticsResponse(
            total_spending=0.0,
            expense_count=0,
            average_expense=0.0,
            highest_expense=None,
            average_daily_spending=0.0,
            first_expense_date=None,
            last_expense_date=None,
            active_days_count=0,
        )

    amounts = df["amount"].to_numpy()
    total_spending = float(np.sum(amounts))
    expense_count = int(len(df))
    average_expense = float(np.mean(amounts))

    # Highest expense details
    highest_idx = df["amount"].idxmax()
    highest_row = df.loc[highest_idx]
    highest_date = highest_row["date"]
    if isinstance(highest_date, pd.Timestamp):
        highest_date_val = highest_date.date()
    else:
        highest_date_val = datetime.strptime(str(highest_date)[:10], "%Y-%m-%d").date()

    highest_expense = HighestExpenseDetail(
        id=int(highest_row["id"]),
        title=str(highest_row["title"]),
        amount=round(float(highest_row["amount"]), 2),
        category=str(highest_row["category"]),
        date=highest_date_val,
        notes=str(highest_row.get("notes", "") or ""),
    )

    # Active days and daily average
    unique_dates = df["date"].dt.date.unique()
    active_days_count = len(unique_dates)
    average_daily_spending = float(total_spending / max(1, active_days_count))

    min_date = df["date"].min().date()
    max_date = df["date"].max().date()

    return StatisticsResponse(
        total_spending=round(total_spending, 2),
        expense_count=expense_count,
        average_expense=round(average_expense, 2),
        highest_expense=highest_expense,
        average_daily_spending=round(average_daily_spending, 2),
        first_expense_date=min_date,
        last_expense_date=max_date,
        active_days_count=active_days_count,
    )


def calculate_monthly_report(records: List[Dict[str, Any]]) -> List[MonthlyReportItem]:
    """
    Calculate monthly expense totals, counts, and averages grouped by month.
    Ordered chronologically.
    """
    if not records:
        return []

    df = _records_to_dataframe(records)
    if df.empty:
        return []

    df["year_month"] = df["date"].dt.strftime("%Y-%m")
    grouped = df.groupby("year_month").agg(
        total_amount=("amount", "sum"),
        count=("amount", "count"),
        average_amount=("amount", "mean"),
    ).reset_index()

    # Sort chronologically by year_month
    grouped = grouped.sort_values(by="year_month")

    report: List[MonthlyReportItem] = []
    for _, row in grouped.iterrows():
        ym_str = str(row["year_month"])
        dt = datetime.strptime(ym_str, "%Y-%m")
        month_name = dt.strftime("%b %Y")

        report.append(
            MonthlyReportItem(
                month=ym_str,
                month_name=month_name,
                total_amount=round(float(row["total_amount"]), 2),
                count=int(row["count"]),
                average_amount=round(float(row["average_amount"]), 2),
            )
        )

    return report


def calculate_category_report(records: List[Dict[str, Any]]) -> List[CategoryReportItem]:
    """
    Calculate category-wise expense totals, percentage of overall spending, and counts.
    Sorted descending by total expenditure.
    """
    if not records:
        return []

    df = _records_to_dataframe(records)
    if df.empty:
        return []

    total_sum = float(np.sum(df["amount"].to_numpy()))
    if total_sum <= 0:
        return []

    grouped = df.groupby("category").agg(
        total_amount=("amount", "sum"),
        count=("amount", "count"),
    ).reset_index()

    grouped["percentage"] = (grouped["total_amount"] / total_sum) * 100.0
    grouped = grouped.sort_values(by="total_amount", ascending=False)

    report: List[CategoryReportItem] = []
    for _, row in grouped.iterrows():
        report.append(
            CategoryReportItem(
                category=str(row["category"]),
                total_amount=round(float(row["total_amount"]), 2),
                percentage=round(float(row["percentage"]), 2),
                count=int(row["count"]),
            )
        )

    return report
