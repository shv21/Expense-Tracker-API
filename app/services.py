import io
import math
import csv
from datetime import date
from typing import Optional, List, Dict, Any

from app.models import (
    ExpenseCreate,
    ExpenseUpdate,
    ExpenseResponse,
    ExpenseListResponse,
)
from app.utils import (
    read_all_records,
    write_all_records,
    append_record,
    generate_next_id,
)
from app.config import CSV_COLUMNS


class ExpenseService:
    """Business logic service layer for Expense management."""

    def __init__(self):
        pass

    def create(self, expense_in: ExpenseCreate) -> ExpenseResponse:
        """Create a new expense, generate a unique ID, and persist it to CSV."""
        records = read_all_records()
        next_id = generate_next_id(records)

        new_record = {
            "id": next_id,
            "title": expense_in.title,
            "amount": expense_in.amount,
            "category": expense_in.category,
            "date": expense_in.date.isoformat(),
            "notes": expense_in.notes or "",
        }

        # Safe append
        append_record(new_record)

        return ExpenseResponse(**new_record)

    def get_by_id(self, expense_id: int) -> Optional[ExpenseResponse]:
        """Fetch a single expense by ID."""
        records = read_all_records()
        for r in records:
            if r["id"] == expense_id:
                return ExpenseResponse(**r)
        return None

    def get_all(
        self,
        category: Optional[str] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        search: Optional[str] = None,
        sort_by: str = "date",
        sort_order: str = "desc",
        page: int = 1,
        page_size: int = 10,
        skip: Optional[int] = None,
        limit: Optional[int] = None,
    ) -> ExpenseListResponse:
        """
        Retrieve expenses with optional filtering, sorting, and pagination.
        Supports both page/page_size and skip/limit pagination conventions.
        """
        records = read_all_records()

        # 1. Filtering
        filtered = records

        if category and category.strip():
            cat_lower = category.strip().lower()
            filtered = [r for r in filtered if r["category"].lower() == cat_lower]

        if start_date:
            s_date_str = start_date.isoformat()
            filtered = [r for r in filtered if r["date"] >= s_date_str]

        if end_date:
            e_date_str = end_date.isoformat()
            filtered = [r for r in filtered if r["date"] <= e_date_str]

        if search and search.strip():
            query = search.strip().lower()
            filtered = [
                r
                for r in filtered
                if query in r["title"].lower() or query in r.get("notes", "").lower()
            ]

        # 2. Sorting
        reverse = sort_order.lower() == "desc"
        valid_sort_keys = {"date", "amount", "id", "title", "category"}
        sort_key = sort_by if sort_by in valid_sort_keys else "date"

        if sort_key == "amount":
            filtered.sort(key=lambda x: x["amount"], reverse=reverse)
        elif sort_key == "id":
            filtered.sort(key=lambda x: x["id"], reverse=reverse)
        elif sort_key == "date":
            # For date ties, sort secondary by id
            filtered.sort(key=lambda x: (x["date"], x["id"]), reverse=reverse)
        else:
            filtered.sort(key=lambda x: x[sort_key].lower(), reverse=reverse)

        total_items = len(filtered)

        # 3. Pagination calculation
        if skip is not None and limit is not None:
            actual_skip = max(0, skip)
            actual_limit = max(1, limit)
            paged_records = filtered[actual_skip : actual_skip + actual_limit]
            effective_page = (actual_skip // actual_limit) + 1
            effective_page_size = actual_limit
        else:
            effective_page = max(1, page)
            effective_page_size = max(1, page_size)
            start_idx = (effective_page - 1) * effective_page_size
            end_idx = start_idx + effective_page_size
            paged_records = filtered[start_idx:end_idx]

        total_pages = math.ceil(total_items / effective_page_size) if total_items > 0 else 1

        items = [ExpenseResponse(**r) for r in paged_records]

        return ExpenseListResponse(
            items=items,
            total=total_items,
            page=effective_page,
            page_size=effective_page_size,
            total_pages=total_pages,
        )

    def update(self, expense_id: int, expense_update: ExpenseUpdate) -> Optional[ExpenseResponse]:
        """Update an existing expense by ID."""
        records = read_all_records()
        target_idx = None

        for idx, r in enumerate(records):
            if r["id"] == expense_id:
                target_idx = idx
                break

        if target_idx is None:
            return None

        current = records[target_idx]

        if expense_update.title is not None:
            current["title"] = expense_update.title
        if expense_update.amount is not None:
            current["amount"] = expense_update.amount
        if expense_update.category is not None:
            current["category"] = expense_update.category
        if expense_update.date is not None:
            current["date"] = expense_update.date.isoformat()
        if expense_update.notes is not None:
            current["notes"] = expense_update.notes

        records[target_idx] = current
        write_all_records(records)

        return ExpenseResponse(**current)

    def delete(self, expense_id: int) -> bool:
        """Delete an expense by ID."""
        records = read_all_records()
        initial_len = len(records)
        records = [r for r in records if r["id"] != expense_id]

        if len(records) == initial_len:
            return False

        write_all_records(records)
        return True

    def get_records_for_analytics(
        self,
        category: Optional[str] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> List[Dict[str, Any]]:
        """Retrieve records for analytics with optional filtering."""
        records = read_all_records()
        filtered = records

        if category and category.strip():
            cat_lower = category.strip().lower()
            filtered = [r for r in filtered if r["category"].lower() == cat_lower]

        if start_date:
            s_date_str = start_date.isoformat()
            filtered = [r for r in filtered if r["date"] >= s_date_str]

        if end_date:
            e_date_str = end_date.isoformat()
            filtered = [r for r in filtered if r["date"] <= e_date_str]

        return filtered

    def export_csv(
        self,
        category: Optional[str] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> str:
        """Export expenses as a formatted CSV string."""
        records = self.get_records_for_analytics(category, start_date, end_date)
        # Sort by date desc
        records.sort(key=lambda x: (x["date"], x["id"]), reverse=True)

        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for r in records:
            writer.writerow({
                "id": r["id"],
                "title": r["title"],
                "amount": f"{r['amount']:.2f}",
                "category": r["category"],
                "date": r["date"],
                "notes": r.get("notes", "") or "",
            })
        return output.getvalue()


expense_service = ExpenseService()
