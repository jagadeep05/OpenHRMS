# -*- coding: utf-8 -*-
from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestMultiLevelApproval(TransactionCase):
    """Multi-level leave approval: validators, self-approval and access."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        groups = (cls.env.ref('base.group_user')
                  | cls.env.ref('hr_holidays.group_hr_holidays_employee'))

        def make_user(login):
            # Bind to a new employee with the core flag, so modules that
            # auto-create an employee per user don't create a duplicate.
            employee = cls.env['hr.employee'].create({'name': login})
            user = cls.env['res.users'].create({
                'name': login,
                'login': login,
                'email': f'{login}@example.com',
                'group_ids': [(6, 0, groups.ids)],
                'create_employee_id': employee.id,
            })
            return user, employee

        cls.user_emp, cls.employee = make_user('mla_employee')
        cls.user_v1, _emp_v1 = make_user('mla_validator1')
        cls.user_v2, _emp_v2 = make_user('mla_validator2')

        Validators = cls.env['hr.holidays.validators']
        cls.leave_type = cls.env['hr.work.entry.type'].create({
            'name': 'Multi Level Test Leave',
            'code': 'MLA_TEST',
            'requires_allocation': False,
            'request_unit': 'day',
            'unit_of_measure': 'day',
            'leave_validation_type': 'multi',
            # The employee is also a validator of this type: they must not
            # end up approving their own request.
            'validator_ids': [(6, 0, [
                Validators.create({'user_id': cls.user_v1.id}).id,
                Validators.create({'user_id': cls.user_v2.id}).id,
                Validators.create({'user_id': cls.user_emp.id}).id,
            ])],
        })
        # A future Monday.
        today = fields.Date.context_today(cls.env.user)
        cls.day = today + timedelta(days=14 + (7 - today.weekday()) % 7)

    def _create_leave(self):
        return self.env['hr.leave'].with_user(self.user_emp).create({
            'employee_id': self.employee.id,
            'work_entry_type_id': self.leave_type.id,
            'request_date_from': self.day,
            'request_date_to': self.day,
        })

    def test_01_flow(self):
        leave = self._create_leave()
        self.assertTrue(leave.multi_level_validation)
        self.assertEqual(leave.state, 'confirm')
        self.assertEqual(
            set(leave.validation_status_ids.user_id.ids),
            {self.user_v1.id, self.user_v2.id},
            "The employee must not be one of their own validators")

        with self.assertRaises(UserError):
            leave.with_user(self.user_emp).action_approve()

        leave.with_user(self.user_v1).action_approve()
        self.assertEqual(leave.state, 'confirm', "Still waits for validator 2")
        self.assertNotIn(self.user_v1, leave.user_ids)

        # Validator 1 no longer sees it in their approval list.
        domain = self.env['hr.leave'].with_user(self.user_v1)._get_approval_requests()['domain']
        self.assertNotIn(leave, self.env['hr.leave'].search(domain))
        domain = self.env['hr.leave'].with_user(self.user_v2)._get_approval_requests()['domain']
        self.assertIn(leave, self.env['hr.leave'].search(domain))

        leave.with_user(self.user_v2).action_approve()
        self.assertEqual(leave.state, 'validate')

    def test_02_validator_access(self):
        leave = self._create_leave()
        as_v1 = leave.with_user(self.user_v1)
        # A validator can comment on their own line...
        own_line = leave.validation_status_ids.filtered(lambda v: v.user_id == self.user_v1)
        as_v1.write({'validation_status_ids': [(1, own_line.id, {'leave_comments': 'OK by me'})]})
        self.assertEqual(own_line.leave_comments, 'OK by me')
        # ...but not on someone else's, nor tick the status directly...
        other_line = leave.validation_status_ids - own_line
        with self.assertRaises(AccessError):
            other_line.with_user(self.user_v1).write({'leave_comments': 'Hacked'})
        with self.assertRaises(AccessError):
            own_line.with_user(self.user_v1).write({'validation_status': True})
        # ...nor edit the colleague's leave itself.
        with self.assertRaises(AccessError):
            as_v1.write({'private_name': 'Changed by validator'})
