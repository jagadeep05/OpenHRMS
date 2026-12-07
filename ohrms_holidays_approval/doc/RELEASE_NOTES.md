## Module <ohrms_holidays_approval>

#### 22.09.2026
#### Version 20.0.1.0.0
##### ADD
- Initial commit for Open HRMS Leave Multi-Level Approval

#### 02.12.2026
#### Version 20.0.1.0.1
##### FIX
- A single validator can no longer force-validate a leave and skip the others.
- Validators can't approve their own leave; a Time Off manager approves when no other validator is left.
- Plain employees set as validators can approve, refuse and comment.
- Validators can only change the validation of colleagues' leaves, nothing else.
- Leaves you have already approved no longer appear in your approvals list.
##### ADD
- Tests for multi-level approval.
