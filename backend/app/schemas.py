from pydantic import BaseModel, EmailStr, ConfigDict
from typing import Optional, List, Any
from datetime import datetime, date


# Auth
class UserRegister(BaseModel):
    email: str
    password: str
    full_name: str
    npi: Optional[str] = None
    role: str = "clinical_pharmacist"
    institution: Optional[str] = None


class UserLogin(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    id: str
    email: str
    full_name: str
    npi: Optional[str]
    role: str
    institution: Optional[str]
    account_status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
class Token(BaseModel):
    access_token: str
    token_type: str
    user: UserOut


# Patients
class PatientCreate(BaseModel):
    mrn: str
    full_name: str
    dob: Optional[date] = None
    weight_kg: Optional[float] = None
    egfr: Optional[float] = None
    child_pugh_class: Optional[str] = None


class PatientOut(BaseModel):
    id: str
    mrn: str
    full_name: str
    dob: Optional[date]
    weight_kg: Optional[float]
    egfr: Optional[float]
    child_pugh_class: Optional[str]
    created_by: str
    created_at: datetime
    risk_band: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)
# Medications
class MedicationCreate(BaseModel):
    rxnorm_cui: str
    drug_name: str
    dose: Optional[str] = None
    route: Optional[str] = None
    frequency: Optional[str] = None
    source: str = "manual"
    start_date: Optional[date] = None
    end_date: Optional[date] = None


class MedicationOut(BaseModel):
    id: str
    patient_id: str
    rxnorm_cui: str
    drug_name: str
    dose: Optional[str]
    route: Optional[str]
    frequency: Optional[str]
    source: str
    is_active: str
    start_date: Optional[date]
    end_date: Optional[date]
    added_by: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
# Drug Interactions
class InteractionCheck(BaseModel):
    drug_a_cui: str
    drug_b_cui: str
    drug_a_name: Optional[str] = None
    drug_b_name: Optional[str] = None


class InteractionOut(BaseModel):
    id: str
    drug_a_cui: str
    drug_b_cui: str
    drug_a_name: str
    drug_b_name: str
    severity: str
    mechanism_text: str
    cyp450_pathway: Optional[str]
    evidence_level: Optional[str]
    source: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
# Alerts
class AlertOut(BaseModel):
    id: str
    patient_id: str
    patient_name: Optional[str] = None
    interaction_id: str
    drug_a_name: str
    drug_b_name: str
    severity: str
    status: str
    assigned_to: Optional[str]
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
class OverrideRequest(BaseModel):
    reason_code: str
    justification_text: str


class OverrideAuditOut(BaseModel):
    id: str
    alert_id: str
    pharmacist_id: str
    reason_code: str
    justification_text: str
    override_at: datetime

    model_config = ConfigDict(from_attributes=True)
# Polypharmacy
class PolypharmacyScoreOut(BaseModel):
    id: str
    patient_id: str
    medication_count: int
    risk_band: str
    dbi_score: Optional[float]
    ars_score: Optional[float]
    amplifiers_json: str
    computed_at: datetime

    model_config = ConfigDict(from_attributes=True)
# Analytics
class AnalyticsOverview(BaseModel):
    total_patients: int
    total_alerts: int
    new_alerts: int
    overrides_today: int
    high_risk_patients: int
    alerts_by_severity: dict
    alerts_by_status: dict
    override_rate: float
