## Module <hr_payroll_account_community>

#### 17.09.2026
#### Version 20.0.1.0.0
#### ADD
- Initial commit for Open HRMS Payroll Accounting

#### 02.12.2026
#### Version 20.0.1.0.1
##### FIX
- Payslip journal entries are now posted, not left in draft.
- The "paid" flag is set when the employee's payable line is reconciled with a payment.
- Cancelling a confirmed payslip reverses its posted entry instead of deleting it; a paid payslip can't be cancelled.
- The core payment Confirm button works again (the module no longer breaks the payment form).
- The salary journal defaults to, and must belong to, the payslip's company.
- A payslip whose lines are all zero is confirmed without creating an empty journal entry.
- Changing the version no longer clears the payslip's journal.
##### UPDT
- Payroll Officers can confirm payslips without accounting rights: they get read access to journals and accounts of their companies, and the entry is created and posted by the system.
- Removed the unused payslip "register payment" methods.
##### ADD
- Tests for posting, zero payslips, cancellation, paid status, journal company and officer access.
