"""Centralized API v1 router registration."""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    assistant,
    comparisons,
    cost_estimates,
    diagnostic_prices,
    facilities,
    medicines,
    metadata,
    navigation,
    procedure_prices,
    professionals,
    reports,
    search,
    services,
    sources,
)


api_router = APIRouter()

api_router.include_router(facilities.router, prefix="/facilities", tags=["Facilities"])
api_router.include_router(professionals.router, prefix="/professionals", tags=["Professionals"])
api_router.include_router(services.router, prefix="/services", tags=["Medical Services"])
api_router.include_router(
    diagnostic_prices.router,
    prefix="/diagnostic-prices",
    tags=["Diagnostic Prices"],
)
api_router.include_router(
    procedure_prices.router,
    prefix="/procedure-prices",
    tags=["Procedure Prices"],
)
api_router.include_router(medicines.router, prefix="/medicines", tags=["Medicines"])
api_router.include_router(sources.router, prefix="/sources", tags=["Sources"])
api_router.include_router(metadata.router, prefix="/meta", tags=["Metadata"])
api_router.include_router(search.router, prefix="/search", tags=["Search"])
api_router.include_router(
    cost_estimates.router,
    prefix="/cost-estimates",
    tags=["Cost Estimation"],
)
api_router.include_router(
    comparisons.router,
    prefix="/comparisons",
    tags=["Comparisons"],
)
api_router.include_router(
    navigation.router,
    prefix="/navigation",
    tags=["Clinical Navigation"],
)
api_router.include_router(
    assistant.router,
    prefix="/assistant",
    tags=["AI Assistant"],
)
api_router.include_router(
    reports.router,
    prefix="/reports",
    tags=["Medical Reports"],
)
