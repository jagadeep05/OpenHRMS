## Module <hr_gratuity_settlement>

#### 17.09.2025
#### Version 20.0.1.0.0
#### ADD

- Initial commit for Open HRMS Gratuity Settlement

#### 02.12.2026
#### Version 20.0.1.0.1
##### FIX
- Gratuity tiers are applied cumulatively (each tier's rate only for its own years), not one tier for all years.
- Service is counted up to the last working day (new "Last Working Day" field) or the contract end, whichever is first.
- Saving several employee versions at once no longer crashes.
- Approval checks the state and the configured accounts, and the entry's partner is the employee's contact.
##### UPDT
- Security: employees can only read their own probation records (they reduce gratuity service); HR officers keep full access.
- The allowances on the employee form now come from Payroll and are hidden for hourly employees.
##### ADD
- Tests for slabs, service dates, approvals, posting and access.
