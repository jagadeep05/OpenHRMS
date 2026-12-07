## Module <oh_appraisal>

#### 22.09.2026
#### Version 20.0.1.0.0
##### ADD
- Initial commit for Open HRMS Employee Appraisal

#### 02.12.2026
#### Version 20.0.1.0.1
##### FIX
- Appraisal answers are private: Survey officers no longer see them, and users only see answers of appraisals they created or their own answers.
- Start, Done, Cancel and Reset to Draft are restricted to appraisal managers (server and view), so employees cannot finish their own appraisal.
- Survey links are blocked whenever the appraisal is not started, done or cancelled, whether opened by URL or cookie; Done and Cancel close unfinished answers.
- The answer deadline is the end of the deadline day in the user's timezone.
- Invitations come from an escaped mail template; reviewers without an email are noted on the appraisal.
##### UPDT
- **Appraisal forms must now be surveys of the new "Appraisal" survey type.** A migration converts forms already linked to appraisals.
- Employees no longer get read access to the full employee model; reviewer data is read with sudo.
- Licence changed from AGPL-3 to LGPL-3.
##### ADD
- "Appraisal" survey type, appraisal invitation mail template and migration script (20.0.1.0.1).
- Tests (2) for manager-only actions.
