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
#    This program is distributed in the hope it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU LESSER GENERAL PUBLIC LICENSE (LGPL v3) for more details.
#
#############################################################################
from datetime import datetime, timedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError


class AttendanceRegular(models.Model):
    """Model to record regularization attendance"""
    _name = 'attendance.regular'
    _rec_name = 'employee_id'
    _rec_names_search = ('employee_id',)
    _description = 'Attendance Regularization'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    def _default_employee_id(self):
        """Get the ID of the currently logged-in employee"""
        return self.env.user.employee_id.id or self.env['hr.employee'].search([
            ('user_id', '=', self.env.uid),
        ], limit=1).id

    reg_category = fields.Many2one(
        'reg.categories',
        string='Regularization Category',
        required=True,
        help='Choose the category of attendance regularization',
    )
    from_date = fields.Datetime(
        required=True,
        help='Start Date',
    )
    to_date = fields.Datetime(
        required=True,
        help='End Date',
    )
    reg_reason = fields.Text(
        string='Reason',
        required=True,
        help='Reason for the attendance regularization',
    )
    employee_id = fields.Many2one(
        'hr.employee',
        default=lambda self: self._default_employee_id(),
        required=True,
        help='Employee',
    )
    state = fields.Selection(
        [
            ('draft', 'Draft'),
            ('requested', 'Requested'),
            ('reject', 'Rejected'),
            ('approved', 'Approved'),
        ],
        default='draft',
        copy=False,
        tracking=True,
        help='Status of record',
    )

    @api.constrains('employee_id')
    def _check_employee_id(self):
        """Validate that non-manager users can only submit regularization requests for themselves."""
        is_manager = self.env.is_superuser() or self.env.user.has_group('hr_attendance.group_hr_attendance_manager')
        for rec in self:
            if not is_manager:
                user_employee = self.env.user.employee_id or self.env['hr.employee'].search([
                    ('user_id', '=', self.env.uid),
                ], limit=1)
                if not user_employee or rec.employee_id != user_employee:
                    raise ValidationError(self.env._("You can only submit attendance regularization requests for yourself."))

    @api.constrains('from_date', 'to_date')
    def _check_dates(self):
        """Ensure that To Date is greater than or equal to From Date."""
        for rec in self:
            if rec.from_date and rec.to_date and rec.from_date > rec.to_date:
                raise ValidationError(self.env._('"To Date" must be greater than or equal to "From Date".'))

    def _is_regularization_manager(self):
        return self.env.su or self.env.user.has_group(
            'hr_attendance.group_hr_attendance_manager')

    def _check_regularization_manager(self):
        """Server-side guard: view ``groups`` only hide buttons."""
        if not self._is_regularization_manager():
            raise AccessError(_("Only Attendance managers can approve or reject regularization requests."))

    def write(self, vals):
        if not self._is_regularization_manager():
            if 'state' in vals or any(rec.state != 'draft' for rec in self):
                raise AccessError(_("Only draft regularization requests can be modified."))
        return super().write(vals)

    def action_submit(self):
        """Change state to 'requested' upon submission"""
        self.check_access('write')
        if any(rec.state != 'draft' for rec in self):
            raise UserError(_("Only draft requests can be submitted."))
        self.sudo().write({'state': 'requested'})

    def _get_attendance_intervals(self):
        """One (check_in, check_out) pair per day: a request spanning several
        days must not become a single multi-day attendance."""
        self.ensure_one()
        start, end = self.from_date, self.to_date
        # Same day, or one overnight shift (e.g. 22:00 -> 06:00): one attendance.
        if start.date() == end.date() or end - start <= timedelta(hours=24):
            return [(start, end)]
        intervals = []
        day = start.date()
        while day <= end.date():
            check_in = datetime.combine(day, start.time())
            check_out = datetime.combine(day, end.time())
            if check_out <= check_in:
                raise UserError(_("For multi-day requests the end time must be later than the start time on each day."))
            intervals.append((check_in, check_out))
            day += timedelta(days=1)
        return intervals

    def action_approve(self):
        """Approve the attendance regularization and create hr.attendance records"""
        self._check_regularization_manager()
        for rec in self:
            if rec.state != 'requested':
                raise UserError(_("Only submitted requests can be approved."))
            if rec.employee_id.user_id == self.env.user and not self.env.su:
                raise AccessError(_("You cannot approve your own regularization request."))
            self.env['hr.attendance'].sudo().create([{
                'check_in': check_in,
                'check_out': check_out,
                'employee_id': rec.employee_id.id,
                'regularization': True,
                # Already approved by a manager here: don't leave it in the
                # v20 attendance validation queue as a draft.
                'state': 'validated',
            } for check_in, check_out in rec._get_attendance_intervals()])
            rec.state = 'approved'

    def action_reject(self):
        """Reject the attendance regularization"""
        self._check_regularization_manager()
        self.write({'state': 'reject'})
