# -*- coding: utf-8 -*-
"""20.0.1.0.1: GOSI no longer hijacks the shared base salary structure.

Earlier versions put the GOSI rules into ``hr_payroll_community.structure_base``
(parent of every structure), so every employee paid GOSI. The data file is
``noupdate``, so existing databases are fixed here: the base structure gets its
original rules back, and the GOSI rules get eligibility conditions and the
new computation. The new Saudi structure and hazard rule are created by the
data file on upgrade.
"""
from lxml import etree

from odoo import SUPERUSER_ID, api
from odoo.tools import file_open


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    base = env.ref('hr_payroll_community.structure_base', raise_if_not_found=False)
    gosi_rules = env['hr.salary.rule']
    for xmlid in ('saudi_gosi.hr_rule_gosi', 'saudi_gosi.hr_rule_gosi_comp'):
        gosi_rules |= env.ref(xmlid, raise_if_not_found=False) or env['hr.salary.rule']
    if base:
        base.write({
            'name': 'Base for new structures',
            'rule_ids': [(3, rule.id) for rule in gosi_rules],
        })
    # Re-apply the rule definitions from the (noupdate) data file.
    with file_open('saudi_gosi/data/saudi_gosi_data.xml', 'rb') as data_file:
        tree = etree.parse(data_file)
    for xmlid in ('hr_rule_gosi', 'hr_rule_gosi_comp'):
        rule = env.ref('saudi_gosi.' + xmlid, raise_if_not_found=False)
        node = tree.find(".//record[@id='%s']" % xmlid)
        if not rule or node is None:
            continue
        vals = {}
        for name in ('condition_select', 'condition_python', 'amount_python_compute'):
            field = node.find("field[@name='%s']" % name)
            if field is not None:
                vals[name] = field.text
        rule.write(vals)
    overseas = env.ref('saudi_gosi.structure_1717', raise_if_not_found=False)
    if overseas:
        overseas.rule_ids -= gosi_rules
