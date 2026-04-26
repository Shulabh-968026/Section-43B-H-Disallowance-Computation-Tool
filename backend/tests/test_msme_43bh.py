"""End-to-end backend tests for AssureAI 43B(h) MSME Disallowance API."""
import io
import os
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://msme-tax-compliance.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"

YEAREND_PATH = "/app/sample_data/yearend.xlsx"
TEMPLATE_PATH = "/app/sample_data/template.xlsx"
PAYMENTS_PATH = "/app/sample_data/payments.json"


# Shared session id across tests (ordered)
@pytest.fixture(scope="module")
def session_state():
    return {}


# ---------- Health & session creation ----------
def test_root():
    r = requests.get(f"{API}/")
    assert r.status_code == 200
    data = r.json()
    assert data.get("status") == "ok"


def test_create_session(session_state):
    r = requests.post(f"{API}/sessions", json={"name": "TEST_43Bh", "fy": "2022-23"})
    assert r.status_code == 200, r.text
    data = r.json()
    assert "id" in data
    assert data["name"] == "TEST_43Bh"
    assert data["fy"] == "2022-23"
    assert data["has_yearend"] is False
    assert data["yearend_count"] == 0
    session_state["sid"] = data["id"]


def test_list_sessions(session_state):
    r = requests.get(f"{API}/sessions")
    assert r.status_code == 200
    arr = r.json()
    assert isinstance(arr, list)
    sids = [s["id"] for s in arr]
    assert session_state["sid"] in sids


def test_get_session_initial(session_state):
    sid = session_state["sid"]
    r = requests.get(f"{API}/sessions/{sid}")
    assert r.status_code == 200
    data = r.json()
    for k in ("has_yearend", "has_profiles", "has_payments", "has_results",
             "yearend_count", "profile_count", "payment_count"):
        assert k in data, f"missing {k}"
    assert data["yearend_count"] == 0


# ---------- Year-end upload ----------
def test_upload_yearend(session_state):
    sid = session_state["sid"]
    with open(YEAREND_PATH, "rb") as f:
        files = {"file": ("yearend.xlsx", f, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}
        r = requests.post(f"{API}/sessions/{sid}/yearend", files=files)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["bill_count"] == 65, f"expected 65 got {d['bill_count']}"
    assert d["unique_ledgers"] == 29
    assert d["profile_count"] == 29


def test_session_after_yearend(session_state):
    sid = session_state["sid"]
    r = requests.get(f"{API}/sessions/{sid}")
    assert r.status_code == 200
    d = r.json()
    assert d["has_yearend"] is True
    assert d["yearend_count"] == 65
    assert d["profile_count"] == 29


# ---------- Template download ----------
def test_template_download(session_state):
    sid = session_state["sid"]
    r = requests.get(f"{API}/sessions/{sid}/template")
    assert r.status_code == 200
    assert "attachment" in r.headers.get("Content-Disposition", "")
    assert r.headers.get("Content-Type", "").startswith("application/vnd.openxmlformats")
    # Validate it's a valid xlsx with profile content
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(r.content))
    assert "MSME Profiles" in wb.sheetnames
    ws = wb["MSME Profiles"]
    rows = list(ws.iter_rows(values_only=True))
    # header + 29 ledger rows
    assert len(rows) >= 30
    assert rows[0][0] == "Creditor Name"


# ---------- Profiles JSON update ----------
def test_update_profiles_json(session_state):
    sid = session_state["sid"]
    # Make first ledger Trading -> exempt; second Medium -> exempt
    r = requests.get(f"{API}/sessions/{sid}")
    profiles = r.json().get("profiles", [])
    if len(profiles) < 2:
        pytest.skip("not enough profiles")
    profiles[0]["sector"] = "Trading"
    profiles[1]["msme_type"] = "Medium"
    payload = {"profiles": [
        {
            "ledger_name": p["ledger_name"],
            "msme_number": p.get("msme_number", ""),
            "sector": p.get("sector", ""),
            "msme_type": p.get("msme_type", ""),
            "capital_goods": p.get("capital_goods", ""),
        } for p in profiles
    ]}
    r = requests.put(f"{API}/sessions/{sid}/profiles", json=payload)
    assert r.status_code == 200
    assert r.json()["profile_count"] == len(profiles)


