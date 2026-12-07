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

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestSalaryAdvance(TransactionCase):
    """Limits, approval rights and the SAR payroll recovery lifecycle."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.company.write({
            'salary_advance_enabled': True,
            'salary_advance_max_percent': 50.0,
            'salary_advance_max_amount': 0.0,
            'salary_advance_min_days': 0,
            'salary_advance_multiple_active': True,
            'salary_advance_auto_deduct': True,
        })
        cls.today = fields.Date.context_today(cls.env.user)
        cls.date_from = cls.today.replace(day=1)
        cls.date_to = cls.date_from + relativedelta(months=1, days=-1)
        cls.structure = cls.env.ref('hr_payroll_community.structure_base')

        Account = cls.env['account.account']
        cls.advance_account = Account.create({
            'name': 'Employee Advances', 'code': 'TADVREC',
            'account_type': 'asset_receivable', 'reconcile': True})
        cls.journal = cls.env['account.journal'].search([
            ('type', '=', 'bank'), ('company_id', '=', cls.company.id)], limit=1)
        if 'account_debit_id' in cls.env['hr.salary.rule']._fields:
            expense = Account.create({'name': 'Adv Test Salaries', 'code': 'TADVSAL',
                                      'account_type': 'expense'})
            payable = Account.create({'name': 'Adv Test Payable', 'code': 'TADVPAY',
                                      'account_type': 'liability_payable',
                                      'reconcile': True})
            cls.env.ref('hr_payroll_community.hr_rule_basic').write({
                'account_debit_id': expense.id, 'account_credit_id': payable.id})

        cls.employee = cls.env['hr.employee'].create({
            'name': 'Advance Test Employee', 'company_id': cls.company.id})
        cls.employee_user = cls.env['res.users'].create({
            'name': 'Advance Test User',
            'login': 'advance_test_user',
            'group_ids': [Command.set([cls.env.ref('base.group_user').id])],
            'create_employee_id': cls.employee.id,
        })
        cls.version = cls.employee.version_id
        cls.version.write({
            'wage': 4000.0,
            'struct_id': cls.structure.id,
            'date_version': cls.date_from - relativedelta(months=3),
            'contract_date_start': cls.date_from - relativedelta(months=3),
        })

    def _advance(self, amount, user=None):
        Advance = self.env['salary.advance']
        if user:
            Advance = Advance.with_user(user)
        return Advance.create({
            'employee_id': self.employee.id,
            'advance': amount,
            'date': self.today,
            'journal_id': self.journal.id,
            'receivable_account_id': self.advance_account.id,
        })

    def _paid_advance(self, amount):
        advance = self._advance(amount)
        advance.action_submit()
        advance.action_approve()
        # Disbursement goes through the payment wizard; only its outcome
        # matters for payroll recovery.
        advance.write({'state': 'paid'})
        return advance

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
    def _sar(slip):
        return sum(slip.line_ids.filtered(lambda l: l.code == 'SAR').mapped('total'))

    # ------------------------------------------------------------------
    def test_01_limits(self):
        advance = self._advance(1000.0)
        self.assertEqual(advance.employee_contract_id, self.version)
        self.assertAlmostEqual(advance.monthly_wage, 4000.0)
        self.assertAlmostEqual(advance.maximum_allowed, 2000.0)
        self.assertAlmostEqual(advance.eligible_amount, 2000.0)

        too_much = self._advance(2500.0)
        with self.assertRaises(UserError):
            too_much.action_submit()

        # A submitted (not yet approved) request already uses the limit.
        advance.action_submit()
        second = self._advance(1500.0)
        self.assertAlmostEqual(second.already_outstanding, 1000.0)
        with self.assertRaises(UserError):
            second.action_submit()

    def test_02_disabled_company_and_min_service(self):
        self.company.salary_advance_enabled = False
        with self.assertRaises(UserError):
            self._advance(100.0).action_submit()
        self.company.salary_advance_enabled = True
        # Service counts from the first contract (3 months ago).
        self.company.salary_advance_min_days = 30
        self._advance(100.0).action_submit()
        self.company.salary_advance_min_days = 400
        with self.assertRaises(UserError):
            self._advance(100.0).action_submit()

    def test_03_limits_rechecked_at_approval(self):
        self.company.salary_advance_multiple_active = True
        first = self._advance(1500.0)
        first.action_submit()
        # Lower the policy after submission: approval must re-check it.
        self.company.salary_advance_max_percent = 25.0
        with self.assertRaises(UserError):
            first.action_approve()

    def test_04_employee_cannot_approve(self):
        advance = self._advance(500.0, user=self.employee_user)
        advance.action_submit()
        self.assertEqual(advance.state, 'submitted')
        with self.assertRaises(AccessError):
            advance.action_approve()
        with self.assertRaises(AccessError):
            advance.write({'state': 'approved'})

    def test_05_payslip_recovers_and_releases(self):
        advance = self._paid_advance(800.0)
        slip = self._payslip()
        self.assertAlmostEqual(self._sar(slip), -800.0)
        slip_dup = self._payslip()

        slip.action_payslip_done()
        self.assertAlmostEqual(advance.deducted_amount, 800.0)
        self.assertAlmostEqual(advance.balance_amount, 0.0)
        self.assertEqual(advance.state, 'closed')
        # The same advance can't be recovered by a second payslip.
        with self.assertRaises(UserError):
            slip_dup.action_payslip_done()

        slip.action_payslip_cancel()
        self.assertAlmostEqual(advance.deducted_amount, 0.0)
        self.assertAlmostEqual(advance.balance_amount, 800.0)
        self.assertEqual(advance.state, 'paid')

        slip2 = self._payslip()
        slip2.action_payslip_done()
        self.assertEqual(advance.state, 'closed')
        slip2.action_payslip_draft()
        self.assertEqual(advance.state, 'paid')

    def test_06_no_line_without_advance(self):
        self.assertFalse(self._payslip().line_ids.filtered(lambda l: l.code == 'SAR'))
