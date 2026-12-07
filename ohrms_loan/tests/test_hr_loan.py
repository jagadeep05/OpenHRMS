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
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestHrLoan(TransactionCase):
    """Loan schedule, approval rights and the payslip deduction lifecycle."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.currency = cls.env.company.currency_id
        cls.date_from = fields.Date.context_today(cls.env.user).replace(day=1)
        cls.date_to = cls.date_from + relativedelta(months=1, days=-1)
        cls.structure = cls.env.ref('hr_payroll_community.structure_base')

        cls.employee = cls.env['hr.employee'].create({
            'name': 'Loan Test Employee',
            'company_id': cls.env.company.id,
        })
        cls.employee_user = cls.env['res.users'].create({
            'name': 'Loan Test User',
            'login': 'loan_test_user',
            'group_ids': [Command.set([cls.env.ref('base.group_user').id])],
            'create_employee_id': cls.employee.id,
        })
        cls.version = cls.employee.version_id
        cls.version.write({
            'wage': 5000.0,
            'struct_id': cls.structure.id,
            'contract_date_start': cls.date_from - relativedelta(months=3),
        })
        # With payroll accounting installed, confirming a payslip posts an
        # entry: give BASIC a balanced pair of accounts.
        if 'account_debit_id' in cls.env['hr.salary.rule']._fields:
            Account = cls.env['account.account']
            expense = Account.create({'name': 'Loan Test Salaries',
                                      'code': 'LTSAL', 'account_type': 'expense'})
            payable = Account.create({'name': 'Loan Test Payable',
                                      'code': 'LTPAY', 'reconcile': True,
                                      'account_type': 'liability_payable'})
            cls.env.ref('hr_payroll_community.hr_rule_basic').write({
                'account_debit_id': expense.id,
                'account_credit_id': payable.id,
            })

    def _create_loan(self, amount=1500.0, installments=3, **extra):
        loan = self.env['hr.loan'].create(dict({
            'employee_id': self.employee.id,
            'loan_amount': amount,
            'installment': installments,
            'payment_date': self.date_from,
        }, **extra))
        loan.action_compute_installment()
        return loan

    def _approved_loan(self, **kw):
        loan = self._create_loan(**kw)
        loan.action_submit()
        # ohrms_loan_accounting (if installed) replaces action_approve with a
        # version that posts the disbursement; the deduction lifecycle under
        # test here doesn't depend on it.
        loan.write({'state': 'approve'})
        return loan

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
    def _lo(slip):
        return sum(slip.line_ids.filtered(lambda l: l.code == 'LO').mapped('total'))

    # ------------------------------------------------------------------
    def test_01_schedule_adds_up_exactly(self):
        loan = self._create_loan(amount=1000.0, installments=3)
        amounts = loan.loan_lines.sorted('date').mapped('principal_amount')
        self.assertEqual(amounts, [333.33, 333.33, 333.34])
        self.assertEqual(self.currency.round(sum(amounts)), 1000.0)

        loan = self._create_loan(amount=1000.0, installments=3,
                                 interest_rate=10.0, interest_type='flat')
        self.assertAlmostEqual(sum(loan.loan_lines.mapped('interest_amount')), 100.0)
        self.assertAlmostEqual(sum(loan.loan_lines.mapped('amount')), 1100.0)
        self.assertAlmostEqual(loan.total_amount, 1100.0)
        self.assertAlmostEqual(loan.balance_amount, 1100.0)

    def test_02_employee_cannot_approve(self):
        loan = self.env['hr.loan'].with_user(self.employee_user).create({
            'employee_id': self.employee.id,
            'loan_amount': 900.0,
            'installment': 3,
            'payment_date': self.date_from,
        })
        loan.action_compute_installment()
        loan.action_submit()
        self.assertEqual(loan.state, 'waiting_approval_1')
        with self.assertRaises(AccessError):
            loan.action_approve()
        with self.assertRaises(AccessError):
            loan.write({'state': 'approve'})
        with self.assertRaises(AccessError):
            loan.action_refuse()
        self.assertEqual(loan.sudo().state, 'waiting_approval_1')

    def test_03_payslip_deducts_installment_once(self):
        loan = self._approved_loan(amount=1500.0, installments=3)
        first = loan.loan_lines.sorted('date')[0]

        slip = self._payslip()
        self.assertAlmostEqual(self._lo(slip), -500.0)
        # A second slip for the same month computed before the first is done
        # carries the same installment ...
        slip_dup = self._payslip()
        self.assertAlmostEqual(self._lo(slip_dup), -500.0)

        slip.action_payslip_done()
        self.assertTrue(first.paid)
        self.assertEqual(first.payslip_id, slip)
        self.assertAlmostEqual(loan.balance_amount, 1000.0)
        # ... and can't deduct it a second time.
        with self.assertRaises(UserError):
            slip_dup.action_payslip_done()
        # Recomputed, it no longer contains the paid installment.
        slip_dup.onchange_employee()
        slip_dup.action_compute_sheet()
        self.assertFalse(self._lo(slip_dup))

    def test_04_cancel_and_draft_release_installments(self):
        loan = self._approved_loan(amount=1500.0, installments=3)
        first = loan.loan_lines.sorted('date')[0]

        slip = self._payslip()
        slip.action_payslip_done()
        self.assertTrue(first.paid)
        slip.action_payslip_cancel()
        self.assertFalse(first.paid)
        self.assertFalse(first.payslip_id)
        self.assertAlmostEqual(loan.balance_amount, 1500.0)

        slip2 = self._payslip()
        slip2.action_payslip_done()
        self.assertEqual(first.payslip_id, slip2)
        slip2.action_payslip_draft()
        self.assertFalse(first.paid)

    def test_05_no_deduction_line_without_loan(self):
        slip = self._payslip()
        self.assertFalse(slip.line_ids.filtered(lambda l: l.code == 'LO'))

    def test_06_refuse_not_blocked_by_other_loan(self):
        other = self._create_loan(amount=300.0, installments=1)
        other.action_submit()
        self._approved_loan(amount=600.0, installments=3)
        # Refusing (or cancelling) a second request must always work, even
        # when the employee has another loan running.
        other.action_refuse()
        self.assertEqual(other.state, 'refuse')

    def test_07_early_settlement_limited_to_remaining_principal(self):
        loan = self._approved_loan(amount=900.0, installments=3)
        wizard = self.env['hr.loan.early.settlement'].create({
            'loan_id': loan.id,
            'amount': 1000.0,
        })
        with self.assertRaises(ValidationError):
            wizard.action_settle()
