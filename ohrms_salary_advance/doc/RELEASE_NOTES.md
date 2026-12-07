## Module <ohrms_salary_advance>

#### 18.09.2026
#### Version 20.0.1.0.0
##### ADD
- Initial commit for Open HRMS Advance Salary

#### 02.12.2026
#### Version 20.0.1.0.1
##### FIX
- Payroll recovery no longer crashes; one SAR input per payslip lists the advances it recovers.
- Each advance is recovered once and closed; cancelling or resetting the payslip reopens it.
- Only managers can approve or refuse advances, also through the API.
- Limits count advances already submitted, and are checked again at approval.
- Minimum service is counted from the first contract date, and the company's "advance enabled" setting is enforced at submit.
- The version is chosen by its validity dates; the search box no longer errors.
##### UPDT
- The SAR salary rule is attached to the BASE structure and applies only when there is an advance to recover. A migration does this on existing databases.
- The payment wizard posts in the advance's company.
##### ADD
- Model for advance deductions (link between advance and payslip).
- Migration 20.0.1.0.1.
- Tests for limits, approvals and recovery.
