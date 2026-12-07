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
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestLoanAccounting(TransactionCase):
    """Disbursement entry on approval; recovery entry on the payslip."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.env['ir.config_parameter'].sudo().set_bool(
            'ohrms_loan_accounting.loan_approve', False)
        cls.date_from = fields.Date.context_today(cls.env.user).replace(day=1)
        cls.date_to = cls.date_from + relativedelta(months=1, days=-1)
        cls.structure = cls.env.ref('hr_payroll_community.structure_base')

        Account = cls.env['account.account']
        cls.receivable = Account.create({
            'name': 'Employee Loans', 'code': 'TLOANREC',
            'account_type': 'asset_current', 'reconcile': True})
        cls.expense = Account.create({
            'name': 'Salaries', 'code': 'TLOANSAL', 'account_type': 'expense'})
        cls.payable = Account.create({
            'name': 'Salaries Payable', 'code': 'TLOANPAY',
            'account_type': 'liability_payable', 'reconcile': True})
        cls.bank_journal = cls.env['account.journal'].search([
            ('type', '=', 'bank'), ('company_id', '=', cls.company.id),
            ('default_account_id', '!=', False)], limit=1)
        if not cls.bank_journal:
            cls.bank_journal = cls.env['account.journal'].create({
                'name': 'Test Loan Bank', 'code': 'TLBK', 'type': 'bank'})

        # BASIC is the salary expense, NET is owed to the employee, LO is
        # the recovery (credited to the loan receivable by this module).
        cls.env.ref('hr_payroll_community.hr_rule_basic').write({
            'account_debit_id': cls.expense.id, 'account_credit_id': False})
        cls.env.ref('hr_payroll_community.hr_rule_net').write({
            'account_debit_id': False, 'account_credit_id': cls.payable.id})
        cls.env.ref('ohrms_loan.hr_rule_loan').write({
            'account_debit_id': False, 'account_credit_id': cls.receivable.id})

        cls.employee = cls.env['hr.employee'].create({
            'name': 'Loan Accounting Employee', 'company_id': cls.company.id})
        cls.employee.version_id.write({
            'wage': 5000.0,
            'struct_id': cls.structure.id,
            'contract_date_start': cls.date_from - relativedelta(months=3),
        })

    def _approved_loan(self, amount=1200.0, installments=3):
        loan = self.env['hr.loan'].create({
            'employee_id': self.employee.id,
            'loan_amount': amount,
            'installment': installments,
            'payment_date': self.date_from,
            'loan_receivable_account_id': self.receivable.id,
            'journal_id': self.bank_journal.id,
        })
        loan.action_compute_installment()
        loan.action_submit()
        loan.action_approve()
        return loan

    def _loan_moves(self, loan):
        return self.env['account.move'].search([('line_ids.loan_id', '=', loan.id)])

    def test_01_approval_posts_disbursement(self):
        loan = self._approved_loan(amount=1200.0)
        self.assertEqual(loan.state, 'approve')
        move = self._loan_moves(loan)
        self.assertEqual(len(move), 1)
        self.assertEqual(move.state, 'posted')
        rec_line = move.line_ids.filtered(lambda l: l.account_id == self.receivable)
        self.assertAlmostEqual(rec_line.debit, 1200.0)
        self.assertEqual(rec_line.partner_id, self.employee.work_contact_id)
        bank_line = move.line_ids.filtered(
            lambda l: l.account_id == self.bank_journal.default_account_id)
        self.assertAlmostEqual(bank_line.credit, 1200.0)

    def test_02_second_approval_waits(self):
        params = self.env['ir.config_parameter'].sudo()
        params.set_bool('ohrms_loan_accounting.loan_approve', True)
        params.set_float('ohrms_loan_accounting.loan_approval_threshold', 1000.0)
        loan = self._approved_loan(amount=1200.0)
        self.assertEqual(loan.state, 'waiting_approval_2')
        self.assertFalse(self._loan_moves(loan))
        loan.action_double_approve()
        self.assertEqual(loan.state, 'approve')
        self.assertEqual(len(self._loan_moves(loan)), 1)

    def test_03_payslip_recovery_matches_deduction(self):
        loan = self._approved_loan(amount=1200.0, installments=3)
        slip = self.env['hr.payslip'].create({
            'employee_id': self.employee.id,
            'contract_id': self.employee.version_id.id,
            'struct_id': self.structure.id,
            'date_from': self.date_from,
            'date_to': self.date_to,
        })
        slip.onchange_employee()
        slip.action_compute_sheet()
        lo_total = sum(slip.line_ids.filtered(lambda l: l.code == 'LO').mapped('total'))
        self.assertAlmostEqual(lo_total, -400.0)

        slip.action_payslip_done()
        move = slip.move_id
        self.assertEqual(move.state, 'posted')
        recovered = move.line_ids.filtered(lambda l: l.account_id == self.receivable)
        self.assertAlmostEqual(sum(recovered.mapped('credit')), 400.0)
        self.assertAlmostEqual(sum(recovered.mapped('debit')), 0.0)
        net_line = move.line_ids.filtered(lambda l: l.account_id == self.payable)
        self.assertAlmostEqual(net_line.credit, slip.net_wage)
        self.assertAlmostEqual(sum(move.line_ids.mapped('debit')),
                               sum(move.line_ids.mapped('credit')))
        self.assertTrue(loan.loan_lines.sorted('date')[0].paid)
        self.assertAlmostEqual(loan.balance_amount, 800.0)
