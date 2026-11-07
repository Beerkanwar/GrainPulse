# GrainPulse Standard Operating Procedures (SOP) & Operations Guide

**Plant Location:** Bokaro Spirits and Allied Industries Private Limited (BSAIPL), Bokaro, Jharkhand, India  
**Applicable Version:** GrainPulse v1.0 Production Release  
**Document Classification:** Internal Plant Operations & Financial Governance Manual  

---

## 1. Plant Context & Master Data Architecture

The Bokaro manufacturing facility operates continuous wet-milling, liquefaction, saccharification, fermentation, multi-pressure distillation, and molecular sieve dehydration processes converting Broken Rice and Maize into Fuel Grade Ethanol (minimum 99.6% ABV) and Extra Neutral Alcohol (minimum 96.0% ABV).

### Configured Operational Storage
- `WH-SILO-01`: Primary Concrete Grain Silo (5,000 MT Capacity) - Broken Rice
- `WH-SILO-02`: Secondary Steel Grain Silo (5,000 MT Capacity) - Maize
- `WH-SHED-01`: Flat Storage Warehouse Shed (2,000 MT Capacity) - Buffer / Bagged Grain

### Standard Reference Specifications
- **Hydrometer Reference Temperature:** $20.0^\circ\text{C}$ (Standard Indian Excise Reference)
- **Standard Moisture Baseline:** $14.00\%$
- **Fuel Ethanol Strength Baseline:** $99.60\%$ ABV
- **ENA Strength Baseline:** $96.00\%$ ABV
- **Default Plant Currency:** INR (₹)
- **Accounting Costing Method:** Moving Weighted Average (MWA)

---

## 2. Workflow 1: Weighbridge & Inbound Grain Receipts

### Roles Involved
- **Weighbridge Operator / Procurement Clerk** (Role: `PROCUREMENT`)
- **Stores Manager** (Role: `STORES`)

### Step-by-Step Procedure

```mermaid
sequenceDiagram
    autonumber
    actor T as Grain Truck
    actor W as Weighbridge Operator
    actor Q as QC Chemist
    actor S as Stores Manager
    participant G as GrainPulse System

    T->>W: Truck arrives with Supplier Invoice
    W->>G: Record Gross Weighment & Vehicle No.
    W->>Q: Dispatch QC Sampling Request
    Q->>G: Analyze Moisture & Foreign Matter
    alt QC Status = ACCEPTED
        W->>G: Record Tare Weighment after unloading
        G->>G: Calculate Net Weight (Gross - Tare)
        G->>G: Calculate Landed Cost (Excl. Recoverable GST)
        S->>G: Post GRN to Silo Stock Balance
        G->>G: Update Moving Weighted Average (MWA)
    else QC Status = REJECTED
        W->>G: Mark GRN REJECTED (Zero stock posted)
        T->>T: Truck leaves plant gate
    end
```

1. **Gate Inward & Gross Weighment:**
   - The truck halts on the certified gross weighbridge.
   - Operator creates a new Goods Receipt (`Procurement -> New Receipt`).
   - Select certified `Supplier Code` (e.g., `SUP-001 Kisan Agro`).
   - Enter `Vehicle Number` (e.g., `JH09AA1122`), `Weighbridge Ticket Number`, and `Gross Weight (kg)`.
   - Enter the Supplier Invoice Number, Base Amount (₹), Freight Amount (₹), and Unloading Levies (₹).
   - Enter Recoverable GST amount. *Note: GrainPulse automatically excludes recoverable GST from inventory valuation by default*.
2. **Quality Sampling Hand-off:**
   - The receipt record enters `DRAFT` status and automatically notifies the laboratory.
3. **Tare Weighment & Net Weight Calculation:**
   - Following silo discharge, the empty truck returns to the tare weighbridge.
   - Operator enters `Tare Weight (kg)`.
   - **System Enforcement:** The backend computes $\text{Net Weight} = \text{Gross} - \text{Tare}$. If Gross $\le$ Tare, the record is rejected immediately with an error.

