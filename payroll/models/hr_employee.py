# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import fields, models


class HrEmployee(models.Model):
    _inherit = "hr.employee"
    _description = "Employee"

    slip_ids = fields.One2many(
        "hr.payslip", "employee_id", string="Payslips", readonly=True
    )
    payslip_count = fields.Integer(
        compute="_compute_payslip_count",
        groups="payroll.group_payroll_user",
    )
    payroll_structure_id = fields.Many2one(
        "hr.payroll.structure",
        string="Default Salary Structure",
        groups="hr.group_hr_user",
        help="Structure given to the new contracts of this employee. Set it "
        "only if this employee needs a different structure than the company "
        "default; leave empty otherwise. Changing it does not modify the "
        "Salary Structure of the existing contracts.",
    )

    # The contract data lives in hr.version since Odoo 19; expose the payroll
    # fields on the employee like the core does for wage or structure_type_id.
    struct_id = fields.Many2one(
        readonly=False,
        related="version_id.struct_id",
        inherited=True,
        groups="hr.group_hr_user",
    )
    schedule_pay = fields.Selection(
        readonly=False,
        related="version_id.schedule_pay",
        inherited=True,
        groups="hr.group_hr_user",
    )

    def _compute_payslip_count(self):
        for employee in self:
            employee.payslip_count = len(employee.slip_ids)
