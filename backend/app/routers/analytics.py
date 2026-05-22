from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from datetime import datetime, date
from app.database import get_db
from app.models import Patient, ClinicalAlert, OverrideAudit, PolypharmacyScore, User
from app.schemas import AnalyticsOverview
from app.auth import get_current_user

router = APIRouter(prefix="/api/v1/analytics", tags=["analytics"])


@router.get("/overview", response_model=AnalyticsOverview)
async def get_overview(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Total patients
    patients_result = await db.execute(select(func.count(Patient.id)))
    total_patients = patients_result.scalar() or 0

    # All alerts
    alerts_result = await db.execute(select(ClinicalAlert))
    all_alerts = alerts_result.scalars().all()
    total_alerts = len(all_alerts)

    # New alerts
    new_alerts = sum(1 for a in all_alerts if a.status == "new")

    # Alerts by severity
    severity_counts = {}
    for alert in all_alerts:
        severity_counts[alert.severity] = severity_counts.get(alert.severity, 0) + 1

    # Alerts by status
    status_counts = {}
    for alert in all_alerts:
        status_counts[alert.status] = status_counts.get(alert.status, 0) + 1

    # Overrides today
    today_start = datetime.combine(date.today(), datetime.min.time())
    overrides_result = await db.execute(
        select(OverrideAudit).where(OverrideAudit.override_at >= today_start)
    )
    overrides_today = len(overrides_result.scalars().all())

    # Override rate
    overridden_count = sum(1 for a in all_alerts if a.status == "overridden")
    override_rate = round((overridden_count / total_alerts * 100) if total_alerts > 0 else 0, 1)

    # High risk patients
    high_risk_result = await db.execute(
        select(func.count(PolypharmacyScore.id)).where(
            PolypharmacyScore.risk_band.in_(["high", "critical"])
        )
    )
    high_risk_patients = high_risk_result.scalar() or 0

    return AnalyticsOverview(
        total_patients=total_patients,
        total_alerts=total_alerts,
        new_alerts=new_alerts,
        overrides_today=overrides_today,
        high_risk_patients=high_risk_patients,
        alerts_by_severity=severity_counts,
        alerts_by_status=status_counts,
        override_rate=override_rate,
    )
