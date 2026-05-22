import os, tempfile
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, Form
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_
from typing import Optional, List
from app.database import get_db
from app.models import (
    Patient, PatientMedication, PolypharmacyScore, User, AuditLog, VoiceConsultation,
)
from app.schemas import PatientCreate, PatientOut, MedicationCreate, MedicationOut
from app.auth import get_current_user
from app.services.whisper_service import WhisperService
from app.services.medication_safety_analyzer import MedicationSafetyAnalyzer
from app.services.consultation_brief_pdf_service import (
    render_consultation_brief_pdf, safe_pdf_filename,
)

router = APIRouter(prefix="/api/v1/patients", tags=["patients"])

_ALLOWED_AUDIO_EXT = {".wav", ".mp3", ".m4a", ".mp4", ".webm", ".ogg", ".flac"}


def _validate_audio_filename(filename: str) -> str:
    if not filename:
        raise HTTPException(status_code=400, detail="Missing filename")
    ext = os.path.splitext(filename)[1].lower()
    if ext not in _ALLOWED_AUDIO_EXT:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported audio type {ext!r}. Allowed: {sorted(_ALLOWED_AUDIO_EXT)}",
        )
    return ext


@router.get("", response_model=List[PatientOut])
async def list_patients(
    search: Optional[str] = Query(None),
    skip: int = 0,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = select(Patient)
    if search:
        query = query.where(
            or_(
                Patient.mrn.ilike(f"%{search}%"),
                Patient.full_name.ilike(f"%{search}%"),
            )
        )
    query = query.offset(skip).limit(limit)
    result = await db.execute(query)
    patients = result.scalars().all()

    # Fetch polypharmacy risk bands for all returned patients in one query
    if patients:
        pids = [p.id for p in patients]
        scores_result = await db.execute(
            select(PolypharmacyScore).where(PolypharmacyScore.patient_id.in_(pids))
        )
        risk_map = {s.patient_id: s.risk_band for s in scores_result.scalars().all()}
    else:
        risk_map = {}

    # Build response dicts with risk_band injected
    out = []
    for p in patients:
        d = PatientOut.model_validate(p).model_dump()
        d["risk_band"] = risk_map.get(p.id)
        out.append(d)
    return out


@router.post("", response_model=PatientOut, status_code=201)
async def create_patient(
    data: PatientCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    existing = await db.execute(select(Patient).where(Patient.mrn == data.mrn))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="MRN already exists")

    patient = Patient(**data.model_dump(), created_by=current_user.id)
    db.add(patient)
    await db.flush()

    log = AuditLog(actor_id=current_user.id, action="create_patient", entity_type="patient", entity_id=patient.id)
    db.add(log)
    await db.commit()
    await db.refresh(patient)
    return patient


@router.get("/{patient_id}", response_model=PatientOut)
async def get_patient(
    patient_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(Patient).where(Patient.id == patient_id))
    patient = result.scalar_one_or_none()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    return patient


@router.get("/{patient_id}/medications", response_model=List[MedicationOut])
async def get_medications(
    patient_id: str,
    active_only: bool = True,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = select(PatientMedication).where(PatientMedication.patient_id == patient_id)
    if active_only:
        query = query.where(PatientMedication.is_active == "true")
    result = await db.execute(query)
    return result.scalars().all()


@router.post("/{patient_id}/medications", response_model=MedicationOut, status_code=201)
async def add_medication(
    patient_id: str,
    data: MedicationCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(Patient).where(Patient.id == patient_id))
    patient = result.scalar_one_or_none()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")

    med = PatientMedication(**data.model_dump(), patient_id=patient_id, added_by=current_user.id)
    db.add(med)
    await db.flush()

    log = AuditLog(actor_id=current_user.id, action="add_medication", entity_type="medication", entity_id=med.id)
    db.add(log)
    await db.commit()
    await db.refresh(med)
    return med


@router.patch("/{patient_id}/medications/{med_id}/deactivate", response_model=MedicationOut)
async def deactivate_medication(
    patient_id: str,
    med_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(PatientMedication).where(
            PatientMedication.id == med_id,
            PatientMedication.patient_id == patient_id,
        )
    )
    med = result.scalar_one_or_none()
    if not med:
        raise HTTPException(status_code=404, detail="Medication not found")

    med.is_active = "false"
    log = AuditLog(actor_id=current_user.id, action="deactivate_medication", entity_type="medication", entity_id=med_id)
    db.add(log)
    await db.commit()
    await db.refresh(med)
    return med


# ===== Phase A — voice consultation intake =====

@router.post("/{patient_id}/voice-consultation", status_code=201)
async def upload_voice_consultation(
    patient_id: str,
    file: UploadFile = File(...),
    consultation_type: str = Form("intake"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Phase A — audio → Whisper Large v3 → VoiceConsultation tied to the patient."""
    p_q = await db.execute(select(Patient).where(Patient.id == patient_id))
    patient = p_q.scalar_one_or_none()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")

    ext = _validate_audio_filename(file.filename or "")
    audio_bytes = await file.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Empty audio file")

    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
        tmp.write(audio_bytes)
        tmp_path = tmp.name

    try:
        whisper = WhisperService()
        result = await whisper.transcribe_audio(tmp_path)
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass

    if "error" in result:
        raise HTTPException(status_code=502, detail=result["error"])

    transcript = result.get("transcript", "") or ""
    consultation = VoiceConsultation(
        patient_id=patient_id,
        pharmacist_id=current_user.id,
        consultation_type=consultation_type,
        voice_file_url=f"blob://rxsafe-consultations/{file.filename}",
        voice_transcript=transcript,
        transcript_status="completed" if transcript else "failed",
        provider=result.get("provider"),
        model=result.get("model"),
    )
    db.add(consultation)
    await db.commit()
    await db.refresh(consultation)
    return {
        "id": consultation.id,
        "patient_id": consultation.patient_id,
        "consultation_type": consultation.consultation_type,
        "transcript": consultation.voice_transcript,
        "provider": consultation.provider,
        "model": consultation.model,
    }


# ===== Phase B + C — voice consultation ↔ medication safety cross-validation =====

async def _gather_med_safety(consultation_id: str, db: AsyncSession):
    c_q = await db.execute(
        select(VoiceConsultation).where(VoiceConsultation.id == consultation_id)
    )
    consultation = c_q.scalar_one_or_none()
    if not consultation:
        raise HTTPException(status_code=404, detail="Voice consultation not found")

    p_q = await db.execute(select(Patient).where(Patient.id == consultation.patient_id))
    patient = p_q.scalar_one_or_none()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found for consultation")

    m_q = await db.execute(
        select(PatientMedication).where(
            PatientMedication.patient_id == consultation.patient_id,
            PatientMedication.is_active == "true",
        )
    )
    meds = m_q.scalars().all()
    med_dicts = [
        {
            "id": m.id, "rxnorm_cui": m.rxnorm_cui, "drug_name": m.drug_name,
            "dose": m.dose, "route": m.route, "frequency": m.frequency, "source": m.source,
        }
        for m in meds
    ]

    patient_dict = {
        "id": patient.id, "mrn": patient.mrn, "full_name": patient.full_name,
        "weight_kg": patient.weight_kg, "egfr": patient.egfr,
    }
    consultation_dict = {
        "id": consultation.id, "consultation_type": consultation.consultation_type,
        "pharmacist_id": consultation.pharmacist_id,
    }

    analyzer = MedicationSafetyAnalyzer()
    result = await analyzer.analyze(consultation.voice_transcript or "", patient_dict, med_dicts)
    return consultation, consultation_dict, patient, patient_dict, med_dicts, result


@router.post("/consultations/{consultation_id}/medication-safety-audit")
async def medication_safety_audit(
    consultation_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Phase B — cross-validate the voice consultation against the patient's active rx + interactions."""
    consultation, c_dict, patient, p_dict, meds, result = await _gather_med_safety(consultation_id, db)
    return {
        "status": "completed" if (consultation.voice_transcript or "").strip() else "no_transcript",
        "mode": result.get("mode"),
        "consultation_id": consultation_id,
        "transcript_excerpt": (consultation.voice_transcript or "")[:500],
        "active_medications_checked": len(meds),
        "rx_mentions": result.get("rx_mentions", {}),
        "otc_mentions": result.get("otc_mentions", {}),
        "supplement_mentions": result.get("supplement_mentions", {}),
        "allergy_mentions": result.get("allergy_mentions", []),
        "allergy_contradictions": result.get("allergy_contradictions", []),
        "potential_interactions": result.get("potential_interactions", []),
        "dose_changes": result.get("dose_changes", []),
        "talking_points": result.get("talking_points", []),
    }


@router.get("/consultations/{consultation_id}/consultation-brief.pdf")
async def consultation_brief_pdf(
    consultation_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Phase C — render the consultation brief PDF."""
    consultation, c_dict, patient, p_dict, meds, result = await _gather_med_safety(consultation_id, db)
    pdf_bytes = render_consultation_brief_pdf(
        patient=p_dict,
        consultation=c_dict,
        transcript=consultation.voice_transcript or None,
        rx_mentions=result.get("rx_mentions", {}),
        otc_mentions=result.get("otc_mentions", {}),
        supplement_mentions=result.get("supplement_mentions", {}),
        allergy_mentions=result.get("allergy_mentions", []),
        allergy_contradictions=result.get("allergy_contradictions", []),
        potential_interactions=result.get("potential_interactions", []),
        dose_changes=result.get("dose_changes", []),
        talking_points=result.get("talking_points", []),
        generated_by=getattr(current_user, "email", None) or str(current_user.id),
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{safe_pdf_filename(patient.mrn or consultation_id)}"',
            "X-RxSafe-AllergyContradictions": str(len(result.get("allergy_contradictions", []))),
            "X-RxSafe-Interactions": str(len(result.get("potential_interactions", []))),
            "X-RxSafe-MissingRx": str(len(result.get("rx_mentions", {}).get("missing", []))),
            "X-RxSafe-Mode": result.get("mode", "unknown"),
        },
    )
