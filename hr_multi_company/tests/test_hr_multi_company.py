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
from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged, TransactionCase


@tagged("post_install", "-at_install")
class TestHrMultiCompany(TransactionCase):
    """Test suite for the hr_multi_company module."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company_a = cls.env.company
        cls.company_b = cls.env["res.company"].create({"name": "Test Company B"})

        cls.hr_user = cls.env["res.users"].create({
            "name": "Multi Company HR",
            "login": "multi_company_hr",
            "company_id": cls.company_a.id,
            "company_ids": [Command.set([cls.company_a.id, cls.company_b.id])],
            "group_ids": [Command.link(cls.env.ref(xmlid).id) for xmlid in (
                "hr.group_hr_manager",
                "hr_attendance.group_hr_attendance_manager",
                "hr_payroll_community.group_hr_payroll_community_manager",
            )],
        })

        cls.employee_a = cls.env["hr.employee"].create(
            {"name": "Employee A", "company_id": cls.company_a.id})
        cls.employee_b = cls.env["hr.employee"].create(
            {"name": "Employee B", "company_id": cls.company_b.id})

        cls.category_b = cls.env["hr.salary.rule.category"].create(
            {"name": "Basic B", "code": "BASICB", "company_id": cls.company_b.id})
        cls.rule_b = cls.env["hr.salary.rule"].create({
            "name": "Basic B",
            "code": "RULEB",
            "sequence": 1,
            "category_id": cls.category_b.id,
            "amount_select": "fix",
            "amount_fix": 1000.0,
            "company_id": cls.company_b.id,
        })
        cls.struct_a = cls.env.ref("hr_payroll_community.structure_base")
        cls.struct_b = cls.env["hr.payroll.structure"].create({
            "name": "Structure B",
            "code": "STRUCTB",
            "company_id": cls.company_b.id,
            "parent_id": False,
            "rule_ids": [Command.set(cls.rule_b.ids)],
        })
        cls.register_b = cls.env["hr.contribution.register"].create(
            {"name": "Register B", "company_id": cls.company_b.id})
        cls.run_a = cls.env["hr.payslip.run"].create({
            "name": "Batch A",
            "date_start": fields.Date.today(),
            "date_end": fields.Date.today(),
            "company_id": cls.company_a.id,
        })
        cls.run_b = cls.env["hr.payslip.run"].create({
            "name": "Batch B",
            "date_start": fields.Date.today(),
            "date_end": fields.Date.today(),
            "company_id": cls.company_b.id,
        })
        cls.employee_a.version_id.struct_id = cls.struct_a
        cls.employee_b.version_id.struct_id = cls.struct_b

    def _env_for(self, *companies):
        """Environment of the HR user with the given companies active."""
        return self.env(user=self.hr_user, context={
            "allowed_company_ids": [company.id for company in companies]})

    def _payslip_vals(self, employee, struct, **extra):
        """Values for a payslip of the current month."""
        today = fields.Date.today()
        vals = {
            "name": "Payslip of %s" % employee.name,
            "employee_id": employee.id,
            "struct_id": struct.id,
            "contract_id": employee.version_id.id,
            "company_id": employee.company_id.id,
            "date_from": today.replace(day=1),
            "date_to": today,
        }
        vals.update(extra)
        return vals

    def test_01_attendance_company_default(self):
        """The attendance company defaults to the active company."""
        attendance = self._env_for(self.company_b, self.company_a)[
            "hr.attendance"].create({
                "employee_id": self.employee_b.id,
                "check_in": "2026-01-05 08:00:00",
                "check_out": "2026-01-05 12:00:00",
            })
        self.assertEqual(attendance.company_id, self.company_b)

    def test_02_attendance_company_field(self):
        """The company field is read-only, not copied and shown on the form."""
        field = self.env["hr.attendance"]._fields["company_id"]
        self.assertTrue(field.readonly)
        self.assertFalse(field.copy)
        arch = self.env["hr.attendance"].get_views(
            [(False, "form")])["views"]["form"]["arch"]
        self.assertIn('name="company_id"', arch)

    def test_03_attendance_restricted_to_active_companies(self):
        """Attendances of an inactive company are hidden."""
        attendance_b = self.env["hr.attendance"].create({
            "employee_id": self.employee_b.id,
            "check_in": "2026-01-06 08:00:00",
            "check_out": "2026-01-06 12:00:00",
            "company_id": self.company_b.id,
        })
        Attendance = self._env_for(self.company_a)["hr.attendance"]
        self.assertNotIn(attendance_b, Attendance.search([]))
        Attendance = self._env_for(self.company_b)["hr.attendance"]
        self.assertIn(attendance_b, Attendance.search([]))

    def test_04_attendance_without_company_stays_visible(self):
        """Attendances without a company are not hidden by the module."""
        attendance = self.env["hr.attendance"].create({
            "employee_id": self.employee_a.id,
            "check_in": "2026-01-07 08:00:00",
            "check_out": "2026-01-07 12:00:00",
        })
        attendance.company_id = False
        Attendance = self._env_for(self.company_a)["hr.attendance"]
        self.assertIn(attendance, Attendance.search([]))

    def test_05_payroll_configuration_restricted(self):
        """Salary configuration of an inactive company is hidden."""
        env_a = self._env_for(self.company_a)
        env_b = self._env_for(self.company_b)
        for record in (self.category_b, self.rule_b, self.struct_b,
                       self.register_b, self.run_b):
            with self.subTest(model=record._name):
                self.assertNotIn(record, env_a[record._name].search([]))
                self.assertIn(record, env_b[record._name].search([]))
                with self.assertRaises(AccessError):
                    record.with_env(env_a).read(["name"])

    def test_06_payslip_restricted(self):
        """Payslips of an inactive company are hidden."""
        payslip_b = self.env["hr.payslip"].create(
            self._payslip_vals(self.employee_b, self.struct_b))
        self.assertNotIn(
            payslip_b, self._env_for(self.company_a)["hr.payslip"].search([]))
        self.assertIn(
            payslip_b, self._env_for(self.company_b)["hr.payslip"].search([]))

    def test_07_cannot_create_in_inactive_company(self):
        """Records cannot be created for a company that is not active."""
        with self.assertRaises(AccessError):
            self._env_for(self.company_a)["hr.payslip.run"].create({
                "name": "Batch B",
                "date_start": fields.Date.today(),
                "date_end": fields.Date.today(),
                "company_id": self.company_b.id,
            })

    def test_08_payslip_valid_in_own_company(self):
        """A payslip whose links all belong to its company is computed."""
        payslip = self._env_for(self.company_b)["hr.payslip"].create(
            self._payslip_vals(self.employee_b, self.struct_b,
                               payslip_run_id=self.run_b.id))
        payslip.action_compute_sheet()
        self.assertEqual(payslip.company_id, self.company_b)
        self.assertEqual(payslip.line_ids.salary_rule_id, self.rule_b)

    def test_09_payslip_company_mismatch_blocked(self):
        """A payslip cannot link records of another company."""
        Payslip = self._env_for(self.company_a, self.company_b)["hr.payslip"]
        cases = {
            "employee": self._payslip_vals(
                self.employee_b, self.struct_b, company_id=self.company_a.id,
                contract_id=False),
            "structure": self._payslip_vals(self.employee_a, self.struct_b),
            "contract": self._payslip_vals(
                self.employee_b, self.struct_b,
                contract_id=self.employee_a.version_id.id),
            "batch": self._payslip_vals(
                self.employee_b, self.struct_b, payslip_run_id=self.run_a.id),
        }
        for name, vals in cases.items():
            with self.subTest(link=name), self.assertRaises(UserError):
                Payslip.create(vals)

    def test_10_reported_case_blocked(self):
        """Only company A active: a company B payslip saved under A fails."""
        with self.assertRaises(UserError):
            self._env_for(self.company_a)["hr.payslip"].create(
                self._payslip_vals(self.employee_b, self.struct_b,
                                   company_id=self.company_a.id))
