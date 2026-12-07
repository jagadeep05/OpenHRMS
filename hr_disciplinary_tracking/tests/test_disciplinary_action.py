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
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestDisciplinaryAction(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.department = cls.env['hr.department'].create({'name': 'Disc Dept'})
        cls.employee = cls.env['hr.employee'].create({
            'name': 'Disc Employee', 'department_id': cls.department.id})
        cls.emp_user = new_test_user(
            cls.env, login='disc_emp', groups='base.group_user',
            create_employee_id=cls.employee.id)
        cls.reason = cls.env['discipline.category'].create({
            'name': 'Late arrival', 'code': 'LATE',
            'category_type': 'disciplinary'})
        cls.case = cls.env['disciplinary.action'].create({
            'employee_id': cls.employee.id,
            'department_id': cls.department.id,
            'discipline_reason_id': cls.reason.id,
        })

    def test_01_employee_does_not_see_draft(self):
        """A case HR is still preparing is invisible to the employee."""
        Action = self.env['disciplinary.action'].with_user(self.emp_user)
        self.assertFalse(Action.search([('id', '=', self.case.id)]))
        self.case.assign_function()
        self.assertTrue(Action.search([('id', '=', self.case.id)]))

    def test_02_employee_explains_but_cannot_decide(self):
        self.case.assign_function()
        case = self.case.with_user(self.emp_user)
        case.explanation = 'Traffic jam'
        case.explanation_function()
        self.assertEqual(self.case.state, 'submitted')
        with self.assertRaises(AccessError):
            case.cancel_function()
        with self.assertRaises(AccessError):
            case.write({'explanation': 'changed after submit'})
