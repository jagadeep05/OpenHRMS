## Module <hr_payroll_community>

#### 17.09.2026
#### Version 20.0.1.0.0
#### ADD
- Initial commit for Odoo 20 HR Payroll

#### 02.12.2026
#### Version 20.0.1.0.1
##### FIX
- Payroll Officers and Managers who are not HR Administrators can now compute payslips (Odoo 20 restricts wage and structure type on employee versions to HR managers).
- A mid-month raise or structure change is applied: the newest employee version in the period is used, and a payslip refuses to compute without a version.
- Mid-month joiners and leavers are paid only for their days under contract (worked days clipped to the contract dates, daily rate based on the full period).
- Unpaid time off is no longer paid: worked days use the leave's work entry type (Unpaid flag and rate) instead of the module's own Paid flag.
- HRA, DA, Travel, Meal, Medical and Other allowance categories now sit under Allowances, so they are counted in Gross and Net.
- Done or paid payslips can no longer be recomputed; a batch with draft payslips can't be marked as paid.
- Year-to-date sums used in salary rules now include paid payslips, not only done ones.
- Refund payslips copy the original payslip's inputs, and a payslip without a name no longer crashes the refund.
- Input amounts computed by other modules (loans, advances, insurance, overtime) always replace stale amounts when a payslip is recomputed.
- Date defaults use the user's timezone (today) instead of the server date.
##### UPDT
- Security: Payroll Officers can only read salary rules, structures, categories, rule inputs and contribution registers; only Payroll Managers can change them (rule code runs during payslip computation).
- Security: officers can't edit their own payslips, and payslip lines, inputs and worked days follow the same access rules as their payslip.
- Salary rules see the employee version through a read-only wrapper, so rule code can no longer use it to gain superuser rights.
- Salary structure, schedule and allowances are now copied from contract templates and editable on the employee's Payroll tab.
- Payroll Officers can read salary structure types.
##### ADD
- Hook `_get_extra_payslip_rules()` so other modules can add salary rules without copying the payroll engine.
- Tests for exact Basic/Gross/Net amounts, unpaid leave, mid-month joiners, version changes, officer access, refunds and batch rules.
