## Module <attendance_regularization>

#### 11.11.2026
#### Version 20.0.1.0.0
#### ADD

- Initial release of Open HRMS Attendance Regularization.
- Manage employee attendance regularization requests for onsite work.

#### 02.12.2026
#### Version 20.0.1.0.1
##### FIX
- Only attendance managers can approve or reject requests, also through the API.
- Approved requests create validated attendances, one per day when the request covers several days.
- Overnight shifts up to 24 hours stay one attendance.
