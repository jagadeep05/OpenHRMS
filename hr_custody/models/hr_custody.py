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
from datetime import timedelta
from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError


class HrCustody(models.Model):
    """
        Hr custody contract creation model.
    """
    _name = 'hr.custody'
    _description = 'Hr Custody Management'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    is_read_only = fields.Boolean(string="Check Field")

    @api.onchange('employee_id')
    def _onchange_employee_id(self):
        """ Use this function to check weather
        the user has the permission
        to change the employee"""
        if self.env.user.has_group('hr.group_hr_user'):
            self.is_read_only = True
        else:
            self.is_read_only = False

    def mail_reminder(self):
        """Cron: remind employees to return custody items due by tomorrow.

        Sends one reminder per return date (a renewal moves the date and
        re-arms it), only to employees with a work email, and logs it on the
        custody record."""
        today = fields.Date.context_today(self)
        template = self.env.ref(
            'hr_custody.mail_template_custody_return_reminder',
            raise_if_not_found=False)
        if not template:
            return
        custodies = self.search([
            ('state', '=', 'approved'),
            ('return_date', '!=', False),
            ('return_date', '<=', today + timedelta(days=1)),
        ]).filtered(lambda c: c.reminded_return_date != c.return_date)
        for custody in custodies:
            if not custody.employee_id.work_email:
                continue
            custody.message_post_with_source(
                template, subtype_xmlid='mail.mt_note')
            template.sudo().send_mail(custody.id)
            custody.reminded_return_date = custody.return_date

    @api.model_create_multi
    def create(self, vals):
        """Create a new record for the HrCustody model.
            This method is responsible for creating a new
            record for the HrCustody model with the provided values.
            It automatically generates a unique name for
            the record using the 'ir.sequence'
            and assigns it to the 'name' field."""
        for val in vals:
            val['name'] = self.env['ir.sequence'].next_by_code('hr.custody')
        return super(HrCustody, self).create(vals)

    def _is_custody_manager(self):
        return self.env.su or self.env.user.has_group('hr.group_hr_manager')

    def _check_custody_manager(self):
        """Server-side guard: view ``groups`` only hide buttons."""
        if not self._is_custody_manager():
            raise AccessError(_("Only HR managers can perform this custody action."))

    def write(self, vals):
        if not self._is_custody_manager():
            if 'state' in vals:
                raise AccessError(_("You cannot change the status of a custody request directly."))
            if not self.env.user.has_group('hr.group_hr_user') and any(
                    rec.state != 'draft' for rec in self):
                raise AccessError(_("Only draft custody requests can be modified."))
        return super().write(vals)

    def _check_property_available(self):
        """A property can only be held by one approved custody at a time."""
        for custody in self:
            others = self.sudo().search_count([
                ('custody_property_id', '=', custody.custody_property_id.id),
                ('state', '=', 'approved'),
                ('id', '!=', custody.id),
            ])
            if others:
                raise UserError(_("Custody is not available now"))

    def action_sent(self):
        """Move the current record to the 'to_approve' state."""
        self.check_access('write')
        if any(rec.state != 'draft' for rec in self):
            raise UserError(_("Only draft custody requests can be sent for approval."))
        self.sudo().write({'state': 'to_approve'})

    def action_send_mail(self):
        """Send email notification using a predefined template."""
        self._check_custody_manager()
        template = self.env.ref(
            'hr_custody.custody_email_notification_template_v2')
        self.env['mail.template'].browse(template.id).send_mail(self.id, force_send=True)
        self.is_mail_send = True

    def action_set_to_draft(self):
        """Set the current record to the 'draft' state."""
        self.check_access('write')
        if not self._is_custody_manager() and any(
                rec.state not in ('to_approve', 'rejected') for rec in self):
            raise AccessError(_("Only HR managers can reset an approved or returned custody."))
        self.sudo().write({'state': 'draft'})

    def action_renew_approve(self):
        """The function Used to renew and approve
        the current custody record."""
        self._check_custody_manager()
        self._check_property_available()
        for custody in self:
            custody.write({
                'return_date': custody.renew_date,
                'renew_date': False,
                'is_renew_return_date': False,
                'state': 'approved',
            })

    def action_renew_refuse(self):
        """the function used to refuse
        the renewal of the current custody record"""
        self._check_custody_manager()
        # The employee still holds the property: keep the custody approved.
        self.write({'renew_date': False, 'is_renew_return_date': False,
                    'state': 'approved'})

    def action_approve(self):
        """The function used to approve
        the current custody record."""
        self._check_custody_manager()
        self._check_property_available()
        self.write({'state': 'approved'})

    def action_set_to_return(self):
        """The function used to set the current
        custody record to the 'returned' state"""
        self._check_custody_manager()
        self.write({'state': 'returned', 'return_date': fields.Date.context_today(self)})

    @api.constrains('return_date')
    def validate_return_date(self):
        """The function validate the return
        date to ensure it is after the request date"""
        if self.return_date < self.date_request:
            raise ValidationError(_('Please Give Valid Return Date'))

    name = fields.Char(string='Code', copy=False,
                       help='A unique code assigned to this record.')
    company_id = fields.Many2one('res.company', string='Company',
                                 readonly=True,
                                 help='The company associated'
                                       ' with this record. ',
                                 default=lambda self: self.env.user.company_id)
    rejected_reason = fields.Text(string='Rejected Reason', copy=False,
                                  readonly=True, help="Reason for the rejection")
    renew_rejected_reason = fields.Text(string='Renew Rejected Reason',
                                        copy=False, readonly=True,
                                        help="Renew rejected reason")
    date_request = fields.Date(string='Requested Date', required=True,
                               tracking=True,
                               help='The date when the request was made',
                               default=fields.Date.context_today)
    employee_id = fields.Many2one('hr.employee', string='Employee',
                                  required=True,
                                  help='The employee associated with '
                                       'this record.',
                                  default=lambda
                                      self: self.env.user.employee_id.id, )
    purpose = fields.Char(string='Reason', tracking=True,
                          required=True,
                          help='The reason or purpose of the custody')
    custody_property_id = fields.Many2one('custody.property',
                                          string='Property', required=True,
                                          help='The property associated '
                                               'with this custody record'
                                          )
    return_date = fields.Date(string='Return Date', required=True,
                              tracking=True,
                              help='The date when the custody '
                                   'is expected to be returned. ')
    renew_date = fields.Date(string='Renewal Return Date',
                             tracking=True,
                             help="Return date for the renewal", readonly=True,
                             copy=False)
    notes = fields.Html(string='Notes', help='Note for Custody')
    reminded_return_date = fields.Date(
        copy=False, readonly=True,
        help="Return date for which the reminder was already sent.")
    is_renew_return_date = fields.Boolean(default=False, copy=False,
                                          help='Rejected Renew Date')
    is_renew_reject = fields.Boolean(default=False, copy=False,
                                     help='Indicates whether '
                                          'the renewal is rejected or not.')
    state = fields.Selection(
        [('draft', 'Draft'), ('to_approve', 'Waiting For Approval'),
         ('approved', 'Approved'),
         ('returned', 'Returned'), ('rejected', 'Refused')], string='Status',
        default='draft',
        tracking=True, help='Custody states visible in statusbar')
    is_mail_send = fields.Boolean(string="Mail Send",
                                  help='Indicates whether an email has '
                                       'been sent or not.')
