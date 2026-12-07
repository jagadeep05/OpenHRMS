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
"""Exact-amount payroll tests: allowances, unpaid leave, proration,
version selection and payroll officer access."""
from datetime import date, datetime, timedelta

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged("post_install", "-at_install")
class TestPayrollAmounts(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.date_from = date(2026, 9, 1)
        cls.date_to = date(2026, 9, 30)

        # Own calendar in UTC without public holidays, so expected day counts
        # can be computed independently of demo data.
        cls.calendar = cls.env["resource.calendar"].create({
            "name": "Payroll Test 40h",
            "company_id": cls.company.id,
        })
        cls.calendar.global_leave_ids.unlink()
        cls.workdays = {int(a.dayofweek) for a in cls.calendar.attendance_ids}

        cat = cls.env.ref
        cls.rule_basic = cat("hr_payroll_community.hr_rule_basic")
        cls.rule_gross = cat("hr_payroll_community.hr_rule_taxable")
        cls.rule_net = cat("hr_payroll_community.hr_rule_net")
        cls.rule_hra = cat("hr_payroll_community.hr_rule_hra")
        cls.structure = cls.env["hr.payroll.structure"].create({
            "name": "Amounts Test Structure",
            "code": "AMT",
            "company_id": cls.company.id,
            "rule_ids": [Command.set([
                cls.rule_basic.id, cls.rule_hra.id,
                cls.rule_gross.id, cls.rule_net.id,
            ])],
        })
        # payroll accounting (if installed) needs accounts to post entries
        if "account_debit_id" in cls.env["hr.salary.rule"]._fields:
            Account = cls.env["account.account"]
            expense = Account.create({
                "name": "Amounts Salary Expense", "code": "TAMTEXP",
                "account_type": "expense",
            })
            payable = Account.create({
                "name": "Amounts Salary Payable", "code": "TAMTPAY",
                "account_type": "liability_payable", "reconcile": True,
            })
            cls.rule_basic.write({"account_debit_id": expense.id,
                                  "account_credit_id": payable.id})
            cls.rule_hra.write({"account_debit_id": expense.id,
                                "account_credit_id": payable.id})

        cls.employee = cls._create_employee("Amounts Employee", date(2026, 1, 1))

        cls.officer = new_test_user(
            cls.env, login="payroll_officer_amt",
            groups="base.group_user,"
                   "hr_payroll_community.group_hr_payroll_community_user",
        )

    @classmethod
    def _create_employee(cls, name, contract_start, wage=3000.0):
        employee = cls.env["hr.employee"].create({
            "name": name,
            "tz": "UTC",
            "resource_calendar_id": cls.calendar.id,
            "company_id": cls.company.id,
        })
        employee.version_id.write({
            # the version must be valid from the contract start, not from
            # the day the test runs
            "date_version": contract_start,
            "wage": wage,
            "hra": 500.0,
            "struct_id": cls.structure.id,
            "resource_calendar_id": cls.calendar.id,
            "contract_date_start": contract_start,
            "contract_date_end": False,
        })
        return employee

    def _count_workdays(self, start, end):
        days, day = 0, start
        while day <= end:
            if day.weekday() in self.workdays:
                days += 1
            day += timedelta(days=1)
        return days

    def _compute_slip(self, employee, env=None):
        env = env or self.env
        slip = env["hr.payslip"].create({
            "name": "Amounts slip",
            "employee_id": employee.id,
            "date_from": self.date_from,
            "date_to": self.date_to,
        })
        slip.onchange_employee()
        slip.action_compute_sheet()
        return slip

    def _line(self, slip, code):
        return sum(slip.line_ids.filtered(lambda l: l.code == code).mapped("total"))

    def test_01_exact_amounts_with_allowance(self):
        """Full month: BASIC = wage, HRA (ALW child) counts in GROSS and NET."""
        slip = self._compute_slip(self.employee)
        self.assertAlmostEqual(self._line(slip, "BASIC"), 3000.0, places=2)
        self.assertAlmostEqual(self._line(slip, "HRA"), 500.0, places=2)
        self.assertAlmostEqual(self._line(slip, "GROSS"), 3500.0, places=2)
        self.assertAlmostEqual(self._line(slip, "NET"), 3500.0, places=2)
        self.assertAlmostEqual(slip.net_wage, 3500.0, places=2)

    def test_02_unpaid_leave_reduces_pay(self):
        """Two days of unpaid leave are deducted from BASIC."""
        unpaid = self.env["hr.work.entry.type"].create({
            "name": "Test Unpaid",
            "code": "TUNPAID",
            "unpaid": True,
            "amount_rate": 0.0,
        })
        # Tuesday 8 and Wednesday 9 September 2026
        self.env["resource.calendar.leaves"].create({
            "name": "Unpaid leave",
            "resource_id": self.employee.resource_id.id,
            "calendar_id": self.calendar.id,
            "date_from": datetime(2026, 9, 8, 0, 0, 0),
            "date_to": datetime(2026, 9, 9, 23, 59, 59),
            "work_entry_type_id": unpaid.id,
            "count_as": "absence",
        })
        slip = self._compute_slip(self.employee)
        period_days = self._count_workdays(self.date_from, self.date_to)
        expected = 3000.0 * (period_days - 2) / period_days
        self.assertAlmostEqual(self._line(slip, "BASIC"), expected, places=2)
        unpaid_line = slip.worked_days_line_ids.filtered(
            lambda w: w.code == "TUNPAID")
        self.assertEqual(unpaid_line.number_of_days, 2)
        self.assertEqual(unpaid_line.amount, 0.0)

    def test_03_mid_month_joiner_prorated(self):
        """A joiner on the 16th is paid only the working days from the 16th."""
        joiner = self._create_employee("Joiner", date(2026, 9, 16))
        slip = self._compute_slip(joiner)
        period_days = self._count_workdays(self.date_from, self.date_to)
        worked = self._count_workdays(date(2026, 9, 16), self.date_to)
        expected = 3000.0 * worked / period_days
        self.assertLess(expected, 3000.0)
        self.assertAlmostEqual(self._line(slip, "BASIC"), expected, places=2)

    def test_04_newest_version_used(self):
        """A raise effective mid-period is used instead of the old wage."""
        new_version = self.employee.create_version({
            "date_version": date(2026, 9, 10),
            "wage": 5000.0,
        })
        self.assertEqual(new_version.wage, 5000.0)
        slip = self._compute_slip(self.employee)
        self.assertEqual(slip.contract_id, new_version)
        self.assertAlmostEqual(self._line(slip, "BASIC"), 5000.0, places=2)

    def test_05_payroll_officer_can_compute(self):
        """A payroll officer who is not an HR administrator can compute
        a slip (hr.version.wage is restricted to hr.group_hr_manager)."""
        self.assertFalse(self.officer.has_group("hr.group_hr_manager"))
        slip = self._compute_slip(self.employee, env=self.env(user=self.officer))
        self.assertAlmostEqual(slip.net_wage, 3500.0, places=2)

    def test_06_officer_cannot_edit_rules(self):
        """Officers are read-only on salary rules (rule code runs for
        everyone who computes a slip)."""
        rule = self.rule_basic.with_user(self.officer)
        self.assertTrue(rule.name)
        with self.assertRaises(AccessError):
            rule.write({"amount_python_compute": "result = 1"})
        with self.assertRaises(AccessError):
            self.env["hr.salary.rule"].with_user(self.officer).create({
                "name": "Officer rule", "code": "OFFR",
                "category_id": self.rule_basic.category_id.id,
            })

    def test_07_done_slip_cannot_be_recomputed(self):
        slip = self._compute_slip(self.employee)
        slip.action_payslip_done()
        self.assertEqual(slip.state, "done")
        with self.assertRaises(UserError):
            slip.action_compute_sheet()

    def test_08_batch_mark_paid_requires_no_draft(self):
        batch = self.env["hr.payslip.run"].create({
            "name": "Batch with draft",
            "date_start": self.date_from,
            "date_end": self.date_to,
        })
        slip = self._compute_slip(self.employee)
        slip.payslip_run_id = batch
        with self.assertRaises(UserError):
            batch.action_mark_as_paid()

    def test_09_template_whitelist_copies_payroll_fields(self):
        whitelist = self.env["hr.version"]._get_whitelist_fields_from_template()
        for field in ("struct_id", "hra", "da", "travel_allowance",
                      "meal_allowance", "medical_allowance", "other_allowance"):
            self.assertIn(field, whitelist)

    def test_10_officer_reads_structure_types(self):
        types = self.env["hr.payroll.structure.type"].with_user(self.officer).search([])
        types.mapped("default_struct_id")

    def test_11_refund_copies_inputs(self):
        slip = self._compute_slip(self.employee)
        self.env["hr.payslip.input"].create({
            "name": "Commission", "code": "TCOMM", "amount": 120.0,
            "payslip_id": slip.id, "contract_id": slip.contract_id.id,
        })
        slip.action_compute_sheet()
        slip.action_payslip_done()
        action = slip.action_refund_sheet()
        refund = self.env["hr.payslip"].browse(action["res_id"])
        self.assertTrue(refund.credit_note)
        refund_input = refund.input_line_ids.filtered(lambda i: i.code == "TCOMM")
        self.assertEqual(refund_input.amount, 120.0)
        self.assertAlmostEqual(refund.net_wage, slip.net_wage, places=2)

    def test_12_merge_inputs_typed_vs_computed(self):
        slip = self._compute_slip(self.employee)
        self.env["hr.payslip.input"].create({
            "name": "Typed", "code": "TTYPED", "amount": 50.0,
            "payslip_id": slip.id, "contract_id": slip.contract_id.id,
        })
        self.env["hr.payslip.input"].create({
            "name": "Computed", "code": "TCOMP", "amount": 30.0,
            "payslip_id": slip.id, "contract_id": slip.contract_id.id,
        })
        merged = slip._merge_input_lines([
            {"name": "Typed", "code": "TTYPED", "contract_id": slip.contract_id.id},
            {"name": "Computed", "code": "TCOMP", "amount": 70.0,
             "contract_id": slip.contract_id.id},
        ])
        amounts = {line.code: line.amount for line in merged}
        self.assertEqual(amounts["TTYPED"], 50.0, "typed amount is kept")
        self.assertEqual(amounts["TCOMP"], 70.0, "computed amount wins")
