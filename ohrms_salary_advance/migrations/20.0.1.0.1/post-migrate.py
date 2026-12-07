# -*- coding: utf-8 -*-
"""Existing databases: attach the SAR rule to the BASE structure and give it
its "only when there is a SAR input" condition (both data records are
``noupdate``, so the data file can't change them on update)."""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    rule = env.ref('ohrms_salary_advance.hr_payslip_rule_advance', raise_if_not_found=False)
    if not rule:
        return
    if rule.condition_select == 'none':
        rule.write({
            'condition_select': 'python',
            'condition_python': 'result = bool(inputs.SAR and inputs.SAR.amount)',
        })
    structure = env.ref('hr_payroll_community.structure_base', raise_if_not_found=False)
    if structure and rule not in structure.rule_ids:
        structure.rule_ids = [(4, rule.id)]
