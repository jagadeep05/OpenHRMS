# -*- coding: utf-8 -*-
"""Attach the LO rule to the BASE structure on existing databases.

On install the data file does it; on update the BASE structure's xmlid is
``noupdate`` (owned by hr_payroll_community), so the data file can't."""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    structure = env.ref('hr_payroll_community.structure_base', raise_if_not_found=False)
    rule = env.ref('ohrms_loan.hr_rule_loan', raise_if_not_found=False)
    if structure and rule and rule not in structure.rule_ids:
        structure.rule_ids = [(4, rule.id)]
