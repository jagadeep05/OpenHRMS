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
from odoo import models, fields


class PropertyReturnReason(models.TransientModel):
    """
        Hr custody contract refuse wizard.
    """
    _name = 'property.return.reason'
    _description = 'Property Return Reason'

    def action_send_reason(self):
        """The function used to send
        rejection reason for the associated record."""
        custody = self.env['hr.custody'].browse(
            self.env.context.get('reject_id')).exists()
        if not custody:
            return
        custody._check_custody_manager()
        if self.env.context.get('renew'):
            # Refusing a renewal must not hide a property the employee still
            # holds: the custody stays approved with the original return date.
            custody.write({
                'state': 'approved',
                'is_renew_reject': True,
                'renew_rejected_reason': self.reason,
                'renew_date': False,
                'is_renew_return_date': False,
            })
        else:
            custody.write({'state': 'rejected',
                           'rejected_reason': self.reason})

    reason = fields.Text(string="Reason", help="Add the reason")
