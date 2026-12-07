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
from odoo import http
from odoo.addons.survey.controllers import main
from odoo.http import request


class Survey(main.Survey):
    """Block appraisal answers once the appraisal is not collecting
    feedback any more (not started yet, done or cancelled)."""

    @staticmethod
    def _appraisal_stage_key(answer_sudo):
        """Return 'draft', 'done' or 'cancel' when the appraisal linked to
        the answer does not accept answers, else False."""
        appraisal = answer_sudo.appraisal_id if answer_sudo else False
        if not appraisal:
            return False
        env = request.env
        stage = appraisal.sudo().stage_id
        if stage == env.ref('oh_appraisal.hr_appraisal_cancel', raise_if_not_found=False):
            return 'cancel'
        if stage == env.ref('oh_appraisal.hr_appraisal_done', raise_if_not_found=False):
            return 'done'
        if stage == env.ref('oh_appraisal.hr_appraisal_start', raise_if_not_found=False):
            return 'draft'
        return False

    def _check_validity(self, survey_sudo, answer_sudo, answer_token,
                        ensure_token=True, check_partner=True):
        """Applies to every survey route (start, page display, begin,
        next question, submit), whether the token comes from the URL or
        from the cookie."""
        if self._appraisal_stage_key(answer_sudo):
            return 'answer_deadline'
        return super()._check_validity(
            survey_sudo, answer_sudo, answer_token,
            ensure_token=ensure_token, check_partner=check_partner)

    @http.route('/survey/start/<string:survey_token>', type='http',
                auth='public', website=True)
    def survey_start(self, survey_token, answer_token=None, email=False,
                     **post):
        """Show a friendly page when the appraisal is not open."""
        token = answer_token or request.cookies.get('survey_%s' % survey_token)
        if token:
            survey_sudo, answer_sudo = self._fetch_from_access_token(
                survey_token, token)
            key = self._appraisal_stage_key(answer_sudo)
            templates = {
                'cancel': 'oh_appraisal.appraisal_canceled',
                'done': 'oh_appraisal.appraisal_done',
                'draft': 'oh_appraisal.appraisal_draft',
            }
            if key:
                return request.render(templates[key], {'survey': survey_sudo})
        return super().survey_start(
            survey_token=survey_token, answer_token=answer_token, email=email,
            **post)
