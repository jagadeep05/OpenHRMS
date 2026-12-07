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
"""Payslip extension to support employee insurance salary deductions."""
from odoo import _, api, fields, models
from odoo.exceptions import UserError


class HrPayslipInput(models.Model):
    _inherit = 'hr.payslip.input'

    insurance_ids = fields.Many2many(
        'hr.insurance', string="Insurances",
        help="Insurance premiums deducted through this INSUR input.")


class HrPayslip(models.Model):
    """Inherited to add insurance deduction inputs and handle deduction confirmation."""

    _inherit = 'hr.payslip'

    @api.model
    def get_inputs(self, contract_ids, date_from, date_to):
        """Include active insurance deductions in payslip inputs (one INSUR
        input per payslip, linked to the policies it covers)."""
        res = super().get_inputs(contract_ids, date_from, date_to)
        contract_obj = self.env['hr.version']
        contracts = contract_ids if hasattr(contract_ids, 'employee_id') \
            else contract_obj.browse(contract_ids)
        employee = contracts[:1].employee_id
        if not employee:
            return res
        eligible_insurances = employee.insurance_ids.filtered(
            lambda i: i.state == 'active' and not i.is_deducted and i.date_from <= date_to,
        )
        total_deduction = sum(eligible_insurances.mapped('deducted_amount'))
        if total_deduction:
            values = {
                'name': 'Insurance Amount',
                'code': 'INSUR',
                'amount': total_deduction,
                'contract_id': contracts[:1].id,
                'insurance_ids': [(6, 0, eligible_insurances.ids)],
            }
            insur_input = next((r for r in res if r.get('code') == 'INSUR'), None)
            if insur_input is not None:
                insur_input.update(values)
            else:
                res.append(values)
        return res

    def _merge_input_lines(self, new_input_dicts):
        """The INSUR amount is computed by this module, never typed in:
        don't let the base merge keep a stale amount from a previous
        computation (e.g. a premium already deducted by another payslip)."""
        lines = super()._merge_input_lines(new_input_dicts)
        fresh = sum(r.get('amount') or 0.0 for r in new_input_dicts
                    if r.get('code') == 'INSUR')
        for line in lines.filtered(lambda l: l.code == 'INSUR'):
            line.amount = fresh
        return lines

    def _get_slip_insurances(self):
        return self.input_line_ids.filtered(lambda i: i.code == 'INSUR').insurance_ids.sudo()

    def action_payslip_done(self):
        """Mark only the insurances included in the INSUR input as deducted,
        and refuse to deduct a premium that another payslip already took."""
        for slip in self:
            taken = slip._get_slip_insurances().filtered('is_deducted')
            if taken:
                raise UserError(_(
                    "The insurance premium(s) %s were already deducted by another "
                    "payslip. Recompute this payslip first.",
                    ', '.join(taken.mapped('display_name'))))
        res = super().action_payslip_done()
        for slip in self:
            insur_lines = slip.line_ids.filtered(lambda l: l.code == 'INSUR')
            if insur_lines and not slip.company_id.currency_id.is_zero(
                    sum(insur_lines.mapped('total'))):
                slip._get_slip_insurances().write({
                    'is_deducted': True,
                    'deduction_payslip_id': slip.id,
                })
        return res

    def _release_insurances(self):
        insurances = self.env['hr.insurance'].sudo().search(
            [('deduction_payslip_id', 'in', self.ids)])
        insurances.write({'is_deducted': False, 'deduction_payslip_id': False})

    def action_payslip_cancel(self):
        self._release_insurances()
        return super().action_payslip_cancel()

    def action_payslip_draft(self):
        self._release_insurances()
        return super().action_payslip_draft()
