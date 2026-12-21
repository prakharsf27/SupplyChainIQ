from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import AuthenticatedUser, require_roles
from app.db.session import get_db
from app.models import ReportGeneration
from app.schemas.ops import ReportHistoryItem, ReportRequest
from app.services.report_service import collect_report_rows, render_csv, render_pdf

router = APIRouter(prefix="/reports", tags=["Reports & Exports"])


@router.post("/generate")
def generate_report(
    payload: ReportRequest,
    user: AuthenticatedUser = Depends(require_roles("admin", "analyst")),
    db: Session = Depends(get_db),
) -> Response:
    title, headers, rows = collect_report_rows(
        db,
        report_type=payload.report_type,
        start_date=payload.start_date,
        end_date=payload.end_date,
        category=payload.category,
        limit=payload.limit,
    )
    stamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    filename = f"supplychainiq_{payload.report_type}_{stamp}.{payload.format}"

    if payload.format == "csv":
        content = render_csv(headers, rows)
        media_type = "text/csv; charset=utf-8"
    else:
        content = render_pdf(title, headers, rows)
        media_type = "application/pdf"

    history_row = ReportGeneration(
        requested_by=user.id,
        report_type=payload.report_type,
        format=payload.format,
        filename=filename,
        filters={
            "start_date": str(payload.start_date) if payload.start_date else None,
            "end_date": str(payload.end_date) if payload.end_date else None,
            "category": payload.category,
            "limit": payload.limit,
        },
        row_count=len(rows),
    )
    db.add(history_row)
    db.commit()

    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Report-Row-Count": str(len(rows)),
        },
    )


@router.get(
    "/history",
    response_model=list[ReportHistoryItem],
    dependencies=[Depends(require_roles("admin", "analyst", "viewer"))],
)
def report_history(
    limit: int = Query(default=25, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[ReportHistoryItem]:
    rows = (
        db.execute(
            select(ReportGeneration).order_by(ReportGeneration.created_at.desc()).limit(limit)
        )
        .scalars()
        .all()
    )
    return [
        ReportHistoryItem(
            id=r.id,
            report_type=r.report_type,
            format=r.format,
            filename=r.filename,
            filters=r.filters,
            row_count=r.row_count,
            created_at=r.created_at,
        )
        for r in rows
    ]
