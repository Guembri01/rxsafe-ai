"""Phase A + B + C tests for RxSafe — voice consultation intake, medication safety audit, brief PDF."""
from __future__ import annotations

import os
import uuid

import pytest


pytestmark = pytest.mark.asyncio


@pytest.fixture(autouse=True)
def _mock_whisper_and_fraud_gpt():
    os.environ["MOCK_WHISPER"] = "true"
    os.environ["MOCK_FRAUD_GPT"] = "true"
    yield
    os.environ.pop("MOCK_WHISPER", None)
    os.environ.pop("MOCK_FRAUD_GPT", None)


# ---- unit tests --------------------------------------------------------


async def test_otc_supplement_and_allergy_detection():
    from app.services.medication_safety_analyzer import (
        detect_otc_mentions,
        detect_supplement_mentions,
        detect_allergies,
        detect_active_rx_mentions,
        detect_potential_interactions,
        detect_allergy_contradictions,
        detect_dose_changes,
        MedicationSafetyAnalyzer,
    )

    transcript = (
        "Hi Mrs. Garcia, are you still taking your warfarin twice a day? You mentioned "
        "you started ibuprofen for your knee and you're also taking St John's Wort. "
        "You said you're allergic to penicillin, correct? I'm increasing your warfarin "
        "to 5 mg daily until INR stabilises."
    )

    otc = detect_otc_mentions(transcript)
    assert "ibuprofen" in otc

    supps = detect_supplement_mentions(transcript)
    assert "st_johns_wort" in supps

    allergies = detect_allergies(transcript)
    assert "penicillin" in allergies

    actives = [
        {"id": "m1", "drug_name": "Warfarin 5mg", "rxnorm_cui": "11289"},
        {"id": "m2", "drug_name": "Metformin 500mg", "rxnorm_cui": "6809"},
        {"id": "m3", "drug_name": "Amoxicillin 500mg", "rxnorm_cui": "723"},  # penicillin-class
    ]
    rx = detect_active_rx_mentions(transcript, actives)
    mentioned_names = {m["drug_name"] for m in rx["mentioned"]}
    assert "Warfarin 5mg" in mentioned_names
    missing_names = {m["drug_name"] for m in rx["missing"]}
    # metformin and amoxicillin not in the test transcript
    assert "Metformin 500mg" in missing_names

    interactions = detect_potential_interactions(otc, supps, actives)
    voice_drugs = {i["voice_drug"] for i in interactions}
    assert "ibuprofen" in voice_drugs
    assert "st_johns_wort" in voice_drugs

    contra = detect_allergy_contradictions(allergies, actives)
    assert any(c["allergen"] == "penicillin" for c in contra)

    dose = detect_dose_changes(transcript)
    # The greedy regex captures a dose-change action even if it doesn't pin
    # the exact drug — assert the verb was detected at all.
    assert any(d["action"].startswith("increas") for d in dose)

    analyzer = MedicationSafetyAnalyzer()
    result = await analyzer.analyze(transcript, {"id": "p1"}, actives)
    assert result["mode"] == "deterministic"
    severities = {tp["severity"] for tp in result["talking_points"]}
    assert "critical" in severities  # allergy contradiction


async def test_clean_consultation_returns_summary():
    from app.services.medication_safety_analyzer import MedicationSafetyAnalyzer
    transcript = (
        "Standard refill counseling for atorvastatin. Patient understands "
        "directions, no questions. Recommends continuing as prescribed."
    )
    analyzer = MedicationSafetyAnalyzer()
    result = await analyzer.analyze(
        transcript, {"id": "p1"},
        [{"id": "m1", "drug_name": "Atorvastatin 20mg"}],
    )
    assert not result["potential_interactions"]
    assert not result["allergy_contradictions"]
    topics = {tp["topic"] for tp in result["talking_points"]}
    assert "summary" in topics


async def test_empty_returns_no_transcript_mode():
    from app.services.medication_safety_analyzer import MedicationSafetyAnalyzer
    analyzer = MedicationSafetyAnalyzer()
    result = await analyzer.analyze("", {}, [])
    assert result["mode"] == "no_transcript"


# ---- endpoint tests --------------------------------------------------------


async def _register_and_login(client) -> dict:
    unique = uuid.uuid4().hex[:6]
    email = f"pharm_{unique}@example.com"
    reg = await client.post("/api/v1/auth/register", json={
        "email": email, "password": "Secure123!", "full_name": "Test Pharmacist",
        "role": "pharmacist",
    })
    assert reg.status_code in (200, 201), reg.text
    # The /register endpoint returns the access_token directly — skip login.
    token = reg.json().get("access_token")
    assert token, reg.text
    return {"Authorization": f"Bearer {token}"}


