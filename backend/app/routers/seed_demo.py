"""
Comprehensive demo data seeder for RxSafe AI.
POST /api/v1/seed-demo — idempotent, safe to call multiple times.
Creates 10 realistic patients with medications, triggers DDI checks,
sets varied alert statuses, and computes polypharmacy scores.
"""
import uuid
import json
from datetime import date, datetime, timedelta, timezone
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.models import (
    Patient, PatientMedication, DrugInteraction,
    ClinicalAlert, OverrideAudit, PolypharmacyScore, AuditLog, User,
    VoiceConsultation,
)
from app.auth import get_current_user
from app.services.ai_service import compute_polypharmacy_risk
from app.routers.interactions import SAMPLE_INTERACTIONS

router = APIRouter(prefix="/api/v1/seed-demo", tags=["seed-demo"])

# Anchor date for staggered prescription dates (last 90 days relative to seed date)
_SEED_ANCHOR = date(2026, 5, 17)

def _days_ago(n: int) -> date:
    return _SEED_ANCHOR - timedelta(days=n)


DEMO_PATIENTS = [
    {
        "mrn": "MRN-2025-0001",
        "full_name": "Margaret Wilson",
        "dob": date(1951, 3, 15),  # age 75 — elderly, post-CABG
        "weight_kg": 58.0,
        "egfr": 52.0,              # moderate CKD
        "child_pugh_class": None,
        "created_at_offset": _days_ago(87),
        "medications": [
            {"rxnorm_cui": "11289", "drug_name": "Warfarin", "dose": "5 mg", "route": "PO", "frequency": "Daily", "start_offset": _days_ago(85)},
            {"rxnorm_cui": "1191",  "drug_name": "Aspirin",  "dose": "81 mg", "route": "PO", "frequency": "Daily", "start_offset": _days_ago(85)},
            {"rxnorm_cui": "3488",  "drug_name": "Digoxin",  "dose": "0.125 mg", "route": "PO", "frequency": "Daily", "start_offset": _days_ago(70)},
            {"rxnorm_cui": "703",   "drug_name": "Amiodarone", "dose": "200 mg", "route": "PO", "frequency": "Daily", "start_offset": _days_ago(70)},
            {"rxnorm_cui": "36567", "drug_name": "Simvastatin", "dose": "40 mg", "route": "PO", "frequency": "Nightly", "start_offset": _days_ago(60)},
        ],
        "alert_overrides": [
            ("Warfarin", "Aspirin", "overridden", "BENEFIT_OUTWEIGHS_RISK",
             "Aspirin at 81mg is prescribed by cardiologist for dual antiplatelet therapy post-CABG. INR closely monitored."),
            ("Digoxin", "Amiodarone", "acknowledged", None, None),
            ("Simvastatin", "Amiodarone", "reviewed", None, None),
        ],
    },
    {
        "mrn": "MRN-2025-0002",
        "full_name": "Robert Chen",
        "dob": date(1957, 8, 22),  # age 68 — T2DM with dyslipidemia
        "weight_kg": 82.0,
        "egfr": 67.0,
        "child_pugh_class": None,
        "created_at_offset": _days_ago(76),
        "medications": [
            {"rxnorm_cui": "6809",  "drug_name": "Metformin", "dose": "1000 mg", "route": "PO", "frequency": "BID", "start_offset": _days_ago(75)},
            {"rxnorm_cui": "36567", "drug_name": "Simvastatin", "dose": "20 mg", "route": "PO", "frequency": "Nightly", "start_offset": _days_ago(75)},
            {"rxnorm_cui": "2551",  "drug_name": "Clarithromycin", "dose": "500 mg", "route": "PO", "frequency": "BID", "start_offset": _days_ago(10)},
        ],
        "alert_overrides": [
            ("Clarithromycin", "Simvastatin", "acknowledged", None, None),
        ],
    },
    {
        "mrn": "MRN-2025-0003",
        "full_name": "Patricia Davis",
        "dob": date(1969, 11, 3),  # age 56 — rheumatoid arthritis
        "weight_kg": 65.0,
        "egfr": 78.0,
        "child_pugh_class": None,
        "created_at_offset": _days_ago(65),
        "medications": [
            {"rxnorm_cui": "7821", "drug_name": "Methotrexate", "dose": "15 mg", "route": "PO", "frequency": "Weekly", "start_offset": _days_ago(64)},
            {"rxnorm_cui": "5640", "drug_name": "Ibuprofen", "dose": "600 mg", "route": "PO", "frequency": "TID", "start_offset": _days_ago(30)},
        ],
        "alert_overrides": [
            ("Methotrexate", "Ibuprofen", "reviewed", None, None),
        ],
    },
    {
        "mrn": "MRN-2025-0004",
        "full_name": "James Thompson",
        "dob": date(1962, 5, 17),  # age 64 — PAH + CAD
        "weight_kg": 78.0,
        "egfr": 71.0,
        "child_pugh_class": None,
        "created_at_offset": _days_ago(58),
        "medications": [
            {"rxnorm_cui": "5032", "drug_name": "Sildenafil", "dose": "20 mg", "route": "PO", "frequency": "TID", "start_offset": _days_ago(57)},
            {"rxnorm_cui": "9054", "drug_name": "Nitroglycerin", "dose": "0.4 mg", "route": "SL", "frequency": "PRN", "start_offset": _days_ago(57)},
        ],
        "alert_overrides": [],
    },
    {
        "mrn": "MRN-2025-0005",
        "full_name": "Sarah Johnson",
        "dob": date(1979, 7, 12),  # age 46 — depression + chronic pain
        "weight_kg": 68.0,
        "egfr": 89.0,
        "child_pugh_class": None,
        "created_at_offset": _days_ago(50),
        "medications": [
            {"rxnorm_cui": "72625", "drug_name": "Sertraline", "dose": "100 mg", "route": "PO", "frequency": "Daily", "start_offset": _days_ago(49)},
            {"rxnorm_cui": "41493", "drug_name": "Tramadol",   "dose": "50 mg",  "route": "PO", "frequency": "TID PRN", "start_offset": _days_ago(20)},
            {"rxnorm_cui": "8934",  "drug_name": "Gabapentin", "dose": "300 mg", "route": "PO", "frequency": "TID", "start_offset": _days_ago(20)},
        ],
        "alert_overrides": [],
    },
    {
        "mrn": "MRN-2025-0006",
        "full_name": "William Brown",
        "dob": date(1945, 12, 30),  # age 80 — gout + transplant
        "weight_kg": 71.0,
        "egfr": 44.0,               # moderate-severe CKD
        "child_pugh_class": None,
        "created_at_offset": _days_ago(43),
        "medications": [
            {"rxnorm_cui": "8031", "drug_name": "Allopurinol",  "dose": "300 mg", "route": "PO", "frequency": "Daily", "start_offset": _days_ago(42)},
            {"rxnorm_cui": "6756", "drug_name": "Azathioprine", "dose": "150 mg", "route": "PO", "frequency": "Daily", "start_offset": _days_ago(42)},
        ],
        "alert_overrides": [
            ("Allopurinol", "Azathioprine", "resolved", None, None),
        ],
    },
    {
        "mrn": "MRN-2025-0007",
        "full_name": "Linda Garcia",
        "dob": date(1966, 9, 8),  # age 59 — bipolar + arthritis
        "weight_kg": 76.0,
        "egfr": 68.0,
        "child_pugh_class": None,
        "created_at_offset": _days_ago(36),
        "medications": [
            {"rxnorm_cui": "6142", "drug_name": "Lithium Carbonate", "dose": "300 mg", "route": "PO", "frequency": "TID", "start_offset": _days_ago(35)},
            {"rxnorm_cui": "5640", "drug_name": "Ibuprofen",          "dose": "400 mg", "route": "PO", "frequency": "TID", "start_offset": _days_ago(15)},
            {"rxnorm_cui": "8163", "drug_name": "Valproate",          "dose": "500 mg", "route": "PO", "frequency": "BID", "start_offset": _days_ago(35)},
        ],
        "alert_overrides": [],
    },
    {
        "mrn": "MRN-2025-0008",
        "full_name": "Thomas Martinez",
        "dob": date(1953, 2, 28),  # age 73 — anticoagulated + fungal infection
        "weight_kg": 83.0,
        "egfr": 55.0,
        "child_pugh_class": None,
        "created_at_offset": _days_ago(28),
        "medications": [
            {"rxnorm_cui": "11289", "drug_name": "Warfarin",    "dose": "7.5 mg", "route": "PO", "frequency": "Daily", "start_offset": _days_ago(27)},
            {"rxnorm_cui": "4450",  "drug_name": "Fluconazole", "dose": "200 mg", "route": "PO", "frequency": "Daily", "start_offset": _days_ago(7)},
            {"rxnorm_cui": "4501",  "drug_name": "Furosemide",  "dose": "40 mg",  "route": "PO", "frequency": "Daily", "start_offset": _days_ago(27)},
        ],
        "alert_overrides": [
            ("Fluconazole", "Warfarin", "overridden", "BENEFIT_OUTWEIGHS_RISK",
             "Systemic candidiasis requires fluconazole; warfarin dose reduced by 30% with daily INR monitoring. Hematology consulted."),
        ],
    },
    {
        "mrn": "MRN-2025-0009",
        "full_name": "Eleanor Kim",
        "dob": date(1961, 4, 19),  # age 65 — epilepsy + thyroid + contraception
        "weight_kg": 63.0,
        "egfr": 75.0,
        "child_pugh_class": None,
        "created_at_offset": _days_ago(22),
        "medications": [
            {"rxnorm_cui": "9532", "drug_name": "Carbamazepine",     "dose": "400 mg", "route": "PO", "frequency": "BID", "start_offset": _days_ago(21)},
            {"rxnorm_cui": "7523", "drug_name": "Oral Contraceptive", "dose": "30 mcg", "route": "PO", "frequency": "Daily", "start_offset": _days_ago(21)},
            {"rxnorm_cui": "8021", "drug_name": "Levothyroxine",     "dose": "100 mcg", "route": "PO", "frequency": "QAM", "start_offset": _days_ago(21)},
        ],
        "alert_overrides": [
            ("Carbamazepine", "Oral Contraceptive", "acknowledged", None, None),
        ],
    },
    {
        "mrn": "MRN-2025-0010",
        "full_name": "David Patel",
        "dob": date(1968, 10, 11),  # age 57 — transplant + severe CKD
        "weight_kg": 88.0,
        "egfr": 24.0,               # severe CKD — amplifies polypharmacy risk
        "child_pugh_class": "A",
        "created_at_offset": _days_ago(15),
        "medications": [
            {"rxnorm_cui": "6912",  "drug_name": "Cyclosporine",          "dose": "150 mg",  "route": "PO", "frequency": "BID", "start_offset": _days_ago(14)},
            {"rxnorm_cui": "7356",  "drug_name": "Diltiazem",             "dose": "120 mg",  "route": "PO", "frequency": "BID", "start_offset": _days_ago(14)},
            {"rxnorm_cui": "5503",  "drug_name": "Tacrolimus",            "dose": "5 mg",    "route": "PO", "frequency": "BID", "start_offset": _days_ago(14)},
            {"rxnorm_cui": "7654",  "drug_name": "Azithromycin",          "dose": "500 mg",  "route": "PO", "frequency": "Daily", "start_offset": _days_ago(5)},
            {"rxnorm_cui": "4501",  "drug_name": "Furosemide",            "dose": "80 mg",   "route": "PO", "frequency": "BID", "start_offset": _days_ago(14)},
            {"rxnorm_cui": "8832",  "drug_name": "Spironolactone",        "dose": "25 mg",   "route": "PO", "frequency": "Daily", "start_offset": _days_ago(14)},
            {"rxnorm_cui": "1343",  "drug_name": "Metoprolol Succinate",  "dose": "50 mg",   "route": "PO", "frequency": "Daily", "start_offset": _days_ago(14)},
            {"rxnorm_cui": "9532",  "drug_name": "Mycophenolate Mofetil", "dose": "750 mg",  "route": "PO", "frequency": "BID", "start_offset": _days_ago(14)},
        ],
        "alert_overrides": [],
    },
    {
        "mrn": "MRN-2025-0011",
        "full_name": "Barbara Nguyen",
        "dob": date(1942, 6, 4),   # age 83 — ESRD, hepatic impairment
        "weight_kg": 52.0,
        "egfr": 18.0,              # ESRD — critical amplifier
        "child_pugh_class": "B",
        "created_at_offset": _days_ago(8),
        "medications": [
            {"rxnorm_cui": "11289", "drug_name": "Warfarin",            "dose": "2.5 mg",   "route": "PO", "frequency": "Daily", "start_offset": _days_ago(7)},
            {"rxnorm_cui": "3488",  "drug_name": "Digoxin",             "dose": "0.0625 mg","route": "PO", "frequency": "Daily", "start_offset": _days_ago(7)},
            {"rxnorm_cui": "703",   "drug_name": "Amiodarone",          "dose": "100 mg",   "route": "PO", "frequency": "Daily", "start_offset": _days_ago(7)},
            {"rxnorm_cui": "4501",  "drug_name": "Furosemide",          "dose": "80 mg",    "route": "PO", "frequency": "BID",  "start_offset": _days_ago(7)},
            {"rxnorm_cui": "8832",  "drug_name": "Spironolactone",      "dose": "12.5 mg",  "route": "PO", "frequency": "Daily","start_offset": _days_ago(7)},
            {"rxnorm_cui": "1343",  "drug_name": "Metoprolol Tartrate", "dose": "12.5 mg",  "route": "PO", "frequency": "BID",  "start_offset": _days_ago(7)},
            {"rxnorm_cui": "5670",  "drug_name": "Atorvastatin",        "dose": "10 mg",    "route": "PO", "frequency": "Nightly","start_offset": _days_ago(7)},
            {"rxnorm_cui": "6809",  "drug_name": "Metformin",           "dose": "500 mg",   "route": "PO", "frequency": "Daily","start_offset": _days_ago(7)},
            {"rxnorm_cui": "36567", "drug_name": "Simvastatin",         "dose": "20 mg",    "route": "PO", "frequency": "Nightly","start_offset": _days_ago(7)},
            {"rxnorm_cui": "4450",  "drug_name": "Fluconazole",         "dose": "150 mg",   "route": "PO", "frequency": "Weekly","start_offset": _days_ago(3)},
        ],
        "alert_overrides": [
            ("Digoxin", "Amiodarone", "new", None, None),
            ("Fluconazole", "Warfarin", "acknowledged", None, None),
        ],
    },
]


