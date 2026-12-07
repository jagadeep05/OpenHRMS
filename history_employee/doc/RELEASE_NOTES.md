## Module <history_employee>

#### 21.09.2026
#### Version 20.0.1.0.0
##### ADD
- Initial commit for Open HRMS Employee History

#### 02.12.2026
#### Version 20.0.1.0.1
##### FIX
- The employee history timeline now checks read access on the employee, so HR users cannot read the history of employees in other companies.
##### UPDT
- Removed the obsolete `@odoo-module` header from the timeline JavaScript (Odoo 20).
##### ADD
- Test for the history access check.
