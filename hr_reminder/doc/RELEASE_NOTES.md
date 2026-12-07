## Module <hr_reminder>

#### 18.09.2026
#### Version 20.0.1.0.0
##### ADD
- Initial commit for Open HRMS Reminders Todo

#### 02.12.2026
#### Version 20.0.1.0.1
##### FIX
- The reminder endpoint now requires a logged-in HR user and no longer reads data as superuser.
- The multi-company rule uses the user's allowed companies; new reminders default to the current company.
