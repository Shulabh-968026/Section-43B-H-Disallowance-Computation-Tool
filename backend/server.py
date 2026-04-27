"""AssureAI 43B(h) MSME Disallowance Computation - Backend."""
from __future__ import annotations

import io
import json
import logging
import os
import uuid
from datetime import datetime, timedelta, timezone, date
from pathlib import Path
from typing import Any, Optional

import pandas as pd
from fastapi import APIRouter, FastAPI, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field
from rapidfuzz import fuzz, process
from starlette.middleware.cors import CORSMiddleware

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

mongo_url = os.environ["MONGO_URL"]
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ["DB_NAME"]]

app = FastAPI(title="AssureAI 43B(h) MSME Disallowance API")
api_router = APIRouter(prefix="/api")

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# Constants
STATUTORY_DAYS = 45
FUZZY_THRESHOLD = 85
SECTOR_OPTIONS = ["Manufacturing", "Services", "Trading"]
MSME_TYPE_OPTIONS = ["Micro", "Small", "Medium"]


# ============================ Pydantic Models ============================
class SessionCreate(BaseModel):
    name: Optional[str] = None
    fy: Optional[str] = None  # e.g., "2022-23"
    client_id: Optional[str] = None


class SessionOut(BaseModel):
    id: str
    client_id: Optional[str] = None
    name: Optional[str] = None
    fy: Optional[str] = None
    scope: Optional[str] = "Single scope"
    source_filename: Optional[str] = ""
    payments_filename: Optional[str] = ""
    generated_by: Optional[str] = "S Dhananjayan"
    created_at: str
    has_yearend: bool = False
    has_profiles: bool = False
    has_payments: bool = False
    has_results: bool = False
    yearend_count: int = 0
    profile_count: int = 0
    payment_count: int = 0


class ClientCreate(BaseModel):
    name: str
    file_no: Optional[str] = ""
    client_type: Optional[str] = "Single"  # Single / Group


class ClientOut(BaseModel):
    id: str
    name: str
    file_no: Optional[str] = ""
    client_type: Optional[str] = "Single"
    created_at: str


class ProfileRow(BaseModel):
    ledger_name: str
    msme_number: Optional[str] = None
    sector: Optional[str] = None  # Manufacturing/Services/Trading
    msme_type: Optional[str] = None  # Micro/Small/Medium
    capital_goods: Optional[str] = None  # Yes/No


class ProfilesUpdate(BaseModel):
    profiles: list[ProfileRow]