async def _seed_interactions(db: AsyncSession) -> int:
    existing = await db.execute(select(DrugInteraction))
    existing_pairs = {
        (i.drug_a_cui, i.drug_b_cui)
        for i in existing.scalars().all()
    }
    added = 0
    for s in SAMPLE_INTERACTIONS:
        pair = (s["drug_a_cui"], s["drug_b_cui"])
        rev = (s["drug_b_cui"], s["drug_a_cui"])
        if pair not in existing_pairs and rev not in existing_pairs:
            db.add(DrugInteraction(id=str(uuid.uuid4()), **s))
            existing_pairs.add(pair)
            added += 1
    if added:
        await db.commit()
    return added


async def _run_ddi_check(
    db: AsyncSession,
    patient_id: str,
    meds: list,
    actor_id: str,
) -> list:
    """Replicate the DDI check logic inline without HTTP round-trip."""
    ints_result = await db.execute(select(DrugInteraction))
    all_interactions = ints_result.scalars().all()

    interaction_map = {}
    for inter in all_interactions:
        interaction_map[(inter.drug_a_cui, inter.drug_b_cui)] = inter
        interaction_map[(inter.drug_b_cui, inter.drug_a_cui)] = inter

    new_alerts = []
    for i in range(len(meds)):
        for j in range(i + 1, len(meds)):
            med_a, med_b = meds[i], meds[j]
            interaction = interaction_map.get((med_a.rxnorm_cui, med_b.rxnorm_cui))
            if interaction:
                existing = await db.execute(
                    select(ClinicalAlert).where(
                        ClinicalAlert.patient_id == patient_id,
                        ClinicalAlert.interaction_id == interaction.id,
                        ClinicalAlert.status.notin_(["resolved"]),
                    )
                )
                if existing.scalar_one_or_none():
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
        db.add(AuditLog(
            actor_id=actor_id,
            action="seed_ddi_check",
            entity_type="patient",
            entity_id=patient_id,
            details=json.dumps({"new_alerts": len(new_alerts)}),
        ))
        await db.commit()
        for a in new_alerts:
            await db.refresh(a)
    return new_alerts


