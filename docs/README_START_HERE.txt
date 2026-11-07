GRAINPULSE PROJECT PACK - BSAIPL
Version 1.0 | 07 November 2026

START HERE

Build the documents in this order:
1. 01_GrainPulse_Product_Requirements.docx - product scope, goals, business rules, KPIs, assumptions and acceptance criteria.
2. 02_GrainPulse_Functional_UX_Specification.docx - screens, fields, workflows, permissions and UX behavior.
3. 03_GrainPulse_Technical_Architecture_Data_API.docx - stack, architecture, schema, formulas, APIs, import contracts and security.
4. 04_GrainPulse_Implementation_QA_Operations_Playbook.docx - sprint plan, backlog, tests, UAT, deployment, SOP and support.

RECOMMENDED BUILD ORDER
- Start with a 1-week discovery/data-profiling sprint. Validate actual feedstocks, products, source reports and SAP capabilities.
- Get Finance sign-off on landed cost, tax treatment, MWA and variable-cost definitions before coding the cost engine.
- Build a controlled CSV/manual pilot before attempting direct SAP or SCADA integration.
- Do not treat the app's unit cost as an official accounting figure until reconciled and approved by BSAIPL Finance.
- Keep PLC/process control and automatic operating recommendations out of scope.

IMPORTANT COMPANY-SPECIFIC CAVEATS
- Public sources describe a 250 KLPD grain-based distillery and 6.5 MW co-generation plant, but the public website has inconsistent product/capacity splits.
- The official site states SAP-integrated ERP. Map existing SAP functionality before duplicating it.
- The 2022 project report lists broken rice and maize options; Acuite's 2026 report refers to rice. Make grain types configurable and confirm the current feedstock mix at discovery.
- Public capacity is not a production target or an app acceptance metric.
- All illustrative payloads and test numbers in the documents are synthetic.

NON-NEGOTIABLE CUSTOMER SIGN-OFFS BEFORE PRODUCTION
1. Plant Head: process, shifts, production records, feedstock, quality and operating standards.
2. QC Head: test definitions, limits, sample process and output strength basis.
3. Finance Controller/CFO: tax treatment, landed cost, inventory valuation, cost inclusion, by-product treatment and period lock.
4. IT/SAP owner: OIDC, hosting, network, SAP data access, backup, data retention and security.

These documents are a build-ready proposed baseline, not an approved internal BSAIPL specification.
