## Module <hr_resignation>

#### 18.09.2026
#### Version 20.0.1.0.0
##### ADD
- Initial commit for Open HRMS Resignation

#### 02.12.2026
#### Version 20.0.1.0.1
##### FIX
- Relieving an employee now registers an Odoo 20 departure (`hr.employee.departure`); departure data was silently lost before. Archiving and user handling are left to the core departure flow.
- Server-side role checks: only HR officers/managers can run HR steps, only the employee's manager or HR can approve, and nobody can approve their own resignation or change its status directly.
- "Resigned"/"Fired" is now set from the departure-reason record, not from its translated name.
- Settlement approval is refused while the employee still holds company assets in custody.
- Reset to Draft (only from Cancelled) and Withdraw no longer force the employee back to active.
##### UPDT
- The ID expiry date is no longer exposed on the public employee profile.
- Records are created in batch (`model_create_multi`).
