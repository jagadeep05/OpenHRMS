## Module <saudi_gosi>

#### 30.09.2026
#### Version 20.0.1.0.0
##### ADD
- Initial commit for Open HRMS GOSI

#### 02.12.2026
#### Version 20.0.1.0.1
##### FIX
- GOSI no longer applies to every employee and structure: it has its own "Saudi Workers" structure with eligibility checks (Saudi, GOSI number, age 18–60).
- Contribution base is wage plus housing (HRA, or 25% of wage if none), capped at 45,000 SAR.
##### UPDT
- Employee share 9% + 0.75% SANED; employer share 9% + 0.75% SANED + 2% occupational hazards. Please confirm these rates against current GOSI rules.
- Non-Saudi employees on the overseas structure: employer 2% occupational hazards only.
- A migration removes the GOSI rules from the BASE structure on existing databases.
##### ADD
- Migration 20.0.1.0.1.
- Tests for the base, cap, eligibility and shares.
