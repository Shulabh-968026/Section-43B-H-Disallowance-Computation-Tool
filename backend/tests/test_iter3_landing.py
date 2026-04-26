"""Iteration 3: Landing-page changes — SessionOut new fields, FY filter, source filename capture."""
import os
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://msme-tax-compliance.preview.emergentagent.com").rstrip("/")
SAMPLE = "/app/sample_data"


@pytest.fixture(scope="module")
def http():
    s = requests.Session()
    return s


@pytest.fixture(scope="module")
def seed_cid(http):
    r = http.get(f"{BASE_URL}/api/clients", timeout=30)
    assert r.status_code == 200
    arr = r.json()
    assert len(arr) >= 1
    seed = next((c for c in arr if c.get("file_no") == "A-504"), arr[0])
    return seed["id"]


# --- SessionOut model includes new fields ---
def test_sessions_list_includes_new_fields(http, seed_cid):
    r = http.get(f"{BASE_URL}/api/sessions", params={"client_id": seed_cid}, timeout=30)
    assert r.status_code == 200
    sessions = r.json()
    assert isinstance(sessions, list)
    if not sessions:
        pytest.skip("No sessions to validate fields against")
    s0 = sessions[0]
    for k in ("scope", "source_filename", "payments_filename", "generated_by", "fy", "client_id", "created_at"):
        assert k in s0, f"missing field {k}"
    assert s0["generated_by"] in ("S Dhananjayan",) or s0["generated_by"]
    assert s0["scope"] in ("Single scope",) or s0["scope"]


# --- create session with FY literal ---
def test_create_session_with_fy_literal(http, seed_cid):
    payload = {"client_id": seed_cid, "fy": "FY 2023-24", "name": "TEST_iter3_run"}
    r = http.post(f"{BASE_URL}/api/sessions", json=payload, timeout=30)
    assert r.status_code == 200
    data = r.json()
    assert data["fy"] == "FY 2023-24"
    assert data["client_id"] == seed_cid
    assert data["scope"] == "Single scope"
    assert data["generated_by"] == "S Dhananjayan"
    assert data["source_filename"] == ""
    assert data["payments_filename"] == ""

    sid = data["id"]
    # GET via list filtered
    r2 = http.get(f"{BASE_URL}/api/sessions", params={"client_id": seed_cid}, timeout=30)
    assert r2.status_code == 200
    ids = [s["id"] for s in r2.json()]
    assert sid in ids
    # cleanup
    http.delete(f"{BASE_URL}/api/sessions/{sid}", timeout=30)


# --- yearend captures source_filename ---
def test_yearend_captures_filename(http, seed_cid):
    create = http.post(f"{BASE_URL}/api/sessions", json={"client_id": seed_cid, "fy": "FY 2022-23", "name": "TEST_yefname"}, timeout=30).json()
    sid = create["id"]
    try:
        with open(f"{SAMPLE}/yearend.xlsx", "rb") as f:
            up = http.post(
                f"{BASE_URL}/api/sessions/{sid}/yearend",
                files={"file": ("yearend.xlsx", f, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
                timeout=60,
            )
        assert up.status_code == 200
        data = up.json()
        assert data["bill_count"] > 0

        # verify session list reflects the filename
        ls = http.get(f"{BASE_URL}/api/sessions", params={"client_id": seed_cid}, timeout=30).json()
        match = next((s for s in ls if s["id"] == sid), None)
        assert match is not None
        assert match["source_filename"] == "yearend.xlsx"
    finally:
        http.delete(f"{BASE_URL}/api/sessions/{sid}", timeout=30)


# --- payments captures filename ---
def test_payments_captures_filename(http, seed_cid):
    create = http.post(f"{BASE_URL}/api/sessions", json={"client_id": seed_cid, "fy": "FY 2022-23", "name": "TEST_pname"}, timeout=30).json()
    sid = create["id"]
    try:
        with open(f"{SAMPLE}/payments.json", "rb") as f:
            up = http.post(
                f"{BASE_URL}/api/sessions/{sid}/payments",
                files={"file": ("payments.json", f, "application/json")},
                timeout=60,
            )
        assert up.status_code == 200

        ls = http.get(f"{BASE_URL}/api/sessions", params={"client_id": seed_cid}, timeout=30).json()
        match = next((s for s in ls if s["id"] == sid), None)
        assert match is not None
        assert match["payments_filename"] == "payments.json"
    finally:
        http.delete(f"{BASE_URL}/api/sessions/{sid}", timeout=30)


# --- list filtered by client_id ---
def test_list_sessions_filtered_by_client(http, seed_cid):
    r = http.get(f"{BASE_URL}/api/sessions", params={"client_id": seed_cid}, timeout=30)
    assert r.status_code == 200
    for s in r.json():
        assert s["client_id"] == seed_cid


# --- full lifecycle still works under new flow ---
def test_full_lifecycle_smoke(http, seed_cid):
    s = http.post(f"{BASE_URL}/api/sessions", json={"client_id": seed_cid, "fy": "FY 2022-23", "name": "TEST_lifecycle"}, timeout=30).json()
    sid = s["id"]
    try:
        with open(f"{SAMPLE}/yearend.xlsx", "rb") as f:
            up = http.post(f"{BASE_URL}/api/sessions/{sid}/yearend", files={"file": ("yearend.xlsx", f)}, timeout=60)
        assert up.status_code == 200

        with open(f"{SAMPLE}/template.xlsx", "rb") as f:
            up2 = http.post(f"{BASE_URL}/api/sessions/{sid}/profiles/upload", files={"file": ("template.xlsx", f)}, timeout=60)
        assert up2.status_code == 200

        with open(f"{SAMPLE}/payments.json", "rb") as f:
            up3 = http.post(f"{BASE_URL}/api/sessions/{sid}/payments", files={"file": ("payments.json", f)}, timeout=60)
        assert up3.status_code == 200

        comp = http.post(f"{BASE_URL}/api/sessions/{sid}/compute", timeout=120)
        assert comp.status_code == 200
        summary = comp.json()["summary"]
        assert summary["bill_count"] > 0

        exp = http.get(f"{BASE_URL}/api/sessions/{sid}/export", timeout=60)
        assert exp.status_code == 200
        assert "spreadsheet" in exp.headers.get("content-type", "")
    finally:
        http.delete(f"{BASE_URL}/api/sessions/{sid}", timeout=30)
