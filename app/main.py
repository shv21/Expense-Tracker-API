import logging
from contextlib import asynccontextmanager
from datetime import date
from typing import Optional, List
from fastapi import FastAPI, HTTPException, Query, status, Response, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response as PlainResponse

from app.config import initialize_csv_file, CORS_ORIGINS
from app.models import (
    ExpenseCreate,
    ExpenseUpdate,
    ExpenseResponse,
    ExpenseListResponse,
    MonthlyReportItem,
    CategoryReportItem,
    StatisticsResponse,
    MessageResponse,
)
from app.services import expense_service
from app.analytics import (
    calculate_statistics,
    calculate_monthly_report,
    calculate_category_report,
)


class _SuppressProbeNoise(logging.Filter):
    """Hide harmless 404 log lines from external tools probing /v1/models."""

    def filter(self, record: logging.LogRecord) -> bool:
        args = getattr(record, "args", ())
        for arg in args:
            if isinstance(arg, str) and (arg == "/v1/models" or arg.startswith("/v1/models?")):
                return False
        return True


logging.getLogger("uvicorn.access").addFilter(_SuppressProbeNoise())


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: ensure CSV file is initialized safely
    initialize_csv_file()
    yield
    # Shutdown logic if needed


app = FastAPI(
    title="Expense Tracker API",
    description="Production-ready REST API for tracking, filtering, and analyzing personal expenses.",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# Enable CORS for local development and production frontends
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS + ["*"],  # Permits local Vite dev server
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Global Exception Handler to sanitize unexpected internal errors
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    # Avoid leaking internal filesystem paths or stack traces
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "An internal server error occurred while processing your request."},
    )


# --- Root & Health Check ---
@app.get("/", tags=["System"])
def root():
    """API landing endpoint so the base URL does not return 404."""
    return {
        "message": "Expense Tracker API is running",
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health", tags=["System"])
def health_check():
    """Health check endpoint to verify backend status."""
    return {"status": "ok", "service": "Expense Tracker API", "version": "1.0.0"}


# --- Expense CRUD Endpoints ---

@app.post(
    "/expenses",
    response_model=ExpenseResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Expenses"],
    summary="Create a new expense",
)
def create_expense(expense_in: ExpenseCreate):
    """
    Create a new expense record:
    - **title**: Non-empty title
    - **amount**: Positive number (> 0)
    - **category**: Non-empty category
    - **date**: Date in YYYY-MM-DD format
    - **notes**: Optional notes
    """
    try:
        created = expense_service.create(expense_in)
        return created
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to record expense. Please check your storage.",
        )


@app.get(
    "/expenses",
    response_model=ExpenseListResponse,
    tags=["Expenses"],
    summary="List expenses with filtering, sorting, and pagination",
)
def list_expenses(
    category: Optional[str] = Query(None, description="Filter by category (case-insensitive)"),
    start_date: Optional[date] = Query(None, description="Start date (YYYY-MM-DD) inclusive"),
    end_date: Optional[date] = Query(None, description="End date (YYYY-MM-DD) inclusive"),
    search: Optional[str] = Query(None, description="Search term in title or notes"),
    sort_by: str = Query("date", description="Field to sort by: 'date', 'amount', 'id', 'title', 'category'"),
    sort_order: str = Query("desc", description="Sort direction: 'asc' or 'desc'"),
    page: int = Query(1, ge=1, description="Page number (1-indexed)"),
    page_size: int = Query(10, ge=1, le=500, description="Items per page"),
    skip: Optional[int] = Query(None, ge=0, description="Alternative skip offset"),
    limit: Optional[int] = Query(None, ge=1, description="Alternative limit size"),
):
    """Retrieve expenses with full pagination, category filtering, search, and date-range limits."""
    return expense_service.get_all(
        category=category,
        start_date=start_date,
        end_date=end_date,
        search=search,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
        skip=skip,
        limit=limit,
    )


@app.get(
    "/expenses/{expense_id}",
    response_model=ExpenseResponse,
    tags=["Expenses"],
    summary="Get single expense by ID",
)
def get_expense(expense_id: int):
    """Fetch details of a specific expense record."""
    expense = expense_service.get_by_id(expense_id)
    if not expense:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Expense with ID {expense_id} not found.",
        )
    return expense


@app.put(
    "/expenses/{expense_id}",
    response_model=ExpenseResponse,
    tags=["Expenses"],
    summary="Update an existing expense",
)
def update_expense(expense_id: int, expense_update: ExpenseUpdate):
    """Update fields on an existing expense record."""
    updated = expense_service.update(expense_id, expense_update)
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Expense with ID {expense_id} not found.",
        )
    return updated


@app.delete(
    "/expenses/{expense_id}",
    response_model=MessageResponse,
    tags=["Expenses"],
    summary="Delete an expense",
)
def delete_expense(expense_id: int):
    """Delete an expense record by its ID."""
    success = expense_service.delete(expense_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Expense with ID {expense_id} not found.",
        )
    return MessageResponse(message=f"Expense {expense_id} deleted successfully.", success=True)


# --- Analytics & Reports Endpoints ---

@app.get(
    "/reports/monthly",
    response_model=List[MonthlyReportItem],
    tags=["Analytics"],
    summary="Monthly expense totals and counts",
)
def get_monthly_report(
    category: Optional[str] = Query(None, description="Optional category filter"),
    start_date: Optional[date] = Query(None, description="Optional start date"),
    end_date: Optional[date] = Query(None, description="Optional end date"),
):
    """Returns monthly spending totals, counts, and averages grouped by year-month."""
    records = expense_service.get_records_for_analytics(category, start_date, end_date)
    return calculate_monthly_report(records)


@app.get(
    "/reports/category",
    response_model=List[CategoryReportItem],
    tags=["Analytics"],
    summary="Category-wise expense breakdown",
)
def get_category_report(
    start_date: Optional[date] = Query(None, description="Optional start date"),
    end_date: Optional[date] = Query(None, description="Optional end date"),
):
    """Returns category-wise totals, spending percentages, and item counts."""
    records = expense_service.get_records_for_analytics(None, start_date, end_date)
    return calculate_category_report(records)


@app.get(
    "/reports/statistics",
    response_model=StatisticsResponse,
    tags=["Analytics"],
    summary="Overall expense statistics and metrics",
)
def get_statistics(
    category: Optional[str] = Query(None, description="Optional category filter"),
    start_date: Optional[date] = Query(None, description="Optional start date"),
    end_date: Optional[date] = Query(None, description="Optional end date"),
):
    """
    Returns summary metrics:
    - **total_spending**: Total sum of expenses.
    - **expense_count**: Number of expense records.
    - **average_expense**: Mean amount spent per transaction.
    - **highest_expense**: Transaction with the maximum amount and its details.
    - **average_daily_spending**: Total spending divided by active spending days.
    """
    records = expense_service.get_records_for_analytics(category, start_date, end_date)
    return calculate_statistics(records)


@app.get(
    "/reports/export",
    tags=["Analytics"],
    summary="Download expenses as CSV report",
)
def export_expenses_csv(
    category: Optional[str] = Query(None, description="Optional category filter"),
    start_date: Optional[date] = Query(None, description="Optional start date"),
    end_date: Optional[date] = Query(None, description="Optional end date"),
):
    """Generates and streams a downloadable CSV report of expenses."""
    csv_content = expense_service.export_csv(category, start_date, end_date)
    return PlainResponse(
        content=csv_content,
        media_type="text/csv",
        headers={
            "Content-Disposition": 'attachment; filename="expenses_export.csv"',
            "Content-Type": "text/csv; charset=utf-8",
        },
    )
