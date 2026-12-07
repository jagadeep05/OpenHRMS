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
from odoo import fields, http
from odoo.addons.portal.controllers.portal import CustomerPortal, \
    pager as portal_pager
from odoo.exceptions import AccessError, UserError
from odoo.http import request


class UserPortal(CustomerPortal):
    """Creates the class Customer Portal to manage the controllers related to
    this module"""

    def _prepare_portal_counter_values(self, counter):
        """Prepare portal counter values for verification requests assigned to
        the logged-in partner agency."""
        if counter == 'verification_count':
            partner = request.env.user.partner_id
            return 'employee.verification', [('state', '=', 'assign'), ('agency_id', '=', partner.id)], 'sudo'
        return super()._prepare_portal_counter_values(counter)

    @http.route(['/my/records', '/my/records/page/<int:page>'], type='http',
                auth="user", website=True)
    def portal_my_records(self, page=1, date_begin=None, date_end=None,
                          sortby=None):
        """Method portal_my_records to return the employee verification records
        assigned for the current agency"""
        partner = request.env.user.partner_id
        domain = [('state', '=', 'assign'), ('agency_id', '=', partner.id)]
        Verification = request.env['employee.verification'].sudo()
        verification_count = Verification.search_count(domain)
        pager = portal_pager(
            url="/my/records",
            url_args={'date_begin': date_begin, 'date_end': date_end,
                      'sortby': sortby},
            total=verification_count,
            page=page,
            step=self._items_per_page)
        employee_records = Verification.search(
            domain, limit=self._items_per_page, offset=pager['offset'])
        values = {
            'date': date_begin,
            'records': employee_records.sudo(),
            'page_name': 'employee',
            'pager': pager,
            'default_url': '/my/records',
            'sortby': sortby,
        }
        return request.render("employee_background.portal_my_records", values)

    def _get_agency_verification(self, verification_id):
        """Return the verification only if it is assigned to the logged-in
        agency and still waiting for its report; otherwise an empty record.
        Records are read with sudo (agencies are portal users), so this
        ownership check is the only access control and must not be skipped."""
        Verification = request.env['employee.verification'].sudo()
        try:
            verification = Verification.browse(int(verification_id)).exists()
        except (TypeError, ValueError):
            return Verification
        partner = request.env.user.partner_id.commercial_partner_id
        if (not verification or verification.state != 'assign'
                or verification.agency_id.commercial_partner_id != partner):
            return Verification
        return verification

    @http.route(['/my/details/<int:order>'], type='http', auth="user",
                website=True)
    def portal_record_page(self, order=None):
        """Method portal_record_page to return the current employee
        verification record"""
        data = self._get_agency_verification(order)
        if not data:
            return request.redirect('/my')
        values = {
            'page_name': 'employee_details',
            'records': data,
            'submit_url': '/my/verification/submit',
        }
        return request.render("employee_background.portal_record_page", values)

    @http.route(['/my/verification/submit', '/my/records/submit'],
                type='http', auth="user", website=True, methods=['POST'])
    def portal_order_report(self, **kw):
        """Method portal_order_report to process agency submission when the
        background verification has been completed for the employee candidate."""
        employee = self._get_agency_verification(kw.get('employee_token'))
        if not employee:
            raise AccessError(request.env._("You are not allowed to submit this verification."))
        if kw.get('description') or kw.get('attachment', False):
            if kw.get('description'):
                employee.description_by_agency = kw['description']
            if kw.get('attachment', False):
                attachments = request.env['ir.attachment']
                name = kw.get('attachment').filename
                file = kw.get('attachment')
                attachment = file.read()
                attachment_id = attachments.sudo().create({
                    'name': name,
                    'type': 'binary',
                    'raw': attachment,
                    'res_model': 'employee.verification',
                    'res_id': employee.id,
                })
                employee.agency_attachment_ids = [
                    fields.Command.link(attachment_id.id)]
            employee.state = 'submit'
            # Revoke the agency's download links to the candidate's resumes.
            employee.resume_ids.sudo().write({'access_token': False})
            values = {
                'page_name': 'employee_submit',
            }
            return request.render("employee_background.portal_record_completed",
                                  values)
        raise UserError(
            request.env._("You need to enter a description or attach a file before submitting."))