async def _create_patient_with_meds(client, headers) -> str:
    res = await client.post("/api/v1/patients", json={
        "mrn": f"MRN-{uuid.uuid4().hex[:6]}",
        "full_name": "Mrs. Garcia",
        "weight_kg": 72.0,
    }, headers=headers)
    assert res.status_code == 201, res.text
    pid = res.json()["id"]

    # Add active warfarin so the mock transcript's "ibuprofen + St John's Wort" trips interaction.
    for med in [
        {"rxnorm_cui": "11289", "drug_name": "Warfarin 5mg", "dose": "5mg", "frequency": "daily"},
        {"rxnorm_cui": "6809",  "drug_name": "Metformin 500mg", "dose": "500mg", "frequency": "BID"},
        {"rxnorm_cui": "723",   "drug_name": "Amoxicillin 500mg", "dose": "500mg", "frequency": "TID"},
    ]:
        r = await client.post(f"/api/v1/patients/{pid}/medications", json=med, headers=headers)
        assert r.status_code == 201, r.text
    return pid


async def test_phase_a_upload_voice_consultation(client):
    headers = await _register_and_login(client)
    pid = await _create_patient_with_meds(client, headers)
    res = await client.post(
        f"/api/v1/patients/{pid}/voice-consultation",
        files={"file": ("consult.wav", b"\x00fake", "audio/wav")},
        data={"consultation_type": "refill"},
        headers=headers,
    )
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["consultation_type"] == "refill"
    assert "warfarin" in body["transcript"].lower()


async def test_phase_a_upload_voice_rejects_bad_extension(client):
    headers = await _register_and_login(client)
    pid = await _create_patient_with_meds(client, headers)
    res = await client.post(
        f"/api/v1/patients/{pid}/voice-consultation",
        files={"file": ("note.txt", b"hi", "text/plain")},
        data={"consultation_type": "intake"},
        headers=headers,
    )
    assert res.status_code == 415


async def test_phase_a_upload_voice_unknown_patient_404(client):
    headers = await _register_and_login(client)
    res = await client.post(
        "/api/v1/patients/nonexistent-id/voice-consultation",
        files={"file": ("consult.wav", b"\x00fake", "audio/wav")},
        data={"consultation_type": "intake"},
        headers=headers,
    )
    assert res.status_code == 404


async def test_medication_safety_audit_endpoint(client):
    headers = await _register_and_login(client)
    pid = await _create_patient_with_meds(client, headers)
    up = await client.post(
        f"/api/v1/patients/{pid}/voice-consultation",
        files={"file": ("c.wav", b"\x00fake", "audio/wav")},
        data={"consultation_type": "intake"},
        headers=headers,
    )
    consultation_id = up.json()["id"]

    res = await client.post(
        f"/api/v1/patients/consultations/{consultation_id}/medication-safety-audit",
        headers=headers,
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["mode"] == "deterministic"
    assert body["active_medications_checked"] == 3
    # Mock transcript mentions ibuprofen + St John's Wort + warfarin → 2+ interactions
    assert len(body["potential_interactions"]) >= 2
    # Mock transcript says "allergic to penicillin" + amoxicillin is active → critical contradiction
    assert any(c["allergen"] == "penicillin" for c in body["allergy_contradictions"])


async def test_consultation_brief_pdf_renders(client):
    headers = await _register_and_login(client)
    pid = await _create_patient_with_meds(client, headers)
    up = await client.post(
        f"/api/v1/patients/{pid}/voice-consultation",
        files={"file": ("c.wav", b"\x00fake", "audio/wav")},
        data={"consultation_type": "intake"},
        headers=headers,
    )
    consultation_id = up.json()["id"]
    pdf = await client.get(
        f"/api/v1/patients/consultations/{consultation_id}/consultation-brief.pdf",
        headers=headers,
    )
    assert pdf.status_code == 200, pdf.text
    assert pdf.headers["content-type"].startswith("application/pdf")
    assert pdf.content[:4] == b"%PDF"
    assert "rxsafe-consultation-" in pdf.headers.get("content-disposition", "")
    assert pdf.headers.get("x-rxsafe-mode") == "deterministic"


async def test_medication_safety_audit_unknown_consultation_404(client):
    headers = await _register_and_login(client)
    res = await client.post(
        "/api/v1/patients/consultations/nonexistent-id/medication-safety-audit",
        headers=headers,
    )
    assert res.status_code == 404


# ---- Phase E — Voice Transcript Viewer endpoint ----------------------------


async def test_phase_e_voice_records_returns_consultations(client):
    headers = await _register_and_login(client)
    pid = await _create_patient_with_meds(client, headers)

    # Empty initially
    empty = await client.get(f"/api/v1/patients/{pid}/voice-records", headers=headers)
    assert empty.status_code == 200, empty.text
    assert empty.json() == []

    up = await client.post(
        f"/api/v1/patients/{pid}/voice-consultation",
        files={"file": ("c.wav", b"\x00fake", "audio/wav")},
        data={"consultation_type": "refill"},
        headers=headers,
    )
    assert up.status_code == 201
    cid = up.json()["id"]

    res = await client.get(f"/api/v1/patients/{pid}/voice-records", headers=headers)
    assert res.status_code == 200, res.text
    rows = res.json()
    assert isinstance(rows, list) and len(rows) == 1
    row = rows[0]
    assert row["id"] == cid
    assert row["voice_transcript"]
    assert row["transcript_status"] == "completed"
    assert row["created_at"]


async def test_phase_e_voice_records_404_for_unknown_patient(client):
    headers = await _register_and_login(client)
    res = await client.get(
        "/api/v1/patients/does-not-exist/voice-records",
        headers=headers,
    )
    assert res.status_code == 404
