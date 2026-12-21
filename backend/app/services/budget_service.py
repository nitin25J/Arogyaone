"""Service layer for Decimal-accurate workspace budgets and planned expenses CRUD."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
import uuid

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.models import BudgetPlan, PlannedExpense, Workspace, WorkspacePreference
from app.schemas.workspace import (
    BudgetSummaryResponse,
    BudgetUpdateRequest,
    ExpenseDeleteResponse,
    PlannedExpenseCreateRequest,
    PlannedExpenseListResponse,
    PlannedExpenseOut,
    PlannedExpenseUpdateRequest,
)


BUDGET_DISCLAIMER = (
    "Planned expenses and budget limits are personal planning estimates entered by the user. "
    "They are not hospital quotations, verified clinical prices, or insurance approvals."
)


def _quantize(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _to_expense_out(exp: PlannedExpense) -> PlannedExpenseOut:
    return PlannedExpenseOut(
        expense_id=exp.expense_id,
        description=exp.description,
        amount=float(_quantize(Decimal(str(exp.amount)))),
        currency=exp.currency,
        category=exp.category,
        budget_id=exp.budget_id,
        created_at=_ensure_utc(exp.created_at),
        updated_at=_ensure_utc(exp.updated_at),
    )


def _aggregate_expenses_by_currency(
    expenses: list[PlannedExpense],
) -> tuple[dict[str, Decimal], str]:
    totals: dict[str, Decimal] = {}
    for exp in expenses:
        curr = exp.currency.strip().upper()
        amt = _quantize(Decimal(str(exp.amount)))
        totals[curr] = totals.get(curr, Decimal("0.00")) + amt
    if not totals:
        return {}, "empty"
    if len(totals) == 1:
        return totals, "single_currency"
    return totals, "mixed_currencies"


def _resolve_effective_budget(
    pref: WorkspacePreference | None,
    plan: BudgetPlan | None,
) -> tuple[Decimal | None, str | None, str, str | None]:
    """Derive active budget limit from a single source of truth without inventing defaults."""
    if plan is not None and plan.budget_limit is not None:
        return (
            _quantize(Decimal(str(plan.budget_limit))),
            plan.currency,
            "custom_budget_plan",
            plan.budget_context or (pref.budget_applies_to if pref else None),
        )
    if pref is not None:
        if pref.budget_max is not None:
            return (
                _quantize(Decimal(str(pref.budget_max))),
                pref.budget_currency,
                "preference_range_upper",
                pref.budget_applies_to,
            )
        if pref.budget_min is not None:
            return (
                None,
                pref.budget_currency,
                "open_ended_preference",
                pref.budget_applies_to,
            )
    return None, (plan.currency if plan else None), "not_configured", (pref.budget_applies_to if pref else None)


def get_budget_summary(db: Session, workspace: Workspace) -> BudgetSummaryResponse:
    """Compute Decimal-accurate budget allocation, remaining balance, and overrun status."""
    pref = db.execute(
        select(WorkspacePreference).where(
            WorkspacePreference.workspace_id == workspace.workspace_id
        )
    ).scalar_one_or_none()
    plan = db.execute(
        select(BudgetPlan).where(BudgetPlan.workspace_id == workspace.workspace_id)
    ).scalar_one_or_none()
    expenses = list(
        db.execute(
            select(PlannedExpense)
            .where(PlannedExpense.workspace_id == workspace.workspace_id)
            .order_by(desc(PlannedExpense.created_at), desc(PlannedExpense.expense_id))
        )
        .scalars()
        .all()
    )

    eff_limit, eff_currency, budget_source, budget_context = _resolve_effective_budget(pref, plan)
    totals_by_curr, curr_status = _aggregate_expenses_by_currency(expenses)
    totals_float = {k: float(_quantize(v)) for k, v in sorted(totals_by_curr.items())}

    # Ensure currency compatibility before computing scalar allocated / remaining amounts
    currencies_match_budget = True
    if curr_status == "mixed_currencies":
        currencies_match_budget = False
    elif curr_status == "single_currency" and eff_currency is not None:
        only_curr = next(iter(totals_by_curr.keys()))
        if only_curr != eff_currency:
            currencies_match_budget = False
            curr_status = "mixed_currencies"

    allocated_dec: Decimal | None = None
    if curr_status == "empty":
        allocated_dec = Decimal("0.00")
    elif curr_status == "single_currency" and currencies_match_budget:
        allocated_dec = _quantize(next(iter(totals_by_curr.values())))

    remaining_dec: Decimal | None = None
    is_over_budget: bool | None = None
    over_budget_dec: Decimal | None = None
    utilization_pct: float | None = None

    if eff_limit is not None and allocated_dec is not None:
        remaining_dec = _quantize(eff_limit - allocated_dec)
        is_over_budget = remaining_dec < Decimal("0.00")
        over_budget_dec = _quantize(abs(remaining_dec)) if is_over_budget else Decimal("0.00")
        if eff_limit > Decimal("0.00"):
            utilization_pct = float(
                ((allocated_dec / eff_limit) * Decimal("100")).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                )
            )

    display_currency = eff_currency
    if display_currency is None and curr_status == "single_currency":
        display_currency = next(iter(totals_by_curr.keys()))

    timestamps = [
        _ensure_utc(dt)
        for dt in (
            plan.updated_at if plan else None,
            pref.updated_at if pref else None,
            *(e.updated_at for e in expenses),
        )
        if dt is not None
    ]
    latest_updated = max(timestamps) if timestamps else None

    return BudgetSummaryResponse(
        budget_id=plan.budget_id if plan else None,
        budget_limit=float(eff_limit) if eff_limit is not None else None,
        budget_currency=display_currency,
        budget_source=budget_source,  # type: ignore[arg-type]
        budget_preference_label=pref.budget_preference_label if pref else None,
        budget_min=float(_quantize(Decimal(str(pref.budget_min)))) if pref and pref.budget_min is not None else None,
        budget_max=float(_quantize(Decimal(str(pref.budget_max)))) if pref and pref.budget_max is not None else None,
        budget_context=budget_context,
        allocated_amount=float(allocated_dec) if allocated_dec is not None else None,
        allocated_totals_by_currency=totals_float,
        currency_status=curr_status,  # type: ignore[arg-type]
        remaining_amount=float(remaining_dec) if remaining_dec is not None else None,
        is_over_budget=is_over_budget,
        over_budget_amount=float(over_budget_dec) if over_budget_dec is not None else None,
        utilization_pct=utilization_pct,
        expenses_count=len(expenses),
        expenses=[_to_expense_out(e) for e in expenses],
        updated_at=latest_updated,
        disclaimer=BUDGET_DISCLAIMER,
    )


def upsert_budget_plan(
    db: Session,
    workspace: Workspace,
    payload: BudgetUpdateRequest,
) -> BudgetSummaryResponse:
    """Create, update, or clear (budget_limit=null) an explicit workspace budget override."""
    now = datetime.now(timezone.utc)
    plan = db.execute(
        select(BudgetPlan).where(BudgetPlan.workspace_id == workspace.workspace_id)
    ).scalar_one_or_none()
    quantized_limit = _quantize(payload.budget_limit) if payload.budget_limit is not None else None

    if plan is None:
        plan = BudgetPlan(
            budget_id=f"bgt_{uuid.uuid4().hex}",
            workspace_id=workspace.workspace_id,
            budget_limit=quantized_limit,
            currency=payload.currency,
            budget_context=payload.budget_context,
            created_at=now,
            updated_at=now,
        )
        db.add(plan)
    else:
        plan.budget_limit = quantized_limit
        plan.currency = payload.currency
        plan.budget_context = payload.budget_context
        plan.updated_at = now

    workspace.updated_at = now
    db.commit()
    return get_budget_summary(db, workspace)


def list_expenses(db: Session, workspace: Workspace) -> PlannedExpenseListResponse:
    """List all planned expenses strictly scoped to the verified workspace."""
    expenses = list(
        db.execute(
            select(PlannedExpense)
            .where(PlannedExpense.workspace_id == workspace.workspace_id)
            .order_by(desc(PlannedExpense.created_at), desc(PlannedExpense.expense_id))
        )
        .scalars()
        .all()
    )
    totals_by_curr, curr_status = _aggregate_expenses_by_currency(expenses)
    totals_float = {k: float(_quantize(v)) for k, v in sorted(totals_by_curr.items())}
    allocated = (
        0.0
        if curr_status == "empty"
        else float(_quantize(next(iter(totals_by_curr.values()))))
        if curr_status == "single_currency"
        else None
    )
    return PlannedExpenseListResponse(
        items=[_to_expense_out(e) for e in expenses],
        total_count=len(expenses),
        currency_status=curr_status,  # type: ignore[arg-type]
        allocated_amount=allocated,
        allocated_totals_by_currency=totals_float,
    )


def create_expense(
    db: Session,
    workspace: Workspace,
    payload: PlannedExpenseCreateRequest,
) -> PlannedExpenseOut:
    """Persist a new planned expense linked to the verified workspace."""
    plan = db.execute(
        select(BudgetPlan).where(BudgetPlan.workspace_id == workspace.workspace_id)
    ).scalar_one_or_none()
    now = datetime.now(timezone.utc)
    expense = PlannedExpense(
        expense_id=f"exp_{uuid.uuid4().hex}",
        workspace_id=workspace.workspace_id,
        budget_id=plan.budget_id if plan else None,
        description=payload.description,
        amount=_quantize(payload.amount),
        currency=payload.currency,
        category=payload.category,
        created_at=now,
        updated_at=now,
    )
    db.add(expense)
    workspace.updated_at = now
    db.commit()
    db.refresh(expense)
    return _to_expense_out(expense)


def update_expense(
    db: Session,
    workspace: Workspace,
    expense_id: str,
    payload: PlannedExpenseUpdateRequest,
) -> PlannedExpenseOut:
    """Update a planned expense strictly within the verified workspace (404 otherwise)."""
    expense = db.execute(
        select(PlannedExpense).where(
            PlannedExpense.expense_id == expense_id,
            PlannedExpense.workspace_id == workspace.workspace_id,
        )
    ).scalar_one_or_none()
    if expense is None:
        raise AppException(
            status_code=404,
            code="RESOURCE_NOT_FOUND",
            message=f"Planned expense '{expense_id}' was not found.",
        )

    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        raise AppException(
            status_code=422,
            code="VALIDATION_ERROR",
            message="Provide at least one field to update.",
        )

    if "description" in updates and updates["description"] is not None:
        expense.description = updates["description"]
    if "amount" in updates and updates["amount"] is not None:
        expense.amount = _quantize(updates["amount"])
    if "currency" in updates and updates["currency"] is not None:
        expense.currency = updates["currency"]
    if "category" in updates and updates["category"] is not None:
        expense.category = updates["category"]

    now = datetime.now(timezone.utc)
    expense.updated_at = now
    workspace.updated_at = now
    db.commit()
    db.refresh(expense)
    return _to_expense_out(expense)


def delete_expense(
    db: Session,
    workspace: Workspace,
    expense_id: str,
) -> ExpenseDeleteResponse:
    """Delete a planned expense strictly within the verified workspace (404 otherwise)."""
    expense = db.execute(
        select(PlannedExpense).where(
            PlannedExpense.expense_id == expense_id,
            PlannedExpense.workspace_id == workspace.workspace_id,
        )
    ).scalar_one_or_none()
    if expense is None:
        raise AppException(
            status_code=404,
            code="RESOURCE_NOT_FOUND",
            message=f"Planned expense '{expense_id}' was not found.",
        )

    db.delete(expense)
    workspace.updated_at = datetime.now(timezone.utc)
    db.commit()
    return ExpenseDeleteResponse(deleted=True, expense_id=expense_id)
