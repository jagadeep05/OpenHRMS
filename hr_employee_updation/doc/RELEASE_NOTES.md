## Module <hr_employee_updation>

#### 21.10.2026
#### Version 20.0.1.0.0
##### ADD
- Initial commit for Open HRMS Employee Info

#### 02.12.2026
#### Version 20.0.1.0.1
##### FIX
- ID and passport expiry reminders are now sent once per expiry date, any day inside the reminder window (previously only on the exact "expiry minus N days" day).
- Reminder emails escape employee names (built from mail templates instead of raw HTML strings).
##### UPDT
- The expiry reminder scheduled action is now `noupdate`, so your changes to it survive module upgrades.
##### ADD
- Mail templates for ID and passport expiry reminders.
- Fields remembering which expiry date was already reminded.
- Tests for the reminder window, no duplicate sends and escaped mail bodies.
