## Module <uae_wps_report>

#### 30.09.2026
#### Version 20.0.1.0.0
##### ADD
- Initial commit for WPS Report Generation for UAE

#### 02.12.2026
#### Version 20.0.1.0.1
##### FIX
- The module installs on Odoo 20 (menu load order).
- The SIF file includes only done or paid payslips of the current company.
- Leave days count only approved leaves.
- The SCR line uses the company's employer ID.
##### UPDT
- Security: WPS agents are read-only for HR and payroll officers; only payroll and accounting managers can change them or create SIF files.
##### ADD
- Tests for payslip selection, leave days and SIF content.
