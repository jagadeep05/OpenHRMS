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
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestHrLawsuit(TransactionCase):

    def setUp(self):
        super().setUp()
        self.case = self.env['hr.lawsuit'].create({
            'party1_id': self.env.company.id,
            'party2': 'other',
            'other_name': 'Opposing party',
        })

    def test_01_state_flow(self):
        self.assertEqual(self.case.state, 'draft')
        with self.assertRaises(UserError):
            self.case.action_won()          # can't win a draft case
        self.case.action_process()
        self.case.action_won()
        self.assertEqual(self.case.state, 'won')
        with self.assertRaises(UserError):
            self.case.action_cancel()       # closed cases stay closed
        self.case.action_reset_to_draft()
        self.assertEqual(self.case.state, 'draft')
