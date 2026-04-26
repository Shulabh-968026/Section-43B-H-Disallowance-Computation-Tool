# AssureAI · §43B(h) MSME Disallowance — PRD

## Original Problem Statement
Build a high-precision module inside the MSS Assure app to quantify the exact tax
disallowance under Section 43B(h) of the Income Tax Act. Match year-end MSME
outstandings with subsequent-FY payments, classify creditors by sector / type /
capital-goods exclusion, and produce an audit-grade report.

## Core Requirements (static)
1. **Data import** — 3 inputs:
   - Year-end Excel (Ledger, Voucher, Bill Amount, Due Date, Analysis Type, > 45 Days, Overdue at Year End)
   - MSME profile grid (Sector / MSME Type / Capital Goods or Fund Creditor)
   - Subsequent-FY books JSON (Tally-style; Payment vouchers extracted)
2. **Computation engine**:
   - Exempt if Sector=Trading OR MSME Type=Medium OR Capital Goods=Yes → disallowance 0
   - Statutory due date: Outstanding Balance Report → source Due Date; FIFO → voucher date + 45 days
   - FIFO payment allocation per ledger (with rapidfuzz name matching, 85% threshold)
   - Disallowed if payment date > statutory due date OR bill unpaid in subsequent FY
   - Year-end flagged bills auto-Disallowed
3. **Reporting**: Summary KPIs (Total Outstanding, Total Exempt, Final Disallowance) clickable for drill-down. Audit table with Creditor/Invoice/Bill Date/Amount/Statutory Due Date/Payment Date/Delay/Status. Excel export with Summary, Audit Detail, Disclaimers sheets.
4. **Disclaimers**: GST-inclusive gross amount; 45-day statutory maximum assumption.

## User Personas
- **Tax Auditor / Chartered Accountant** — primary user; needs precision and a tax-audit-ready Excel.
- **Audit Partner / Reviewer** — drills into KPI cards to validate numbers.

## Architecture
- **Backend** FastAPI + MongoDB + pandas/openpyxl + rapidfuzz + xlsxwriter
- **Frontend** React 19 + Shadcn UI + Tailwind + Lucide
- **Endpoints** /api/sessions, /api/sessions/{sid}/{yearend|template|profiles|profiles/upload|payments|compute|results|export}

## Implemented (2026-04-26)
- ✅ Session-scoped workflow with persisted state in MongoDB
- ✅ Year-end Excel parser (works with the supplied AssureAI report format)
- ✅ MSME profile auto-population + editable Shadcn Select grid + Excel template download
- ✅ Tally JSON parser (Payment voucher extraction, party-ledger amount extraction)
- ✅ FIFO computation engine with fuzzy ledger matching (85% threshold)
- ✅ Three-card clickable Summary dashboard with drill-down filtering
- ✅ Status-coloured audit table with delay days, reason, due date basis
- ✅ Multi-sheet Excel export (Summary / Audit Detail / Disclaimers)
- ✅ Swiss high-contrast Light theme per design_guidelines.json

### Iteration 2 (2026-04-26)
- ✅ Three-step navigation: `/clients` → `/clients/:cid` (9-module catalog) → `/clients/:cid/utilities/43bh` (workbench)
- ✅ Client model + auto-seeded "ABC Textile Mills" (file A-504, Single)
- ✅ Sidebar shell (MSS × Assure / Audit Utilities) matching reference design
- ✅ 9-module catalog: 43BH MSME Disallowance + Clause 44 - 3CD enabled (LIVE), other 7 "Coming Soon"
- ✅ Sessions are now scoped to a client_id; `/sessions?client_id=...` filter
- ✅ Add Client dialog (name + file_no + Single/Group)
- ✅ Bug fix: MSME Profile editable grid now refreshes after Excel import (useEffect dep on `session?.profiles` array)
- ✅ 14/14 iteration-2 backend tests pass · frontend e2e verified

## Backlog
- **P1** Multi-FY history view with comparison metrics
- **P1** Bulk MSME-number lookup against the official Udyam registry API
- **P2** Auth (Emergent Google or JWT) and per-CA workspace
- **P2** Save/load named "scenarios" (e.g., aggressive vs. conservative interpretation)
- **P2** Charts (top creditors by disallowance, monthly delay heatmap)
- **P2** Backend file-size limits + rate-limiting before public exposure
- **P3** Refactor server.py into routers/services modules
- **P3** Move bills/profiles/payments into separate collections to scale beyond MongoDB 16 MB doc limit

## Sample Data
- /app/sample_data/yearend.xlsx (65 bills, 29 unique creditors)
- /app/sample_data/template.xlsx (29 classified creditor profiles)
- /app/sample_data/payments.json (Tally export, 318 Payment vouchers)

## Verified Numbers (sample run)
- Total Outstanding: ₹33,44,769
- Total Exempt: ₹3,21,053
- Final Disallowance §43B(h): ₹28,54,490
- 51 disallowed · 6 allowed · 8 exempt (out of 65 bills)
