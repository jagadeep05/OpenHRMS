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
from odoo.exceptions import UserError
from odoo import fields, models, _


class HrSalaryRule(models.Model):
    """
    Inherit hr.salary.rule to add a boolean flag identifying loan deduction rules.
    This helps the payroll system differentiate loan deductions from regular deductions.
    """
    _inherit = 'hr.salary.rule'
    
    is_loan_rule = fields.Boolean(
        string="Is Loan Rule", 
        help="Check this if this rule is used for Loan Deductions. It will trigger the balanced loan accounting triplet."
    )


class HrPayslipAcc(models.Model):
    """
    Inherit hr.payslip to integrate loan accounting.
    Manages the deduction of loan installments from employee payslips and 
    generates the corresponding accounting journal entries for principal and interest.
    """
    _inherit = 'hr.payslip'

    def action_payslip_done(self):
        """Refuse payslips whose loan deduction makes the net pay negative.

        The installments themselves are marked paid by ``ohrms_loan``; their
        recovery is booked in the payslip's own journal entry (see
        ``_get_salary_rule_move_lines``), so no separate move is posted."""
        for slip in self.filtered(lambda s: not s.credit_note):
            if slip.net_wage < 0:
                raise UserError(_("The Net Salary for %s is negative. The loan deduction exceeds the available salary. Please reduce the loan installment amount on the payslip.") % slip.employee_id.name)
        return super(HrPayslipAcc, self).action_payslip_done()

    def _get_salary_rule_move_lines(self, line, amount):
        """
        Override to intercept accounting entries for loan deductions.
        Instead of a single credit to a clearing account, this splits the deduction 
        into Principal (credited to the Loan Receivable Account) and Interest 
        (credited to the Interest Income Account) based on the associated loan installments.
        """
        res = super(HrPayslipAcc, self)._get_salary_rule_move_lines(line, amount)
        
        # Check if it's a loan rule (either via the new boolean flag or fallback to legacy 'LO' code)
        is_loan = False
        if hasattr(line.salary_rule_id, 'is_loan_rule') and line.salary_rule_id.is_loan_rule:
            is_loan = True
        elif line.code == 'LO':
            is_loan = True
            
        if is_loan:
            installments = self._get_loan_lines()
            if not installments or not res:
                return res

            new_lines = []
            currency = self.company_id.currency_id or self.env.company.currency_id

            # A refund (credit note) reverses the recovery: debit instead.
            refund = bool(self.credit_note)
            target_total = abs(amount)
            current_total = 0.0

            for i, installment in enumerate(installments):
                loan = installment.loan_id
                principal = currency.round(installment.principal_amount)
                interest = currency.round(installment.interest_amount)

                # Absorb penny rounding differences into the final principal amount
                # so the generated credits exactly match the payslip deduction amount
                if i == len(installments) - 1:
                    remaining = target_total - current_total
                    diff = remaining - (principal + interest)
                    if abs(diff) < 1.0:
                        principal += diff

                current_total += principal + interest

                # Doublet approach (no clearing debit): the NET rule already
                # provides the balancing amount.
                common = {
                    'partner_id': res[0][2]['partner_id'],
                    'journal_id': res[0][2]['journal_id'],
                    'date': res[0][2]['date'],
                }

                def _side(value):
                    return {'debit': value, 'credit': 0.0} if refund \
                        else {'debit': 0.0, 'credit': value}

                if principal > 0:
                    new_lines.append((0, 0, dict(
                        common,
                        name=f"{line.name} ({loan.name}) Principal Recovery",
                        account_id=loan.loan_receivable_account_id.id,
                        **_side(principal),
                    )))
                if interest > 0:
                    if not loan.interest_income_account_id:
                        raise UserError(_("Interest Income Account must be configured on loan %s") % loan.name)
                    new_lines.append((0, 0, dict(
                        common,
                        name=f"{line.name} ({loan.name}) Interest Recovery",
                        account_id=loan.interest_income_account_id.id,
                        **_side(interest),
                    )))
            return new_lines
        return res