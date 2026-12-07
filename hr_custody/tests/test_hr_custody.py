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
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestHrCustody(TransactionCase):

    def test_01_return_reminder_once_and_escaped(self):
        today = fields.Date.context_today(self.env.user)
        employee = self.env['hr.employee'].create({
            'name': 'Custody Holder', 'work_email': 'holder@example.com'})
        prop = self.env['custody.property'].create({'name': 'Laptop'})
        custody = self.env['hr.custody'].create({
            'employee_id': employee.id,
            'custody_property_id': prop.id,
            'purpose': '<script>x</script> travel',
            'date_request': today - timedelta(days=10),
            'return_date': today + timedelta(days=1),
        })
        # Bypass the request/approval workflow for this unit test.
        custody.sudo().write({'state': 'approved'})
        Mail = self.env['mail.mail']
        before = Mail.search_count([])
        self.env['hr.custody'].mail_reminder()
        self.assertEqual(Mail.search_count([]), before + 1)
        mail = Mail.search([], order='id desc', limit=1)
        self.assertNotIn('<script>', mail.body_html)
        self.assertIn(fields.Date.to_string(custody.return_date)[:4], mail.body_html)
        # Second run the same day (or the next one) doesn't resend.
        self.env['hr.custody'].mail_reminder()
        self.assertEqual(Mail.search_count([]), before + 1)
        # A renewal (new return date) re-arms the reminder once it is due.
        custody.sudo().write({'return_date': today})
        self.env['hr.custody'].mail_reminder()
        self.assertEqual(Mail.search_count([]), before + 2)
