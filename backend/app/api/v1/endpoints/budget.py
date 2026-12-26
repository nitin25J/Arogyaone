"""Workspace-scoped budget planning and planned expenses CRUD endpoints."""

from fastapi import APIRouter, Depends, Path, status
from sqlalchemy.orm import Session

from app.core.workspace_auth import require_workspace
from app.db.dependencies import get_db
from app.models import Workspace
from app.schemas.workspace import (
    BudgetSummaryResponse,
    BudgetUpdateRequest,
    ExpenseDeleteResponse,
    PlannedExpenseCreateRequest,
    PlannedExpenseListResponse,
    PlannedExpenseOut,
    PlannedExpenseUpdateRequest,
)
from app.services.budget_service import (
    create_expense,
    delete_expense,
    get_budget_summary,
    list_expenses,
    update_expense,
    upsert_budget_plan,
)


router = APIRouter()


@router.get(
    "",
    response_model=BudgetSummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get computed workspace budget summary",
    description=(
        "Computes budget limit (custom override or preference range upper bound), "
        "allocated total, un-clamped remaining balance, overrun status, and saved expenses."
    ),
)
def read_budget_summary(
    workspace: Workspace = Depends(require_workspace),
    db: Session = Depends(get_db),
) -> BudgetSummaryResponse:
    """Retrieve the computed budget summary for the verified workspace."""
    return get_budget_summary(db, workspace)


@router.put(
    "",
    response_model=BudgetSummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Create, update, or clear a custom workspace budget limit",
    description=(
        "Sets an explicit custom budget limit override, or clears it by sending "
        "budget_limit=null so the budget reverts to saved preferences."
    ),
)
def save_custom_budget(
    payload: BudgetUpdateRequest,
    workspace: Workspace = Depends(require_workspace),
    db: Session = Depends(get_db),
) -> BudgetSummaryResponse:
    """Upsert or clear the custom budget limit override for the verified workspace."""
    return upsert_budget_plan(db, workspace, payload)


@router.get(
    "/expenses",
    response_model=PlannedExpenseListResponse,
    status_code=status.HTTP_200_OK,
    summary="List saved planned expenses",
    description="Returns all planned expenses for the active anonymous workspace.",
)
def read_planned_expenses(
    workspace: Workspace = Depends(require_workspace),
    db: Session = Depends(get_db),
) -> PlannedExpenseListResponse:
    """List planned expenses for the verified workspace."""
    return list_expenses(db, workspace)


@router.post(
    "/expenses",
    response_model=PlannedExpenseOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a planned expense",
    description="Persists a user-entered planned healthcare expense under the active workspace.",
)
def add_planned_expense(
    payload: PlannedExpenseCreateRequest,
    workspace: Workspace = Depends(require_workspace),
    db: Session = Depends(get_db),
) -> PlannedExpenseOut:
    """Create a planned expense in the verified workspace."""
    return create_expense(db, workspace, payload)


@router.patch(
    "/expenses/{expense_id}",
    response_model=PlannedExpenseOut,
    status_code=status.HTTP_200_OK,
    summary="Update a planned expense",
    description=(
        "Updates one or more fields of an existing planned expense scoped to the "
        "active workspace. Returns 404 for unknown or cross-workspace expense IDs."
    ),
)
def edit_planned_expense(
    payload: PlannedExpenseUpdateRequest,
    expense_id: str = Path(..., min_length=1, max_length=64),
    workspace: Workspace = Depends(require_workspace),
    db: Session = Depends(get_db),
) -> PlannedExpenseOut:
    """Partially update a planned expense in the verified workspace."""
    return update_expense(db, workspace, expense_id, payload)


@router.delete(
    "/expenses/{expense_id}",
    response_model=ExpenseDeleteResponse,
    status_code=status.HTTP_200_OK,
    summary="Delete a planned expense",
    description=(
        "Deletes a planned expense scoped to the active workspace. "
        "Returns 404 for unknown or cross-workspace expense IDs."
    ),
)
def remove_planned_expense(
    expense_id: str = Path(..., min_length=1, max_length=64),
    workspace: Workspace = Depends(require_workspace),
    db: Session = Depends(get_db),
) -> ExpenseDeleteResponse:
    """Delete a planned expense from the verified workspace."""
    return delete_expense(db, workspace, expense_id)
