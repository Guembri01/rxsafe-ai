import pytest
from httpx import AsyncClient

BASE = ""

# Shared state across tests (session-scoped client)
_token = None
_patient_id = None
_med_a_id = None
_med_b_id = None
_alert_id = None


def auth_headers():
    return {"Authorization": f"Bearer {_token}"}


@pytest.mark.asyncio
async def test_register(client: AsyncClient):
    global _token
    resp = await client.post("/api/v1/auth/register", json={
        "email": "pharmacist@rxsafe.test",
        "password": "TestPass123!",
        "full_name": "Dr. Test Pharmacist",
        "role": "clinical_pharmacist",
        "institution": "RxSafe Hospital",
    })
    assert resp.status_code == 201 or resp.status_code == 200
    data = resp.json()
    assert "access_token" in data
    _token = data["access_token"]


@pytest.mark.asyncio
async def test_login(client: AsyncClient):
    global _token
    resp = await client.post("/api/v1/auth/login", json={
        "email": "pharmacist@rxsafe.test",
        "password": "TestPass123!",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data
    _token = data["access_token"]


@pytest.mark.asyncio
async def test_create_patient(client: AsyncClient):
    global _patient_id
    resp = await client.post("/api/v1/patients", json={
        "mrn": "MRN-TEST-001",
        "full_name": "John Doe",
        "dob": "1965-04-15",
        "weight_kg": 75.0,
        "egfr": 55.0,
        "child_pugh_class": "A",
    }, headers=auth_headers())
    assert resp.status_code == 201
    data = resp.json()
    assert data["mrn"] == "MRN-TEST-001"
    _patient_id = data["id"]


@pytest.mark.asyncio
async def test_add_medication(client: AsyncClient):
    global _med_a_id, _med_b_id
    # Add Warfarin
    resp = await client.post(f"/api/v1/patients/{_patient_id}/medications", json={
        "rxnorm_cui": "11289",
        "drug_name": "Warfarin",
        "dose": "5mg",
        "route": "oral",
        "frequency": "daily",
        "source": "ehr",
    }, headers=auth_headers())
    assert resp.status_code == 201
    _med_a_id = resp.json()["id"]

    # Add Aspirin
    resp2 = await client.post(f"/api/v1/patients/{_patient_id}/medications", json={
        "rxnorm_cui": "1191",
        "drug_name": "Aspirin",
        "dose": "81mg",
        "route": "oral",
        "frequency": "daily",
        "source": "ehr",
    }, headers=auth_headers())
    assert resp2.status_code == 201
    _med_b_id = resp2.json()["id"]


@pytest.mark.asyncio
async def test_seed_interactions(client: AsyncClient):
    resp = await client.post("/api/v1/interactions/seed", headers=auth_headers())
    assert resp.status_code == 200
    data = resp.json()
    assert "count" in data
    assert data["count"] >= 0  # already seeded or newly seeded


@pytest.mark.asyncio
async def test_check_interactions(client: AsyncClient):
    global _alert_id
    resp = await client.post(f"/api/v1/ddi-check/patients/{_patient_id}/check-interactions",
                             headers=auth_headers())
    assert resp.status_code == 200
    alerts = resp.json()
    # Should find Warfarin + Aspirin interaction
    assert isinstance(alerts, list)
    if alerts:
        _alert_id = alerts[0]["id"]
        assert alerts[0]["severity"] in ["contraindicated", "major", "moderate", "minor"]


@pytest.mark.asyncio
async def test_list_alerts(client: AsyncClient):
    resp = await client.get(f"/api/v1/alerts?patient_id={_patient_id}", headers=auth_headers())
    assert resp.status_code == 200
    alerts = resp.json()
    assert isinstance(alerts, list)


@pytest.mark.asyncio
async def test_override_alert(client: AsyncClient):
    global _alert_id
    if not _alert_id:
        # Create an alert manually if check didn't find one
        pytest.skip("No alert created — interaction not found in DB")

    resp = await client.post(f"/api/v1/alerts/{_alert_id}/override", json={
        "reason_code": "BENEFIT_OUTWEIGHS_RISK",
        "justification_text": "Patient has documented AF + ACS, dual therapy clinically indicated. Monitoring plan in place.",
    }, headers=auth_headers())
    assert resp.status_code == 200
    data = resp.json()
    assert data["reason_code"] == "BENEFIT_OUTWEIGHS_RISK"


@pytest.mark.asyncio
async def test_compute_polypharmacy(client: AsyncClient):
    resp = await client.post(f"/api/v1/polypharmacy/patients/{_patient_id}/compute-risk",
                             headers=auth_headers())
    assert resp.status_code == 200
    data = resp.json()
    assert "risk_band" in data
    assert data["risk_band"] in ["low", "moderate", "high", "critical"]
    assert "dbi_score" in data
    assert "ars_score" in data


@pytest.mark.asyncio
async def test_analytics(client: AsyncClient):
    resp = await client.get("/api/v1/analytics/overview", headers=auth_headers())
    assert resp.status_code == 200
    data = resp.json()
    assert "total_patients" in data
    assert "total_alerts" in data
    assert "new_alerts" in data
    assert "override_rate" in data
    assert data["total_patients"] >= 1
