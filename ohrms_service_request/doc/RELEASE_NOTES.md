## Module <ohrms_service_request>

#### 22.09.2026
#### Version 20.0.1.0.0
##### ADD
- Initial commit for Open HRMS Service Request

#### 02.12.2026
#### Version 20.0.1.0.1
##### FIX
- Assign, approve and reject are checked server-side (manager), and requesters can no longer approve their own requests.
- Only users in the Service Executor group can be assigned, enforced on the field and when assigning.
- Executors only read the requests assigned to them and edit their own executions.
##### UPDT
- Access domains tightened; duplicate import removed.
##### ADD
- Tests for the executor check.
