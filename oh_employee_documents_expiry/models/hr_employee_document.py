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
from odoo.exceptions import UserError


class HrEmployeeDocument(models.Model):
    """This class represents HR employee documents and provides methods
    for managing document expiry notifications."""
    _name = 'hr.employee.document'
    _description = 'HR Employee Documents'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    state = fields.Selection([
        ('draft', 'Draft'),
        ('active', 'Active'),
        ('expired', 'Expired')
    ], string='Status', default='draft', tracking=True)

    name = fields.Char(string='Document Number', copy=False, readonly=True,
                       help='Auto-generated document reference number.')
    description = fields.Text(string='Description', copy=False,
                              help="Description of the documents.")
    expiry_date = fields.Date(string='Expiry Date', copy=False,
                              help="Expiry date of the documents.")
    employee_ref_id = fields.Many2one('hr.employee',
                                      copy=False,
                                      help='Specify the employee name.')
    company_id = fields.Many2one('res.company',
                                 related='employee_ref_id.company_id',
                                 store=True, index=True,
                                 help="Company of the employee.")
    doc_attachment_ids = fields.Many2many('ir.attachment',
                                          'doc_attach_rel',
                                          'doc_id', 'attach_id3',
                                          string="Current Attachment(s)",
                                          help='You can attach the copy of your'
                                               ' document', copy=False)
    issue_date = fields.Date(string='Issue Date', default=fields.Date.context_today,
                             help="Date of issued", copy=False)
    document_type_id = fields.Many2one('document.type',
                                       string="Document Type",
                                       help="Type of the document.")
    before_days = fields.Integer(related='document_type_id.before_days', string="Days", store=True, readonly=True)
    notification_type = fields.Selection(related='document_type_id.notification_type', string='Notification Type', store=True, readonly=True)
    
    remaining_days = fields.Integer(string="Remaining Days", compute='_compute_remaining_days', search='_search_remaining_days')
    expiry_status = fields.Char(compute='_compute_expiry_status', string='Status Text')
    history_ids = fields.One2many('hr.employee.document.history', 'document_id', string='Renewal History', readonly=True)
    history_count = fields.Integer(compute='_compute_history_count', string='History Count')

    @api.model_create_multi
    def create(self, vals_list):
        """Override create to assign an auto-generated sequence number on save."""
        for vals in vals_list:
            if not vals.get('name'):
                vals['name'] = self.env['ir.sequence'].next_by_code('hr.employee.document') or '/'
        return super().create(vals_list)

    def _search_remaining_days(self, operator, value):
        """Custom search method for filtering documents based on remaining days."""
        target_date = fields.Date.context_today(self) + timedelta(days=value)
        return [('expiry_date', operator, target_date)]

    @api.depends('expiry_date')
    def _compute_remaining_days(self):
        """Compute the number of days remaining until the document expiry date."""
        for rec in self:
            if rec.expiry_date:
                delta = rec.expiry_date - fields.Date.context_today(rec)
                rec.remaining_days = delta.days
            else:
                rec.remaining_days = 0

    @api.depends('expiry_date', 'state')
    def _compute_expiry_status(self):
        """Compute a human-readable text representation of the expiry status."""
        for rec in self:
            if not rec.expiry_date:
                rec.expiry_status = ''
            else:
                delta = rec.expiry_date - fields.Date.context_today(rec)
                if delta.days < 0:
                    rec.expiry_status = _('Expired %s Days') % abs(delta.days)
                elif delta.days == 0:
                    rec.expiry_status = _('Today')
                elif delta.days == 1:
                    rec.expiry_status = _('Tomorrow')
                else:
                    rec.expiry_status = str(delta.days)

    @api.depends('history_ids')
    def _compute_history_count(self):
        """Compute the total number of renewal history records for the document."""
        for rec in self:
            rec.history_count = len(rec.history_ids)

    def action_view_history(self):
        """Open a view showing the renewal history records for this document."""
        self.ensure_one()
        return {
            'name': _('Renewal History'),
            'type': 'ir.actions.act_window',
            'res_model': 'hr.employee.document.history',
            'view_mode': 'list,form',
            'domain': [('document_id', '=', self.id)],
            'context': {'default_document_id': self.id},
        }

    @api.constrains('document_type_id', 'employee_ref_id', 'state')
    def _check_duplicate_active_documents(self):
        """Ensure that an employee can only have one active document of a specific type."""
        for rec in self:
            if rec.state == 'active' and rec.document_type_id and rec.employee_ref_id:
                domain = [
                    ('employee_ref_id', '=', rec.employee_ref_id.id),
                    ('document_type_id', '=', rec.document_type_id.id),
                    ('state', '=', 'active'),
                    ('id', '!=', rec.id)
                ]
                if self.search_count(domain) > 0:
                    raise UserError(_("Employee already has an active document of this type. Renew the existing one instead."))

    def action_active(self):
        """Set document to active state."""
        for rec in self:
            if rec.expiry_date and rec.expiry_date < fields.Date.context_today(rec):
                raise UserError(_('You cannot validate a document that is already expired.'))
        self.write({'state': 'active'})

    def action_expired(self):
        """Set document to expired state."""
        self.write({'state': 'expired'})

    def action_draft(self):
        """Set document to draft state."""
        self.write({'state': 'draft'})



    def _send_expiry_mail(self):
        """Queue the expiry reminder for each document whose employee has a
        work email, and log it on the document."""
        template = self.env.ref(
            'oh_employee_documents_expiry.mail_template_document_expiry_reminder',
            raise_if_not_found=False)
        if not template:
            return
        today = fields.Date.context_today(self)
        for record in self:
            if not record.employee_ref_id.work_email:
                continue
            record.with_context(today=today).message_post_with_source(
                template, subtype_xmlid='mail.mt_note')
            template.sudo().with_context(today=today).send_mail(record.id)

    def _get_expiry_activity_user(self):
        """User responsible for following up an expiring document."""
        self.ensure_one()
        employee = self.employee_ref_id.sudo()
        return (employee.parent_id.user_id or employee.hr_responsible_id
                or employee.user_id
                or self.env.ref('base.user_admin', raise_if_not_found=False))

    def mail_reminder(self):
        """Cron: expire overdue documents and send expiry reminders."""
        today = fields.Date.context_today(self)
        expired_documents = self.search([
            ('expiry_date', '<', today),
            ('state', 'in', ['draft', 'active'])
        ])
        if expired_documents:
            expired_documents.action_expired()

        activity_type = self.env.ref(
            'oh_employee_documents_expiry.mail_activity_data_document_expiry',
            raise_if_not_found=False)
        for record in self.search([('expiry_date', '!=', False),
                                   ('state', 'in', ['draft', 'active', 'expired'])]):
            exp_date = record.expiry_date
            days_before = timedelta(days=record.before_days or 0)
            is_expiry_today = today == exp_date
            is_notification_day = any([
                record.notification_type == 'single' and is_expiry_today,
                record.notification_type == 'multi' and (today == exp_date - days_before or is_expiry_today),
                record.notification_type == 'everyday' and exp_date - days_before <= today <= exp_date,
                record.notification_type == 'everyday_after' and exp_date <= today <= exp_date + days_before,
                not record.notification_type and today == exp_date - timedelta(days=7),
            ])
            if not is_notification_day:
                continue
            record._send_expiry_mail()
            # One open follow-up activity per document is enough.
            if activity_type and not record.activity_ids.filtered(
                    lambda a: a.activity_type_id == activity_type):
                user = record._get_expiry_activity_user()
                if user:
                    record.activity_schedule(
                        activity_type_id=activity_type.id,
                        summary=_('Document Expiry: %s - %s') % (
                            record.employee_ref_id.name, record.document_type_id.name or ''),
                        note=_('Please review the expiring document (%s).') % record.name,
                        user_id=user.id,
                        date_deadline=record.expiry_date)

    def action_send_manual_reminder(self):
        """Manually send document expiry notification to the employee."""
        self.filtered('expiry_date')._send_expiry_mail()
        return True

    def action_open_employee(self):
        """ Opens the linked employee's profile. """
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'hr.employee',
            'view_mode': 'form',
            'res_id': self.employee_ref_id.id,
            'target': 'current',
        }

    def action_renew(self):
        """ Open wizard to renew document. """
        self.ensure_one()
        return {
            'name': _('Renew Document'),
            'type': 'ir.actions.act_window',
            'res_model': 'document.renew.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'active_id': self.id},
        }