async def _apply_alert_overrides(
    db: AsyncSession,
    patient_id: str,
    overrides: list,
    actor_id: str,
) -> None:
    """Set alert statuses and create OverrideAudit records where applicable."""
    alerts_result = await db.execute(
        select(ClinicalAlert).where(ClinicalAlert.patient_id == patient_id)
    )
    alerts = alerts_result.scalars().all()

    for drug_a_frag, drug_b_frag, status, reason_code, justification in overrides:
        for alert in alerts:
            a_match = drug_a_frag.lower() in alert.drug_a_name.lower() or drug_a_frag.lower() in alert.drug_b_name.lower()
            b_match = drug_b_frag.lower() in alert.drug_b_name.lower() or drug_b_frag.lower() in alert.drug_a_name.lower()
            if a_match and b_match:
                alert.status = status
                alert.assigned_to = actor_id
                alert.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)

                if status == "overridden" and reason_code:
                    override = OverrideAudit(
                        id=str(uuid.uuid4()),
                        alert_id=alert.id,
                        pharmacist_id=actor_id,
                        reason_code=reason_code,
                        justification_text=justification,
                    )
                    db.add(override)
                break

    await db.commit()


# Realistic Whisper-style consultation transcripts keyed by patient MRN.
# These power the "Voice ↔ Consultation Safety Audit" demo without any API key.
DEMO_VOICE_TRANSCRIPTS = {
    "MRN-2025-0001": [
        ("medication_reconciliation",
         "Patient is Margaret Wilson, seventy-five year old female, post-CABG one year ago. "
         "Today's reconciliation: warfarin five milligrams daily, aspirin eighty-one milligrams daily, "
         "digoxin one hundred twenty-five micrograms daily, amiodarone two hundred milligrams daily, "
         "simvastatin forty milligrams at night. Patient reports occasional bruising on forearms. "
         "Last INR was three point one — within target. Patient also mentioned taking over-the-counter "
         "ginkgo biloba for memory; advised her to stop given the warfarin interaction. "
         "Cardiology will recheck INR in seven days."),
    ],
    "MRN-2025-0002": [
        ("refill",
         "Robert Chen, sixty-eight, type two diabetes. Refill for metformin one thousand milligrams twice "
         "daily and simvastatin twenty milligrams nightly. Currently on a ten-day clarithromycin course for "
         "atypical pneumonia. Counseled patient that simvastatin and clarithromycin interact — agreed to "
         "hold simvastatin until the antibiotic course completes on the fourteenth. Patient confirmed "
         "understanding."),
    ],
    "MRN-2025-0005": [
        ("intake",
         "Sarah Johnson, forty-six year old, presenting for chronic lower back pain follow-up. "
         "Current meds: sertraline one hundred milligrams daily for major depressive disorder, "
         "gabapentin three hundred milligrams three times daily, tramadol fifty milligrams as needed "
         "up to three times daily. Patient reports good mood stability and adequate pain control. "
         "No serotonin-syndrome symptoms — no diaphoresis, tremor, or agitation reported. "
         "Advised her to avoid SSRIs from any future urgent-care visit without flagging tramadol."),
    ],
    "MRN-2025-0008": [
        ("discharge_counseling",
         "Discharge counseling for Thomas Martinez, seventy-three, post systemic candidiasis. "
         "Going home on fluconazole two hundred milligrams daily for fourteen more days, "
         "warfarin reduced to five milligrams daily — was seven point five before the antifungal — "
         "and furosemide forty milligrams daily. Patient instructed to obtain INR draw in three days. "
         "Hematology booked for follow-up next Tuesday. Patient verbalized understanding of bleed-precaution "
         "signs including melena, hematuria, and unusual bruising."),
    ],
    "MRN-2025-0010": [
        ("medication_reconciliation",
         "David Patel, fifty-seven, post-renal transplant, severe CKD with eGFR twenty-four. "
         "Immunosuppression: cyclosporine one fifty milligrams BID, tacrolimus five milligrams BID, "
         "mycophenolate mofetil seven fifty milligrams BID. Also on diltiazem one twenty milligrams BID, "
         "azithromycin five hundred milligrams daily for a five-day course, furosemide eighty milligrams BID, "
         "spironolactone twenty-five milligrams daily, metoprolol succinate fifty milligrams daily. "
         "Multiple CYP3A4 substrates with diltiazem and azithromycin — trough levels ordered for "
         "cyclosporine and tacrolimus on the third day. Patient counseled about grapefruit avoidance and "
         "the importance of strict timing for immunosuppressants."),
    ],
    "MRN-2025-0011": [
        ("intake",
         "Barbara Nguyen, eighty-three year old female, ESRD on conservative management, hepatic Child-Pugh B. "
         "Active meds reviewed: warfarin two point five milligrams daily, digoxin sixty-two point five "
         "micrograms daily, amiodarone one hundred milligrams daily, furosemide eighty milligrams twice daily, "
         "spironolactone twelve point five milligrams daily, metoprolol tartrate twelve point five milligrams "
         "twice daily, atorvastatin ten milligrams nightly, metformin five hundred milligrams daily — "
         "patient counseled to discontinue given eGFR eighteen — simvastatin twenty milligrams nightly — "
         "duplicate statin therapy, will discontinue — and fluconazole one fifty milligrams weekly for "
         "onychomycosis. Significant polypharmacy with critical risk band; suggested deprescribing "
         "consultation with geriatrics."),
        ("otc_review",
         "Follow-up OTC review with Barbara Nguyen. Patient asked about taking ibuprofen for knee pain — "
         "advised strongly against given warfarin co-administration and reduced renal function. "
         "Recommended topical capsaicin or acetaminophen up to two grams daily as alternative. "
         "Also discussed grapefruit interaction with amiodarone — patient confirmed she avoids it."),
    ],
}