# ============================ Helpers ============================
def _norm_str(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and pd.isna(v):
        return ""
    return str(v).strip()


def _parse_date(v: Any) -> Optional[str]:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    if isinstance(v, (datetime, pd.Timestamp)):
        return v.date().isoformat()
    if isinstance(v, date):
        return v.isoformat()
    s = str(v).strip()
    if not s:
        return None
    try:
        return pd.to_datetime(s).date().isoformat()
    except Exception:
        return None


def _to_float(v: Any) -> float:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return 0.0
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def _date_from_iso(s: Optional[str]) -> Optional[date]:
    if not s:
        return None
    try:
        return datetime.fromisoformat(s).date()
    except Exception:
        return None


# ============================ Excel Parsing ============================
def parse_yearend_excel(content: bytes) -> list[dict]:
    """Parse the Year-End MSME Ageing Excel file."""
    bio = io.BytesIO(content)
    xl = pd.ExcelFile(bio)
    # Use first sheet by default
    sheet = xl.sheet_names[0]
    df = pd.read_excel(bio, sheet_name=sheet)
    df.columns = [str(c).strip() for c in df.columns]

    # Column map (case-insensitive lookup)
    cols = {c.lower(): c for c in df.columns}

    def col(name: str) -> Optional[str]:
        return cols.get(name.lower())

    bills: list[dict] = []
    for _, row in df.iterrows():
        ledger = _norm_str(row.get(col("Ledger Name"), ""))
        if not ledger:
            continue
        analysis = _norm_str(row.get(col("Analysis Type"), ""))
        voucher_no = _norm_str(row.get(col("Voucher No"), ""))
        voucher_date = _parse_date(row.get(col("Voucher Date")))
        bill_amount = _to_float(row.get(col("Bill Amount")))
        due_date = _parse_date(row.get(col("Due Date")))
        gt_45 = _to_float(row.get(col("> 45 Days")))
        overdue_year_end = _to_float(row.get(col("Overdue at Year End")))

        bills.append({
            "id": str(uuid.uuid4()),
            "ledger_name": ledger,
            "is_msme": bool(row.get(col("Is MSME"), True)) if col("Is MSME") else True,
            "analysis_type": analysis,
            "voucher_no": voucher_no,
            "voucher_date": voucher_date,
            "bill_amount": bill_amount,
            "due_date": due_date,
            "gt_45_days": gt_45,
            "overdue_at_year_end": overdue_year_end,
        })
    return bills


def parse_payments_json(content: bytes) -> list[dict]:
    """Parse Tally-style JSON; extract Payment vouchers per ledger."""
    data = json.loads(content)
    out: list[dict] = []
    vouchers = data.get("vouchers", []) if isinstance(data, dict) else []

    for v in vouchers:
        if v.get("voucherTypeName") != "Payment":
            continue
        pay_date = _parse_date(v.get("date"))
        # Sum of negative party-ledger entries (party ledger gets debited / amount goes negative)
        for entry in v.get("ledgerEntries", []) or []:
            if entry.get("isPartyLedger") != "Yes":
                continue
            amt = _to_float(entry.get("amount"))
            # Payment to creditor → party ledger entry shows negative amount.
            # But in this Tally export, party shows -ve when paid OUT. Take abs of -ve only.
            if amt >= 0:
                continue
            ledger = _norm_str(entry.get("ledger"))
            if not ledger:
                continue
            out.append({
                "id": str(uuid.uuid4()),
                "ledger_name": ledger,
                "payment_date": pay_date,
                "amount": abs(amt),
                "voucher_number": _norm_str(v.get("voucherNumber")),
                "narration": _norm_str(v.get("narration")),
            })
    return out


# ============================ Computation Engine ============================
def compute_disallowance(
    bills: list[dict],
    profiles: list[dict],
    payments: list[dict],
    force_fifo: bool = False,
) -> dict:
    """Apply Section 43B(h) rules: Exemption -> Statutory Due Date -> FIFO payment match -> Status."""
    # Profile lookup: exact (lower) + fuzzy fallback
    profile_by_name = {p["ledger_name"].strip().lower(): p for p in profiles}
    profile_keys = list(profile_by_name.keys())

    def find_profile(ledger: str) -> Optional[dict]:
        key = ledger.strip().lower()
        if key in profile_by_name:
            return profile_by_name[key]
        if profile_keys:
            match = process.extractOne(key, profile_keys, scorer=fuzz.token_set_ratio)
            if match and match[1] >= FUZZY_THRESHOLD:
                return profile_by_name[match[0]]
        return None

    # Group payments by ledger (using fuzzy bucket on bill ledger names)
    bill_ledgers = sorted({b["ledger_name"] for b in bills})
    bill_lower_to_orig = {b.lower(): b for b in bill_ledgers}
    bill_keys = list(bill_lower_to_orig.keys())

    payments_by_bill_ledger: dict[str, list[dict]] = {b: [] for b in bill_ledgers}
    for p in payments:
        pl_lower = p["ledger_name"].strip().lower()
        if pl_lower in bill_lower_to_orig:
            payments_by_bill_ledger[bill_lower_to_orig[pl_lower]].append(p)
            continue
        if not bill_keys:
            continue
        match = process.extractOne(pl_lower, bill_keys, scorer=fuzz.token_set_ratio)
        if match and match[1] >= FUZZY_THRESHOLD:
            payments_by_bill_ledger[bill_lower_to_orig[match[0]]].append(p)

    # Sort payments by date asc per ledger
    for k in payments_by_bill_ledger:
        payments_by_bill_ledger[k].sort(key=lambda x: x["payment_date"] or "9999-12-31")

    # Sort bills by voucher_date asc per ledger (FIFO allocation)
    bills_sorted = sorted(
        bills, key=lambda b: (b["ledger_name"], b["voucher_date"] or "9999-12-31")
    )

    # For each ledger, FIFO-allocate payments to bills
    # We track remaining_unpaid per bill and earliest_clear_date once fully paid.
    ledger_groups: dict[str, list[dict]] = {}
    for b in bills_sorted:
        ledger_groups.setdefault(b["ledger_name"], []).append(b)

    audit_rows: list[dict] = []

    for ledger, ledger_bills in ledger_groups.items():
        profile = find_profile(ledger)
        sector = (profile or {}).get("sector") or ""
        msme_type = (profile or {}).get("msme_type") or ""
        capital_goods = (profile or {}).get("capital_goods") or ""

        is_exempt = (
            sector == "Trading"
            or msme_type == "Medium"
            or capital_goods == "Yes"
        )

        # Allocate payments via FIFO
        ledger_payments = list(payments_by_bill_ledger.get(ledger, []))
        # Build a simulated FIFO allocation: each bill gets paid sequentially; track per-bill clear-date
        bill_clear_info: dict[str, dict] = {}
        pay_idx = 0
        pay_remaining = ledger_payments[pay_idx]["amount"] if ledger_payments else 0.0

        for b in ledger_bills:
            need = b["bill_amount"]
            applied_payments: list[dict] = []
            while need > 0.001 and pay_idx < len(ledger_payments):
                if pay_remaining <= 0.001:
                    pay_idx += 1
                    if pay_idx >= len(ledger_payments):
                        break
                    pay_remaining = ledger_payments[pay_idx]["amount"]
                    continue
                applied = min(need, pay_remaining)
                applied_payments.append({
                    "payment_date": ledger_payments[pay_idx]["payment_date"],
                    "amount": applied,
                    "voucher_number": ledger_payments[pay_idx].get("voucher_number"),
                })
                need -= applied
                pay_remaining -= applied
            fully_paid = need <= 0.001
            clear_date = applied_payments[-1]["payment_date"] if (fully_paid and applied_payments) else None
            bill_clear_info[b["id"]] = {
                "fully_paid": fully_paid,
                "clear_date": clear_date,
                "applied_payments": applied_payments,
                "remaining_unpaid": max(0.0, need),
            }

        # Build audit rows
        for b in ledger_bills:
            info = bill_clear_info.get(b["id"], {"fully_paid": False, "clear_date": None, "applied_payments": [], "remaining_unpaid": b["bill_amount"]})

            # Statutory due date
            fifo_forced = False
            if force_fifo:
                vd = _date_from_iso(b["voucher_date"])
                stat_due = (vd + timedelta(days=STATUTORY_DAYS)).isoformat() if vd else None
                due_basis = "FIFO Forced"
                # Mark only when source was OBR with a due_date — i.e. force actually overrode something
                if b["analysis_type"] != "FIFO" and b["due_date"]:
                    fifo_forced = True
                else:
                    fifo_forced = False
            elif b["analysis_type"] == "FIFO":
                vd = _date_from_iso(b["voucher_date"])
                stat_due = (vd + timedelta(days=STATUTORY_DAYS)).isoformat() if vd else None
                due_basis = "FIFO + 45 days"
            else:
                # Outstanding Balance Report: prefer source Due Date; fallback to voucher+45
                if b["due_date"]:
                    stat_due = b["due_date"]
                    due_basis = "Source Due Date"
                else:
                    vd = _date_from_iso(b["voucher_date"])
                    stat_due = (vd + timedelta(days=STATUTORY_DAYS)).isoformat() if vd else None
                    due_basis = "Fallback +45 days"

            stat_due_d = _date_from_iso(stat_due)
            clear_d = _date_from_iso(info["clear_date"])
            payment_date = info["clear_date"]

            # Delay days (if paid)
            delay_days: Optional[int] = None
            if clear_d and stat_due_d:
                delay_days = (clear_d - stat_due_d).days

            # Year-end flag override
            year_end_flagged = (b["gt_45_days"] > 0) or (b["overdue_at_year_end"] > 0)

            # Status & disallowance
            if is_exempt:
                status = "Exempt"
                disallowance = 0.0
                reason = f"Excluded: Sector={sector or '-'}, Type={msme_type or '-'}, CapitalGoods={capital_goods or '-'}"
            else:
                if year_end_flagged and not info["fully_paid"]:
                    status = "Disallowed"
                    disallowance = b["bill_amount"]
                    reason = "Already overdue at year-end and unpaid in subsequent FY"
                elif not info["fully_paid"]:
                    status = "Disallowed"
                    disallowance = b["bill_amount"]
                    reason = "Bill remains unpaid in subsequent FY records"
                elif clear_d and stat_due_d and clear_d > stat_due_d:
                    status = "Disallowed"
                    disallowance = b["bill_amount"]
                    reason = f"Paid {delay_days} day(s) after statutory due date"
                else:
                    status = "Allowed"
                    disallowance = 0.0
                    reason = "Paid within statutory limit"

            audit_rows.append({
                "id": b["id"],
                "ledger_name": ledger,
                "voucher_no": b["voucher_no"],
                "voucher_date": b["voucher_date"],
                "bill_amount": round(b["bill_amount"], 2),
                "analysis_type": b["analysis_type"],
                "source_due_date": b["due_date"],
                "statutory_due_date": stat_due,
                "due_date_basis": due_basis,
                "payment_date": payment_date,
                "delay_days": delay_days,
                "status": status,
                "disallowance": round(disallowance, 2),
                "reason": reason,
                "year_end_flag": "> 45 Days" if b["gt_45_days"] > 0 else ("Overdue at Year End" if b["overdue_at_year_end"] > 0 else ""),
                "fully_paid": info["fully_paid"],
                "remaining_unpaid": round(info["remaining_unpaid"], 2),
                "applied_payments": info["applied_payments"],
                "sector": sector,
                "msme_type": msme_type,
                "capital_goods": capital_goods,
                "fifo_forced": fifo_forced,
            })

    # KPI summary
    total_outstanding = sum(r["bill_amount"] for r in audit_rows)
    total_exempt = sum(r["bill_amount"] for r in audit_rows if r["status"] == "Exempt")
    total_disallowed = sum(r["disallowance"] for r in audit_rows)
    total_allowed = sum(r["bill_amount"] for r in audit_rows if r["status"] == "Allowed")

    summary = {
        "total_outstanding": round(total_outstanding, 2),
        "total_exempt": round(total_exempt, 2),
        "total_allowed": round(total_allowed, 2),
        "final_disallowance": round(total_disallowed, 2),
        "bill_count": len(audit_rows),
        "disallowed_count": sum(1 for r in audit_rows if r["status"] == "Disallowed"),
        "allowed_count": sum(1 for r in audit_rows if r["status"] == "Allowed"),
        "exempt_count": sum(1 for r in audit_rows if r["status"] == "Exempt"),
        "fifo_forced_count": sum(1 for r in audit_rows if r.get("fifo_forced")),
        "force_fifo": bool(force_fifo),
        "computed_at": datetime.now(timezone.utc).isoformat(),
    }

    return {"summary": summary, "audit_rows": audit_rows}


# ============================ API Endpoints ============================
@api_router.get("/")
async def root():
    return {"app": "AssureAI 43B(h) MSME Disallowance API", "status": "ok"}


# ----- Clients -----
async def _ensure_seed_client() -> dict:
    """Ensure ABC Textile Mills seed client exists; attach orphan sessions to it."""
    seed = await db.clients.find_one({"file_no": "A-504"}, {"_id": 0})
    if not seed:
        seed = {
            "id": str(uuid.uuid4()),
            "name": "ABC Textile Mills",
            "file_no": "A-504",
            "client_type": "Single",
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        await db.clients.insert_one(seed)
    # Attach any session without client_id to the seed client (one-time migration)
    await db.sessions.update_many(
        {"$or": [{"client_id": {"$exists": False}}, {"client_id": None}, {"client_id": ""}]},
        {"$set": {"client_id": seed["id"]}},
    )
    return seed


@api_router.get("/clients", response_model=list[ClientOut])
async def list_clients():
    await _ensure_seed_client()
    docs = await db.clients.find({}, {"_id": 0}).sort("created_at", 1).to_list(500)
    return [ClientOut(**d) for d in docs]


@api_router.get("/clients/{cid}", response_model=ClientOut)
async def get_client(cid: str):
    await _ensure_seed_client()
    doc = await db.clients.find_one({"id": cid}, {"_id": 0})
    if not doc:
        raise HTTPException(404, "Client not found")
    return ClientOut(**doc)


@api_router.post("/clients", response_model=ClientOut)
async def create_client(payload: ClientCreate):
    cid = str(uuid.uuid4())
    doc = {
        "id": cid,
        "name": payload.name,
        "file_no": payload.file_no or "",
        "client_type": payload.client_type or "Single",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.clients.insert_one(doc)
    return ClientOut(**doc)


@api_router.post("/sessions", response_model=SessionOut)
async def create_session(payload: SessionCreate):
    sid = str(uuid.uuid4())
    # Default to seed client when client_id missing
    client_id = payload.client_id
    if not client_id:
        seed = await _ensure_seed_client()
        client_id = seed["id"]
    doc = {
        "id": sid,
        "client_id": client_id,
        "name": payload.name or "Untitled Computation",
        "fy": payload.fy or "",
        "scope": "Single scope",
        "source_filename": "",
        "payments_filename": "",
        "generated_by": "S Dhananjayan",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "yearend_bills": [],
        "profiles": [],
        "payments": [],
        "results": None,
    }
    await db.sessions.insert_one(doc)
    return _session_summary(doc)


@api_router.get("/sessions", response_model=list[SessionOut])
async def list_sessions(client_id: Optional[str] = None):
    query: dict = {}
    if client_id:
        query["client_id"] = client_id
    docs = await db.sessions.find(query, {"_id": 0}).sort("created_at", -1).to_list(200)
    return [_session_summary(d) for d in docs]


@api_router.get("/sessions/{sid}")
async def get_session(sid: str):
    doc = await db.sessions.find_one({"id": sid}, {"_id": 0})
    if not doc:
        raise HTTPException(404, "Session not found")
    # Augment with summary flags so frontend can read uniformly
    doc["has_yearend"] = bool(doc.get("yearend_bills"))
    doc["has_profiles"] = bool(doc.get("profiles"))
    doc["has_payments"] = bool(doc.get("payments"))
    doc["has_results"] = bool(doc.get("results"))
    doc["yearend_count"] = len(doc.get("yearend_bills") or [])
    doc["profile_count"] = len(doc.get("profiles") or [])
    doc["payment_count"] = len(doc.get("payments") or [])
    return doc


@api_router.delete("/sessions/{sid}")
async def delete_session(sid: str):
    result = await db.sessions.delete_one({"id": sid})
    if result.deleted_count == 0:
        raise HTTPException(404, "Session not found")
    return {"deleted": True}


@api_router.post("/sessions/{sid}/yearend")
async def upload_yearend(sid: str, file: UploadFile = File(...)):
    doc = await db.sessions.find_one({"id": sid}, {"_id": 0})
    if not doc:
        raise HTTPException(404, "Session not found")
    content = await file.read()
    try:
        bills = parse_yearend_excel(content)
    except Exception as e:
        logger.exception("yearend parse failed")
        raise HTTPException(400, f"Failed to parse Excel: {e}")

    # Pre-populate profile rows from unique ledgers if profiles empty
    if not doc.get("profiles"):
        unique_ledgers = sorted({b["ledger_name"] for b in bills})
        profiles = [
            {
                "ledger_name": ldg,
                "msme_number": "",
                "sector": "",
                "msme_type": "",
                "capital_goods": "",
            }
            for ldg in unique_ledgers
        ]
    else:
        profiles = doc["profiles"]

    await db.sessions.update_one(
        {"id": sid},
        {"$set": {
            "yearend_bills": bills,
            "profiles": profiles,
            "results": None,
            "source_filename": file.filename or "",
        }},
    )
    return {
        "bill_count": len(bills),
        "unique_ledgers": len({b["ledger_name"] for b in bills}),
        "profile_count": len(profiles),
    }


@api_router.get("/sessions/{sid}/template")
async def download_template(sid: str):
    """Download a pre-populated MSME profile template Excel."""
    doc = await db.sessions.find_one({"id": sid}, {"_id": 0})
    if not doc:
        raise HTTPException(404, "Session not found")
    profiles = doc.get("profiles") or []
    if not profiles:
        # Fall back to unique ledgers from yearend bills
        profiles = [
            {"ledger_name": ldg, "msme_number": "", "sector": "", "msme_type": "", "capital_goods": ""}
            for ldg in sorted({b["ledger_name"] for b in doc.get("yearend_bills", [])})
        ]

    df = pd.DataFrame([
        {
            "Creditor Name": p["ledger_name"],
            "MSME Number": p.get("msme_number", ""),
            "Sector": p.get("sector", ""),
            "MSME Type": p.get("msme_type", ""),
            "Capital goods Creditor / Fund Creditor": p.get("capital_goods", ""),
        }
        for p in profiles
    ])

    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="xlsxwriter") as writer:
        df.to_excel(writer, sheet_name="MSME Profiles", index=False)
        ws = writer.sheets["MSME Profiles"]
        ws.set_column("A:A", 35)
        ws.set_column("B:B", 22)
        ws.set_column("C:E", 18)
        # data validations
        ws.data_validation(1, 2, len(df) + 1, 2, {"validate": "list", "source": SECTOR_OPTIONS})
        ws.data_validation(1, 3, len(df) + 1, 3, {"validate": "list", "source": MSME_TYPE_OPTIONS})
        ws.data_validation(1, 4, len(df) + 1, 4, {"validate": "list", "source": ["Yes", "No"]})

    output.seek(0)
    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="MSME_Profile_Template_{sid[:8]}.xlsx"'},
    )


@api_router.put("/sessions/{sid}/profiles")
async def update_profiles(sid: str, payload: ProfilesUpdate):
    doc = await db.sessions.find_one({"id": sid}, {"_id": 0})
    if not doc:
        raise HTTPException(404, "Session not found")
    profiles = [p.model_dump() for p in payload.profiles]
    await db.sessions.update_one({"id": sid}, {"$set": {"profiles": profiles, "results": None}})
    return {"profile_count": len(profiles)}


@api_router.post("/sessions/{sid}/profiles/upload")
async def upload_profiles(sid: str, file: UploadFile = File(...)):
    doc = await db.sessions.find_one({"id": sid}, {"_id": 0})
    if not doc:
        raise HTTPException(404, "Session not found")
    content = await file.read()
    try:
        df = pd.read_excel(io.BytesIO(content))
        df.columns = [str(c).strip() for c in df.columns]
        cols = {c.lower(): c for c in df.columns}

        def col(name: str) -> Optional[str]:
            return cols.get(name.lower())

        profiles = []
        for _, row in df.iterrows():
            ledger = _norm_str(row.get(col("Creditor Name") or col("Ledger Name") or "Creditor Name"))
            if not ledger:
                continue
            profiles.append({
                "ledger_name": ledger,
                "msme_number": _norm_str(row.get(col("MSME Number"))) if col("MSME Number") else "",
                "sector": _norm_str(row.get(col("Sector"))) if col("Sector") else "",
                "msme_type": _norm_str(row.get(col("MSME Type"))) if col("MSME Type") else "",
                "capital_goods": _norm_str(row.get(col("Capital goods Creditor / Fund Creditor")) or row.get(col("Capital Goods")))
                if (col("Capital goods Creditor / Fund Creditor") or col("Capital Goods")) else "",
            })
    except Exception as e:
        logger.exception("profile parse failed")
        raise HTTPException(400, f"Failed to parse Excel: {e}")

    await db.sessions.update_one({"id": sid}, {"$set": {"profiles": profiles, "results": None}})
    return {"profile_count": len(profiles)}


@api_router.post("/sessions/{sid}/payments")
async def upload_payments(sid: str, file: UploadFile = File(...)):
    doc = await db.sessions.find_one({"id": sid}, {"_id": 0})
    if not doc:
        raise HTTPException(404, "Session not found")
    content = await file.read()
    try:
        payments = parse_payments_json(content)
    except Exception as e:
        logger.exception("payments parse failed")
        raise HTTPException(400, f"Failed to parse JSON: {e}")
    await db.sessions.update_one(
        {"id": sid},
        {"$set": {
            "payments": payments,
            "results": None,
            "payments_filename": file.filename or "",
        }},
    )
    return {"payment_count": len(payments)}


@api_router.post("/sessions/{sid}/compute")
async def compute_session(sid: str, force_fifo: bool = False):
    doc = await db.sessions.find_one({"id": sid}, {"_id": 0})
    if not doc:
        raise HTTPException(404, "Session not found")
    bills = doc.get("yearend_bills", [])
    if not bills:
        raise HTTPException(400, "Year-end bills not uploaded")
    profiles = doc.get("profiles", [])
    payments = doc.get("payments", [])
    result = compute_disallowance(bills, profiles, payments, force_fifo=force_fifo)
    await db.sessions.update_one({"id": sid}, {"$set": {"results": result}})
    return result


@api_router.get("/sessions/{sid}/results")
async def get_results(sid: str):
    doc = await db.sessions.find_one({"id": sid}, {"_id": 0})
    if not doc:
        raise HTTPException(404, "Session not found")
    if not doc.get("results"):
        raise HTTPException(404, "No results yet — run /compute first")
    return doc["results"]


@api_router.get("/sessions/{sid}/export")
async def export_results(sid: str):
    doc = await db.sessions.find_one({"id": sid}, {"_id": 0})
    if not doc:
        raise HTTPException(404, "Session not found")
    res = doc.get("results")
    if not res:
        raise HTTPException(400, "Run computation first")

    rows = res["audit_rows"]
    summary = res["summary"]

    df = pd.DataFrame([
        {
            "Creditor": r["ledger_name"],
            "Invoice #": r["voucher_no"],
            "Bill Date": r["voucher_date"],
            "Amount (INR)": r["bill_amount"],
            "Analysis Type": r["analysis_type"],
            "Source Due Date": r["source_due_date"] or "",
            "Statutory Due Date": r["statutory_due_date"] or "",
            "Due Date Basis": r["due_date_basis"],
            "FIFO Forced": "Yes" if r.get("fifo_forced") else "",
            "Payment Date": r["payment_date"] or "",
            "Delay Days": r["delay_days"] if r["delay_days"] is not None else "",
            "Year-End Flag": r["year_end_flag"],
            "Sector": r["sector"],
            "MSME Type": r["msme_type"],
            "Capital Goods/Fund": r["capital_goods"],
            "Status": r["status"],
            "Disallowance (INR)": r["disallowance"],
            "Reason": r["reason"],
        }
        for r in rows
    ])

    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="xlsxwriter") as writer:
        # Summary sheet
        summary_df = pd.DataFrame([
            ["Total Outstanding (INR)", summary["total_outstanding"]],
            ["Total Exempt (INR)", summary["total_exempt"]],
            ["Total Allowed (INR)", summary["total_allowed"]],
            ["Final Disallowance u/s 43B(h) (INR)", summary["final_disallowance"]],
            ["Bill Count", summary["bill_count"]],
            ["Disallowed Count", summary["disallowed_count"]],
            ["Allowed Count", summary["allowed_count"]],
            ["Exempt Count", summary["exempt_count"]],
            ["Force FIFO Applied", "Yes" if summary.get("force_fifo") else "No"],
            ["FIFO Forced Bill Count", summary.get("fifo_forced_count", 0)],
            ["Computed At (UTC)", summary["computed_at"]],
        ], columns=["Metric", "Value"])
        summary_df.to_excel(writer, sheet_name="Summary", index=False)

        df.to_excel(writer, sheet_name="Audit Detail", index=False)

        # Disclaimers sheet
        disc_df = pd.DataFrame([
            ["Disclaimer 1", "Outstanding amount includes GST; disallowance is calculated on the gross amount for conservative compliance."],
            ["Disclaimer 2", "In the absence of a tracked credit agreement, a statutory maximum of 45 days is assumed."],
            ["Disclaimer 3", "When 'Force FIFO' is enabled, all bills are evaluated against Voucher Date + 45 days, ignoring any source Due Date provided by the books."],
        ], columns=["#", "Note"])
        disc_df.to_excel(writer, sheet_name="Disclaimers", index=False)

        # Format widths
        for sheet_name, frame in [("Summary", summary_df), ("Audit Detail", df), ("Disclaimers", disc_df)]:
            ws = writer.sheets[sheet_name]
            for i, col in enumerate(frame.columns):
                width = max(14, min(40, int(frame[col].astype(str).map(len).max() if len(frame) else 12) + 2))
                ws.set_column(i, i, width)

    output.seek(0)
    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="AssureAI_43Bh_Audit_{sid[:8]}.xlsx"'
        },
    )


def _session_summary(doc: dict) -> SessionOut:
    return SessionOut(
        id=doc["id"],
        client_id=doc.get("client_id"),
        name=doc.get("name"),
        fy=doc.get("fy"),
        scope=doc.get("scope") or "Single scope",
        source_filename=doc.get("source_filename") or "",
        payments_filename=doc.get("payments_filename") or "",
        generated_by=doc.get("generated_by") or "S Dhananjayan",
        created_at=doc.get("created_at", ""),
        has_yearend=bool(doc.get("yearend_bills")),
        has_profiles=bool(doc.get("profiles")),
        has_payments=bool(doc.get("payments")),
        has_results=bool(doc.get("results")),
        yearend_count=len(doc.get("yearend_bills") or []),
        profile_count=len(doc.get("profiles") or []),
        payment_count=len(doc.get("payments") or []),
    )


@app.on_event("startup")
async def _startup_seed():
    try:
        await _ensure_seed_client()
    except Exception:
        logger.exception("seed client failed")


# ============================ App wiring ============================
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
