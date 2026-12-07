## Module <ohrms_loan>

#### 18.09.2026
#### Version 20.0.1.0.0
##### ADD
- Initial commit for Open HRMS Loan Management

#### 02.12.2026
#### Version 20.0.1.0.1
##### FIX
- A loan installment is deducted exactly once: it is linked to the payslip that deducted it, and a second payslip in the same month can't deduct it again.
- Cancelling a payslip or resetting it to draft makes its installments due again; refund payslips give them back.
- Installments are rounded to the currency, with the remainder on the last one, so the schedule adds up to the loan amount.
- Only HR managers can approve, refuse or change the state of a loan, also through the API.
- Early settlement can't exceed the remaining principal.
- Refusing or cancelling a loan is no longer blocked by another pending loan.
- The multi-company rule uses the user's allowed companies.
##### UPDT
- The LO salary rule is attached to the BASE structure and applies only when the payslip has a loan input. A migration does this on existing databases.
- Loan notification mails are queued instead of sent immediately.
##### ADD
- Migration 20.0.1.0.1.
- Tests for the schedule, approval rights, single deduction, release on cancel/draft and early settlement.
