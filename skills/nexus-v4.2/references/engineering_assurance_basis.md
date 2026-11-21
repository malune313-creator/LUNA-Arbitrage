# Engineering Assurance Basis — NEXUS v4.1

This is a design reference, not a certification claim. Verify the exact edition, status, scope, contract, jurisdiction, and tailoring obligations before applying a standard to a real project.

## Primary sources checked for this revision

1. **ISO/IEC/IEEE 15288:2023, Edition 2 — Systems and software engineering — System life cycle processes.** Official ISO record: https://www.iso.org/standard/81702.html. The published standard describes a common framework for system life-cycle processes across conception, development, production, utilization, support, and retirement. It states processes may be applied iteratively, concurrently, and recursively, and that the standard does not prescribe one specific life-cycle model, methodology, method, modeling approach, or technique. This supports tailoring NEXUS's workflow rather than presenting its 12-step or the user's 14-stage model as universally mandated.

2. **NASA Systems Engineering Handbook — NASA official handbook portal and appendix.** https://www.nasa.gov/reference/system-engineering-handbook-appendix/ and handbook PDF: https://science.nasa.gov/wp-content/uploads/2023/04/nasa_systems_engineering_handbook_0.pdf. NASA provides example verification and validation requirements matrices. Requirements should have unique identifiers, source links, and planned verification approaches; validation planning should connect to stakeholder needs and intended use. Use the handbook as engineering guidance, not as a universal mandate for every project.

3. **NASA-HDBK-1009A, NASA Systems Modeling Handbook for Systems Engineering, dated 2025-03-12, listed ACTIVE by NASA Technical Standards System.** Official record: https://standards.nasa.gov/standard/NASA/NASA-HDBK-1009. Its scope connects model planning and SysML system models with stakeholder expectations, technical requirements, verification, and validation work products. This supports explicit model planning and relationship/traceability discipline. It does not mean SysML is required for all projects.

4. **NASA NPR 7123.1D, Systems Engineering Processes and Requirements, effective 2023-07-05, listed with expiration 2028-07-05.** Official record: https://nodis3.gsfc.nasa.gov/displayDir.cfm?Internal_ID=N_PR_7123_001D_&page_name=AppendixI. It lists additional standards such as IEEE 1012 for verification and validation, IEEE 1028 for reviews and audits, ISO/IEC/IEEE 29148 for requirements engineering, and ISO/IEC/IEEE 15288 for life-cycle processes. NASA directives are binding within their stated organizational scope; they are not automatically binding on unrelated projects.

## Engineering rules adopted in NEXUS

- Tailor life-cycle process selection to project context, risk, stakeholder needs, and contractual/regulatory obligations.
- Establish traceability from stakeholder need → requirement → design/implementation → verification/validation evidence.
- Plan verification when requirements are defined, not only after implementation.
- Preserve the configuration/baseline tested and the exact result/evidence.
- Distinguish verification, integration, validation, and operational readiness.
- Model only what is needed to reason about the system; do not require SysML, a graph database, EVM, FMEA, or any other technique by default.
- Treat a process checklist or report as a plan until it has executed evidence.

## Limits
NEXUS is not ISO-, IEEE-, NASA-, or regulator-certified. A reference to a standard is not proof of compliance. Compliance and assurance require project-specific applicability analysis, evidence, competent review, and any required independent or accountable authority.
