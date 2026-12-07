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
from odoo.exceptions import UserError, ValidationError


class PropertyReturnDate(models.TransientModel):
    """Hr custody contract renewal wizard"""
    _name = 'property.return.date'
    _description = 'Property Return Date'

    returned_date = fields.Date(string='Renewal Date', required=True,
                                help='Add the Return date')

    @api.constrains('returned_date')
    def validate_return_date(self):
        """The function used to validate the return date"""
        custody_id = self.env.context.get('custody_id')
        if custody_id:
            custody_obj = self.env['hr.custody'].browse(custody_id)
            if custody_obj and custody_obj.date_request:
                if self.returned_date <= custody_obj.date_request:
                    raise ValidationError('Please give a valid renewal date.')

    def action_proceed(self):
        """The function used to proceed
        with the renewal process for the associated custody."""
        custody_obj = self.env['hr.custody'].browse(
            self.env.context.get('custody_id')).exists()
        if not custody_obj:
            return
        # Requesting a renewal is allowed on custodies the user can edit;
        # the state change itself is done with sudo after that check.
        custody_obj.check_access('write')
        if custody_obj.state != 'approved':
            raise UserError(_("Only approved custodies can be renewed."))
        custody_obj.sudo().write({'is_renew_return_date': True,
                                  'renew_date': self.returned_date,
                                  'state': 'to_approve'})
