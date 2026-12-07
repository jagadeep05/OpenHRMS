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


class HrPayslipInput(models.Model):
    """  Extends the 'hr.payslip.input' model to include additional
    fields related to loan information and date details"""
    _inherit = 'hr.payslip.input'

    loan_line_id = fields.Many2one('hr.loan.line',
                                   string="Loan Installment",
                                   help="Loan installment associated "
                                        "with this payslip input.")
    loan_line_ids = fields.Many2many(
        'hr.loan.line', string="Loan Installments",
        help="All installments deducted through this input. The payroll "
             "engine keeps a single input per code, so due installments are "
             "summed into one LO input.")
    date_to = fields.Date(string="Date To", help="End date for the "
                                                 "payslip input.")
    date_from = fields.Date(string='Date from', help="Start date for the "
                                                     "payslip input.")