---

## 3. Workflow 2: Laboratory Quality Assurance

### Roles Involved
- **Laboratory Chemist / QC Manager** (Role: `QC`)

### Step-by-Step Procedure
1. **Composite Sampling:**
   - QC Chemist collects representative spear samples across front, middle, and rear sections of the truck bed before unloading.
   - QC Chemist logs sample in `Quality -> New Sample` linked to the pending Goods Receipt.
2. **Standard Analytical Tests:**
   - **Moisture Determination:** Rapid halogen moisture balance / 105°C oven method. Standard benchmark: $\le 14.0\%$.
   - **Foreign Matter (Dust, Stones, Chaff):** Visual screen separation. Standard benchmark: $\le 2.0\%$.
   - **Damaged / Discolored Grains:** Physical count. Standard benchmark: $\le 3.0\%$.
   - **Starch Content (% dry basis):** Polarimetric / enzymatic method. Standard benchmark: $\ge 68.0\%$.
3. **Quality Disposition:**
   - Navigate to `Quality -> Sample Details -> Record Decision`.
   - Select disposition:
     - `ACCEPTED`: Parameters within specification. GRN is unlocked for warehouse stock posting.
     - `ACCEPTED_WITH_DEVIATION`: Moisture between 14.1% and 15.0%. Requires supervisory sign-off and price penalty deduction.
     - `REJECTED`: Moisture $> 15.0\%$ or heavy fungal infestation. Material is prohibited from being unloaded.
   - **Critical System Guardrail:** Any attempt by stores to post a receipt with status `REJECTED` or `QUARANTINED` will be blocked with HTTP 400 (`TC-004`).

---

## 4. Workflow 3: Silo Warehouse & Inventory Accounting

### Roles Involved
- **Stores Manager** (Role: `STORES`)
- **Plant Head** (Role: `PLANT_HEAD` - for adjustments)

### Step-by-Step Procedure
1. **Goods Receipt Posting:**
   - Once QC approves the sample, the Stores Manager navigates to `Receipts -> Approved Receipts`.
   - Select destination silo (e.g., `WH-SILO-01`).
   - Click `Post Receipt to Stock`.
   - **Automated Ledger Actions:**
     - Creates an immutable `StockMovement` of type `RECEIPT`.
     - Increments `available_quantity_kg` in `StockBalance`.
     - Recomputes Silo Moving Weighted Average:
       $$MWA_{new} = \frac{(Q_{old} \times MWA_{old}) + (Q_{rcpt} \times C_{landed})}{Q_{old} + Q_{rcpt}}$$
2. **Issuing Stock to Milling / Liquefaction:**
   - Production requests grain for a designated shift run.
   - Stores Manager enters `Inventory -> Stock Movements -> New Issue`.
   - Specify Grain Type, Source Silo, Production Run ID, and Issue Quantity (kg).
   - **Negative Stock Prevention:** If Issue Quantity exceeds Silo Available Balance, GrainPulse aborts the transaction with an `Insufficient available stock` error (`TC-007`).
3. **Cycle-Count Adjustments & Stock Corrections:**
   - Physical silo soundings are performed weekly.
   - Discrepancies require an `ADJUSTMENT_GAIN` or `ADJUSTMENT_LOSS` movement.
   - Reason and authorization must be documented.
   - Direct database edits to posted records are strictly prohibited; all adjustments create timestamped counter-movements.

---

## 5. Workflow 4: Distillation Shift Operations

### Roles Involved
- **Production Supervisor** (Role: `PRODUCTION`)

### Step-by-Step Procedure
1. **Shift Schedule:**
   - Shift A: 06:00 to 14:00 (Morning)
   - Shift B: 14:00 to 22:00 (Evening)
   - Shift C: 22:00 to 06:00 (Night)
