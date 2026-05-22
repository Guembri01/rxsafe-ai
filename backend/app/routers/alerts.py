import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_
from typing import Optional, List
from datetime import datetime, timezone
from app.database import get_db
from app.models import ClinicalAlert, OverrideAudit, AuditLog, User, Patient
from app.schemas import AlertOut, OverrideRequest, OverrideAuditOut
from app.auth import get_current_user

router = APIRouter(prefix="/api/v1/alerts", tags=["alerts"])


@router.get("", response_model=List[AlertOut])
async def list_alerts(
    patient_id: Optional[str] = Query(None),
    severity: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = select(ClinicalAlert)
    if patient_id:
        query = query.where(ClinicalAlert.patient_id == patient_id)
    if severity:
        query = query.where(ClinicalAlert.severity == severity)
    if status:
        query = query.where(ClinicalAlert.status == status)
    query = query.order_by(ClinicalAlert.created_at.desc()).offset(skip).limit(limit)
    result = await db.execute(query)
    alerts = result.scalars().all()

    # Batch-load patient names
    patient_ids = list({a.patient_id for a in alerts})
    name_map: dict[str, str] = {}
    if patient_ids:
        pts = await db.execute(select(Patient).where(Patient.id.in_(patient_ids)))
        name_map = {p.id: p.full_name for p in pts.scalars().all()}

    out = []
    for alert in alerts:
        d = AlertOut.model_validate(alert).model_dump()
        d["patient_name"] = name_map.get(alert.patient_id)
        out.append(d)
    return out


@router.get("/{alert_id}", response_model=AlertOut)
async def get_alert(
    alert_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(ClinicalAlert).where(ClinicalAlert.id == alert_id))
    alert = result.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    pt = await db.execute(select(Patient).where(Patient.id == alert.patient_id))
    patient = pt.scalar_one_or_none()
    d = AlertOut.model_validate(alert).model_dump()
    d["patient_name"] = patient.full_name if patient else None
    return d


@router.post("/{alert_id}/acknowledge", response_model=AlertOut)
async def acknowledge_alert(
    alert_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(ClinicalAlert).where(ClinicalAlert.id == alert_id))
    alert = result.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    alert.status = "acknowledged"
    alert.assigned_to = current_user.id
    alert.updated_at = datetime.now(timezone.utc)

    log = AuditLog(actor_id=current_user.id, action="acknowledge_alert", entity_type="alert", entity_id=alert_id)
    db.add(log)
    await db.commit()
    await db.refresh(alert)
    return alert


@router.post("/{alert_id}/override", response_model=OverrideAuditOut)
async def override_alert(
    alert_id: str,
    data: OverrideRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(ClinicalAlert).where(ClinicalAlert.id == alert_id))
    alert = result.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    alert.status = "overridden"
    alert.updated_at = datetime.now(timezone.utc)

    override = OverrideAudit(
        id=str(uuid.uuid4()),
        alert_id=alert_id,
        pharmacist_id=current_user.id,
        reason_code=data.reason_code,
        justification_text=data.justification_text,
    )
    db.add(override)

    log = AuditLog(
        actor_id=current_user.id,
        action="override_alert",
        entity_type="alert",
        entity_id=alert_id,
        details=f'{{"reason_code": "{data.reason_code}"}}',
    )
    db.add(log)
    await db.commit()
    await db.refresh(override)
    return override


@router.post("/{alert_id}/resolve", response_model=AlertOut)
async def resolve_alert(
    alert_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(ClinicalAlert).where(ClinicalAlert.id == alert_id))
    alert = result.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    alert.status = "resolved"
    alert.updated_at = datetime.now(timezone.utc)

    log = AuditLog(actor_id=current_user.id, action="resolve_alert", entity_type="alert", entity_id=alert_id)
    db.add(log)
    await db.commit()
    await db.refresh(alert)
    return alert
