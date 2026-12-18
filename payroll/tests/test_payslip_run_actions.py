# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo.exceptions import UserError
from odoo.fields import Date

from .common import TestPayslipBase


class TestPayslipRunActions(TestPayslipBase):
    def setUp(self):
        super().setUp()
        self.run = self.env["hr.payslip.run"].create(
            {
                "name": "Batch",
                "date_start": Date.today().replace(day=1),
                "date_end": Date.today(),
            }
        )
        wizard = self.env["hr.payslip.employees"].with_context(
            active_id=self.run.id, active_model="hr.payslip.run"
        )
        wizard.create(
            {"employee_ids": [(6, 0, (self.richard_emp | self.sally).ids)]}
        ).compute_sheet()

    def test_employee_count(self):
        self.assertEqual(self.run.employee_count, 2)
        self.run.slip_ids[:1].write({"state": "cancel"})
        self.assertEqual(self.run.employee_count, 1)

    def test_pay_needs_confirmed_payslips(self):
        self.assertTrue(self.run.slips_to_confirm_count)
        self.assertFalse(self.run.slips_to_pay_count)
        with self.assertRaises(UserError):
            self.run.action_pay_payslips()

    def test_confirm_all_then_pay_all(self):
        slips = self.run.slip_ids
        self.assertEqual(len(slips), 2)
        self.run.action_confirm_payslips()
        self.assertEqual(set(slips.mapped("state")), {"done"})
        self.assertFalse(self.run.slips_to_confirm_count)
        self.assertEqual(self.run.slips_to_pay_count, 2)
        self.assertFalse(self.run.total_paid)
        with self.assertRaises(UserError):
            self.run.action_confirm_payslips()

        self.run.action_pay_payslips()
        self.assertTrue(all(slips.mapped("paid")))
        self.assertFalse(self.run.slips_to_pay_count)
        self.assertAlmostEqual(self.run.total_paid, self.run.total_net)
        with self.assertRaises(UserError):
            self.run.action_pay_payslips()
