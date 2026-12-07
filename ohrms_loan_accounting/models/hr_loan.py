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
from odoo.exceptions import AccessError, UserError


class HrLoanAcc(models.Model):
    """
    Inherit hr.loan to add accounting capabilities to the HR loan management process.
    Provides fields for configuring the Loan Journal, Loan Receivable Account, and 
    Interest Income Account. Modifies the approval workflow to automatically generate 
    the principal disbursement and interest recognition accounting entries.
    """
    _inherit = 'hr.loan'

    loan_receivable_account_id = fields.Many2one('account.account',
                                          domain="[('account_type', 'in', ('asset_current', 'asset_non_current', 'asset_receivable'))]",
                                          string="Loan Receivable Account",
                                          help="Employee loan receivable account")
    interest_income_account_id = fields.Many2one('account.account',
                                          domain="[('account_type', 'in', ('income', 'income_other'))]",
                                          string="Interest Income Account",
                                          help="Account for interest income")
    journal_id = fields.Many2one('account.journal', 
                                 domain="[('type', 'in', ('bank', 'cash'))]",
                                 string="Loan Journal",
                                 help="Journal for the loan")
    state = fields.Selection(
        selection_add=[('waiting_approval_2', 'Waiting Approval'), ('approve',)],
        ondelete={'waiting_approval_2': 'set default'}, tracking=True)
        
    move_count = fields.Integer(string="Journal Entries", compute='_compute_move_count', compute_sudo=True)

    def _compute_move_count(self):
        """
        Compute the total number of accounting journal entries (account.move) 
        associated with this loan.
        """
        for loan in self:
            if loan.id:
                loan.move_count = self.env['account.move'].sudo().search_count([('line_ids.loan_id', '=', loan.id)])
            else:
                loan.move_count = 0

    def action_view_journal_entries(self):
        """
        Action to open the tree or form view of the accounting journal entries 
        (account.move) linked to this loan.
        """
        self.ensure_one()
        moves = self.env['account.move'].sudo().search([('line_ids.loan_id', '=', self.id)])
        action = self.env.ref('account.action_move_journal_line').sudo().read()[0]
        if len(moves) > 1:
            action['domain'] = [('id', 'in', moves.ids)]
        elif len(moves) == 1:
            action['views'] = [(self.env.ref('account.view_move_form').id, 'form')]
            action['res_id'] = moves.id
        else:
            action = {'type': 'ir.actions.act_window_close'}
        return action

    def _check_loan_accounts(self):
        for loan in self:
            if not loan.loan_receivable_account_id or not loan.journal_id:
                raise UserError(_(
                    "You must enter the Loan Receivable account and journal "
                    "on %s.", loan.name))
            if not loan.journal_id.default_account_id:
                raise UserError(_(
                    "You must configure a default account on the journal %s.",
                    loan.journal_id.name))

    def _post_disbursement_move(self, amount, label, ref):
        """Post Dr Loan Receivable (employee) / Cr Bank for ``amount``."""
        self.ensure_one()
        today = fields.Date.context_today(self)
        partner = self.employee_id.sudo().work_contact_id
        common = {'journal_id': self.journal_id.id, 'date': today,
                  'loan_id': self.id}
        debit_vals = dict(common,
                          name=label,
                          partner_id=partner.id,
                          account_id=self.loan_receivable_account_id.id,
                          debit=amount > 0.0 and amount or 0.0,
                          credit=amount < 0.0 and -amount or 0.0)
        credit_vals = dict(common,
                           name=label,
                           account_id=self.journal_id.default_account_id.id,
                           debit=amount < 0.0 and -amount or 0.0,
                           credit=amount > 0.0 and amount or 0.0)
        move = self.env['account.move'].create({
            'narration': label,
            'ref': ref,
            'journal_id': self.journal_id.id,
            'date': today,
            'line_ids': [(0, 0, debit_vals), (0, 0, credit_vals)],
        })
        move.action_post()
        return move

    def action_approve(self):
        """Approve; post the disbursement unless a second approval is needed."""
        self._check_loan_manager()
        if any(loan.state != 'waiting_approval_1' for loan in self):
            raise UserError(_("Only submitted loan requests can be approved."))
        params = self.env['ir.config_parameter'].sudo()
        loan_approve = params.get_bool('ohrms_loan_accounting.loan_approve')
        threshold = params.get_float(
            'ohrms_loan_accounting.loan_approval_threshold', default=0.0)
        for loan in self:
            if not self.env['hr.version'].sudo().search_count(
                    [('employee_id', '=', loan.employee_id.id)], limit=1):
                raise UserError(_('You must define a contract for %s.',
                                  loan.employee_id.name))
            if not loan.loan_lines:
                raise UserError(_('You must compute installments before approving.'))
            if loan_approve and loan.loan_amount >= threshold:
                loan.write({'state': 'waiting_approval_2'})
                continue
            loan._check_loan_accounts()
            loan._post_disbursement_move(
                loan.loan_amount, loan.employee_id.name, loan.name)
            loan.write({'state': 'approve'})
        return True

    def action_double_approve(self):
        """Second approval (accounting manager): post the disbursement."""
        if not (self.env.su or self.env.user.has_group('account.group_account_manager')):
            raise AccessError(_("Only accounting managers can give the second loan approval."))
        if any(loan.state != 'waiting_approval_2' for loan in self):
            raise UserError(_("Only loans waiting for the second approval can be approved here."))
        self._check_loan_accounts()
        for loan in self:
            if not loan.loan_lines:
                raise UserError(_('You must compute installments before approving.'))
            loan._post_disbursement_move(
                loan.loan_amount, loan.employee_id.name, loan.name)
        # Accounting managers are not necessarily HR managers.
        self.sudo().write({'state': 'approve'})
        return True

    def action_topup_accounting(self, topup_amount):
        """Post the disbursement of a loan top-up."""
        self._check_loan_accounts()
        for loan in self:
            loan._post_disbursement_move(
                topup_amount, _("Top-Up: %s", loan.employee_id.name),
                _("Top-Up: %s", loan.name))
        return True