2. **Logging Production Run:**
   - Supervisor navigates to `Production -> New Production Run`.
   - Enter Shift Date, Shift Code, Product Manufactured (`FUEL_ETHANOL` or `ENA`).
   - Enter Observed Volume in liters ($V_{obs}$) and Observed Temperature ($T_{obs}$ in $^\circ\text{C}$).
   - Enter Hydrometer Alcohol by Volume ($ABV_{obs}\%$).
3. **Volume Normalization & KLAA Calculation:**
   - GrainPulse applies standard Indian excise thermal expansion correction tables:
     $$V_{std} = V_{obs} \times \left[ 1 - \beta \times (T_{obs} - 20.0) \right]$$
   - Total Bulk Output: $\text{KL} = \frac{V_{std}}{1000}$
   - Total Absolute Alcohol Output:
     $$\text{KLAA} = \text{KL} \times \frac{ABV_{std}\%}{100}$$
4. **Recording Raw Materials & Chemicals:**
   - Log grain consumption (verified against Stores Issue slip).
   - Log Liquefying Enzyme (Alpha Amylase, kg), Saccharifying Enzyme (Gluco Amylase, kg), Active Yeast (kg), and Urea/Nutrients (kg).
5. **Recording Co-Products (DDGS):**
   - Log Wet Distillers Grain (WDGS) or Dried Distillers Grains with Solubles (DDGS) generated in Metric Tons.
   - *Accounting Rule: Co-product DDGS revenue is captured separately in commercial accounts and is not netted against production cost in v1.0*.

---

## 6. Workflow 5: Utilities & Energy Balance

### Roles Involved
- **Utilities Operator** (Role: `UTILITIES`)

### Step-by-Step Procedure
1. **Shift Meter Readings:**
   - At the conclusion of every 8-hour shift, the Utilities Operator records visual and telemetry meter readings in `Utilities -> Record Readings`:
     - `STM-BOIL-01`: High-Pressure Boiler Steam Output (Metric Tons)
     - `STM-DIST-01`: Distillation Column Process Steam Consumption (Metric Tons)
     - `ELE-GEN-01`: Captive Steam Turbine Cogeneration (kWh)
     - `ELE-GRID-01`: JBVNL State Grid Incomer (kWh)
     - `WAT-RAW-01`: Raw Borewell / Canal Water Intake ($m^3$)
     - `WAT-RO-01`: Reverse Osmosis Process Boiler Feedwater ($m^3$)
2. **Meter Rollover Handling:**
   - If an electro-mechanical meter reaches its maximum register (e.g. 999,999) and resets to zero:
     $$\text{Consumption} = (\text{Meter Max} - \text{Previous Reading}) + \text{Current Reading}$$
   - GrainPulse handles rollover mathematically without generating negative consumption anomalies (`TC-018`).
3. **Tariff Schedules:**
   - Effective tariffs (₹/MT steam, ₹/kWh grid power, ₹/$m^3$ water) are maintained in `Utilities -> Tariff Master` with effective date ranges.

---

## 7. Workflow 6: Production Costing Engine & Financial Close

### Roles Involved
- **Finance Manager / Cost Controller** (Role: `FINANCE`)
- **Plant Head** (Role: `PLANT_HEAD` - for final lock)

### Step-by-Step Procedure
1. **Executing Shift & Period Costing:**
   - Finance Manager navigates to `Costing -> Costing Engine`.
   - Select Period Range (e.g., `2026-11-01` to `2026-11-30`).
   - Click `Execute Period Costing`.
