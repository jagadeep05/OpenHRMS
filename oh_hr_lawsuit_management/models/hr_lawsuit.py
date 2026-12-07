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
from odoo import _, api, fields, models
from odoo.exceptions import UserError


class HrLawsuit(models.Model):
    """Inherited to add more fields and functions"""
    _name = 'hr.lawsuit'
    _description = 'Hr Lawsuit Management'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Code', help='Name of lawsuit', copy=False)
    company_id = fields.Many2one('res.company', string='Company',
                                 readonly=True,
                                 default=lambda self: self.env.company,
                                 help='Company name of the user')
    requested_date = fields.Date(string='Date', copy=False,
                                 default=fields.Date.context_today,
                                 help='Start Date')
    hearing_date = fields.Date(string='Hearing Date',
                               help='Date of hearing')
    court_id = fields.Many2one('court.court', string='Court',
                               tracking=True,
                               help='Name of the Court')
    judge_id = fields.Many2one('res.partner',
                               related="court_id.judge_id",
                               string='Judge',
                               tracking=True,
                               domain="[('is_judge', '=', True)]",
                               help='Name of the Judge')
    lawyer_id = fields.Many2one('res.partner', string='Lawyer',
                                tracking=True,
                                help='Choose the Lawyer')
    party1_id = fields.Many2one('res.company', string='Party 1',
                                required=True,
                                default=lambda self: self.env.company,
                                help='Choose the company as first Party')
    party2 = fields.Selection([('employee', 'Employee'),
                               ('partner', 'Partner'),
                               ('other', 'Others')], string='Party 2',
                              required=True,
                              help='Choose the type of second party of the '
                                   'legal issue.', )
    employee_id = fields.Many2one('hr.employee', string='Employee',
                                  copy=False,
                                  help='Choose the Employee')
    partner_id = fields.Many2one('res.partner', string='Partner',
                                 copy=False,
                                 help='Choose the partner')
    other_name = fields.Char(string='Name',
                             help='Enter the details of other type')
    case_details = fields.Html(string='Case Details', copy=False,
                               help='More details regarding the case')
    state = fields.Selection([('draft', 'Draft'),
                              ('running', 'Running'),
                              ('cancel', 'Cancelled'),
                              ('fail', 'Failed'),
                              ('won', 'Won')], string='Status',
                             default='draft', tracking=True,
                             copy=False,
                             help='Status of the record')

    @api.model_create_multi
    def create(self, vals_list):
        """Inherited to create sequence"""
        for vals in vals_list:
            if vals.get('name', 'New') == 'New' or not vals.get('name'):
                vals['name'] = self.env['ir.sequence'].next_by_code('hr.lawsuit')
        return super().create(vals_list)

    def _set_state(self, new_state, allowed_from):
        """Move to ``new_state`` only from one of ``allowed_from``."""
        labels = dict(self._fields['state']._description_selection(self.env))
        for case in self:
            if case.state not in allowed_from:
                raise UserError(_(
                    "Case %(case)s can't be set to %(new)s from %(old)s.",
                    case=case.name, new=labels[new_state],
                    old=labels[case.state]))
        self.write({'state': new_state})

    def action_won(self):
        """Method for updating the state to won"""
        self._set_state('won', ('running',))

    def action_cancel(self):
        """Method for updating the state to cancel"""
        self._set_state('cancel', ('draft', 'running'))

    def action_loss(self):
        """Method for updating the state to fail"""
        self._set_state('fail', ('running',))

    def action_process(self):
        """Method for updating the state to running"""
        self._set_state('running', ('draft',))

    def action_reset_to_draft(self):
        """Reopen a cancelled, lost or won case (e.g. wrong click, appeal)."""
        self._set_state('draft', ('cancel', 'fail', 'won'))
