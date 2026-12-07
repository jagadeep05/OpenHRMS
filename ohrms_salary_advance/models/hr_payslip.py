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
from odoo import _, fields, models
from odoo.exceptions import UserError


class HrPayslipInput(models.Model):
    """
    Inherited model hr.payslip.input.
    Links SAR deduction inputs to the salary advances they recover.
    """
    _inherit = 'hr.payslip.input'

    advance_id = fields.Many2one('salary.advance', string='Salary Advance',
                                 help="The salary advance this deduction is linked to.")
    advance_ids = fields.Many2many('salary.advance', string='Salary Advances',
                                   help="All salary advances recovered through this input.")


class HrPayslip(models.Model):
    """Class for the inherited model hr_payslip. Supering get_inputs() method
        inorder to add details of advance salary in the payslip."""
    _inherit = 'hr.payslip'

    def get_inputs(self, contract_ids, date_from, date_to):
        """Add ONE SAR input with the total of all outstanding advances.

        The base payroll already returns a SAR input (without amount) when
        the SAR rule is in the structure: fill that one instead of crashing
        on a missing 'amount' key or adding a second SAR input."""
        res = super(HrPayslip, self).get_inputs(contract_ids, date_from, date_to)

        contract = self.env['hr.version'].browse(contract_ids[0].id) if contract_ids else False
        employee = contract.employee_id if contract else self.employee_id
        if not employee:
            return res
        advance_inputs = employee._get_salary_advance_inputs(date_from, date_to)
        if not advance_inputs:
            return res
        advance_ids = [a['advance_id'] for a in advance_inputs]
        values = {
            'name': 'Salary Advance Recovery',
            'code': 'SAR',
            'amount': sum(a['amount'] for a in advance_inputs),
            'contract_id': contract.id if contract else False,
            'advance_id': advance_ids[0],
            'advance_ids': [(6, 0, advance_ids)],
        }
        existing = next((r for r in res if r.get('code') == 'SAR'), None)
        if existing is not None:
            existing.update(values)
        else:
            res.append(values)
        return res

    def _merge_input_lines(self, new_input_dicts):
        """The SAR amount is computed by this module, never typed in:
        don't let the base merge keep a stale amount from a previous
        computation (e.g. an advance already deducted by another payslip)."""
        lines = super()._merge_input_lines(new_input_dicts)
        fresh = sum(r.get('amount') or 0.0 for r in new_input_dicts
                    if r.get('code') == 'SAR')
        for line in lines.filtered(lambda l: l.code == 'SAR'):
            line.amount = fresh
        return lines

    def _get_salary_advances(self):
        sar_inputs = self.input_line_ids.filtered(lambda i: i.code == 'SAR')
        return (sar_inputs.advance_ids | sar_inputs.advance_id).sudo()

    def action_payslip_done(self):
        """Record what each advance recovered, close fully recovered ones."""
        for slip in self:
            recovered = slip._get_salary_advances().filtered(
                lambda a: a.state != 'paid' or a.balance_amount <= 0)
            if recovered:
                raise UserError(_(
                    "Salary advance(s) %s were already recovered by another "
                    "payslip. Recompute this payslip first.",
                    ', '.join(recovered.mapped('name'))))
        res = super(HrPayslip, self).action_payslip_done()
        Deduction = self.env['salary.advance.deduction'].sudo()
        for slip in self:
            currency = slip.company_id.currency_id
            sar_total = -sum(slip.line_ids.filtered(lambda l: l.code == 'SAR').mapped('total'))
            if currency.compare_amounts(sar_total, 0.0) <= 0:
                continue
            remaining = sar_total
            for advance in slip._get_salary_advances().sorted('id'):
                amount = min(advance.balance_amount, remaining)
                if amount <= 0:
                    break
                Deduction.create({'advance_id': advance.id,
                                  'payslip_id': slip.id,
                                  'amount': amount})
                remaining -= amount
                if currency.is_zero(advance.balance_amount):
                    # Payroll officers are not HR managers: close via sudo.
                    advance.state = 'closed'
        return res

    def _release_salary_advances(self):
        deductions = self.env['salary.advance.deduction'].sudo().search(
            [('payslip_id', 'in', self.ids)])
        advances = deductions.advance_id
        deductions.unlink()
        advances.filtered(lambda a: a.state == 'closed' and a.balance_amount > 0).write(
            {'state': 'paid'})

    def action_payslip_cancel(self):
        self._release_salary_advances()
        return super().action_payslip_cancel()

    def action_payslip_draft(self):
        self._release_salary_advances()
        return super().action_payslip_draft()
