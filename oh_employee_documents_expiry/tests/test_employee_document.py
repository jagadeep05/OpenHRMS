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
from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestEmployeeDocument(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.today = fields.Date.context_today(cls.env.user)
        cls.officer = new_test_user(
            cls.env, login='doc_officer', groups='hr.group_hr_user')
        cls.employee = cls.env['hr.employee'].create({
            'name': '<i>Doc</i> Employee',
            'work_email': 'doc.employee@example.com',
        })
        cls.doc_type = cls.env['document.type'].create({
            'name': 'Visa',
            'notification_type': 'everyday',
            'before_days': 10,
        })

    def _make_doc(self, expiry, **kw):
        return self.env['hr.employee.document'].create(dict({
            'employee_ref_id': self.employee.id,
            'document_type_id': self.doc_type.id,
            'expiry_date': expiry,
        }, **kw))

    def test_01_expired_document_can_be_recorded(self):
        """HR can record an already-expired document (no constraint)."""
        doc = self._make_doc(self.today - timedelta(days=30))
        self.assertTrue(doc.id)
        doc.description = 'edited later'

    def test_02_manual_reminder_as_officer(self):
        """A non-admin HR officer can send the reminder; names are escaped."""
        doc = self._make_doc(self.today + timedelta(days=5))
        before = self.env['mail.mail'].sudo().search_count([])
        doc.with_user(self.officer).action_send_manual_reminder()
        mails = self.env['mail.mail'].sudo().search([], order='id desc')
        self.assertEqual(len(mails) - before, 1)
        self.assertIn('&lt;i&gt;Doc&lt;/i&gt;', mails[0].body_html)

    def test_03_no_mail_without_email(self):
        """No mail is queued when the employee has no work email."""
        self.employee.work_email = False
        doc = self._make_doc(self.today + timedelta(days=5))
        before = self.env['mail.mail'].sudo().search_count([])
        doc.action_send_manual_reminder()
        self.assertEqual(self.env['mail.mail'].sudo().search_count([]), before)

    def test_04_cron_single_activity(self):
        """Daily reminders don't pile up duplicate follow-up activities."""
        doc = self._make_doc(self.today + timedelta(days=5))
        model = self.env['hr.employee.document']
        model.mail_reminder()
        model.mail_reminder()
        activity_type = self.env.ref(
            'oh_employee_documents_expiry.mail_activity_data_document_expiry')
        self.assertEqual(len(doc.activity_ids.filtered(
            lambda a: a.activity_type_id == activity_type)), 1)

    def test_05_cron_expires_overdue(self):
        doc = self._make_doc(self.today - timedelta(days=1))
        self.env['hr.employee.document'].mail_reminder()
        self.assertEqual(doc.state, 'expired')

    def test_06_multi_company(self):
        """Documents of another company are hidden from its non-members."""
        company_b = self.env['res.company'].create({'name': 'Docs Co B'})
        emp_b = self.env['hr.employee'].create({
            'name': 'B Employee', 'company_id': company_b.id})
        doc_b = self.env['hr.employee.document'].create({
            'employee_ref_id': emp_b.id,
            'document_type_id': self.doc_type.id,
        })
        self.assertEqual(doc_b.company_id, company_b)
        with self.assertRaises(AccessError):
            doc_b.with_user(self.officer).read(['name'])
