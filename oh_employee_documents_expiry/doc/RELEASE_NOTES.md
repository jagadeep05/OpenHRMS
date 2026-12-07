## Module <oh_employee_documents_expiry>

#### 17.09.2026
#### Version 20.0.1.0.0
##### ADD
- Initial commit for Open HRMS Employee Documents Expiry

#### 02.12.2026
#### Version 20.0.1.0.1
##### FIX
- Document templates (`hr.document`) now load: the model is imported, its view and menu (HR > Configuration) are in the manifest and it has access rights.
- The manual expiry reminder works for non-admin users and is logged on the document; employees without an email are skipped.
- Reminder emails come from a mail template, so names are escaped.
- The daily cron creates a single follow-up activity per document (assigned to the manager, then the HR responsible, then admin) instead of a new one every day.
- Documents that are already expired can be saved.
- Dates use the user's timezone (`context_today`).
##### UPDT
- Documents now have a company and a multi-company rule.
##### ADD
- Mail template for expiry reminders; the activity type data file is now loaded.
- Tests (6) for reminders, activities, expired documents and access.
