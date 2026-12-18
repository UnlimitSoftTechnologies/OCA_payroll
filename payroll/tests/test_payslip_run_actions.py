# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo.exceptions import UserError
from odoo.fields import Date
from odoo.tests import Form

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

    def test_batch_payslips_have_the_other_inputs(self):
        """The inputs of the rules are there as soon as the batch generates the
        payslips, without having to refetch the data of every payslip."""
        expected_any = False
        for slip in self.run.slip_ids:
            expected = set(slip._get_salary_rules().input_ids.mapped("code"))
            expected_any = expected_any or bool(expected)
            self.assertEqual(set(slip.input_line_ids.mapped("code")), expected)
        self.assertTrue(expected_any, "The test needs a structure with inputs")

    def test_search_the_payslips_of_the_batch(self):
        run = self.run
        self.assertEqual(len(run.visible_slip_ids), 2)
        run.slip_search = self.richard_emp.name[:4]
        self.assertEqual(run.visible_slip_ids.employee_id, self.richard_emp)
        run.slip_search = "no employee has this name"
        self.assertFalse(run.visible_slip_ids)
        run.slip_search = False
        run.slip_filter = "done"
        self.assertFalse(run.visible_slip_ids)
        run.action_confirm_payslips()
        run.slip_filter = "done"
        self.assertEqual(len(run.visible_slip_ids), 2)
        run.slip_filter = "unpaid"
        self.assertEqual(len(run.visible_slip_ids), 2)
        run.action_pay_payslips()
        run.slip_filter = "unpaid"
        self.assertFalse(run.visible_slip_ids)
        run.slip_filter = "paid"
        self.assertEqual(len(run.visible_slip_ids), 2)

    def test_search_box_of_the_form(self):
        with Form(self.run) as form:
            self.assertEqual(len(form.visible_slip_ids), 2)
            form.slip_search = self.richard_emp.name[:4]
            self.assertEqual(len(form.visible_slip_ids), 1)
            form.slip_search = ""
            form.slip_filter = "paid"
            self.assertEqual(len(form.visible_slip_ids), 0)

    def test_open_payslips_of_the_batch(self):
        action = self.run.action_open_payslips()
        self.assertEqual(action["context"]["search_default_payslip_run_id"], self.run.id)
        slips = self.env["hr.payslip"].search(
            [("payslip_run_id", "=", self.run.id)], order="id"
        )
        self.assertEqual(slips.department_id, slips.employee_id.department_id)
        self.assertEqual(len(slips), 2)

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
