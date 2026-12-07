# -*- coding: utf-8 -*-
#############################################################################
#
#    Cybrosys Technologies Pvt. Ltd.
#
#    Copyright (C) 2026-TODAY Cybrosys Technologies(<https://www.cybrosys.com>)
#    Author: Cybrosys Techno Solutions(<https://www.cybrosys.com>)
#
#    You can modify it under the terms of the GNU LESSER
#    GENERAL PUBLIC LICENSE (LGPL v3), Version 3.
#
#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU LESSER GENERAL PUBLIC LICENSE (LGPL v3) for more details.
#
#############################################################################
from odoo import api, fields, models


class SurveySurvey(models.Model):
    """Appraisal forms get their own survey type. Core survey record rules
    only give Survey officers/managers access to answers of the generic
    types, so appraisal feedback stays restricted to the appraisal groups
    (same approach as core hr_recruitment_survey)."""
    _inherit = 'survey.survey'

    survey_type = fields.Selection(
        selection_add=[('appraisal', 'Appraisal')],
        ondelete={'appraisal': 'set default'})

    @api.depends_context('uid')
    def _compute_allowed_survey_types(self):
        """Let appraisal managers (and survey officers) pick the type."""
        super()._compute_allowed_survey_types()
        user = self.env.user
        if user.has_group('oh_appraisal.oh_appraisal_group_manager') or \
                user.has_group('survey.group_survey_user'):
            for survey in self:
                survey.allowed_survey_types = [
                    *(survey.allowed_survey_types or []), 'appraisal']
