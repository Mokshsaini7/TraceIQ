"""Milestone 4.1 defect analytics API."""
from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from bugdiag.database.session import get_db
from bugdiag.services.analytics_service import AnalyticsService

router = APIRouter(prefix="/analytics", tags=["Defect Analytics"])


@router.get("")
def get_defect_analytics(
    component: Optional[str] = Query(None, min_length=1, max_length=128),
    severity: Optional[str] = Query(None, min_length=1, max_length=32),
    priority: Optional[str] = Query(None, min_length=1, max_length=32),
    exception_type: Optional[str] = Query(None, min_length=1, max_length=128),
    category: Optional[str] = Query(None, min_length=1, max_length=128),
    language: Optional[str] = Query(None, min_length=1, max_length=64),
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    source: str = Query("all", pattern="^(all|submitted|historical)$"),
    include_clusters: bool = True,
    db: Session = Depends(get_db),
):
    if start_date and end_date and start_date > end_date:
        raise HTTPException(status_code=422, detail="start_date must be on or before end_date")
    return AnalyticsService(db).get_analytics(
        component=component, severity=severity, priority=priority,
        exception_type=exception_type, category=category, language=language,
        start_date=start_date, end_date=end_date, source=source, include_clusters=include_clusters,
    )
