## Module <employee_background>
#### 21.09.2026
#### Version 20.0.1.0.0
#### ADD
- Initial commit for Open HRMS Employee Background Verification

#### 02.12.2026
#### Version 20.0.1.0.1
##### FIX
- Portal pages and the submit route require a logged-in user, check that the verification belongs to the agency and that it is assigned, and keep CSRF protection on.
- Resumes are no longer made public: the agency gets tokenised download links on its portal page, revoked when it submits the report.
- The portal list pages correctly (limit/offset).
- Multi-company rule added on verification requests.
##### UPDT
- Removed the access rows that gave HR users write access to every contact. HR managers now need the core "Contact Creation" right to tick "Is Agent" on a contact.
- Removed a dead portal override.
##### ADD
- Tests updated for the tokenised resume links and the contact access change.
