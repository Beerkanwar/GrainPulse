# GrainPulse Implementation Plan
**Bokaro Spirits and Allied Industries Private Limited (BSAIPL)**
**Version:** 1.0.0
**Target Environment:** Local Docker & Native Development / Production Architecture
**Author:** Lead Architect & Senior Full-Stack Engineering Team

---

## 1. Executive Overview & Architectural Principles

GrainPulse is an industrial-grade distillery procurement, production, inventory, and profitability intelligence platform designed for Bokaro Spirits and Allied Industries Private Limited (BSAIPL). The application provides management with an auditable, real-time decision-support layer connecting grain procurement, quality inspection, inventory movements, production runs, and utilities to deliver accurate landed costs, conversion yields, and variable manufacturing cost per KL and KLAA.

### Key Architectural Tenets
1. **Financial & Numerical Integrity:**
   - All financial and physical measurements must utilize `Decimal` in Python and `NUMERIC(18, 4)` / `NUMERIC(18, 2)` in PostgreSQL. Binary floating point arithmetic is strictly forbidden for financial calculations.
   - If required parameters are missing for calculations, return explicit `not-calculated` status with reasoning; never substitute zero.
2. **Immutable Stock Ledger:**
   - Posted inventory movements are append-only and immutable. No silent edits or deletions. Corrections are executed strictly via counter-movement reversal entries.
   - Prohibit negative available inventory under all circumstances.
3. **Traceability & Versioning:**
   - Calculations preserve `formula_version`, `calculation_timestamp`, cost policy version, and source transaction lineage.
   - Versioned specifications for QC parameters and effective-dated utility/input tariffs.
4. **Security & Role-Based Access Control (RBAC):**
   - 9 granular system roles: `Administrator`, `Plant Head`, `Procurement Manager`, `Stores Manager`, `QC Manager`, `Production Supervisor`, `Utilities Operator`, `Finance Manager`, `Auditor`.
   - Backend API enforces authorization on every endpoint. Frontend controls visibility and UI flow.
5. **Clean Modular Architecture:**
   - Backend: Python 3.10+ / FastAPI / SQLAlchemy 2.0 / Alembic / Pydantic v2.
   - Frontend: React 18+ / TypeScript / Vite / Tailwind CSS / Lucide icons / TanStack Query / React Hook Form / Zod / Recharts.
   - Persistence & Caching: PostgreSQL 16, Redis, Local private file storage abstraction.

---

## 2. Milestone Breakdown

### Milestone 1: Project Foundation & Infrastructure
- [x] Analyze all project specifications and extraction of requirements.
- [x] Create `IMPLEMENTATION_PLAN.md` and `TASK_TRACKER.md`.
- [ ] Initialize repository structure (`backend`, `frontend`, `infra`, `scripts`, `docs`).
- [ ] Configure Docker Compose (`docker-compose.yml`) for PostgreSQL, Redis, backend, frontend.
- [ ] Set up Python virtual environment, dependencies (`fastapi`, `uvicorn`, `sqlalchemy`, `alembic`, `pydantic`, `pydantic-settings`, `psycopg2-binary`, `python-jose`, `passlib`, `bcrypt`, `pytest`, `pandas`, `openpyxl`, `reportlab`).
- [ ] Scaffold React + Vite + TypeScript frontend with Tailwind CSS, Lucide icons, TanStack Query, React Router, Recharts.
- [ ] Implement environment variable management (`.env.example`, `.env`).
- [ ] Verify baseline frontend and backend health endpoints.

### Milestone 2: Core Domain, Security & Application Shell
- [ ] Database schema models in SQLAlchemy:
  - `plants`, `users`, `roles`, `user_roles`
  - `suppliers`, `grain_types`, `products`, `storage_locations`, `uom_conversions`
  - `audit_events`, `cost_policies`, `period_locks`
- [ ] Alembic migration initialization and baseline schema migration.
- [ ] Authentication system:
  - JWT token generation, password hashing (Argon2/bcrypt).
  - Dev authentication with pre-seeded credentials for all 9 roles.
  - Role-based authorization dependencies (`require_permission`, `require_role`).
- [ ] Audit logging middleware and event capture service.
- [ ] Frontend enterprise UI shell:
  - Industrial design system: deep slate navigation, crisp light surfaces, emerald/teal accents.
  - Top header (plant badge "Bokaro", period selector, notification badge, user profile).
  - Sidebar navigation with permission-aware menu items.
  - Reusable UI primitives: Metric Card, Status Badge, DataTable with search/sort/filter/pagination, Modal dialogs, File uploader.

### Milestone 3: Procurement & Quality Management
- [ ] Supplier master management (CRUD, GSTIN validation, SAP vendor mapping).
- [ ] Goods Receipt Note (GRN) workflow:
  - Weighbridge calculation: gross, tare, backend-computed net weight.
  - Commercial charges: base amount, freight, unloading, non-recoverable tax, discount, recoverable GST.
  - File attachment support (weighbridge slip, invoice, challan).
  - Status progression: `DRAFT` -> `SUBMITTED` -> `QC_PENDING`.
