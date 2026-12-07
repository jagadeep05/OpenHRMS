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
from dateutil.relativedelta import relativedelta

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestInsuranceDeductionLifecycle(TransactionCase):
    """The INSUR premium is deducted once and released on cancel/draft."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.date_from = fields.Date.context_today(cls.env.user).replace(day=1)
        cls.date_to = cls.date_from + relativedelta(months=1, days=-1)
        cls.structure = cls.env.ref('hr_payroll_community.structure_base')
        if 'account_debit_id' in cls.env['hr.salary.rule']._fields:
            Account = cls.env['account.account']
            expense = Account.create({'name': 'Ins Test Salaries', 'code': 'TINSSAL',
                                      'account_type': 'expense'})
            payable = Account.create({'name': 'Ins Test Payable', 'code': 'TINSPAY',
                                      'account_type': 'liability_payable',
                                      'reconcile': True})
            cls.env.ref('hr_payroll_community.hr_rule_basic').write({
                'account_debit_id': expense.id, 'account_credit_id': payable.id})
        cls.employee = cls.env['hr.employee'].create({'name': 'Insurance Lifecycle Employee'})
        cls.version = cls.employee.version_id
        cls.version.write({
            'wage': 5000.0,
            'struct_id': cls.structure.id,
            'contract_date_start': cls.date_from - relativedelta(months=3),
        })
        policy = cls.env['insurance.policy'].create({
            'name': 'Lifecycle Health', 'amount': 300.0, 'sum_insured': 10000.0,
            'policy_coverage': 'monthly', 'company_percentage': 0.0,
        })
        cls.insurance = cls.env['hr.insurance'].create({
            'employee_id': cls.employee.id,
            'policy_id': policy.id,
            'policy_coverage': 'monthly',
            'amount': 300.0,
            'sum_insured': 10000.0,
            'company_percentage': 0.0,
            'date_from': cls.date_from,
            'state': 'active',
        })

    def _payslip(self):
        slip = self.env['hr.payslip'].create({
            'employee_id': self.employee.id,
            'contract_id': self.version.id,
            'struct_id': self.structure.id,
            'date_from': self.date_from,
            'date_to': self.date_to,
        })
        slip.onchange_employee()
        slip.action_compute_sheet()
        return slip

    @staticmethod
    def _insur(slip):
        return sum(slip.line_ids.filtered(lambda l: l.code == 'INSUR').mapped('total'))

    def test_01_two_slips_same_month_deduct_once(self):
        slip_a = self._payslip()
        slip_b = self._payslip()
        self.assertAlmostEqual(self._insur(slip_a), -300.0)
        self.assertAlmostEqual(self._insur(slip_b), -300.0)
        slip_a.action_payslip_done()
        self.assertTrue(self.insurance.is_deducted)
        self.assertEqual(self.insurance.deduction_payslip_id, slip_a)
        with self.assertRaises(UserError):
            slip_b.action_payslip_done()
        slip_b.onchange_employee()
        slip_b.action_compute_sheet()
        self.assertFalse(self._insur(slip_b))

    def test_02_cancel_and_draft_release(self):
        slip = self._payslip()
        slip.action_payslip_done()
        self.assertTrue(self.insurance.is_deducted)
        slip.action_payslip_cancel()
        self.assertFalse(self.insurance.is_deducted)
        self.assertFalse(self.insurance.deduction_payslip_id)

        slip2 = self._payslip()
        self.assertAlmostEqual(self._insur(slip2), -300.0)
        slip2.action_payslip_done()
        self.assertTrue(self.insurance.is_deducted)
        slip2.action_payslip_draft()
        self.assertFalse(self.insurance.is_deducted)

    def test_03_no_line_without_insurance(self):
        self.insurance.state = 'draft'
        self.assertFalse(self._payslip().line_ids.filtered(lambda l: l.code == 'INSUR'))
