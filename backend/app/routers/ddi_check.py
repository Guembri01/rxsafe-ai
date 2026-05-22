import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_
from typing import List
from datetime import datetime
from app.database import get_db
from app.models import Patient, PatientMedication, DrugInteraction, ClinicalAlert, AuditLog, User
from app.schemas import AlertOut
from app.auth import get_current_user

router = APIRouter(prefix="/api/v1/ddi-check", tags=["ddi-check"])


@router.post("/patients/{patient_id}/check-interactions", response_model=List[AlertOut])
async def check_patient_interactions(
    patient_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Verify patient exists
    result = await db.execute(select(Patient).where(Patient.id == patient_id))
    patient = result.scalar_one_or_none()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")

    # Get all active medications
    meds_result = await db.execute(
        select(PatientMedication).where(
            PatientMedication.patient_id == patient_id,
            PatientMedication.is_active == "true",
        )
    )
    meds = meds_result.scalars().all()

    if len(meds) < 2:
        return []

    # Get all interactions from DB
    interactions_result = await db.execute(select(DrugInteraction))
    all_interactions = interactions_result.scalars().all()

    # Build interaction lookup by CUI pairs
    interaction_map = {}
    for inter in all_interactions:
        key1 = (inter.drug_a_cui, inter.drug_b_cui)
        key2 = (inter.drug_b_cui, inter.drug_a_cui)
        interaction_map[key1] = inter
        interaction_map[key2] = inter

    new_alerts = []

    # Check all pairs of active medications
    for i in range(len(meds)):
        for j in range(i + 1, len(meds)):
            med_a = meds[i]
            med_b = meds[j]

            key = (med_a.rxnorm_cui, med_b.rxnorm_cui)
            interaction = interaction_map.get(key)

            if interaction:
                # Check if alert already exists for this patient/interaction combo
                existing_alert = await db.execute(
                    select(ClinicalAlert).where(
                        ClinicalAlert.patient_id == patient_id,
                        ClinicalAlert.interaction_id == interaction.id,
                        ClinicalAlert.status.notin_(["resolved"]),
                    )
                )
                if existing_alert.scalar_one_or_none():
                    continue

                alert = ClinicalAlert(
                    id=str(uuid.uuid4()),
                    patient_id=patient_id,
                    interaction_id=interaction.id,
                    drug_a_name=med_a.drug_name,
                    drug_b_name=med_b.drug_name,
                    severity=interaction.severity,
                    status="new",
                )
                db.add(alert)
                new_alerts.append(alert)

    if new_alerts:
        log = AuditLog(
            actor_id=current_user.id,
            action="check_interactions",
            entity_type="patient",
            entity_id=patient_id,
            details=f'{{"new_alerts": {len(new_alerts)}}}',
        )
        db.add(log)
        await db.commit()
        for alert in new_alerts:
            await db.refresh(alert)

    return new_alerts
