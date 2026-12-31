<<<<<<< HEAD
from pydantic import BaseModel


class ExpenseCreate(BaseModel):
    title: str
    amount: float
    category: str
=======
import datetime as dt
from typing import Optional, List
from pydantic import BaseModel, Field, field_validator, ConfigDict


class ExpenseBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=200, description="Title of the expense")
    amount: float = Field(..., gt=0, description="Amount must be a positive number greater than 0")
    category: str = Field(..., min_length=1, max_length=100, description="Expense category")
    date: dt.date = Field(..., description="Date of the expense in YYYY-MM-DD format")
    notes: Optional[str] = Field(default="", max_length=1000, description="Optional descriptive notes")

    @field_validator("title")
    @classmethod
    def validate_title(cls, v: str) -> str:
        trimmed = v.strip()
        if not trimmed:
            raise ValueError("Expense title cannot be empty or whitespace only")
        return trimmed

    @field_validator("category")
    @classmethod
    def validate_category(cls, v: str) -> str:
        trimmed = v.strip()
        if not trimmed:
            raise ValueError("Category cannot be empty or whitespace only")
        return trimmed.title()

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("Amount must be strictly greater than 0")
        return round(float(v), 2)


class ExpenseCreate(ExpenseBase):
    """Payload for creating a new expense."""
    pass


class ExpenseUpdate(BaseModel):
    """Payload for updating an existing expense. All fields optional."""
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    amount: Optional[float] = Field(default=None, gt=0)
    category: Optional[str] = Field(default=None, min_length=1, max_length=100)
    date: Optional[dt.date] = None
    notes: Optional[str] = Field(default=None, max_length=1000)

    @field_validator("title")
    @classmethod
    def validate_title(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            trimmed = v.strip()
            if not trimmed:
                raise ValueError("Expense title cannot be empty or whitespace only")
            return trimmed
        return v

    @field_validator("category")
    @classmethod
    def validate_category(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            trimmed = v.strip()
            if not trimmed:
                raise ValueError("Category cannot be empty or whitespace only")
            return trimmed.title()
        return v

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, v: Optional[float]) -> Optional[float]:
        if v is not None:
            if v <= 0:
                raise ValueError("Amount must be strictly greater than 0")
            return round(float(v), 2)
        return v


class ExpenseResponse(ExpenseBase):
    """Response model representing a stored expense record."""
    id: int = Field(..., description="Unique auto-generated identifier")

    model_config = ConfigDict(from_attributes=True)


class ExpenseListResponse(BaseModel):
    """Paginated list of expenses."""
    items: List[ExpenseResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class MonthlyReportItem(BaseModel):
    month: str = Field(..., description="Month in YYYY-MM format")
    month_name: str = Field(..., description="Formatted month name e.g. Sep 2026")
    total_amount: float
    count: int
    average_amount: float


class CategoryReportItem(BaseModel):
    category: str
    total_amount: float
    percentage: float
    count: int


class HighestExpenseDetail(BaseModel):
    id: int
    title: str
    amount: float
    category: str
    date: dt.date
    notes: Optional[str] = ""


class StatisticsResponse(BaseModel):
    total_spending: float
    expense_count: int
    average_expense: float
    highest_expense: Optional[HighestExpenseDetail] = None
    average_daily_spending: float
    first_expense_date: Optional[dt.date] = None
    last_expense_date: Optional[dt.date] = None
    active_days_count: int = 0


class MessageResponse(BaseModel):
    message: str
    success: bool = True
>>>>>>> e561903acb5e83c7dda99c8fa42e4f671c103cc6
