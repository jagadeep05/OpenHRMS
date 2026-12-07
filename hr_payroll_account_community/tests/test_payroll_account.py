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
"""Payroll accounting: posting, zero slips, cancellation, paid status and
journal company checks."""
from datetime import date

from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged("post_install", "-at_install")
class TestPayrollAccount(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.date_from = date(2026, 9, 1)
        cls.date_to = date(2026, 9, 30)
        Account = cls.env["account.account"]
        cls.expense = Account.create({
            "name": "PA Salary Expense", "code": "TPAEXP",
            "account_type": "expense",
        })
        cls.payable = Account.create({
            "name": "PA Salary Payable", "code": "TPAPAY",
            "account_type": "liability_payable", "reconcile": True,
        })
        cls.bank_account = Account.create({
            "name": "PA Bank", "code": "TPABNK",
            "account_type": "asset_current",
        })
        cls.journal = cls.env["account.journal"].create({
            "name": "PA Salaries", "code": "TPASL", "type": "general",
            "company_id": cls.company.id,
        })
        cls.rule_basic = cls.env.ref("hr_payroll_community.hr_rule_basic")
        cls.rule_basic.write({
            "account_debit_id": cls.expense.id,
            "account_credit_id": cls.payable.id,
        })
        cls.structure = cls.env["hr.payroll.structure"].create({
            "name": "PA Structure", "code": "PAS",
            "company_id": cls.company.id,
            "rule_ids": [Command.set([
                cls.rule_basic.id,
                cls.env.ref("hr_payroll_community.hr_rule_taxable").id,
                cls.env.ref("hr_payroll_community.hr_rule_net").id,
            ])],
        })
        cls.calendar = cls.env["resource.calendar"].create({
            "name": "PA 40h", "company_id": cls.company.id,
        })
        cls.calendar.global_leave_ids.unlink()
        cls.employee = cls.env["hr.employee"].create({
            "name": "PA Employee", "tz": "UTC",
            "resource_calendar_id": cls.calendar.id,
        })
        cls.employee.version_id.write({
            "date_version": date(2026, 1, 1),
            "contract_date_start": date(2026, 1, 1),
            "wage": 2000.0,
            "struct_id": cls.structure.id,
            "resource_calendar_id": cls.calendar.id,
        })

    def _slip(self, with_worked_days=True):
        slip = self.env["hr.payslip"].create({
            "name": "PA slip",
            "employee_id": self.employee.id,
            "contract_id": self.employee.version_id.id,
            "struct_id": self.structure.id,
            "date_from": self.date_from,
            "date_to": self.date_to,
            "journal_id": self.journal.id,
        })
        if with_worked_days:
            slip.onchange_employee()
        slip.action_compute_sheet()
        return slip

    def test_01_post_creates_balanced_posted_move(self):
        slip = self._slip()
        slip.action_payslip_done()
        move = slip.move_id
        self.assertTrue(move)
        self.assertEqual(move.state, "posted")
        self.assertEqual(move.journal_id, self.journal)
        debit = move.line_ids.filtered(lambda l: l.account_id == self.expense)
        credit = move.line_ids.filtered(lambda l: l.account_id == self.payable)
        self.assertAlmostEqual(sum(debit.mapped("debit")), 2000.0, places=2)
        self.assertAlmostEqual(sum(credit.mapped("credit")), 2000.0, places=2)
        self.assertAlmostEqual(
            sum(move.line_ids.mapped("debit")),
            sum(move.line_ids.mapped("credit")), places=2)
        self.assertEqual(credit.partner_id, self.employee.work_contact_id)
        self.assertFalse(slip.paid)

    def test_02_zero_slip_creates_no_move(self):
        slip = self._slip(with_worked_days=False)
        slip.action_payslip_done()
        self.assertEqual(slip.state, "done")
        self.assertFalse(slip.move_id)

    def test_03_cancel_reverses_posted_move(self):
        slip = self._slip()
        slip.action_payslip_done()
        move = slip.move_id
        slip.action_payslip_cancel()
        self.assertEqual(slip.state, "cancel")
        self.assertTrue(move.exists(), "posted entries are reversed, not deleted")
        reversal = self.env["account.move"].search(
            [("reversed_entry_id", "=", move.id)])
        self.assertTrue(reversal)
        self.assertEqual(reversal.state, "posted")

    def test_04_paid_after_reconciliation(self):
        slip = self._slip()
        slip.action_payslip_done()
        payable_line = slip.move_id.line_ids.filtered(
            lambda l: l.account_id == self.payable)
        payment = self.env["account.move"].create({
            "journal_id": self.journal.id,
            "date": self.date_to,
            "line_ids": [
                Command.create({
                    "name": "Salary payment",
                    "account_id": self.payable.id,
                    "partner_id": self.employee.work_contact_id.id,
                    "debit": 2000.0,
                }),
                Command.create({
                    "name": "Salary payment",
                    "account_id": self.bank_account.id,
                    "credit": 2000.0,
                }),
            ],
        })
        payment.action_post()
        (payable_line + payment.line_ids.filtered(
            lambda l: l.account_id == self.payable)).reconcile()
        self.assertTrue(slip.paid)
        with self.assertRaises(UserError):
            slip.action_payslip_cancel()

    def test_05_journal_company_check(self):
        slip = self._slip()
        self.assertEqual(slip.journal_id.company_id, self.company)
        default_journal = self.env["hr.payslip"].default_get(
            ["journal_id"]).get("journal_id")
        if default_journal:
            self.assertEqual(
                self.env["account.journal"].browse(default_journal).company_id,
                self.company)
        other_company = self.env["res.company"].create({"name": "PA Other Co"})
        other_journal = self.env["account.journal"].create({
            "name": "Other Salaries", "code": "TPAOT", "type": "general",
            "company_id": other_company.id,
        })
        with self.assertRaises(UserError):
            slip.journal_id = other_journal

    def test_06_payroll_officer_confirms_without_accounting_rights(self):
        """A payroll officer with no accounting group can confirm a slip;
        the salary entry is still posted."""
        officer = new_test_user(
            self.env, login="pa_payroll_officer",
            groups="base.group_user,"
                   "hr_payroll_community.group_hr_payroll_community_user",
        )
        self.assertFalse(officer.has_group("account.group_account_invoice"))
        slip = self._slip().with_user(officer)
        slip.action_payslip_done()
        self.assertEqual(slip.state, "done")
        self.assertEqual(slip.sudo().move_id.state, "posted")
