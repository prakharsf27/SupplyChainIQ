"""CSV and PDF report generation backed by real PostgreSQL queries."""

from __future__ import annotations

import csv
import io
from datetime import UTC, date, datetime
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import InventoryScenario
from app.services.analytics_service import (
    get_category_performance,
    get_dashboard_summary,
    list_sellers,
    list_shipments,
)
from app.services.ml_service import get_demand_forecaster


def collect_report_rows(
    db: Session,
    *,
    report_type: str,
    start_date: date | None = None,
    end_date: date | None = None,
    category: str | None = None,
    limit: int = 200,
) -> tuple[str, list[str], list[dict[str, Any]]]:
    """Return (title, column_headers, rows) for a report type."""
    if report_type == "executive":
        summary = get_dashboard_summary(db, start_date=start_date, end_date=end_date, category=category)
        cats = get_category_performance(db, start_date=start_date, end_date=end_date, limit=min(limit, 50))
        headers = ["section", "metric_or_category", "value", "extra"]
        kpi_specs = [
            ("total_orders", summary["total_orders"], ""),
            ("delivered_orders", summary["delivered_orders"], ""),
            ("delayed_orders", summary["delayed_orders"], f"{summary['delayed_delivery_pct']}%"),
            ("on_time_delivery_pct", summary["on_time_delivery_pct"], "%"),
            ("avg_delivery_days", summary["avg_delivery_days"], "days"),
            ("total_revenue_brl", summary["total_revenue"], "BRL"),
            ("avg_order_value_brl", summary["avg_order_value"], "BRL"),
        ]
        rows: list[dict[str, Any]] = [
            {"section": "KPI", "metric_or_category": name, "value": val, "extra": extra}
            for name, val, extra in kpi_specs
        ]
        for c in cats:
            rows.append(
                {
                    "section": "Category",
                    "metric_or_category": c["category_name_en"],
                    "value": c["gross_revenue"],
                    "extra": f"orders={c['order_count']}, delay={c['delay_rate_pct']}%",
                }
            )
        return "SupplyChainIQ Executive Analytics Report", headers, rows

    if report_type == "delivery_performance":
        data = list_shipments(
            db,
            page=1,
            page_size=limit,
            start_date=start_date,
            end_date=end_date,
            category=category,
        )
        headers = [
            "order_id",
            "customer_state",
            "primary_seller_state",
            "primary_category_en",
            "order_status",
            "delivery_days",
            "estimated_days",
            "delay_days",
            "is_delayed",
        ]
        rows = [{h: item.get(h) for h in headers} for item in data["items"]]
        return "SupplyChainIQ Delivery Performance Report", headers, rows

    if report_type == "demand_forecasts":
        forecaster = get_demand_forecaster()
        df = forecaster.forecasts.copy()
        if category:
            df = df.loc[df["category_name_en"] == category.lower().strip()]
        df = df.head(limit)
        headers = [
            "category_name_en",
            "week_start_date",
            "horizon_step",
            "predicted",
            "lower_80",
            "upper_80",
            "lower_95",
            "upper_95",
        ]
        rows = [
            {h: str(r[h]) if h == "week_start_date" else r[h] for h in headers}
            for r in df.to_dict(orient="records")
        ]
        return "SupplyChainIQ Weekly Category Demand Forecast Report", headers, rows

    if report_type == "seller_performance":
        data = list_sellers(db, page=1, page_size=limit, min_orders=1)
        headers = [
            "seller_id",
            "seller_state",
            "total_orders",
            "delivered_orders",
            "delayed_orders",
            "delayed_pct",
            "avg_delivery_days",
            "avg_review_score",
            "reliability_score",
            "insufficient_history",
        ]
        rows = [{h: item.get(h) for h in headers} for item in data["items"]]
        return "SupplyChainIQ Marketplace Seller Performance Report", headers, rows

    if report_type == "inventory_scenarios":
        objs = (
            db.execute(
                select(InventoryScenario).order_by(InventoryScenario.created_at.desc()).limit(limit)
            )
            .scalars()
            .all()
        )
        headers = [
            "scenario_name",
            "category_name_en",
            "is_simulated",
            "current_stock",
            "avg_daily_demand",
            "lead_time_days",
            "reorder_point",
            "suggested_replenishment_qty",
            "estimated_stockout_risk",
            "risk_band",
        ]
        rows = [
            {
                "scenario_name": o.scenario_name,
                "category_name_en": o.category_name_en or "",
                "is_simulated": True,
                "current_stock": float(o.current_stock),
                "avg_daily_demand": float(o.avg_daily_demand),
                "lead_time_days": o.lead_time_days,
                "reorder_point": float(o.reorder_point),
                "suggested_replenishment_qty": float(o.suggested_replenishment_qty),
                "estimated_stockout_risk": float(o.estimated_stockout_risk),
                "risk_band": o.risk_band,
            }
            for o in objs
        ]
        return "SupplyChainIQ Inventory Simulation Scenarios (SIMULATED)", headers, rows

    raise ValueError(f"Unsupported report_type: {report_type}")


def render_csv(headers: list[str], rows: list[dict[str, Any]]) -> bytes:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=headers, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow({k: "" if v is None else v for k, v in row.items()})
    return buf.getvalue().encode("utf-8")


def render_pdf(title: str, headers: list[str], rows: list[dict[str, Any]]) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(letter), title=title)
    styles = getSampleStyleSheet()
    elements: list[Any] = [
        Paragraph(title, styles["Title"]),
        Paragraph(f"Generated UTC: {datetime.now(UTC).strftime('%Y-%m-%d %H:%M:%S')}", styles["Normal"]),
        Spacer(1, 12),
    ]

    # Cap PDF table rows for crisp readable output
    display_rows = rows[:60]
    table_data = [headers] + [
        [str(r.get(h, ""))[:28] for h in headers] for r in display_rows
    ]
    tbl = Table(table_data, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
            ]
        )
    )
    elements.append(tbl)
    if len(rows) > 60:
        elements.append(Spacer(1, 8))
        elements.append(
            Paragraph(
                f"Showing first 60 of {len(rows)} rows. Use CSV export for full dataset.",
                styles["Italic"],
            )
        )
    doc.build(elements)
    return buf.getvalue()
