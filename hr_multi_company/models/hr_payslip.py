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
    """Make sure a payslip only links records of its own company."""
    _inherit = 'hr.payslip'
    _check_company_auto = True

    employee_id = fields.Many2one(check_company=True)
    struct_id = fields.Many2one(check_company=True)
    contract_id = fields.Many2one(check_company=True)
    payslip_run_id = fields.Many2one(check_company=True)
