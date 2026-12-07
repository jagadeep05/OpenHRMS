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
from odoo import _, api, fields, models, tools
from odoo.exceptions import AccessError


class EmployeeBroadFactor(models.Model):
    """ For calculating employees broad factor(depend on the leaves)"""
    _name = "hr.employee.broad.factor"
    _description = "Employee Broadfactor"
    _auto = False

    name = fields.Char(string="Name", help="Name for the record")
    no_of_occurrence = fields.Integer(string="No.of Occurrence",
                                      help="No.of Occurrence")
    no_of_days = fields.Integer(string="No.of Days", help="No.of days")
    broad_factor = fields.Integer(string="Broad Factor", help="Broad factor")

    def init(self):
        """Calculate broad factor that depends on employee leaves"""
        tools.drop_view_if_exists(self.env.cr, 'hr_employee_broad_factor')
        self.env.cr.execute("""
            create or replace view hr_employee_broad_factor as (
                select
                    e.id, e.name, count(h.*) as no_of_occurrence,
                    sum(h.number_of_days) as no_of_days,
                    count(h.*)*count(h.*)*sum(h.number_of_days) as broad_factor
                from hr_employee e
                    full join (select * from hr_leave where state = 'validate' 
                    and date_to <= now()::timestamp) h
                    on e.id =h.employee_id
                group by e.id
               )""")


class ReportOverdue(models.AbstractModel):
    """Report Overdue for Broadfactor."""
    _name = 'report.hrms_dashboard.report_broadfactor'
    _description = 'Employee Broad Factor Report'

    @api.model
    def _get_report_values(self, docids=None, data=None):
        """Retrieve the broad factor report values for rendering the template."""
        if not self.env.user.has_group('hr.group_hr_manager'):
            raise AccessError(_("Only HR managers can print the Bradford factor report."))
        sql = """select * from hr_employee_broad_factor"""
        self.env.cr.execute(sql)
        lines = self.env.cr.dictfetchall()
        return {
            'doc_model': 'hr.employee.broad_factor',
            'lines': lines,
            'Date': fields.Date.context_today(self),
        }
