import uuid
from datetime import datetime, date, timezone
from sqlalchemy import (
    Column, String, Float, Integer, Text, DateTime, Date,
    ForeignKey, Boolean, func
)
from sqlalchemy.orm import relationship
from app.database import Base


def gen_uuid():
    return str(uuid.uuid4())


class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    email = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=False)
    npi = Column(String(50), nullable=True)
    role = Column(String(50), nullable=False, default="clinical_pharmacist")
    institution = Column(String(255), nullable=True)
    account_status = Column(String(20), nullable=False, default="active")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None), onupdate=lambda: datetime.now(timezone.utc).replace(tzinfo=None))

    patients_created = relationship("Patient", back_populates="creator", foreign_keys="Patient.created_by")
    medications_added = relationship("PatientMedication", back_populates="adder", foreign_keys="PatientMedication.added_by")
    alerts_assigned = relationship("ClinicalAlert", back_populates="assignee", foreign_keys="ClinicalAlert.assigned_to")
    overrides = relationship("OverrideAudit", back_populates="pharmacist")


class Patient(Base):
    __tablename__ = "patients"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    mrn = Column(String(100), unique=True, nullable=False, index=True)
    full_name = Column(String(255), nullable=False)
    dob = Column(Date, nullable=True)
    weight_kg = Column(Float, nullable=True)
    egfr = Column(Float, nullable=True)
    child_pugh_class = Column(String(5), nullable=True)
    created_by = Column(String(36), ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))

    creator = relationship("User", back_populates="patients_created", foreign_keys=[created_by])
    medications = relationship("PatientMedication", back_populates="patient")
    alerts = relationship("ClinicalAlert", back_populates="patient")
    polypharmacy_score = relationship("PolypharmacyScore", back_populates="patient", uselist=False)


class PatientMedication(Base):
    __tablename__ = "patient_medications"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    patient_id = Column(String(36), ForeignKey("patients.id"), nullable=False)
    rxnorm_cui = Column(String(50), nullable=False)
    drug_name = Column(String(255), nullable=False)
    dose = Column(String(100), nullable=True)
    route = Column(String(50), nullable=True)
    frequency = Column(String(50), nullable=True)
    source = Column(String(20), nullable=False, default="manual")
    is_active = Column(String(5), nullable=False, default="true")
    start_date = Column(Date, nullable=True)
    end_date = Column(Date, nullable=True)
    added_by = Column(String(36), ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))

    patient = relationship("Patient", back_populates="medications")
    adder = relationship("User", back_populates="medications_added", foreign_keys=[added_by])


class DrugInteraction(Base):
    __tablename__ = "drug_interactions"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    drug_a_cui = Column(String(50), nullable=False, index=True)
    drug_b_cui = Column(String(50), nullable=False, index=True)
    drug_a_name = Column(String(255), nullable=False)
    drug_b_name = Column(String(255), nullable=False)
    severity = Column(String(20), nullable=False)
    mechanism_text = Column(Text, nullable=False)
    cyp450_pathway = Column(String(100), nullable=True)
    evidence_level = Column(String(50), nullable=True)
    source = Column(String(100), nullable=False, default="FDA")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))

    alerts = relationship("ClinicalAlert", back_populates="interaction")


class ClinicalAlert(Base):
    __tablename__ = "clinical_alerts"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    patient_id = Column(String(36), ForeignKey("patients.id"), nullable=False)
    interaction_id = Column(String(36), ForeignKey("drug_interactions.id"), nullable=False)
    drug_a_name = Column(String(255), nullable=False)
    drug_b_name = Column(String(255), nullable=False)
    severity = Column(String(20), nullable=False)
    status = Column(String(20), nullable=False, default="new")
    assigned_to = Column(String(36), ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None), onupdate=lambda: datetime.now(timezone.utc).replace(tzinfo=None))

    patient = relationship("Patient", back_populates="alerts")
    interaction = relationship("DrugInteraction", back_populates="alerts")
    assignee = relationship("User", back_populates="alerts_assigned", foreign_keys=[assigned_to])
    override_audits = relationship("OverrideAudit", back_populates="alert")


class OverrideAudit(Base):
    __tablename__ = "override_audit"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    alert_id = Column(String(36), ForeignKey("clinical_alerts.id"), nullable=False)
    pharmacist_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    reason_code = Column(String(100), nullable=False)
    justification_text = Column(Text, nullable=False)
    override_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))

    alert = relationship("ClinicalAlert", back_populates="override_audits")
    pharmacist = relationship("User", back_populates="overrides")


class PolypharmacyScore(Base):
    __tablename__ = "polypharmacy_scores"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    patient_id = Column(String(36), ForeignKey("patients.id"), nullable=False, unique=True)
    medication_count = Column(Integer, nullable=False)
    risk_band = Column(String(20), nullable=False)
    dbi_score = Column(Float, nullable=True)
    ars_score = Column(Float, nullable=True)
    amplifiers_json = Column(Text, nullable=False, default="{}")
    computed_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))

    patient = relationship("Patient", back_populates="polypharmacy_score")


class AuditLog(Base):
    __tablename__ = "audit_log"

    id = Column(Integer, primary_key=True, autoincrement=True)
    actor_id = Column(String(36), nullable=True)
    action = Column(String(255), nullable=False)
    entity_type = Column(String(100), nullable=False)
    entity_id = Column(String(255), nullable=True)
    details = Column(Text, nullable=False, default="{}")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))


class VoiceConsultation(Base):
    """Phase A — pharmacist voice consultation tied to a patient.

    A pharmacist verbalises a medication consultation (intake / refill / OTC review);
    Whisper Large v3 transcribes it so it can be cross-validated against the
    patient's active rx list + interaction database.
    """
    __tablename__ = "voice_consultations"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    patient_id = Column(String(36), ForeignKey("patients.id"), nullable=False, index=True)
    pharmacist_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)

    consultation_type = Column(String(50), nullable=False, default="intake")
    # intake | refill | otc_review | discharge_counseling | medication_reconciliation

    voice_file_url = Column(String(500), nullable=True)
    voice_transcript = Column(Text, nullable=True)
    transcript_status = Column(String(50), nullable=False, default="pending")
    provider = Column(String(50), nullable=True)
    model = Column(String(100), nullable=True)
    audio_duration_seconds = Column(Integer, nullable=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None), index=True)
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        onupdate=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
    )
