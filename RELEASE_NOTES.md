# GrainPulse 1.0.0

**Release Tag:** `v1.0.0`  
**Date:** 07 November 2026  
**Plant Location:** Bokaro Spirits and Allied Industries Private Limited (BSAIPL), Bokaro, Jharkhand  
**Architecture:** Full-Stack Enterprise Industrial Intelligence & Financial Costing Platform  
**Repository:** [Beerkanwar/GrainPulse](https://github.com/Beerkanwar/GrainPulse.git)

---

## System Overview

GrainPulse 1.0.0 is a specialized procurement, production, and profitability intelligence platform for continuous grain-based ethanol and Extra Neutral Alcohol (ENA) distillery manufacturing operations.

The platform integrates weighbridge gross-tare weighments, laboratory quality specifications, silo inventories, shift distillation logs, energy/utilities telemetry, and financial variable-cost accounting into a unified, auditable intelligence system.

---

## Modules and Capabilities

### 1. Inbound Procurement & Landed Cost Engine
* Backend weighment validation enforcing Net Weight = Gross - Tare > 0.
* Automatic isolation of base invoice, inbound freight, and unloading charges.
* Default exclusion of recoverable Input Tax Credit (ITC GST) from grain valuation.
* Deterministic landed cost per kg calculation quantized to 4 decimal places.

### 2. Inventory Ledger & Moving Weighted Average (MWA)
* Real-time Moving Weighted Average (MWA) valuation upon accepted goods receipt posting.
* Database-level check constraints enforcing non-negative available stock balances.
* Physical and logical isolation preventing quarantined or rejected material issues.
* Append-only ledger recording all stock receipts, issues, transfers, and reversals.

### 3. Production & Fermentation Accounting
* Hydrometer temperature normalization to standard reference volume at 20°C.
* Calculation of pure alcohol volume (KLAA) alongside physical volume (KL).
* Feedstock conversion monitoring (liters per quintal and liters per metric ton).
* Shift-level yield telemetry across continuous 8-hour production blocks.

### 4. Utilities, Energy & Cogeneration
* Meter difference tracking for high-pressure steam, captive turbine power, grid power, and process water.
* Date-effective utility tariff allocation matched to meter reading timestamps.
* By-product and electricity export credit offsets against manufacturing costs.

### 5. Financial Costing Waterfall
* High-precision fixed-point calculations utilizing Python Decimal and PostgreSQL NUMERIC types.
* Gross variable manufacturing cost calculation broken down per KL and per KLAA of saleable output.
* Consumable intensities: grain intensity (kg/KL), steam intensity (kg/KL), power intensity (kWh/KL), water intensity (m³/KL).

### 6. Governance, Period Locking & Security
* Financial period lock preventing retrospective record modifications post-accounting close.
* Dual-control maker-checker workflows for period reopen and cost policy approval.
* Role-based access control across 9 operational roles with route-level and endpoint enforcement.
* Immutable append-only audit trail capturing full JSON before/after state diffs.
* Cryptographic SHA-256 batch validation and idempotency checking for CSV imports.

---

## Standalone Windows Executable Distribution

GrainPulse provides a standalone Windows application package:

* **File:** `GrainPulse-v1.0.0-Windows-x64.zip`
* **Size:** ~52 MB
* **Runtime:** Self-contained executable with embedded HTTP server and web interface. No separate Python or Node.js runtime installation required.
* **Execution:**
  1. Download and extract `GrainPulse-v1.0.0-Windows-x64.zip`.
  2. Double-click `GrainPulse.exe`.
  3. The local management console opens automatically at `http://localhost:8000`.

---

## Verification and Test Coverage

* **Automated Backend Tests:** 29 test cases passing (100%) in `backend/tests/`.
* **Browser End-to-End Validation:** 7 test workflows validated in `frontend/scripts/audit_e2e_browser.js`.
* **Frontend Production Build:** Verified clean compilation with Vite, TypeScript, and Tailwind CSS.
