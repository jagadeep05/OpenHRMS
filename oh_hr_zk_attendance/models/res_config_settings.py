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
from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    """ Inherited res.config.settings to add new fields """
    _inherit = 'res.config.settings'

    schedule_attendance_downloads = fields.Boolean(string="Schedule Downloads",
               config_parameter='oh_hr_zk_attendance.schedule_downloads',
                                                   default=False,
                                                   help='If Enabled we can '
                                                        'schedule attendance '
                                                        'downloading from '
                                                        'device')
    schedule_time_interval = fields.Integer(string="Schedule Time Interval",
            config_parameter='oh_hr_zk_attendance.schedule_time_interval',
                                            default=1,
                                            help='We can set Time interval '
                                                 'for the Scheduling')
    schedule_time_period = fields.Selection(
        selection=[('hours', 'Hours'), ('days', 'Days')],
        string="Schedule Time Period",
        config_parameter='oh_hr_zk_attendance.schedule_time_period',
        default='days', help='We can set Time Period for the Scheduling')

    def _get_attendance_cron(self):
        """The attendance download cron (by XML id, not by its name)."""
        return self.env.ref(
            'oh_hr_zk_attendance.ir_cron_schedule_attendance_action',
            raise_if_not_found=False) or self.env['ir.cron']

    def set_values(self):
        """Save settings and update the scheduled attendance download cron job."""
        super().set_values()
        if self.schedule_attendance_downloads:
            self._get_attendance_cron().write({
                'active': True,
                'interval_type': self.schedule_time_period,
                'interval_number': self.schedule_time_interval,
                'nextcall': fields.Datetime.now() + timedelta(
                    hours=self.schedule_time_interval) if
                self.schedule_time_period == 'hours' else
                fields.Datetime.now() + timedelta(
                    days=self.schedule_time_interval),
            })
        else:
            self._get_attendance_cron().write({
                'active': False
            })
