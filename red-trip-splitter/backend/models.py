from typing import List, Literal, Optional
from pydantic import BaseModel, Field, field_validator


EXPENSE_CATEGORIES = (
    "Accommodation",
    "Food",
    "Transport",
    "Activities",
    "Shopping",
    "Other",
)

CategoryType = Literal[
    "Accommodation",
    "Food",
    "Transport",
    "Activities",
    "Shopping",
    "Other",
]

SplitType = Literal["equal_all", "equal_selected"]


class TripCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    destination: str = Field(..., min_length=1, max_length=120)
    start_date: str = Field(..., min_length=1)
    end_date: str = Field(..., min_length=1)
    members: List[str] = Field(default_factory=list)

    @field_validator("name", "destination", "start_date", "end_date")
    @classmethod
    def strip_non_empty(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Field cannot be empty or whitespace")
        return cleaned

    @field_validator("members")
    @classmethod
    def clean_members(cls, members: List[str]) -> List[str]:
        seen = set()
        cleaned: List[str] = []
        for m in members:
            name = m.strip()
            if not name:
                continue
            key = name.lower()
            if key in seen:
                raise ValueError(f"Duplicate member name: '{name}'")
            seen.add(key)
            cleaned.append(name)
        return cleaned


class MemberAdd(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)

    @field_validator("name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Member name cannot be empty")
        return cleaned


class ExpenseCreate(BaseModel):
    description: str = Field(..., min_length=1, max_length=200)
    amount: float = Field(..., gt=0)
    paid_by: str = Field(..., min_length=1)
    category: CategoryType
    split_type: SplitType = "equal_all"
    participants: List[str] = Field(default_factory=list)
    date: Optional[str] = None

    @field_validator("description", "paid_by")
    @classmethod
    def strip_text(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Field cannot be empty")
        return cleaned

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, v: float) -> float:
        if v <= 0 or v > 10_000_000:
            raise ValueError("Amount must be greater than 0 and at most 10,000,000 INR")
        return round(v, 2)


class Expense(BaseModel):
    id: str
    description: str
    amount: float
    paid_by: str
    category: CategoryType
    split_type: SplitType
    participants: List[str]
    created_at: str
    date: Optional[str] = None


class SettlementPaymentRecord(BaseModel):
    id: str
    from_member: str
    to_member: str
    amount: float
    paid_at: str
    status: Literal["paid"] = "paid"


class Trip(BaseModel):
    id: str
    name: str
    destination: str
    start_date: str
    end_date: str
    status: str = "Active"
    members: List[str] = Field(default_factory=list)
    expenses: List[Expense] = Field(default_factory=list)
    settlement_payments: List[SettlementPaymentRecord] = Field(default_factory=list)
    created_at: str = ""


class MemberBalance(BaseModel):
    member: str
    total_paid: float
    total_share: float
    raw_balance: float
    settled_paid: float
    settled_received: float
    net_balance: float
    status: Literal["receives", "owes", "settled"]


class BalancesResponse(BaseModel):
    trip_id: str
    balances: List[MemberBalance]
    total_expenses: float
    balance_sum: float


class PendingSettlement(BaseModel):
    id: str
    from_member: str
    to_member: str
    amount: float
    status: Literal["pending"] = "pending"


class SettlementsResponse(BaseModel):
    trip_id: str
    pending: List[PendingSettlement]
    completed: List[SettlementPaymentRecord]
    total_pending_transactions: int
    total_completed_transactions: int
    is_fully_settled: bool
    algorithm: str = "exact_backtracking_memoized"


class InsightsResponse(BaseModel):
    trip_id: str
    total_expenditure: float
    expense_count: int
    category_breakdown: dict[str, float]
    member_spending: dict[str, float]
    member_personal_share: dict[str, float]
    highest_individual_expense: Optional[dict] = None
    highest_spending_member: Optional[dict] = None
    most_frequent_payer: Optional[dict] = None
