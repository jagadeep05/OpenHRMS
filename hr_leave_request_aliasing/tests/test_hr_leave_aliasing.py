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

from odoo import Command, fields
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestHrLeaveAliasing(TransactionCase):
    """Test suite for hr_leave_request_aliasing module."""

    @staticmethod
    def _fmt(day):
        return day.strftime('%d/%m/%Y')

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Dates relative to today (weekdays in the future), so the tests
        # don't break once a hard-coded date has passed.
        today = fields.Date.context_today(cls.env.user)
        monday = today + timedelta(days=28 + (7 - today.weekday()) % 7)
        cls.d1 = monday
        cls.d2, cls.d3 = monday + timedelta(days=7), monday + timedelta(days=11)
        cls.d4 = monday + timedelta(days=15)
        cls.d5, cls.d6 = monday + timedelta(days=21), monday + timedelta(days=25)
        cls.env['ir.config_parameter'].sudo().set_str(
            'hr_holidays.alias_prefix', 'Leave')
        cls.env['ir.config_parameter'].sudo().set_str(
            'hr_holidays.alias_domain', 'example.com')

        cls.manager_user = cls.env['res.users'].create({
            'name': 'Leave Manager',
            'login': 'leave_manager@example.com',
            'email': 'leave_manager@example.com',
            'group_ids': [Command.link(cls.env.ref('hr_holidays.group_hr_holidays_manager').id)],
        })

        cls.employee = cls.env['hr.employee'].create({
            'name': 'Test Employee',
            'work_email': 'john.doe@example.com',
            'leave_manager_id': cls.manager_user.id,
        })

        # Bind the user to an existing employee with the core
        # ``create_employee_id`` flag, so modules that auto-create an
        # employee per user don't create a duplicate.
        cls.employee_with_user = cls.env['hr.employee'].create({
            'name': 'Employee with User',
        })
        cls.user_employee = cls.env['res.users'].create({
            'name': 'User Employee',
            'login': 'user_emp@example.com',
            'email': 'user_emp@example.com',
            'create_employee_id': cls.employee_with_user.id,
        })

        cls.work_entry_type = cls.env['hr.work.entry.type'].sudo().search([
            ('requires_allocation', '=', False),
        ], limit=1)
        if not cls.work_entry_type:
            cls.work_entry_type = cls.env['hr.work.entry.type'].sudo().create({
                'name': 'Test Unpaid Leave',
                'code': 'TEST_UNPAID',
                'requires_allocation': False,
            })

    def test_01_res_config_settings(self):
        """Test alias prefix and domain configuration in res.config.settings."""
        settings = self.env['res.config.settings'].create({
            'alias_prefix': 'TimeOff',
            'alias_domain': 'company.com',
        })
        settings.execute()
        prefix = self.env['ir.config_parameter'].sudo().get_str(
            'hr_holidays.alias_prefix', '')
        domain = self.env['ir.config_parameter'].sudo().get_str(
            'hr_holidays.alias_domain', '')
        self.assertEqual(prefix, 'TimeOff')
        self.assertEqual(domain, 'company.com')

    def test_02_leave_creation_single_date(self):
        """Test automated leave request generation with a single date."""
        self.env['ir.config_parameter'].sudo().set_str(
            'hr_holidays.alias_prefix', 'Leave')
        self.env['ir.config_parameter'].sudo().set_str(
            'hr_holidays.alias_domain', 'example.com')

        msg_dict = {
            'subject': 'Leave Request - Medical',
            'email_from': 'john.doe@example.com',
            'body': f'<p>Hello, please approve leave for {self._fmt(self.d1)}.</p>',
        }
        leave = self.env['hr.leave'].message_new(msg_dict)
        self.assertTrue(leave)
        self.assertEqual(leave.employee_id, self.employee)
        self.assertEqual(leave.request_date_from, self.d1)
        self.assertEqual(leave.request_date_to, self.d1)

    def test_03_leave_creation_date_range(self):
        """Test automated leave request generation with start and end dates."""
        self.env['ir.config_parameter'].sudo().set_str(
            'hr_holidays.alias_prefix', 'Leave')
        self.env['ir.config_parameter'].sudo().set_str(
            'hr_holidays.alias_domain', 'example.com')

        msg_dict = {
            'subject': 'Leave for Vacations',
            'email_from': '"John Doe" <john.doe@example.com>',
            'body': f'<div>Requesting leave from {self._fmt(self.d2)} to {self._fmt(self.d3)}. Thanks!</div>',
        }
        leave = self.env['hr.leave'].message_new(msg_dict)
        self.assertTrue(leave)
        self.assertEqual(leave.employee_id, self.employee)
        self.assertEqual(leave.request_date_from, self.d2)
        self.assertEqual(leave.request_date_to, self.d3)

    def test_04_leave_creation_user_email_match(self):
        """Test matching employee by user_id email."""
        self.env['ir.config_parameter'].sudo().set_str(
            'hr_holidays.alias_prefix', 'Leave')
        self.env['ir.config_parameter'].sudo().set_str(
            'hr_holidays.alias_domain', 'example.com')

        msg_dict = {
            'subject': 'Leave - Urgent',
            'email_from': 'user_emp@example.com',
            'body': f'<p>Off on {self._fmt(self.d4)}.</p>',
        }
        leave = self.env['hr.leave'].message_new(msg_dict)
        self.assertTrue(leave)
        self.assertEqual(leave.employee_id, self.employee_with_user)

    def test_05_leave_creation_no_dates_in_body(self):
        """Test incoming email when body contains no valid dates."""
        self.env['ir.config_parameter'].sudo().set_str(
            'hr_holidays.alias_prefix', 'Leave')
        self.env['ir.config_parameter'].sudo().set_str(
            'hr_holidays.alias_domain', 'example.com')

        msg_dict = {
            'subject': 'Leave - Question',
            'email_from': 'john.doe@example.com',
            'body': '<p>I would like to take leave next Monday.</p>',
        }
        leave = self.env['hr.leave'].message_new(msg_dict)
        self.assertTrue(leave)

    def test_06_leave_creation_non_matching_email(self):
        """Test incoming email from an outsider with no matching employee."""
        self.env['ir.config_parameter'].sudo().set_str(
            'hr_holidays.alias_prefix', 'SpecialLeave')
        self.env['ir.config_parameter'].sudo().set_str(
            'hr_holidays.alias_domain', 'specialcompany.com')

        msg_dict = {
            'subject': 'General Discussion',
            'email_from': 'outsider@otherdomain.com',
            'body': '<p>Meeting on 05/05/2026.</p>',
        }
        with self.assertRaises(UserError):
            self.env['hr.leave'].message_new(msg_dict)

    def test_07_leave_creation_labeled_dates(self):
        """Test leave creation with 'Date From:' and 'Date To:' labels in body."""
        msg_dict = {
            'subject': 'Leave Request',
            'email_from': 'john.doe@example.com',
            'body': f'<p>Date From: {self._fmt(self.d5)} and Date To: {self._fmt(self.d6)}</p>',
        }
        leave = self.env['hr.leave'].message_new(msg_dict)
        self.assertTrue(leave)
        self.assertEqual(leave.request_date_from, self.d5)
        self.assertEqual(leave.request_date_to, self.d6)

    def test_08_approval_activity_and_type(self):
        """An emailed request gets an approval activity, and never picks a
        non-time-off work entry type (overtime, attendance...)."""
        msg_dict = {
            'subject': 'Leave Request - Activity',
            'email_from': 'john.doe@example.com',
            'body': f'<p>Leave on {self._fmt(self.d1)}.</p>',
        }
        leave = self.env['hr.leave'].message_new(msg_dict)
        self.assertTrue(leave.work_entry_type_id.time_off_selectable)
        if leave.state == 'confirm' and leave.validation_type != 'no_validation':
            self.assertTrue(leave.activity_ids,
                            "The approver must get a Time Off Approval activity")