async def _seed_voice_consultations(
    db: AsyncSession,
    patient: Patient,
    actor_id: str,
) -> int:
    """Create realistic voice consultation rows for selected demo patients."""
    transcripts = DEMO_VOICE_TRANSCRIPTS.get(patient.mrn, [])
    if not transcripts:
        return 0

    created = 0
    for idx, (consult_type, transcript) in enumerate(transcripts):
        # Stagger created_at by patient.created_at + days, so timeline looks natural
        offset_days = idx * 2
        created_at = patient.created_at + timedelta(days=offset_days)
        consultation = VoiceConsultation(
            id=str(uuid.uuid4()),
            patient_id=patient.id,
            pharmacist_id=actor_id,
            consultation_type=consult_type,
            voice_file_url=f"blob://rxsafe-consultations/demo_{patient.mrn}_{idx}.wav",
            voice_transcript=transcript,
            transcript_status="completed",
            provider="demo-seed",
            model="openai/whisper-large-v3",
            audio_duration_seconds=int(len(transcript.split()) * 0.5),
        )
        consultation.created_at = created_at
        consultation.updated_at = created_at
        db.add(consultation)
        created += 1

    if created:
        db.add(AuditLog(
            actor_id=actor_id,
            action="seed_voice_consultations",
            entity_type="patient",
            entity_id=patient.id,
            details=json.dumps({"count": created}),
        ))
        await db.commit()
    return created


