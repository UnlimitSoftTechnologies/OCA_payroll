# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import _, api, fields, models


class HrVersion(models.Model):
    """
    Employee version (the contract data in Odoo 19+) used to configure
    the salary structure and the pay schedule.
    """

    _inherit = "hr.version"

    struct_id = fields.Many2one("hr.payroll.structure", string="Salary Structure")
    # bi-weekly: every two weeks (26 payslips a year); semi-monthly: twice a
    # month (24 payslips a year); bi-monthly: every two months.
    schedule_pay = fields.Selection(
        [
            ("monthly", "Monthly"),
            ("quarterly", "Quarterly"),
            ("semi-annually", "Semi-annually"),
            ("annually", "Annually"),
            ("weekly", "Weekly"),
            ("bi-weekly", "Bi-weekly"),
            ("semi-monthly", "Semi-monthly"),
            ("bi-monthly", "Bi-monthly"),
        ],
        string="Scheduled Pay",
        index=True,
        default="monthly",
        help="Defines the frequency of the wage payment.",
    )
    @api.model
    def _get_whitelist_fields_from_template(self):
        whitelist = super()._get_whitelist_fields_from_template()
        for field_name in ("schedule_pay", "struct_id"):
            if field_name not in whitelist:
                whitelist.append(field_name)
        return whitelist

    def get_all_structures(self):
        """
        @return: the structures linked to the given contracts, ordered by
                 hierachy (parent=False first, then first level children and
                 so on) and without duplicates
        """
        # TODO: remove, too simple and not used
        return self.struct_id.get_structure_with_parents()

    @api.model
    def _get_default_payroll_structure(self, employee):
        """Default salary structure: employee, else company."""
        return employee.payroll_structure_id or self.env.company.payroll_structure_id

    @api.model_create_multi
    def create(self, vals_list):
        # The contract is edited from the employee form (no onchange), so the
        # default structure is applied when the version is created.
        for vals in vals_list:
            if not vals.get("struct_id") and vals.get("employee_id"):
                employee = self.env["hr.employee"].browse(vals["employee_id"])
                structure = self._get_default_payroll_structure(employee)
                if structure:
                    vals["struct_id"] = structure.id
        return super().create(vals_list)

    @api.onchange("employee_id")
    def _onchange_employee_id_default_structure(self):
        """Set struct_id from the default when the employee changes."""
        for version in self:
            structure = self._get_default_payroll_structure(version.employee_id)
            if structure:
                version.struct_id = structure.id

    @api.onchange("struct_id")
    def _onchange_struct_id_default_warning(self):
        """Warn when the chosen structure differs from the default."""
        if not self.struct_id:
            return
        structure = self._get_default_payroll_structure(self.employee_id)
        if structure and structure != self.struct_id:
            return {
                "warning": {
                    "title": _("Warning: default salary structure"),
                    "message": _(
                        "Selected structure differs from the default for "
                        "this employee/company (expected: %s).",
                        structure.display_name,
                    ),
                }
            }
