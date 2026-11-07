# Release Notes - GrainPulse v1.0.0

**Release Tag:** `v1.0.0`  
**Date:** 07 November 2026  
**Target Organization:** Bokaro Spirits and Allied Industries Private Limited (BSAIPL), Bokaro, Jharkhand  
**Architecture:** Full-Stack Enterprise Industrial Intelligence & Financial Costing Platform  
**Repository:** [Beerkanwar/GrainPulse](https://github.com/Beerkanwar/GrainPulse.git)

---

## 🌟 Overview

We are pleased to announce the formal release of **GrainPulse v1.0.0**, an enterprise distillery procurement, production, and profitability intelligence platform engineered specifically for continuous grain-based ethanol and Extra Neutral Alcohol (ENA) manufacturing at BSAIPL's Bokaro facility.

GrainPulse bridges gate weighbridge operations, laboratory quality tests, silo inventories, shift distillation, boiler/turbine utilities, and financial cost accounting into a unified, auditable, high-precision intelligence platform.

---

## 🚀 Key Modules & Capabilities

### 1. Inbound Procurement & Landed Cost Engine
* **Net Weighment Enforcement:** Backend calculation enforcing $\text{Net Weight} = \text{Gross} - \text{Tare} > 0$.
* **Recoverable GST Exclusion:** Automatically isolates base invoice, inbound freight, and unloading levies while excluding recoverable Input GST (ITC) from inventory valuation.
* **Effective Landed Cost per kg:** Computed deterministically to 4 decimal places.

### 2. Auditable Inventory Ledger & MWA Engine
* **Moving Weighted Average (MWA):** Real-time recalculation of moving weighted average costs on every accepted goods receipt.
* **Negative Stock Prevention:** Database and business layer constraints preventing negative stock balances under all circumstances.
* **Quarantine & Rejection Isolation:** Quarantined or rejected materials cannot be issued to production.
* **Immutable Movement History:** All stock issues, receipts, and transfers are recorded with reversal-only adjustments.

### 3. Production & Fermentation Management
* **Standard Reference Volume at 20°C:** Temperature and hydrometer normalization to standard reference liters.
* **Pure Alcohol Accounting:** Automatic calculation of Absolute Alcohol basis (KLAA) alongside physical volume (KL).
* **Live Shift Telemetry:** Interactive yield and conversion telemetry (Liters per MT / Quintal of grain).

### 4. Energy, Utilities & Cogeneration
* **Steam, Electricity & Water Tracking:** Meter-based cumulative difference counters and rollover handling.
* **Effective-Dated Tariffs:** Dynamic allocation of approved utility tariffs matched to historical reading dates.

### 5. High-Precision Variable Costing Waterfall
* **Fixed-Point Decimal Arithmetic:** Strict Python `Decimal` and PostgreSQL `NUMERIC` types avoiding binary floating-point errors.
* **Unit Costs per Saleable Output:** Explicit separation of gross variable manufacturing cost, cost per KL, and cost per KLAA.
* **Specific Consumable Intensities:** Grain intensity (kg/KL), steam intensity (kg/KL), power intensity (kWh/KL), water intensity (m³/KL).

### 6. Governance, Period Locking & Security
* **Financial Period Lock:** Two-step monthly close locking operational transactions against unauthorized retroactive modifications.
* **Granular RBAC:** 9 specialized operational roles (Administrator, Plant Head, Procurement, Stores, QC, Production, Utilities, Finance, Auditor).
* **Immutable Audit Trail:** Comprehensive JSON before/after state diff recording for all business events.
* **Idempotent CSV Import Engine:** Cryptographic SHA-256 batch validation and row-level duplicate detection.

---

## 🧪 Quality Assurance & Test Verification

GrainPulse v1.0.0 has been validated through an independent technical and functional audit:

* **Automated Unit & Integration Tests:** 29 tests passed (100%) in `backend/tests/`.
* **Automated Browser E2E Headless Tests:** 7 tests passed (100%) in `frontend/scripts/audit_e2e_browser.js`.
* **Zero Runtime Crashes:** All Decimal serialization and formatting bugs resolved.
* **Frontend Production Build:** Verified clean TypeScript build with Vite and Tailwind CSS.

---

## 📦 Getting Started

Refer to the [README.md](README.md) for quick start instructions using:
1. **Local Native Execution:** Python 3.10+ virtualenv and Node.js Vite server with pre-seeded 60-day operational dataset.
2. **Docker Compose:** Orchestrated multi-container stack with PostgreSQL 16, Redis 7, Backend API, and Nginx frontend.
