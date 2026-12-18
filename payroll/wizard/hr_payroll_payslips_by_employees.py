from odoo import _, api, fields, models
from odoo.exceptions import UserError


class HrPayslipEmployees(models.TransientModel):
    _name = "hr.payslip.employees"
    _description = "Generate payslips for all selected employees"

    employee_ids = fields.Many2many(
        "hr.employee", "hr_employee_group_rel", "payslip_id", "employee_id", "Employees"
    )

    @api.model
    def _employees_in_batch(self, run):
        """Employees that already have a payslip in the batch (rejected ones do
        not count: they can be generated again)."""
        return run.slip_ids.filtered(lambda slip: slip.state != "cancel").employee_id

    @api.model
    def default_get(self, fields_list):
        """Propose the employees of the payslip batch.

        Employees with a contract running during the period of the batch, in the
        company of the batch and, when the batch has a salary structure, with
        that structure. Employees that already have a payslip in the batch are not
        proposed. The user can still add or remove employees.
        """
        res = super().default_get(fields_list)
        run_id = self.env.context.get("active_id")
        if (
            "employee_ids" in fields_list
            and run_id
            and self.env.context.get("active_model", "hr.payslip.run")
            == "hr.payslip.run"
        ):
            run = self.env["hr.payslip.run"].browse(run_id).exists()
            if run:
                domain = [
                    ("employee_id", "!=", False),
                    ("employee_id.active", "=", True),
                    ("employee_id.company_id", "=", run.company_id.id),
                    ("contract_date_start", "!=", False),
                    ("contract_date_start", "<=", run.date_end),
                    "|",
                    ("contract_date_end", "=", False),
                    ("contract_date_end", ">=", run.date_start),
                ]
                if run.struct_id:
                    domain.append(("struct_id", "=", run.struct_id.id))
                versions = self.env["hr.version"].search(domain)
                employees = versions.employee_id - self._employees_in_batch(run)
                res["employee_ids"] = [(6, 0, employees.ids)]
        return res

    def compute_sheet(self):
        payslips = self.env["hr.payslip"]
        [data] = self.read()
        active_id = self.env.context.get("active_id")
        if active_id:
            [run_data] = (
                self.env["hr.payslip.run"]
                .browse(active_id)
                .read(["date_start", "date_end", "credit_note", "struct_id"])
            )
        from_date = run_data.get("date_start")
        to_date = run_data.get("date_end")
        struct_id = run_data.get("struct_id")
        if not data["employee_ids"]:
            raise UserError(_("You must select employee(s) to generate payslip(s)."))
        run = self.env["hr.payslip.run"].browse(active_id)
        # Never duplicate the payslip of an employee that is already in the batch
        employees = self.env["hr.employee"].browse(
            data["employee_ids"]
        ) - self._employees_in_batch(run)
        if not employees:
            raise UserError(
                _("All the selected employees already have a payslip in this batch.")
            )
        for employee in employees:
            slip_data = self.env["hr.payslip"].get_payslip_vals(
                from_date, to_date, employee.id, contract_id=False, struct_id=struct_id
            )
            res = {
                "employee_id": employee.id,
                "name": slip_data["value"].get("name"),
                "struct_id": slip_data["value"].get("struct_id"),
                "contract_id": slip_data["value"].get("contract_id"),
                "payslip_run_id": active_id,
                "input_line_ids": [
                    (0, 0, x) for x in slip_data["value"].get("input_line_ids")
                ],
                "worked_days_line_ids": [
                    (0, 0, x) for x in slip_data["value"].get("worked_days_line_ids")
                ],
                "date_from": from_date,
                "date_to": to_date,
                "credit_note": run_data.get("credit_note"),
                "company_id": employee.company_id.id,
            }
            payslips += self.env["hr.payslip"].create(res)
        payslips._compute_name()
        payslips.compute_sheet()
        return {"type": "ir.actions.act_window_close"}
