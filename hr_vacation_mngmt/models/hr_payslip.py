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
from odoo import fields, models


class HrPayslip(models.Model):
    """Extend the hr.payslip model to include additional functionality."""
    _inherit = 'hr.payslip'

    leave_salary = fields.Boolean(string='Leave Salary',
                                  help="Check leave if salary should be paid"
                                       " for the employee if is on ,leave")

    def _get_extra_payslip_rules(self):
        """Add the leave salary rule (on basic or on gross, per the Time Off
        setting) to payslips marked as leave salary."""
        rules = super()._get_extra_payslip_rules()
        if not self.leave_salary:
            return rules
        default_leave_salary = (
            self.env['ir.config_parameter'].sudo().get_str(
                'hr_vacation_mngmt.default_leave_salary')
            or self.env['ir.config_parameter'].sudo().get_str(
                'default_leave_salary')
        )
        if default_leave_salary == '1':
            leave_salary = self.env.ref(
                'hr_vacation_mngmt.hr_salary_rule_leave_salary_gross')
        else:
            leave_salary = self.env.ref(
                'hr_vacation_mngmt.hr_salary_rule_leave_salary_basic')
        return rules + [(leave_salary.id, leave_salary.sequence)]
