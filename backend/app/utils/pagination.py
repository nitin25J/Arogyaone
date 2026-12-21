"""Shared pagination math helper."""

import math

from app.schemas.common import PaginationMeta


def build_pagination_meta(page: int, page_size: int, total_items: int) -> PaginationMeta:
    """Compute pagination metadata dynamically from total_items."""
    total_pages = math.ceil(total_items / page_size) if total_items > 0 else 0
    return PaginationMeta(
        page=page,
        page_size=page_size,
        total_items=total_items,
        total_pages=total_pages,
        has_next=page < total_pages,
        has_prev=page > 1 and total_pages > 0,
    )
