"""Phase E — Voice Transcript Viewer endpoint for RxSafe.

Exposes the Whisper-generated transcript stored on the VoiceConsultation
row so the Patient detail page can render it without scraping the audit
endpoint. Lists the most recent consultations for a patient.
"""
from __future__ import annotations

from typing import Any, Dict, List

from fastapi import Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user
from app.database import get_db
from app.models import Patient, User, VoiceConsultation
from app.routers.patients import router


@router.get("/{patient_id}/voice-records")
async def list_patient_voice_records(
    patient_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    """Return the voice consultations recorded for a patient (newest first)."""
    p_q = await db.execute(select(Patient).where(Patient.id == patient_id))
    if not p_q.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Patient not found")

    v_q = await db.execute(
        select(VoiceConsultation)
        .where(VoiceConsultation.patient_id == patient_id)
        .order_by(VoiceConsultation.created_at.desc())
    )
    consultations = v_q.scalars().all()
    return [
        {
            "id": c.id,
            "voice_transcript": c.voice_transcript or "",
            "transcript_status": c.transcript_status,
            "provider": c.provider,
            "created_at": c.created_at.isoformat() if c.created_at else None,
        }
        for c in consultations
    ]
