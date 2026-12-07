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
from odoo import fields
from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestServiceRequest(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.requester = cls.env['hr.employee'].create({'name': 'Requester'})
        cls.plain_employee = cls.env['hr.employee'].create({'name': 'Not an executor'})
        cls.exec_employee = cls.env['hr.employee'].create({'name': 'Executor'})
        new_test_user(
            cls.env, login='svc_exec',
            groups='base.group_user,ohrms_service_request.service_group_executor',
            create_employee_id=cls.exec_employee.id)
        cls.category = cls.env['service.category'].create({'name': 'IT'})
        cls.product = cls.env['product.product'].create({'name': 'Laptop repair'})

    def _request(self, executor):
        req = self.env['service.request'].create({
            'service_name': 'Fix laptop',
            'employee_id': self.requester.id,
            'service_date': fields.Datetime.now(),
            'service_type': self.category.id,
            'service_product_id': self.product.id,
            'service_executor_id': executor.id,
        })
        req.action_submit_reg()
        return req

    def test_01_executor_must_be_in_group(self):
        req = self._request(self.plain_employee)
        with self.assertRaises(ValidationError):
            req.action_assign_executor()
        req = self._request(self.exec_employee)
        req.action_assign_executor()
        self.assertEqual(req.state, 'assign')
