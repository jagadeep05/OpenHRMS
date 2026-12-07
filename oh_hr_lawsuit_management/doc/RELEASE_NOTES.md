## Module <oh_hr_lawsuit_management>

#### 22.09.2026
#### Version 20.0.1.0.0
##### ADD
- Initial commit for Open HRMS Legal Actions

#### 02.12.2026
#### Version 20.0.1.0.1
##### FIX
- Lawsuit counts on employees and partners are visible to lawsuit managers only (no more sudo leak to every user).
- State changes check the current state, and managers can reset a case to draft.
- The filing date is now editable in the right states (readonly condition was inverted).
##### UPDT
- Licence changed from AGPL-3 to LGPL-3.
##### ADD
- Tests for the state checks.
