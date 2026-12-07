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
class TestSaudiGosi(TransactionCase):
    """GOSI scoping and amounts.

    Encoded rates (to be confirmed against current GOSI rules):
    * GOSI base = min(wage + housing, 45,000); housing = version HRA, or 25%
      of the wage when no HRA is set.
    * Saudi employee share: 9% annuity + 0.75% SANED = 9.75%  (GOSI, DED)
    * Saudi employer share: 9% + 0.75% + 2% hazards = 11.75% (GOSI_COMP)
    * Non-Saudi (overseas structure): employer 2% hazards only (GOSI_OH)
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.today = fields.Date.context_today(cls.env.user)
        cls.date_from = cls.today.replace(day=1)
        cls.date_to = cls.date_from + relativedelta(months=1, days=-1)
        cls.structure_base = cls.env.ref('hr_payroll_community.structure_base')
        cls.structure_saudi = cls.env.ref('saudi_gosi.structure_saudi')
        cls.structure_overseas = cls.env.ref('saudi_gosi.structure_1717')
        cls.adult_birthday = cls.today - relativedelta(years=30)

    def _employee(self, wage, hra=0.0, saudi=True, gosi_number='GOSI-1',
                  birthday=None):
        employee = self.env['hr.employee'].create({
            'name': 'GOSI Employee',
            'type': 'saudi' if saudi else False,
            'gosi_number': gosi_number,
            'birthday': birthday or self.adult_birthday,
        })
        employee.version_id.write({
            'wage': wage,
            'hra': hra,
            'contract_date_start': self.date_from - relativedelta(years=1),
        })
        return employee

    def _compute(self, employee, structure):
        slip = self.env['hr.payslip'].create({
            'name': 'GOSI slip',
            'employee_id': employee.id,
            'contract_id': employee.version_id.id,
            'struct_id': structure.id,
            'date_from': self.date_from,
            'date_to': self.date_to,
        })
        slip.action_compute_sheet()
        return {line.code: line.total for line in slip.line_ids}

    def test_01_saudi_default_housing(self):
        """No HRA: housing is 25% of the wage. Base 10,000 + 2,500."""
        lines = self._compute(self._employee(10000.0), self.structure_saudi)
        self.assertAlmostEqual(lines['GOSI'], -1218.75)       # 12,500 x 9.75%
        self.assertAlmostEqual(lines['GOSI_COMP'], 1468.75)   # 12,500 x 11.75%
        self.assertNotIn('GOSI_OH', lines)

    def test_02_saudi_actual_housing(self):
        lines = self._compute(self._employee(8000.0, hra=2000.0),
                              self.structure_saudi)
        self.assertAlmostEqual(lines['GOSI'], -975.0)         # 10,000 x 9.75%
        self.assertAlmostEqual(lines['GOSI_COMP'], 1175.0)    # 10,000 x 11.75%

    def test_03_wage_cap(self):
        """Base capped at 45,000 SAR."""
        lines = self._compute(self._employee(40000.0, hra=10000.0),
                              self.structure_saudi)
        self.assertAlmostEqual(lines['GOSI'], -4387.5)        # 45,000 x 9.75%
        self.assertAlmostEqual(lines['GOSI_COMP'], 5287.5)    # 45,000 x 11.75%

    def test_04_ineligible_saudi_excluded(self):
        """No GOSI number, or outside the 18-60 age band: no GOSI lines."""
        no_number = self._compute(self._employee(10000.0, gosi_number=False),
                                  self.structure_saudi)
        self.assertNotIn('GOSI', no_number)
        self.assertNotIn('GOSI_COMP', no_number)
        too_old = self._compute(
            self._employee(10000.0,
                           birthday=self.today - relativedelta(years=65)),
            self.structure_saudi)
        self.assertNotIn('GOSI', too_old)
        self.assertNotIn('GOSI_COMP', too_old)

    def test_05_non_saudi_hazard_only(self):
        lines = self._compute(self._employee(8000.0, hra=2000.0, saudi=False),
                              self.structure_overseas)
        self.assertAlmostEqual(lines['GOSI_OH'], 200.0)       # 10,000 x 2%
        self.assertNotIn('GOSI', lines)
        self.assertNotIn('GOSI_COMP', lines)

    def test_06_saudi_on_overseas_structure_no_hazard_line(self):
        lines = self._compute(self._employee(8000.0), self.structure_overseas)
        self.assertNotIn('GOSI_OH', lines)
        self.assertNotIn('GOSI', lines)

    def test_07_base_structure_has_no_gosi(self):
        """GOSI must not leak into the shared base structure."""
        codes = set(self.structure_base.rule_ids.mapped('code'))
        self.assertFalse(codes & {'GOSI', 'GOSI_COMP', 'GOSI_OH'})
        lines = self._compute(self._employee(10000.0), self.structure_base)
        self.assertFalse(set(lines) & {'GOSI', 'GOSI_COMP', 'GOSI_OH'})
        self.assertIn('NET', lines)

    def test_08_gosi_reduces_net(self):
        """The employee share is a deduction: NET = BASIC + ALW + DED."""
        lines = self._compute(self._employee(10000.0), self.structure_saudi)
        self.assertAlmostEqual(lines['NET'], lines['GROSS'] + lines['GOSI'])
