## Module <hr_custody>

#### 08.09.2026
#### Version 20.0.1.0.0
##### ADD
- Initial commit for Open HRMS Custody

#### 02.12.2026
#### Version 20.0.1.0.1
##### FIX
- Approve, renew and return are checked server-side (HR manager), and the status can no longer be changed directly.
- A refused renewal keeps the custody approved, so the held asset still shows in exit clearance.
- An asset cannot be issued twice while it is still held.
- Return reminders use an escaped mail template, are logged on the custody and are sent once per return date; a renewal re-arms the reminder.
- Wizards are tied to custody records and check that the user may act on them.
- Dates use the user's timezone (`context_today`).
##### ADD
- Return reminder mail template.
- First tests (return reminder).
