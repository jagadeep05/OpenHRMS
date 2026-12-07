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
from odoo import api, fields, models, Command

GENDER_SELECTION = [('male', 'Male'),
                    ('female', 'Female'),
                    ('other', 'Other')]


class HrEmployee(models.Model):
    """Extended model for HR employees with additional features."""
    _inherit = 'hr.employee'

    joining_date = fields.Date(compute='_compute_joining_date',
                               store=True,
                               groups="hr.group_hr_user",
                               help="Employee joining date computed from the"
                                    " contract start date")
    id_expiry_date = fields.Date(help='Expiry date of Identification document',
                                 groups="hr.group_hr_user",
                                 string='Expiry Date')
    identification_attachment_ids = fields.Many2many(
        'ir.attachment', 'id_attachment_rel',
        'id_ref', 'attach_ref', string="ID Attachment",
        groups="hr.group_hr_user",
        help='Attach the copy of Identification document')
    passport_attachment_ids = fields.Many2many(
        'ir.attachment',
        'passport_attachment_rel',
        'passport_ref', 'attach_ref1',
        groups="hr.group_hr_user",
        help='Attach the copy of Passport')
    family_info_ids = fields.One2many('hr.employee.family', 'employee_id',
                                      string='Family',
                                      groups="hr.group_hr_user",
                                      help='Family Information')

    @api.depends('version_ids.date_start')
    def _compute_joining_date(self):
        """Compute the joining date of the employee based on their contract
         information."""
        for employee in self:
            dates = [d for d in employee.version_ids.mapped('date_start') if d]
            employee.joining_date = min(dates) if dates else False

    @api.onchange('spouse_complete_name', 'spouse_birthdate')
    def _onchange_spouse_complete_name(self):
        """Populates the family_info_ids field with the spouse's information,
         creating or updating a family member record associated with the employee when
         spouse's complete name or birthdate changed."""
        relation = self.env.ref('hr_employee_updation.employee_relationship', raise_if_not_found=False)
        if not relation:
            return
        if self.spouse_complete_name:
            spouse_line = self.family_info_ids.filtered(lambda f: f.relation_id == relation)
            if spouse_line:
                spouse_line[0].member_name = self.spouse_complete_name
                spouse_line[0].birth_date = self.spouse_birthdate or False
            else:
                existing_cmds = [Command.link(f.id) for f in self.family_info_ids if f.id]
                self.family_info_ids = existing_cmds + [Command.create({
                    'member_name': self.spouse_complete_name,
                    'relation_id': relation.id,
                    'birth_date': self.spouse_birthdate or False,
                })]

    id_expiry_reminded_date = fields.Date(
        groups="hr.group_hr_user", copy=False,
        help="ID expiry date for which the automatic reminder was sent.")
    passport_expiry_reminded_date = fields.Date(
        groups="hr.group_hr_user", copy=False,
        help="Passport expiry date for which the automatic reminder was sent.")

    def _send_expiry_reminder(self, template_xmlid):
        """Queue the expiry reminder mail for each employee that has an
        email address. Returns the employees a mail was queued for."""
        template = self.env.ref(template_xmlid, raise_if_not_found=False)
        sent = self.browse()
        if not template:
            return sent
        for employee in self:
            if employee.work_email or employee.private_email:
                template.sudo().send_mail(employee.id)
                sent |= employee
        return sent

    def expiry_mail_reminder(self):
        """Cron: send ID and passport expiry reminders.

        A reminder is due once the expiry date is within the configured lead
        time (and not past). It is sent once per expiry date, so a delayed
        cron still sends it and a renewed document gets a new reminder."""
        today = fields.Date.context_today(self)
        params = self.env['ir.config_parameter'].sudo()
        id_days = params.get_int('hr_employee_updation.id_expiry_days', 14)
        passport_days = params.get_int(
            'hr_employee_updation.passport_expiry_days', 180)
        employees = self.sudo().search([
            '|', ('id_expiry_date', '!=', False),
            ('passport_expiration_date', '!=', False)])
        for employee in employees:
            expiry = employee.id_expiry_date
            if (expiry and expiry - timedelta(days=id_days) <= today <= expiry
                    and employee.id_expiry_reminded_date != expiry):
                if employee._send_expiry_reminder(
                        'hr_employee_updation.mail_template_id_expiry_reminder'):
                    employee.id_expiry_reminded_date = expiry
            expiry = employee.passport_expiration_date
            if (expiry and expiry - timedelta(days=passport_days) <= today <= expiry
                    and employee.passport_expiry_reminded_date != expiry):
                if employee._send_expiry_reminder(
                        'hr_employee_updation.mail_template_passport_expiry_reminder'):
                    employee.passport_expiry_reminded_date = expiry

    def action_send_manual_reminder_id(self):
        """Manually send ID expiry notification to the employee."""
        self.filtered('id_expiry_date')._send_expiry_reminder(
            'hr_employee_updation.mail_template_id_expiry_reminder')
        return True

    def action_send_manual_reminder_pass(self):
        """Manually send Passport expiry notification to the employee."""
        self.filtered('passport_expiration_date')._send_expiry_reminder(
            'hr_employee_updation.mail_template_passport_expiry_reminder')
        return True
