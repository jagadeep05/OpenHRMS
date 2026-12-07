## Module <hr_insurance>

#### 21.09.2026
#### Version 20.0.1.0.0
##### ADD
- Initial release of HR Insurance for Odoo 20.0.

#### 02.12.2026
#### Version 20.0.1.0.1
##### FIX
- The insurance premium is deducted once per month: it is linked to the payslip that deducted it.
- Cancelling a payslip or resetting it to draft releases the premium again.
- Recomputing a payslip no longer keeps a stale premium amount.
##### UPDT
- The INSUR salary rule applies only when there is a premium to deduct.
##### ADD
- Tests for the deduction lifecycle.
