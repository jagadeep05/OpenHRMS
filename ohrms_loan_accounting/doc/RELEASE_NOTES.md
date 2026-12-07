## Module <ohrms_loan_accounting>

#### 18.09.2026
#### Version 20.0.1.0.0
##### ADD
- Initial commit for Open HRMS Loan Accounting

#### 02.12.2026
#### Version 20.0.1.0.1
##### FIX
- Approving several loans at once no longer crashes; each loan's accounts are checked.
- Receivable lines carry the employee's contact as partner.
- Loan recovery on refund payslips posts with the correct sign.
- Only HR managers approve; the second approval requires an accounting manager.
- Entry dates use the user's timezone.
##### UPDT
- Now depends on Payroll Accounting (hr_payroll_account_community), which it already needed.
##### ADD
- Tests for disbursement posting, second approval and payroll recovery.
