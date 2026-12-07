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
from odoo import _, models
from odoo.exceptions import UserError


class HrPayslip(models.Model):
    """ Extends the 'hr.payslip' model to include
    additional functionality related to employee loans."""
    _inherit = 'hr.payslip'

    def get_inputs(self, contracts, date_from, date_to):
        """Compute additional inputs for the employee payslip,
        considering active loans.

        All installments due in the period are summed into ONE ``LO`` input:
        the payroll engine keys inputs by code, so several LO inputs would
        only deduct the last one while all of them got marked as paid.
        :param contracts: Contract ID of the current employee.
        :param date_from: Start date of the payslip.
        :param date_to: End date of the payslip.
        :return: List of dictionaries representing additional inputs for
        the payslip."""
        res = super(HrPayslip, self).get_inputs(contracts, date_from,
                                                date_to)
        employee_id = self.env['hr.version'].browse(
            contracts[0].id).employee_id if contracts \
            else self.employee_id
        due_lines = self.env['hr.loan.line'].sudo().search([
            ('loan_id.employee_id', '=', employee_id.id),
            ('loan_id.state', '=', 'approve'),
            ('paid', '=', False),
            ('date', '>=', date_from),
            ('date', '<=', date_to),
        ])
        if due_lines:
            values = {
                'name': 'Loan Deduction',
                'code': 'LO',
                'amount': sum(due_lines.mapped('amount')),
                'contract_id': contracts[0].id if contracts else False,
                'loan_line_id': due_lines[:1].id,
                'loan_line_ids': [(6, 0, due_lines.ids)],
            }
            # The base already returns an (empty) LO input when the LO rule
            # is in the structure: fill it instead of adding a second one.
            existing = next((r for r in res if r.get('code') == 'LO'), None)
            if existing is not None:
                existing.update(values)
            else:
                res.append(values)
        return res

    def _merge_input_lines(self, new_input_dicts):
        """The LO amount is computed by this module, never typed in:
        don't let the base merge keep a stale amount from a previous
        computation (e.g. installments already deducted by another payslip)."""
        lines = super()._merge_input_lines(new_input_dicts)
        fresh = sum(r.get('amount') or 0.0 for r in new_input_dicts
                    if r.get('code') == 'LO')
        for line in lines.filtered(lambda l: l.code == 'LO'):
            line.amount = fresh
        return lines

    def _get_loan_lines(self):
        return self.input_line_ids.loan_line_ids | self.input_line_ids.loan_line_id

    def action_payslip_done(self):
        """Mark loan installments as paid, but only those actually deducted.

        - an installment already paid by another payslip blocks confirmation
          (no double deduction);
        - installments are only marked paid when the payslip computed a
          non-zero LO line (the LO rule may not be in the structure)."""
        for slip in self.filtered(lambda s: not s.credit_note):
            already_paid = slip._get_loan_lines().filtered('paid')
            if already_paid:
                raise UserError(_(
                    "Loan installment(s) %(lines)s of %(employee)s were already "
                    "deducted by another payslip. Recompute this payslip first.",
                    lines=', '.join(already_paid.mapped('display_name')),
                    employee=slip.employee_id.name))
        res = super(HrPayslip, self).action_payslip_done()
        for slip in self.filtered('credit_note'):
            # A refund gives the deducted installments back: they are due
            # again and will be picked up by the next payslip.
            refunded = slip._get_loan_lines().filtered('paid')
            if refunded:
                refunded.write({'paid': False, 'payslip_id': False})
                refunded.loan_id._compute_total_amount()
        for slip in self.filtered(lambda s: not s.credit_note):
            deducted = slip.line_ids.filtered(
                lambda l: l.code == 'LO'
                and not slip.company_id.currency_id.is_zero(l.total))
            loan_lines = slip._get_loan_lines()
            if deducted and loan_lines:
                loan_lines.write({'paid': True, 'payslip_id': slip.id})
                loan_lines.loan_id._compute_total_amount()
        return res

    def _release_loan_lines(self):
        """Installments deducted by these payslips become due again."""
        lines = self.env['hr.loan.line'].search([('payslip_id', 'in', self.ids)])
        if lines:
            lines.write({'paid': False, 'payslip_id': False})
            lines.loan_id._compute_total_amount()

    def action_payslip_cancel(self):
        self._release_loan_lines()
        return super().action_payslip_cancel()

    def action_payslip_draft(self):
        self._release_loan_lines()
        return super().action_payslip_draft()
