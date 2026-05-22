import json
import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from datetime import datetime, timezone
from app.database import get_db
from app.models import Patient, PatientMedication, PolypharmacyScore, AuditLog, User
from app.schemas import PolypharmacyScoreOut
from app.auth import get_current_user
from app.services.ai_service import compute_polypharmacy_risk

router = APIRouter(prefix="/api/v1/polypharmacy", tags=["polypharmacy"])


@router.post("/patients/{patient_id}/compute-risk", response_model=PolypharmacyScoreOut)
async def compute_risk(
    patient_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(Patient).where(Patient.id == patient_id))
    patient = result.scalar_one_or_none()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")

    meds_result = await db.execute(
        select(PatientMedication).where(
            PatientMedication.patient_id == patient_id,
            PatientMedication.is_active == "true",
        )
    )
    meds = meds_result.scalars().all()

    patient_ctx = {
        "egfr": patient.egfr,
        "child_pugh_class": patient.child_pugh_class,
        "weight_kg": patient.weight_kg,
    }
    med_list = [{"drug_name": m.drug_name, "rxnorm_cui": m.rxnorm_cui} for m in meds]

    risk_data = compute_polypharmacy_risk(med_list, patient_ctx)

    # Upsert polypharmacy score
    existing = await db.execute(
        select(PolypharmacyScore).where(PolypharmacyScore.patient_id == patient_id)
    )
    score = existing.scalar_one_or_none()

    amplifiers_json = json.dumps(risk_data.get("amplifiers", []))

    if score:
        score.medication_count = len(meds)
        score.risk_band = risk_data["risk_band"]
        score.dbi_score = risk_data.get("dbi_score")
        score.ars_score = risk_data.get("ars_score")
        score.amplifiers_json = amplifiers_json
        score.computed_at = datetime.now(timezone.utc)
    else:
        score = PolypharmacyScore(
            id=str(uuid.uuid4()),
            patient_id=patient_id,
            medication_count=len(meds),
            risk_band=risk_data["risk_band"],
            dbi_score=risk_data.get("dbi_score"),
            ars_score=risk_data.get("ars_score"),
            amplifiers_json=amplifiers_json,
        )
        db.add(score)

    log = AuditLog(
        actor_id=current_user.id,
        action="compute_polypharmacy",
        entity_type="patient",
        entity_id=patient_id,
        details=f'{{"risk_band": "{risk_data["risk_band"]}"}}',
    )
    db.add(log)
    await db.commit()
    await db.refresh(score)
    return score


@router.get("/patients/{patient_id}/score", response_model=PolypharmacyScoreOut)
async def get_score(
    patient_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(PolypharmacyScore).where(PolypharmacyScore.patient_id == patient_id)
    )
    score = result.scalar_one_or_none()
    if not score:
        raise HTTPException(status_code=404, detail="No polypharmacy score computed for this patient")
    return score
