"""Reusable dialect-aware search, pg_trgm fuzzy matching, and relevance ranking."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import ColumnElement, case, func, literal, or_, text
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.utils.search import escape_like


@dataclass(frozen=True)
class SearchQueryPlan:
    """Compiled SQLAlchemy filter predicate and numeric relevance expression."""

    cleaned_query: str
    where_clause: ColumnElement[bool]
    relevance_expr: ColumnElement[float]
    used_fuzzy: bool


def normalize_search_query(q: str | None) -> str | None:
    """Normalize whitespace in user search input; return None for empty queries."""
    if q is None:
        return None
    collapsed = " ".join(q.split())
    return collapsed if collapsed else None


def is_postgres_session(db: Session) -> bool:
    """Return True when the active SQLAlchemy session is bound to PostgreSQL."""
    bind = db.get_bind()
    return bind is not None and bind.dialect.name == "postgresql"


def configure_pg_trgm_thresholds(
    db: Session,
    *,
    settings: Settings | None = None,
) -> None:
    """Scope pg_trgm similarity thresholds to the current PostgreSQL transaction."""
    cfg = settings or get_settings()
    sim = float(cfg.search_similarity_threshold)
    word_sim = float(cfg.search_word_similarity_threshold)
    db.execute(text(f"SET LOCAL pg_trgm.similarity_threshold = {sim}"))
    db.execute(text(f"SET LOCAL pg_trgm.word_similarity_threshold = {word_sim}"))


def _pg_trgm_score(col: ColumnElement[str], query: str) -> ColumnElement[float]:
    return func.greatest(
        func.extensions.similarity(col, query),
        func.extensions.word_similarity(query, col),
    )


def _pg_trgm_match(col: ColumnElement[str], query: str) -> ColumnElement[bool]:
    return or_(
        col.op("OPERATOR(extensions.%)")(query),
        col.op("OPERATOR(extensions.%>)")(query),
    )


def build_search_plan(
    db: Session,
    *,
    query: str,
    primary_col: ColumnElement[str],
    secondary_cols: Sequence[ColumnElement[str]] = (),
    primary_fuzzy: bool = True,
    secondary_fuzzy_cols: Sequence[ColumnElement[str]] = (),
    settings: Settings | None = None,
) -> SearchQueryPlan:
    """Build a 4-tier (exact > prefix > substring > fuzzy) SQLAlchemy search plan."""
    cfg = settings or get_settings()
    q_lower = query.lower()
    escaped = escape_like(query)
    prefix_pattern = f"{escaped}%"
    substr_pattern = f"%{escaped}%"

    exact_primary = func.lower(primary_col) == q_lower
    prefix_primary = primary_col.ilike(prefix_pattern, escape="\\")
    substr_primary = primary_col.ilike(substr_pattern, escape="\\")

    secondary_exact_conds = [func.lower(col) == q_lower for col in secondary_cols]
    secondary_substr_conds = [col.ilike(substr_pattern, escape="\\") for col in secondary_cols]

    use_fuzzy = len(query) >= cfg.search_min_fuzzy_query_length and is_postgres_session(db)
    fuzzy_where_conds: list[ColumnElement[bool]] = []
    fuzzy_rank_cases: list[tuple[ColumnElement[bool], ColumnElement[float]]] = []

    if use_fuzzy:
        configure_pg_trgm_thresholds(db, settings=cfg)
        if primary_fuzzy:
            p_match = _pg_trgm_match(primary_col, query)
            fuzzy_where_conds.append(p_match)
            fuzzy_rank_cases.append(
                (p_match, literal(10.0) + literal(10.0) * _pg_trgm_score(primary_col, query))
            )
        for s_col in secondary_fuzzy_cols:
            s_match = _pg_trgm_match(s_col, query)
            fuzzy_where_conds.append(s_match)
            fuzzy_rank_cases.append(
                (s_match, literal(5.0) + literal(5.0) * _pg_trgm_score(s_col, query))
            )

    where_parts: list[ColumnElement[bool]] = [substr_primary, *secondary_substr_conds, *fuzzy_where_conds]
    where_clause = or_(*where_parts)

    rank_cases: list[tuple[ColumnElement[bool], ColumnElement[float] | float]] = [
        (exact_primary, 100.0),
        (prefix_primary, 80.0),
        (substr_primary, 60.0),
    ]
    if secondary_exact_conds:
        rank_cases.append((or_(*secondary_exact_conds), 50.0))
    if secondary_substr_conds:
        rank_cases.append((or_(*secondary_substr_conds), 30.0))
    rank_cases.extend(fuzzy_rank_cases)

    relevance_expr = case(*rank_cases, else_=0.0)
    return SearchQueryPlan(
        cleaned_query=query,
        where_clause=where_clause,
        relevance_expr=relevance_expr,
        used_fuzzy=use_fuzzy,
    )


def classify_match_type(score: float) -> str:
    """Map numeric relevance tier back to a readable match classification."""
    if score >= 100.0:
        return "exact"
    if score >= 80.0:
        return "prefix"
    if score >= 30.0:
        return "substring"
    return "fuzzy"
