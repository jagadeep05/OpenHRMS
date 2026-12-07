## Module <hr_vacation_mngmt>

#### 22.09.2026
#### Version 20.0.1.0.0
##### ADD
- Initial commit for Open HRMS Vacation Management

#### 02.12.2026
#### Version 20.0.1.0.1
##### FIX
- The module installs on Odoo 20 (settings view).
- Payroll fixes now apply when this module is installed: it no longer replaces the payroll engine and only adds its leave-salary rule.
- The leave-salary setting (Basic or Gross) is applied.
- Approving several leaves at once no longer crashes.
- Reassigning pending tasks keeps double and multi-level approval.
##### UPDT
- Employees can only read their own flight tickets.