2. **Cost Engine Formulation:**
   - **Direct Material Cost:**
     $$\text{Material Cost} = (\text{Grain Consumed kg} \times MWA) + \sum (\text{Chemical Qty} \times \text{Chemical Rate})$$
   - **Utility Cost:**
     $$\text{Utility Cost} = (\text{Steam MT} \times \text{Steam Tariff}) + (\text{Grid kWh} \times \text{Grid Tariff}) + (\text{Water } m^3 \times \text{Water Tariff})$$
   - **Total Variable Manufacturing Cost:**
     $$\text{Total Cost (₹)} = \text{Direct Material Cost} + \text{Utility Cost}$$
   - **Unit Cost Metrics:**
     $$\text{Variable Cost per KL} = \frac{\text{Total Variable Cost}}{\text{Saleable Standard Volume (KL)}}$$
     $$\text{Variable Cost per KLAA} = \frac{\text{Total Variable Cost}}{\text{Saleable Standard Absolute Alcohol (KLAA)}}$$
3. **Operational Specific Intensities:**
   - Grain Intensity: $\text{kg grain consumed} / \text{KL ethanol produced}$ (Norm: 2,150–2,300 kg/KL for Broken Rice)
   - Steam Intensity: $\text{MT steam} / \text{KL ethanol}$ (Norm: 3.2–3.8 MT/KL)
   - Power Intensity: $\text{Total kWh} / \text{KL ethanol}$ (Norm: 18–24 kWh/KL)
4. **Period Locking Protocol:**
   - Once all shift runs, receipts, and utility invoices are verified, the Finance Manager clicks `Lock Costing Period`.
   - **Security Enforcement:** Locking the period sets all underlying production runs, inventory movements, and cost records to read-only `LOCKED` status.
   - Attempting to post a receipt, issue grain, or alter a production run in a locked period returns HTTP 403 Forbidden (`TC-016`).
   - Reopening an approved locked period requires joint authentication by the `FINANCE` manager and `PLANT_HEAD` with a mandatory audit justification.

---

## 8. Workflow 7: Controlled CSV Data Import Protocol

### Roles Involved
- **System Administrator / Procurement / Finance** (Roles: `ADMIN`, `PROCUREMENT`, `FINANCE`)

### Step-by-Step Procedure
1. **Prepare Import File:**
   - Download the official CSV templates from `/sample_data`.
   - Ensure header row matches exactly (case-sensitive).
2. **Upload & Preliminary Checksum Inspection:**
   - Navigate to `Data Imports -> Upload CSV`.
   - Select the target entity type (e.g., `grain_receipts`, `quality_results`, `production_runs`).
   - Upload file. GrainPulse calculates a SHA-256 file checksum (`TC-014`). If an identical file was already committed, the upload is rejected to prevent duplicate transactions.
3. **Data Validation & Staging Preview:**
   - GrainPulse parses every row in the staging table and returns:
     - Total Rows, Valid Rows, Error Rows.
     - Specific cell-level error diagnostics (e.g., `Unknown supplier_code: 'SUP-999'`, `gross_weight_kg must be > tare_weight_kg`).
4. **Error Correction or Commit:**
   - If error rows are detected, download the error report, correct source data, and re-upload.
   - When all rows indicate `VALID`, click `Commit Import Batch`.
   - The batch atomically updates the live operational database and logs an audit record.

---

## 9. Workflow 8: Audit, Compliance & Security Governance

### Roles Involved
- **Internal / External Auditor** (Role: `AUDITOR`)
- **System Administrator** (Role: `ADMIN`)

### Step-by-Step Procedure
1. **Audit Event Exploration:**
   - Auditors navigate to `Audit Events`.
   - Filter by date range, user account, entity type (`GOODS_RECEIPT`, `STOCK_MOVEMENT`, `COST_CALCULATION`), or action (`CREATE`, `UPDATE`, `POST`, `LOCK`).
2. **State Diff Inspection:**
   - Click any event record to open the Audit State Diff Modal.
   - Compare `before_state` JSON vs. `after_state` JSON highlighting modified fields, actor IP, and justification.
3. **Compliance Reporting:**
   - Export audit logs, stock ledger balances, and monthly production costing summaries to Excel and PDF for statutory excise and corporate financial reporting.

---

*End of Operations Guide.*

