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
from datetime import datetime, time, timedelta

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestHrAppraisal(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.employee = cls.env['hr.employee'].create({
            'name': '<b>Appraised</b>', 'work_email': 'appraised@example.com'})
        cls.emp_user = new_test_user(
            cls.env, login='appr_emp',
            groups='oh_appraisal.oh_appraisal_group_employee',
            create_employee_id=cls.employee.id)
        cls.manager_user = new_test_user(
            cls.env, login='appr_mgr', tz='Asia/Kolkata',
            groups='oh_appraisal.oh_appraisal_group_manager')
        cls.survey_officer = new_test_user(
            cls.env, login='appr_survey_officer',
            groups='survey.group_survey_user')
        cls.form = cls.env['survey.survey'].create({
            'title': 'Self review',
            'survey_type': 'appraisal',
            'access_mode': 'token',
            'question_and_page_ids': [fields.Command.create({
                'title': 'How did it go?', 'question_type': 'text_box'})],
        })

    def _appraisal(self, user):
        return self.env['hr.appraisal'].with_user(user).create({
            'employee_id': self.employee.id,
            'appraisal_deadline': fields.Date.today() + timedelta(days=7),
            'hr_emp': True,
            'emp_survey_id': self.form.id,
        })

    def test_01_employee_cannot_run_own_appraisal(self):
        appraisal = self._appraisal(self.emp_user)
        for method in ('action_start_appraisal', 'action_done',
                       'action_cancel', 'action_set_draft'):
            with self.assertRaises(AccessError, msg=method):
                getattr(appraisal, method)()

    def test_02_start_invites_and_hides_answers(self):
        appraisal = self._appraisal(self.manager_user)
        appraisal.action_start_appraisal()
        answer = self.env['survey.user_input'].search(
            [('appraisal_id', '=', appraisal.id)])
        self.assertEqual(len(answer), 1)
        # Deadline is the end of the deadline day in the user's timezone
        # (Asia/Kolkata, UTC+5:30), not 00:00 UTC of that day.
        self.assertEqual(
            answer.deadline,
            datetime.combine(appraisal.appraisal_deadline, time(18, 29, 59)))
        mail = self.env['mail.mail'].search(
            [('model', '=', 'hr.appraisal'), ('res_id', '=', appraisal.id)])
        self.assertEqual(len(mail), 1)
        self.assertIn('&lt;b&gt;Appraised&lt;/b&gt;', mail.body_html)
        # Survey officers don't see appraisal feedback.
        self.assertFalse(self.env['survey.user_input'].with_user(
            self.survey_officer).search([('id', '=', answer.id)]))
        # Closing the appraisal closes the answer.
        appraisal.with_user(self.manager_user).action_done()
        self.assertLessEqual(answer.deadline, fields.Datetime.now())