async def _compute_polypharmacy(
    db: AsyncSession,
    patient: Patient,
    meds: list,
    actor_id: str,
) -> None:
    med_list = [{"drug_name": m.drug_name, "rxnorm_cui": m.rxnorm_cui} for m in meds]
    patient_ctx = {
        "egfr": patient.egfr,
        "child_pugh_class": patient.child_pugh_class,
        "weight_kg": patient.weight_kg,
    }
    risk_data = compute_polypharmacy_risk(med_list, patient_ctx)

    existing = await db.execute(
        select(PolypharmacyScore).where(PolypharmacyScore.patient_id == patient.id)
    )
    score = existing.scalar_one_or_none()

    if score:
        score.medication_count = len(meds)
        score.risk_band = risk_data["risk_band"]
        score.dbi_score = risk_data.get("dbi_score")
        score.ars_score = risk_data.get("ars_score")
        score.amplifiers_json = json.dumps(risk_data.get("amplifiers", []))
        score.computed_at = datetime.now(timezone.utc).replace(tzinfo=None)
    else:
        db.add(PolypharmacyScore(
            id=str(uuid.uuid4()),
            patient_id=patient.id,
            medication_count=len(meds),
            risk_band=risk_data["risk_band"],
            dbi_score=risk_data.get("dbi_score"),
            ars_score=risk_data.get("ars_score"),
            amplifiers_json=json.dumps(risk_data.get("amplifiers", [])),
        ))

    db.add(AuditLog(
        actor_id=actor_id,
        action="seed_polypharmacy",
        entity_type="patient",
        entity_id=patient.id,
        details=json.dumps({"risk_band": risk_data["risk_band"]}),
    ))
    await db.commit()


