"""Iteration 2 backend tests: Clients endpoints + client-scoped sessions + 43BH lifecycle."""
import io
import os
import pytest
import requests

BASE_URL = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")
API = f"{BASE_URL}/api"

YEAREND_PATH = "/app/sample_data/yearend.xlsx"
TEMPLATE_PATH = "/app/sample_data/template.xlsx"
PAYMENTS_PATH = "/app/sample_data/payments.json"


@pytest.fixture(scope="module")
def state():
    return {}


# ---- Clients ----
def test_list_clients_seeded(state):
    r = requests.get(f"{API}/clients")
    assert r.status_code == 200
    arr = r.json()
    assert isinstance(arr, list) and len(arr) >= 1
    abc = next((c for c in arr if c.get("file_no") == "A-504"), None)
    assert abc is not None, f"seeded ABC client not found: {arr}"
    assert abc["name"] == "ABC Textile Mills"
    assert abc["client_type"] == "Single"
    assert isinstance(abc["id"], str) and len(abc["id"]) > 0
    state["seed_cid"] = abc["id"]


def test_get_client_by_id(state):
    cid = state["seed_cid"]
    r = requests.get(f"{API}/clients/{cid}")
    assert r.status_code == 200
    d = r.json()
    assert d["id"] == cid
    assert d["name"] == "ABC Textile Mills"
    assert d["file_no"] == "A-504"


def test_get_client_404():
    r = requests.get(f"{API}/clients/does-not-exist-xyz")
    assert r.status_code == 404


def test_create_client(state):
    payload = {"name": "TEST_Co", "file_no": "T-001", "client_type": "Group"}
    r = requests.post(f"{API}/clients", json=payload)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["name"] == "TEST_Co"
    assert d["file_no"] == "T-001"
    assert d["client_type"] == "Group"
    assert "id" in d
    state["new_cid"] = d["id"]
    # Verify persisted via GET
    r2 = requests.get(f"{API}/clients/{d['id']}")
    assert r2.status_code == 200
    assert r2.json()["name"] == "TEST_Co"


# ---- Sessions client-scoped ----
def test_create_session_with_client(state):
    cid = state["seed_cid"]
    r = requests.post(f"{API}/sessions", json={"client_id": cid, "fy": "2022-23", "name": "TEST_iter2_session"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["client_id"] == cid
    assert d["fy"] == "2022-23"
    state["sid"] = d["id"]


def test_list_sessions_filtered_by_client(state):
    cid = state["seed_cid"]
    sid = state["sid"]
    r = requests.get(f"{API}/sessions", params={"client_id": cid})
    assert r.status_code == 200
    arr = r.json()
    assert any(s["id"] == sid for s in arr)
    # All returned must belong to cid
    for s in arr:
        assert s["client_id"] == cid

    # New client should have no sessions
    cid2 = state["new_cid"]
    r2 = requests.get(f"{API}/sessions", params={"client_id": cid2})
    assert r2.status_code == 200
    arr2 = r2.json()
    assert all(s["client_id"] == cid2 for s in arr2)
    assert not any(s["id"] == sid for s in arr2)


def test_get_session_includes_client_id(state):
    sid = state["sid"]
    r = requests.get(f"{API}/sessions/{sid}")
    assert r.status_code == 200
    d = r.json()
    assert "client_id" in d
    assert d["client_id"] == state["seed_cid"]


# ---- Full 43BH lifecycle ----
def test_yearend_upload(state):
    sid = state["sid"]
    with open(YEAREND_PATH, "rb") as f:
        files = {"file": ("yearend.xlsx", f,
                          "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}
        r = requests.post(f"{API}/sessions/{sid}/yearend", files=files)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["bill_count"] == 65
    assert d["unique_ledgers"] == 29
    assert d["profile_count"] == 29


def test_profile_upload(state):
    sid = state["sid"]
    with open(TEMPLATE_PATH, "rb") as f:
        files = {"file": ("template.xlsx", f,
                          "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}
        r = requests.post(f"{API}/sessions/{sid}/profiles/upload", files=files)
    assert r.status_code == 200, r.text
    assert r.json()["profile_count"] == 29


def test_payments_upload(state):
    sid = state["sid"]
    with open(PAYMENTS_PATH, "rb") as f:
        files = {"file": ("payments.json", f, "application/json")}
        r = requests.post(f"{API}/sessions/{sid}/payments", files=files)
    assert r.status_code == 200, r.text
    pc = r.json()["payment_count"]
    assert pc > 0


def test_compute_totals(state):
    sid = state["sid"]
    r = requests.post(f"{API}/sessions/{sid}/compute", timeout=60)
    assert r.status_code == 200, r.text
    s = r.json()["summary"]
    assert s["bill_count"] == 65
    assert abs(s["total_outstanding"] - 3344769) < 10000
    assert abs(s["final_disallowance"] - 2854490) < 10000
    assert abs(s["total_exempt"] - 321053) < 10000
    assert s["disallowed_count"] == 51
    assert s["allowed_count"] == 6
    assert s["exempt_count"] == 8


def test_template_download(state):
    sid = state["sid"]
    r = requests.get(f"{API}/sessions/{sid}/template")
    assert r.status_code == 200
    assert r.headers.get("Content-Type", "").startswith("application/vnd.openxmlformats")
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(r.content))
    assert "MSME Profiles" in wb.sheetnames


def test_export_xlsx(state):
    sid = state["sid"]
    r = requests.get(f"{API}/sessions/{sid}/export")
    assert r.status_code == 200
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(r.content))
    for sh in ("Summary", "Audit Detail", "Disclaimers"):
        assert sh in wb.sheetnames


def test_delete_session(state):
    sid = state["sid"]
    r = requests.delete(f"{API}/sessions/{sid}")
    assert r.status_code == 200
    r2 = requests.get(f"{API}/sessions/{sid}")
    assert r2.status_code == 404
