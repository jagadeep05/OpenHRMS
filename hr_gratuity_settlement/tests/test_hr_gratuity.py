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
from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestHrGratuity(TransactionCase):
    """Gratuity amounts, service period, approval and version writes.

    Slabs used below (UAE-style, monthly wage 3,000 so the daily wage is
    3,000 / 30 = 100):

    * years 0-5: 21 days per year  -> 2,100 per year
    * years 5+ : 30 days per year  -> 3,000 per year
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.today = fields.Date.context_today(cls.env.user)
        cls.leaving = cls.today
        # Only our configurations may match.
        cls.env['hr.gratuity.accounting.configuration'].search(
            []).write({'active': False})
        Account = cls.env['account.account']
        cls.expense = Account.create({
            'name': 'Gratuity Expense', 'code': 'TGRATEXP',
            'account_type': 'expense',
        })
        cls.provision = Account.create({
            'name': 'Gratuity Provision', 'code': 'TGRATPRV',
            'account_type': 'liability_current',
        })
        cls.journal = cls.env['account.journal'].create({
            'name': 'Test Gratuity Journal', 'code': 'TGRJ',
            'type': 'general',
        })
        cls.config_unlimited = cls._make_config('Test Unlimited', 'unlimited')
        cls.config_limited = cls._make_config('Test Limited', 'limited')

    @classmethod
    def _make_config(cls, name, contract_type):
        return cls.env['hr.gratuity.accounting.configuration'].create({
            'name': name,
            'config_contract_type': contract_type,
            'gratuity_journal_id': cls.journal.id,
            'gratuity_debit_account_id': cls.expense.id,
            'gratuity_credit_account_id': cls.provision.id,
            'gratuity_configuration_table_ids': [
                (0, 0, {'name': name + ' 0-5', 'from_year': 0.0,
                        'to_year': 5.0, 'employee_daily_wage_days': 30,
                        'employee_working_days': 21, 'percentage': 1.0}),
                (0, 0, {'name': name + ' 5+', 'from_year': 5.0,
                        'to_year': 0.0, 'employee_daily_wage_days': 30,
                        'employee_working_days': 30, 'percentage': 1.0}),
            ],
        })

    def _employee(self, years, contract_end=None, wage=3000.0):
        """Employee who joined ``years`` * 365 days before the leaving date."""
        employee = self.env['hr.employee'].create({
            'name': 'Gratuity Employee %s' % years,
        })
        employee.version_id.write({
            'wage': wage,
            'contract_date_start': self.leaving - timedelta(days=int(years * 365)),
            'contract_date_end': contract_end,
        })
        return employee

    def _gratuity(self, employee, leaving=None):
        gratuity = self.env['hr.gratuity'].create({
            'employee_id': employee.id,
            'date_of_leaving': leaving or self.leaving,
        })
        gratuity._onchange_employee_id()
        return gratuity

    def test_01_unlimited_three_years(self):
        """3 years, all inside the first slab: 3 x 2,100."""
        gratuity = self._gratuity(self._employee(3))
        self.assertEqual(gratuity.employee_contract_type, 'unlimited')
        self.assertEqual(gratuity.employee_gratuity_configuration_id,
                         self.config_unlimited)
        self.assertAlmostEqual(gratuity.employee_gratuity_years, 3.0)
        self.assertAlmostEqual(gratuity.employee_gratuity_amount, 6300.0)

    def test_02_unlimited_seven_years_cumulative(self):
        """7 years: 5 x 2,100 for the first slab + 2 x 3,000 for the next.

        The old code applied the 30-day rate to all 7 years (21,000)."""
        gratuity = self._gratuity(self._employee(7))
        self.assertAlmostEqual(gratuity.employee_gratuity_years, 7.0)
        self.assertAlmostEqual(gratuity.employee_gratuity_amount, 16500.0)

    def test_03_limited_counts_to_last_working_day(self):
        """A contract ending after the leaving date: count to leaving only."""
        employee = self._employee(
            3, contract_end=self.leaving + timedelta(days=365))
        gratuity = self._gratuity(employee)
        self.assertEqual(gratuity.employee_contract_type, 'limited')
        self.assertEqual(gratuity.employee_gratuity_configuration_id,
                         self.config_limited)
        self.assertAlmostEqual(gratuity.total_working_years, 3.0)
        self.assertAlmostEqual(gratuity.employee_gratuity_amount, 6300.0)

    def test_04_limited_contract_ended_before_leaving(self):
        """A contract that ended earlier: count to the contract end."""
        employee = self._employee(
            4, contract_end=self.leaving - timedelta(days=365))
        gratuity = self._gratuity(employee)
        self.assertAlmostEqual(gratuity.total_working_years, 3.0)
        self.assertAlmostEqual(gratuity.employee_gratuity_amount, 6300.0)

    def test_05_leaving_date_moves_service(self):
        """Service is measured to date_of_leaving, not to today."""
        employee = self._employee(6)
        gratuity = self._gratuity(
            employee, leaving=self.leaving - timedelta(days=365))
        self.assertAlmostEqual(gratuity.employee_gratuity_years, 5.0)
        self.assertAlmostEqual(gratuity.employee_gratuity_amount, 10500.0)

    def test_06_less_than_one_year_not_eligible(self):
        with self.assertRaises(UserError):
            self._gratuity(self._employee(0.5))

    def test_07_approval_guard_and_posting(self):
        gratuity = self._gratuity(self._employee(3))
        # Draft requests can't be approved.
        with self.assertRaises(UserError):
            gratuity.action_approved_request()
        gratuity.action_submit_request()
        # Missing accounts are refused.
        gratuity.hr_gratuity_debit_account_id = False
        with self.assertRaises(UserError):
            gratuity.action_approved_request()
        gratuity.hr_gratuity_debit_account_id = self.expense
        gratuity.action_approved_request()
        self.assertEqual(gratuity.state, 'approve')
        move = gratuity.move_id
        self.assertEqual(move.state, 'posted')
        partner = gratuity.employee_id.work_contact_id
        debit = move.line_ids.filtered(lambda l: l.account_id == self.expense)
        credit = move.line_ids.filtered(
            lambda l: l.account_id == self.provision)
        self.assertAlmostEqual(debit.debit, 6300.0)
        self.assertAlmostEqual(credit.credit, 6300.0)
        self.assertEqual(debit.partner_id, partner)
        # Approving twice is refused.
        with self.assertRaises(UserError):
            gratuity.action_approved_request()

    def test_08_version_write_multi_record(self):
        """Writing several versions at once (as Odoo 20 does) works and
        creates one probation record per employee."""
        emp1 = self._employee(2)
        emp2 = self._employee(2)
        versions = emp1.version_id | emp2.version_id
        trial_end = self.today + timedelta(days=90)
        versions.write({'state': 'probation', 'trial_date_end': trial_end})
        trainings = self.env['hr.training'].search(
            [('employee_id', 'in', (emp1 | emp2).ids)])
        self.assertEqual(len(trainings), 2)
        self.assertEqual(set(trainings.mapped('end_date')), {trial_end})
        # Probation versions can't be moved to open without approval.
        with self.assertRaises(UserError):
            versions.write({'state': 'open'})
        versions.write({'wage': 3500.0})
        self.assertEqual(set(versions.mapped('wage')), {3500.0})

    def test_09_training_access(self):
        """Employees can only read their own probation records."""
        own = self.env['hr.employee'].create({'name': 'Own Emp'})
        # Bind through the core flag so no second employee is auto-created.
        user = self.env['res.users'].create({
            'name': 'Gratuity Plain User', 'login': 'grat_plain_user',
            'group_ids': [(6, 0, [self.env.ref('base.group_user').id])],
            'create_employee_id': own.id,
        })
        other = self.env['hr.employee'].create({'name': 'Other Emp'})
        Training = self.env['hr.training']
        own_tr = Training.create({'employee_id': own.id,
                                  'start_date': self.today,
                                  'end_date': self.today})
        other_tr = Training.create({'employee_id': other.id,
                                    'start_date': self.today,
                                    'end_date': self.today})
        visible = Training.with_user(user).search(
            [('id', 'in', (own_tr | other_tr).ids)])
        self.assertEqual(visible, own_tr)
        with self.assertRaises(AccessError):
            Training.with_user(user).create({'employee_id': own.id,
                                             'start_date': self.today,
                                             'end_date': self.today})
        with self.assertRaises(AccessError):
            own_tr.with_user(user).write({'end_date': self.today})
