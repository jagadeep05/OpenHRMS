# -*- coding: utf-8 -*-
#############################################################################
#
#    Cybrosys Technologies Pvt. Ltd.
#
#    You can modify it under the terms of the GNU LESSER
#    GENERAL PUBLIC LICENSE (LGPL v3), Version 3.
#
#############################################################################
from odoo import fields, models


class SalaryAdvanceDeduction(models.Model):
    """Amount of a salary advance recovered by one confirmed payslip.

    One SAR payslip input can recover several advances at once (the payroll
    engine keeps a single input per code), so the per-advance split is
    recorded here. Records are created when the payslip is confirmed and
    removed when it is cancelled or reset to draft."""
    _name = 'salary.advance.deduction'
    _description = 'Salary Advance Deduction'

    advance_id = fields.Many2one('salary.advance', required=True,
                                 ondelete='cascade', index=True)
    payslip_id = fields.Many2one('hr.payslip', required=True,
                                 ondelete='cascade', index=True)
    amount = fields.Float(required=True)