@router.post("")
async def seed_demo_data(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Idempotency guard — skip if first demo patient already exists
    existing_check = await db.execute(
        select(Patient).where(Patient.mrn == "MRN-2025-0001")
    )
    already_seeded = existing_check.scalar_one_or_none() is not None

    # Always ensure interactions are seeded
    new_interactions = await _seed_interactions(db)

    if already_seeded:
        patients_result = await db.execute(select(Patient))
        patient_count = len(patients_result.scalars().all())
        alerts_result = await db.execute(select(ClinicalAlert))
        alert_count = len(alerts_result.scalars().all())
        return {
            "status": "already_seeded",
            "patients": patient_count,
            "alerts": alert_count,
            "interactions_added": new_interactions,
            "message": "Demo data already present. Refresh the dashboard.",
        }

    patients_created = 0
    total_alerts = 0
    total_voice = 0

    for demo in DEMO_PATIENTS:
        overrides = demo.pop("alert_overrides")
        meds_data = demo.pop("medications")
        created_at_offset = demo.pop("created_at_offset", None)

        patient_kwargs = {k: v for k, v in demo.items()}
        patient = Patient(
            id=str(uuid.uuid4()),
            created_by=current_user.id,
            **patient_kwargs,
        )
        # Override created_at to stagger patient registration dates
        if created_at_offset:
            patient.created_at = datetime.combine(created_at_offset, datetime.min.time())
        db.add(patient)
        await db.commit()
        await db.refresh(patient)

        # Add medications
        meds = []
        for m in meds_data:
            start_offset = m.pop("start_offset", None)
            med = PatientMedication(
                id=str(uuid.uuid4()),
                patient_id=patient.id,
                added_by=current_user.id,
                is_active="true",
                source="ehr_import",
                start_date=start_offset if start_offset else date(2024, 1, 1),
                **m,
            )
            db.add(med)
            meds.append(med)
        await db.commit()
        for med in meds:
            await db.refresh(med)

        # Run DDI check
        new_alerts = await _run_ddi_check(db, patient.id, meds, current_user.id)
        total_alerts += len(new_alerts)

        # Apply alert status overrides
        if overrides:
            await _apply_alert_overrides(db, patient.id, overrides, current_user.id)

        # Compute polypharmacy score
        await _compute_polypharmacy(db, patient, meds, current_user.id)

        # Seed realistic voice consultations for the AI-feature demo
        total_voice += await _seed_voice_consultations(db, patient, current_user.id)

        patients_created += 1

    return {
        "status": "seeded",
        "patients": patients_created,
        "alerts": total_alerts,
        "interactions_added": new_interactions,
        "voice_consultations": total_voice,
        "message": (
            f"Demo data seeded: {patients_created} patients, {total_alerts} alerts, "
            f"{total_voice} voice consultations."
        ),
    }
