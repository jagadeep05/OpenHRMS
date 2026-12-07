# -*- coding: utf-8 -*-
"""Move the survey forms already used by appraisals to the new 'appraisal'
survey type, so their answers are no longer readable by every Survey
officer."""


def migrate(cr, version):
    cr.execute("""
        UPDATE survey_survey s
           SET survey_type = 'appraisal'
         WHERE s.id IN (
                SELECT manager_survey_id FROM hr_appraisal WHERE manager_survey_id IS NOT NULL
                UNION SELECT emp_survey_id FROM hr_appraisal WHERE emp_survey_id IS NOT NULL
                UNION SELECT collaborator_survey_id FROM hr_appraisal WHERE collaborator_survey_id IS NOT NULL
                UNION SELECT colleague_survey_id FROM hr_appraisal WHERE colleague_survey_id IS NOT NULL
                UNION SELECT survey_id FROM survey_user_input WHERE appraisal_id IS NOT NULL)
    """)
