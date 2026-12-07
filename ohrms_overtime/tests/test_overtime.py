# -*- coding: utf-8 -*-
from datetime import datetime, timedelta

from odoo import fields
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestOvertime(TransactionCase):
    """Comp-time allocation and payslip lifecycle of overtime requests."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.employee = cls.env['hr.employee'].create({'name': 'OT Employee'})
        cls.employee.version_id.write({'wage': 3000.0, 'over_hour': 20.0})
        cls.comp_type = cls.env['hr.work.entry.type'].create({
            'name': 'Comp Off (test)',
            'code': 'OT_COMP_TEST',
            'requires_allocation': True,
            'request_unit': 'hour',
        })
        cls.type_leave = cls.env['overtime.type'].create({
            'name': 'OT as leave (test)',
            'type': 'leave',
            'duration_type': 'hours',
            'leave_type_id': cls.comp_type.id,
        })
        cls.type_cash = cls.env['overtime.type'].create({
            'name': 'OT as cash (test)',
            'type': 'cash',
            'duration_type': 'hours',
        })
        cls.start = datetime.combine(
            fields.Date.context_today(cls.env.user) - timedelta(days=3),
            datetime.min.time()).replace(hour=18)

    def _overtime(self, ot_type, day_offset=0):
        start = self.start + timedelta(days=day_offset)
        return self.env['hr.overtime'].create({
            'employee_id': self.employee.id,
            'overtime_type_id': ot_type.id,
            'type': ot_type.type,
            'duration_type': 'hours',
            'date_from': start,
            'date_to': start + timedelta(hours=2),
        })

    def test_01_comp_time_allocation_is_usable(self):
        overtime = self._overtime(self.type_leave)
        overtime.action_approve()
        allocation = overtime.leave_id
        self.assertTrue(allocation)
        self.assertEqual(allocation.state, 'validate',
                         "Comp time is approved together with the overtime")
        self.assertFalse(allocation.date_to,
                         "Comp time must stay usable after the overtime day")

    def test_02_release_on_payslip_cancel(self):
        overtime = self._overtime(self.type_cash, day_offset=1)
        overtime.sudo().write({'state': 'approved'})
        payslip = self.env['hr.payslip'].create({
            'employee_id': self.employee.id,
            'contract_id': self.employee.version_id.id,
            'date_from': fields.Date.context_today(self.env.user).replace(day=1),
            'date_to': fields.Date.context_today(self.env.user),
        })
        domain = payslip._get_payable_overtime_domain(self.employee, payslip.date_to)
        self.assertIn(overtime, self.env['hr.overtime'].search(domain))
        # Overtime after the payslip end is not payable yet.
        domain = payslip._get_payable_overtime_domain(
            self.employee, fields.Date.context_today(self.env.user) - timedelta(days=10))
        self.assertNotIn(overtime, self.env['hr.overtime'].search(domain))

        payslip.write({'state': 'done', 'overtime_ids': [(6, 0, overtime.ids)]})
        overtime.sudo().is_payslip_paid = True
        payslip.action_payslip_cancel()
        self.assertFalse(overtime.is_payslip_paid,
                         "Cancelling the payslip makes the overtime payable again")