class HrLoanLineAcc(models.Model):
    """ Creating account move for while confirm the loan lines"""
    _inherit = "hr.loan.line"

    def action_paid_amount(self, month):
        """This creates the account move line for payment of each installment.
            """
        if self.env.context.get('is_payslip'):
            return True
            
        timenow = fields.Date.context_today(self)
        for line in self:
            if line.loan_id.state != 'approve':
                raise UserError("Loan Request must be approved")
            if not line.loan_id.journal_id.default_account_id:
                raise UserError("You must configure a default account on the selected Journal.")
            amount = line.amount
            principal = line.principal_amount
            interest = line.interest_amount
            loan_name = line.employee_id.name
            reference = line.loan_id.name
            journal_id = line.loan_id.journal_id.id
            debit_account_id = line.loan_id.journal_id.default_account_id.id
            credit_receivable_account_id = line.loan_id.loan_receivable_account_id.id
            partner_id = line.loan_id.employee_id.sudo().work_contact_id.id
            credit_interest_account_id = line.loan_id.interest_income_account_id.id
            line_ids = []
            
            # Debit: Bank/Treasury Account (Total Amount)
            line_ids.append((0, 0, {
                'name': loan_name,
                'account_id': debit_account_id,
                'journal_id': journal_id,
                'date': timenow,
                'debit': amount > 0.0 and amount or 0.0,
                'credit': amount < 0.0 and -amount or 0.0,
                'loan_id': line.loan_id.id,
            }))
            
            # Credit: Employee Loan Receivable (Principal Amount)
            if principal > 0:
                line_ids.append((0, 0, {
                    'name': loan_name,
                    'account_id': credit_receivable_account_id,
                    'partner_id': partner_id,
                    'journal_id': journal_id,
                    'date': timenow,
                    'debit': principal < 0.0 and -principal or 0.0,
                    'credit': principal > 0.0 and principal or 0.0,
                    'loan_id': line.loan_id.id,
                }))

            # Credit: Interest Income Account (Interest Amount)
            if interest > 0:
                if not credit_interest_account_id:
                    raise UserError("You must configure an Interest Income account on the loan.")
                line_ids.append((0, 0, {
                    'name': loan_name + ' Interest',
                    'account_id': credit_interest_account_id,
                    'journal_id': journal_id,
                    'date': timenow,
                    'debit': interest < 0.0 and -interest or 0.0,
                    'credit': interest > 0.0 and interest or 0.0,
                    'loan_id': line.loan_id.id,
                }))

            vals = {
                'narration': loan_name,
                'ref': reference,
                'journal_id': journal_id,
                'date': timenow,
                'line_ids': line_ids
            }
            move = self.env['account.move'].create(vals)
            move.action_post()
        return True
