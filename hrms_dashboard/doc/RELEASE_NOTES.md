## Module <hrms_dashboard>

#### 18.09.2026
#### Version 20.0.1.0.0
##### ADD
- Initial commit for Open HRMS dashboard

#### 02.12.2026
#### Version 20.0.1.0.1
##### FIX
- SQL injection fixed: all dashboard queries use parameters.
- Birthdays respect the employee's consent setting; non-HR users see only day and month.
- 29 February birthdays no longer crash the dashboard.
- Expense statuses use the Odoo 20 states (posted and paid expenses no longer show as refused).
- Users without an employee record no longer get an error.
- The Bradford factor report no longer crashes.
##### UPDT
- pandas is no longer required.
- Security: removed the access rows that let payroll officers read all payslips and all employee versions; department, trend and attrition data and the Bradford report are for HR managers only.