# ---------- Profiles xlsx upload ----------
def test_upload_profiles_xlsx(session_state):
    sid = session_state["sid"]
    with open(TEMPLATE_PATH, "rb") as f:
        files = {"file": ("template.xlsx", f, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}
        r = requests.post(f"{API}/sessions/{sid}/profiles/upload", files=files)
    assert r.status_code == 200, r.text
    assert r.json()["profile_count"] == 29


# ---------- Payments upload ----------
def test_upload_payments(session_state):
    sid = session_state["sid"]
    with open(PAYMENTS_PATH, "rb") as f:
        files = {"file": ("payments.json", f, "application/json")}
        r = requests.post(f"{API}/sessions/{sid}/payments", files=files)
    assert r.status_code == 200, r.text
    pc = r.json()["payment_count"]
    assert pc > 0
    # Around 255 expected
    assert 200 <= pc <= 350, f"payment_count={pc} out of expected range"


# ---------- Compute & verify totals ----------
def test_compute_and_verify(session_state):
    sid = session_state["sid"]
    r = requests.post(f"{API}/sessions/{sid}/compute", timeout=60)
    assert r.status_code == 200, r.text
    res = r.json()
    s = res["summary"]
    rows = res["audit_rows"]

    # Required keys
    for k in ("total_outstanding", "total_exempt", "final_disallowance", "bill_count",
             "disallowed_count", "allowed_count", "exempt_count", "computed_at"):
        assert k in s, f"missing {k} in summary"

    assert s["bill_count"] == 65
    # Tolerances
    assert abs(s["total_outstanding"] - 3344769) < 10000, s["total_outstanding"]
    assert abs(s["final_disallowance"] - 2854490) < 10000, s["final_disallowance"]
    assert abs(s["total_exempt"] - 321053) < 10000, s["total_exempt"]
    assert s["disallowed_count"] == 51, s["disallowed_count"]
    assert s["allowed_count"] == 6, s["allowed_count"]
    assert s["exempt_count"] == 8, s["exempt_count"]

    # Disallowed row checks
    disallowed = [r for r in rows if r["status"] == "Disallowed"]
    assert disallowed
    d0 = disallowed[0]
    assert d0["disallowance"] > 0
    assert d0["reason"]
    assert d0["statutory_due_date"]

    # Exempt row checks - sector=Trading or msme_type=Medium or capital_goods=Yes => disallowance==0
    exempt = [r for r in rows if r["status"] == "Exempt"]
    assert exempt
    for e in exempt:
        assert e["disallowance"] == 0
        cond = (e.get("sector") == "Trading") or (e.get("msme_type") == "Medium") or (e.get("capital_goods") == "Yes")
        assert cond, f"Exempt row has no exemption condition: {e}"

    # FIFO row uses voucher_date+45
    fifo = [r for r in rows if r["analysis_type"] == "FIFO"]
    if fifo:
        f0 = fifo[0]
        assert f0["due_date_basis"] == "FIFO + 45 days"

    # Outstanding Balance Report uses Source Due Date when present
    obr_with_due = [r for r in rows if r["analysis_type"] != "FIFO" and r["source_due_date"]]
    if obr_with_due:
        assert obr_with_due[0]["due_date_basis"] == "Source Due Date"
        assert obr_with_due[0]["statutory_due_date"] == obr_with_due[0]["source_due_date"]


# ---------- Get results ----------
def test_get_results_persisted(session_state):
    sid = session_state["sid"]
    r = requests.get(f"{API}/sessions/{sid}/results")
    assert r.status_code == 200
    res = r.json()
    assert res["summary"]["bill_count"] == 65


# ---------- Export xlsx ----------
def test_export_xlsx(session_state):
    sid = session_state["sid"]
    r = requests.get(f"{API}/sessions/{sid}/export")
    assert r.status_code == 200
    assert "attachment" in r.headers.get("Content-Disposition", "")
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(r.content))
    for sh in ("Summary", "Audit Detail", "Disclaimers"):
        assert sh in wb.sheetnames


# ---------- Delete session (cleanup) ----------
def test_delete_session(session_state):
    sid = session_state["sid"]
    r = requests.delete(f"{API}/sessions/{sid}")
    assert r.status_code == 200
    # Verify gone
    r = requests.get(f"{API}/sessions/{sid}")
    assert r.status_code == 404