- [ ] Quality specifications master (effective-dated parameters by grain type).
- [ ] Quality sample & inspection results:
  - Moisture %, foreign matter %, broken grains %, etc.
  - QC decision engine: `ACCEPTED`, `ACCEPTED_WITH_DEVIATION` (requires approval), `REJECTED`.
  - Block rejected lots from entering available stock.
- [ ] Frontend screens for Suppliers, Goods Receipts, and QC Sample Register.

### Milestone 4: Inventory Management & Moving Weighted Average (MWA)
- [ ] Stock ledger domain models:
  - `inventory_lots`, `stock_movements`, `stock_balances`.
- [ ] Movement types: Receipt Accepted, Quarantine, Issue to Production, Return, Transfer, Adjustment, Reversal.
- [ ] Strict business constraints:
  - Available balance verification (prevent negative stock).
  - Reversal transaction logic for immutable ledger integrity.
- [ ] Moving Weighted Average (MWA) valuation engine:
  - $$MWA_{new} = \frac{(Qty_{old} \times MWA_{old}) + (Qty_{new} \times LandedCost_{new})}{Qty_{old} + Qty_{new}}$$
- [ ] Inventory reconciliation service (opening balance + sum(movements) = closing balance).
- [ ] Frontend screens for Stock by Location/Lot, Movement Ledger, and Stock Reconciliation.

### Milestone 5: Production & Utilities Management
- [ ] Production run & shift models:
  - Production date, shift (A/B/C), line/process area, supervisor.
  - Feedstock inputs (grain issue links, unallocated lot fallback flag).
  - Auxiliary chemical/enzyme inputs (enzymes, yeast, nutrients, antifoam).
  - Product outputs: observed volume, temperature, ABV % v/v, standard volume at 20°C, saleable volume, rejected volume.
  - By-product capture: DDGS production quantity (held separate from direct ethanol cost in v1.0).
- [ ] Workflow state machine: `DRAFT` -> `SUBMITTED` -> `APPROVED` -> `COSTED`.
- [ ] Utilities management:
  - Meter registry (steam, electricity, captive generation, export, water, boiler fuel).
  - Utility readings (start/end meters, rollover support, period quantity).
  - Effective-dated utility tariff cards.
- [ ] Frontend screens for Production Runs, Input/Output capture, and Utility Readings.

### Milestone 6: Costing Engine & Advanced Analytics
- [ ] High-precision financial costing engine implementing all Document 03 formulas:
  - Net weight, Landed cost per kg, Quality-normalized cost (for comparison only).
  - Direct material cost (grain + chemicals + enzymes + nutrients).
  - Utility cost (steam, electricity, water, fuel).
  - Variable manufacturing cost = Direct material + Utilities.
  - Saleable KL & KLAA:
    $$KL_{saleable} = \frac{V_{saleable\_std}}{1000}$$
    $$KLAA_{saleable} = \frac{V_{saleable\_std} \times (ABV / 100)}{1000}$$
  - Specific intensities: Grain kg/KL, Grain kg/KLAA, Steam kg/KL, Power kWh/KL, Water $m^3$/KL.
  - Variable cost per saleable KL and variable cost per saleable KLAA.
  - Completeness validation: flags for provisional, incomplete, or locked periods.
- [ ] Analytics & Reporting APIs:
  - Executive Plant Overview KPIs.
  - Cost trend over time with component breakdown.
  - Supplier comparison (landed cost vs accepted volume vs quality).
  - Shift-wise yield and utility intensity performance.
  - Export engine (CSV, Excel `.xlsx`, and PDF summary generation).
- [ ] Period Lock & Reopen workflow (restricted to Finance Controller).
- [ ] Frontend Management Dashboard and drill-down Analytics screens.

### Milestone 7: Controlled Data Import & Audit Trail
- [ ] Idempotent CSV import engine for 8 standard templates:
  - `grain_receipts`, `quality_results`, `opening_inventory`, `grain_issues`,
  - `production_runs`, `production_inputs`, `utility_readings`, `rate_master`.
- [ ] Import pipeline:
  - File upload, cryptographic checksum calculation.
  - Header & schema parsing, foreign key code resolution.
  - Row-by-row validation & duplicate detection.
  - Preview generation (valid vs error row counts).
  - Downloadable error report.
  - User-confirmed atomic commit.
- [ ] Comprehensive Audit Log viewer with before/after diffs and actor attribution.

### Milestone 8: Testing, Verification & Delivery
- [ ] Comprehensive automated test suite:
  - Backend unit tests for all mathematical calculation rules.
  - Inventory ledger negative-stock prevention and MWA tests.
  - End-to-end receipt-to-cost integration test.
  - Import duplicate detection and rejection tests.
  - RBAC permission enforcement tests.
- [ ] Synthetic seed data generator representing 60 days of operations for BSAIPL Bokaro plant.
- [ ] Frontend end-to-end verification and UI polish.
- [ ] Documentation deliverables:
  - `README.md` with startup and execution commands.
  - `OPERATIONS_GUIDE.md` for plant operators and managers.
  - Sample CSV import templates.
  - Sign-off requirements and known limitations.

