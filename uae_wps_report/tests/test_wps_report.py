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
import io
from datetime import timedelta

import openpyxl
from dateutil.relativedelta import relativedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged


class _Stream:
    def __init__(self):
        self.buffer = io.BytesIO()

    def write(self, data):
        self.buffer.write(data)


class _Response:
    def __init__(self):
        self.stream = _Stream()


@tagged('post_install', '-at_install')
class TestWpsReport(TransactionCase):
    """Which payslips go into the SIF file, leave days and the SCR line."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        today = fields.Date.context_today(cls.env.user)
        # A full past month, so every day of it is in the past.
        cls.start = today.replace(day=1) - relativedelta(months=1)
        cls.end = cls.start + relativedelta(months=1, days=-1)
        cls.company = cls.env.company
        cls.agent = cls.env['wps.agent'].create({
            'name': 'Test Exchange House', 'routing_code': '12345',
        })
        cls.company.write({
            'company_registry': 'REG-1',
            'employer_id': '0000012345678',
            'wps_agent_id': cls.agent.id,
        })
        cls.env.user.tz = 'Asia/Dubai'
        cls.structure = cls.env.ref('hr_payroll_community.structure_base')
        cls.emp_done = cls._employee('WPS Done', '10000000000001')
        cls.emp_paid = cls._employee('WPS Paid', '10000000000002')
        cls.emp_draft = cls._employee('WPS Draft', '10000000000003')
        cls.emp_other = cls._employee('WPS Other Company', '10000000000004')
        cls.slip_done = cls._slip(cls.emp_done, 'done')
        cls.slip_paid = cls._slip(cls.emp_paid, 'paid')
        cls.slip_draft = cls._slip(cls.emp_draft, 'draft')
        cls.company2 = cls.env['res.company'].create({'name': 'WPS Other Co'})
        cls.slip_other = cls._slip(cls.emp_other, 'done')
        vals = {'company_id': cls.company2.id}
        if 'journal_id' in cls.slip_other._fields:
            # With payroll accounting installed the salary journal must
            # belong to the payslip's company.
            vals['journal_id'] = cls.env['account.journal'].create({
                'name': 'Salaries WPS Other Co', 'code': 'WSAL',
                'type': 'general', 'company_id': cls.company2.id,
            }).id
        cls.slip_other.write(vals)

    @classmethod
    def _employee(cls, name, labour_card):
        employee = cls.env['hr.employee'].create({
            'name': name,
            'labour_card_number': labour_card,
            'salary_card_number': '9' + labour_card,
            'agent_id': cls.agent.id,
        })
        employee.version_id.write({
            'wage': 6000.0,
            'contract_date_start': cls.start - relativedelta(years=1),
        })
        return employee

    @classmethod
    def _slip(cls, employee, state):
        slip = cls.env['hr.payslip'].create({
            'name': 'WPS slip',
            'employee_id': employee.id,
            'contract_id': employee.version_id.id,
            'struct_id': cls.structure.id,
            'date_from': cls.start,
            'date_to': cls.end,
        })
        slip.onchange_employee()
        slip.action_compute_sheet()
        # Simulate a confirmed/paid slip without posting accounting entries.
        slip.state = state
        return slip

    def _wizard(self):
        return self.env['wps.report'].create({
            'start_date': self.start, 'end_date': self.end,
        })

    def _net(self, slip):
        return slip.line_ids.filtered(lambda l: l.code == 'NET').total

    def test_01_only_confirmed_slips_of_current_company(self):
        rows = self._wizard().get_data(self.start, self.end)
        employees = {row[0] for row in rows}
        self.assertEqual(employees, {self.emp_done.id, self.emp_paid.id})
        row = next(r for r in rows if r[0] == self.emp_done.id)
        self.assertEqual(row[1], '10000000000001')
        self.assertEqual(row[3], '000012345')   # routing code zero-padded
        self.assertGreater(row[4], 0.0)
        self.assertAlmostEqual(row[4], self._net(self.slip_done))

    def test_02_only_validated_leaves_count(self):
        employee = self.emp_done
        absence_auto = self.env['hr.work.entry.type'].create({
            'name': 'WPS Test Absence (auto)', 'code': 'WPSTESTAUTO',
            'count_as': 'absence', 'request_unit': 'day',
            'requires_allocation': False,
            'leave_validation_type': 'no_validation',
        })
        absence_hr = self.env['hr.work.entry.type'].create({
            'name': 'WPS Test Absence (hr)', 'code': 'WPSTESTHR',
            'count_as': 'absence', 'request_unit': 'day',
            'requires_allocation': False,
            'leave_validation_type': 'hr',
        })
        # Second week of the month: Tuesday + Wednesday validated,
        # Thursday refused.
        monday = self.start + timedelta(days=7 - self.start.weekday())
        tue, wed, thu = (monday + timedelta(days=d) for d in (1, 2, 3))
        Leave = self.env['hr.leave'].with_context(tracking_disable=True)
        validated = Leave.create({
            'employee_id': employee.id,
            'work_entry_type_id': absence_auto.id,
            'request_date_from': tue, 'request_date_to': wed,
        })
        pending = Leave.create({
            'employee_id': employee.id,
            'work_entry_type_id': absence_hr.id,
            'request_date_from': thu, 'request_date_to': thu,
        })
        # Created by an HR officer, the request may be approved right away;
        # refuse it so it is a non-validated leave in the period.
        pending.action_refuse()
        self.assertEqual(validated.state, 'validate')
        self.assertEqual(pending.state, 'refuse')
        leaves = self._wizard().get_leaves(employee.id, self.start, self.end)
        self.assertEqual(leaves, 2)

    def test_03_sif_file_lines(self):
        wizard = self._wizard()
        options = {
            'start_date': str(self.start), 'end_date': str(self.end),
            'date': '%s 09:30:00' % self.end,
        }
        response = _Response()
        wizard.get_xlsx_report(options, response)
        sheet = openpyxl.load_workbook(
            io.BytesIO(response.stream.buffer.getvalue())).active
        rows = [list(r) for r in sheet.iter_rows(values_only=True)]
        edr = [r for r in rows if r[0] == 'EDR']
        scr = [r for r in rows if r[0] == 'SCR']
        self.assertEqual(len(edr), 2)
        self.assertEqual(len(scr), 1)
        scr = scr[0]
        total = self._net(self.slip_done) + self._net(self.slip_paid)
        self.assertEqual(scr[1], '0000012345678')   # company employer id
        self.assertEqual(scr[2], '000012345')       # company agent routing
        self.assertEqual(scr[4], '0930')
        self.assertEqual(scr[5], self.end.strftime('%m%Y'))
        self.assertEqual(scr[6], 2)                 # number of EDR records
        self.assertAlmostEqual(scr[7], round(total, 2))
        self.assertEqual(scr[8], 'AED')

    def test_04_print_requires_employer_id(self):
        self.company.employer_id = False
        with self.assertRaises(UserError):
            self._wizard().action_print_xlsx()

    def test_05_print_action(self):
        action = self._wizard().action_print_xlsx()
        self.assertEqual(action['report_type'], 'wps_xlsx')

    def test_06_agent_access(self):
        """Only managers may change bank routing codes."""
        hr_user = self.env['res.users'].create({
            'name': 'WPS HR Officer', 'login': 'wps_hr_officer',
            'group_ids': [(6, 0, [self.env.ref('hr.group_hr_user').id])],
        })
        agent = self.agent.with_user(hr_user)
        self.assertEqual(agent.routing_code, '000012345')
        with self.assertRaises(AccessError):
            agent.write({'routing_code': '999'})
