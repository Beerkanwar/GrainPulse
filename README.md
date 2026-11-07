# GrainPulse

[![Release](https://img.shields.io/badge/release-v1.0.0-emerald.svg)](https://github.com/Beerkanwar/GrainPulse/releases/tag/v1.0.0)
[![Tests](https://img.shields.io/badge/tests-29%20passed-brightgreen.svg)]()
[![License](https://img.shields.io/badge/license-Proprietary%20BSAIPL-blue.svg)]()

**Distillery Procurement, Production & Profitability Intelligence Application**  
*Built for Bokaro Spirits and Allied Industries Private Limited (BSAIPL), Bokaro, Jharkhand, India*

---

## Executive Summary

**GrainPulse** is an enterprise-grade full-stack intelligence application engineered specifically for grain-based ethanol and Extra Neutral Alcohol (ENA) distillery operations. Designed for BSAIPL's continuous manufacturing plant in Bokaro, GrainPulse bridges the operational chasm between gate weighbridge weighments, laboratory quality determinations, silo inventory movements, shift distillation runs, utility power and steam consumptions, and financial unit-cost accounting.

### Primary Business Objectives
- **Accurate Landed Cost Discovery:** Automatically compute landed grain cost per kg by isolating base invoice value, inbound freight, unloading levies, and non-recoverable duties while strictly excluding recoverable GST (ITC) by default.
- **Auditable Stock Ledger:** Real-time Moving Weighted Average (MWA) inventory valuation with strict enforcement against negative stock and immutable transaction history (corrections via counter-movement reversals only).
- **Yield & Conversion Monitoring:** Track actual feedstock conversion efficiency (liters of ethanol / quintal of grain) against operational benchmarks.
- **Specific Utility Intensity:** Monitor steam (MT/KL), captive and grid electricity (kWh/KL), and fresh water consumption ($m^3$/KL) across shifts.
- **High-Precision Cost Engine:** Deterministic calculation of Variable Manufacturing Cost per Kiloliter (KL) and per Kiloliter of Absolute Alcohol (KLAA) at reference temperature ($20^\circ\text{C}$) using fixed-point `Decimal` arithmetic.
- **Finance Governance:** Two-step period locking with strict role-based access control preventing modifications to approved operational and costing periods.

---

## Technology Stack

| Layer | Technologies | Key Highlights |
|---|---|---|
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, Recharts, Lucide Icons, React Router 6, TanStack Query | Responsive executive dashboards, interactive shift charts, one-click role switcher, instant CSV import wizard, modal drilldowns. |
| **Backend** | Python 3.10+, FastAPI, SQLAlchemy 2.0, Pydantic v2, Alembic | Fully asynchronous REST API, high-precision `Decimal` financial engine, modular domain structure. |
| **Database** | PostgreSQL 16 (Production / Docker) / SQLite (Zero-dependency local dev & unit tests) | Strict foreign keys, `NUMERIC(18, 4)` and `NUMERIC(18, 6)` high-precision columns, check constraints preventing negative inventory. |
| **Asynchronous Engine** | Celery 5.7, Redis 7 (Configured for background processing in Docker; local development runs synchronous handlers) | Background task processing, CSV parsing, export report generation. |
| **Containerization** | Docker, Docker Compose, Multi-stage builds, Nginx alpine | Production-ready orchestrated containers for backend, frontend, database, and cache. |

---

## Architectural & Accounting Rules

GrainPulse strictly adheres to the core domain specifications defined in BSAIPL technical directives:

1. **Fixed-Point High-Precision Arithmetic:**  
   Floating-point arithmetic is strictly prohibited in financial and mass-balance modules. All landed costs, stock valuations, distillation volumes, utility tariffs, and unit costs utilize Python `Decimal` and PostgreSQL `NUMERIC` types with explicit quantization (`0.01` for currency and `0.0001` for rate/unit ratios).
2. **Net Weight Calculation:**  
   Net weight is calculated in the backend as:
   $$\text{Net Weight (kg)} = \text{Gross Weight (kg)} - \text{Tare Weight (kg)}$$
   User entry of net weight is rejected if discordant.
3. **Landed Cost & GST Treatment:**  
   $$\text{Landed Cost per kg} = \frac{\text{Base Invoice} + \text{Freight} + \text{Unloading} + \text{Non-Recoverable Taxes} - \text{Discounts}}{\text{Net Weight (kg)}}$$
   Recoverable GST is excluded from landed grain cost by default.
4. **Moving Weighted Average (MWA) Valuation:**  
   $$MWA_{new} = \frac{(Q_{current} \times MWA_{current}) + (Q_{receipt} \times C_{landed})}{Q_{current} + Q_{receipt}}$$
5. **Standard Volume & Alcohol Strength:**  
   Hydrometer observed volumes and temperatures are normalized to standard reference volume at $20^\circ\text{C}$. Unit costs per KL and per KLAA are computed strictly on saleable standard volume output.
6. **Immutable Stock Ledger:**  
   Stock ledger movements cannot be edited or deleted once committed. Adjustments and error corrections require explicit counter-movement reversal entries with supervisory approval. Available inventory is strictly prohibited from dropping below zero.

---

## User Roles & Pre-Seeded Credentials

GrainPulse implements 9 granular operational roles matching plant organizational structure. For demonstration and evaluation, all seed accounts share the default development password:

| Role Name | Username | Password | Organizational Purpose | Key Permissions |
|---|---|---|---|---|
| **Administrator** | `admin` | `admin123` | Plant IT & System Admin | Full access, user setup, system config |
| **Plant Head** | `planthead` | `planthead123` | General Manager / VP Plant | Executive dashboard, cost policy approvals |
| **Procurement Manager** | `procurement` | `procure123` | Inbound Grain Sourcing | Supplier master, POs, GRN creation |
| **Stores Manager** | `stores` | `stores123` | Warehouse & Silos | Goods receipt posting, stock issues, transfers |
| **QC Manager** | `qc` | `qc123` | Central Laboratory | Moisture/starch testing, pass/quarantine/reject |
| **Production Supervisor** | `production` | `prod123` | Distillation & Fermentation | Shift run logs, grain & chemical consumption |
| **Utilities Operator** | `utilities` | `util123` | Boiler, Turbine, Water | Steam, power, water meter readings |
| **Finance Manager** | `finance` | `finance123` | Cost Accounting & Control | Cost engine execution, period locking |
| **Auditor** | `auditor` | `audit123` | Compliance & Risk | Read-only ledger audit, event log review |

> [!TIP]
> The GrainPulse web application features a **1-Click Role Switcher** on the login page allowing reviewers to instantly test permissions across all 9 roles without manually typing credentials.

---

## Quick Start: Local Native Execution

### Prerequisites
- Python 3.10 or higher
- Node.js 18+ and npm
- Git

### 1. Clone & Configure Environment
```bash
git clone https://github.com/Beerkanwar/GrainPulse.git
cd GrainPulse

# Copy sample environment configuration
cp .env.example .env
```
*(The pre-configured `.env` automatically defaults to the zero-dependency SQLite database `grainpulse.db` containing 60 days of fully costed operational data).*

### 2. Backend Setup & Startup
```bash
# Navigate to backend and create virtual environment
cd backend
python -m venv .venv

# Activate virtual environment
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# Linux/macOS:
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run automated test suite to verify calculation engine
pytest ../backend/tests -v

# Start the FastAPI server (Port 8000)
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
The interactive OpenAPI documentation will be accessible at:  
👉 `http://localhost:8000/docs`

### 3. Frontend Setup & Startup
In a separate terminal window:
```bash
cd frontend

# Install npm dependencies
npm install

# Start Vite development server (Port 3000)
npm run dev
```
Open your browser and navigate to:  
👉 `http://localhost:3000`

---

## Quick Start: Docker Compose

To deploy the entire production stack including PostgreSQL 16, Redis 7, Backend API, and Nginx-served Frontend:

```bash
# From the project root
docker compose up --build -d

# Verify running services
docker compose ps
```

The application will be live at:
- **Frontend Web Portal:** `http://localhost` (or `http://localhost:3000`)
- **Backend API Docs:** `http://localhost:8000/docs`
- **PostgreSQL Database:** `localhost:5432` (`grainpulse_db`)

---

## Pre-Loaded 60-Day Synthetic Dataset

GrainPulse includes an authentic, continuous operational dataset modeling 60 days of plant operations for the Bokaro distillery:
- **184 Goods Receipts:** Truck deliveries of Broken Rice and Maize from 5 certified suppliers with gross/tare tickets and invoice breakdowns.
- **120 Production Runs:** 3 shifts daily (Shift A: 06:00-14:00, Shift B: 14:00-22:00, Shift C: 22:00-06:00) producing Fuel Grade Ethanol (99.6% ABV) and ENA (96.0% ABV).
- **Complete Feedstock & Chemical Issues:** Alpha Amylase, Gluco Amylase, active distiller's yeast, nutrients, and defoamers.
- **Utility Logs:** High-pressure turbine steam readings, captive power cogenerated, grid import, and water consumption.
- **Cost Calculations:** Shift-wise and monthly consolidated variable manufacturing costs per KL and per KLAA.

To re-generate or extend synthetic seed data:
```bash
python backend/scripts/seed_data.py
```

---

## Controlled CSV Import Templates

Located in `/sample_data`, GrainPulse supports standardized, checksummed, idempotent bulk data imports with full pre-commit validation:

1. `grain_receipts_sample.csv` - Inbound truck weighments, invoice numbers, freight, and tax components.
2. `quality_results_sample.csv` - Lab test parameters (Moisture %, Foreign Matter %, Starch %).
3. `opening_inventory_sample.csv` - Silo opening balances and landed valuations.
4. `grain_issues_sample.csv` - Feedstock issued to milling and slurry preparation.
5. `production_runs_sample.csv` - Shift distillation volumes and alcohol strengths.
6. `production_inputs_sample.csv` - Enzymes and process chemical additions.
7. `utility_readings_sample.csv` - Steam, electricity, and water meter increments.
8. `rate_master_sample.csv` - Effective-dated chemical and utility tariffs.

---

## Testing & Quality Assurance

GrainPulse maintains an automated test suite covering all critical math and security specifications:
- **`test_calculations.py`:** TC-001 (Weighbridge net weight), TC-002 (Invalid weighment rejection), TC-003 (Landed cost with tax exclusion), TC-008 (MWA formula), TC-010 (Standard volume & KLAA), TC-011 (Missing ABV handling), TC-018 (Meter rollover).
- **`test_inventory_ledger.py`:** TC-004 (QC quarantine blocks stock issue), TC-006 (Stock roll-forward balance), TC-007 (Negative stock strict rejection).
- **`test_rbac_permissions.py`:** TC-016 (Role permission boundaries, period lock restrictions).
- **`test_imports_validation.py`:** TC-014 (Duplicate checksum prevention), TC-015 (Row-level error rejection).
- **`test_e2e_receipt_to_cost.py`:** Full lifecycle verification from truck weighment -> QC sample -> silo receipt -> shift issue -> distillation -> utility roll-up -> final variable manufacturing cost per KL.

Run tests:
```bash
pytest backend/tests -v
```

---

## Operational Documentation

For day-to-day standard operating procedures, shift routines, approval workflows, and monthly closing steps, consult:  
👉 [OPERATIONS_GUIDE.md](file:///c:/Users/beer1/Desktop/Code/Projects/GrainPulse/OPERATIONS_GUIDE.md)

---

## License & Intellectual Property
Confidential & Proprietary. Developed for **Bokaro Spirits and Allied Industries Private Limited (BSAIPL)**. All rights reserved.

