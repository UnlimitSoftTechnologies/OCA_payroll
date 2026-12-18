# Part of Odoo. See LICENSE file for full copyright and licensing details.

from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class HrPayslipRun(models.Model):
    _name = "hr.payslip.run"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _description = "Payslip Batches"
    _order = "id desc"

    name = fields.Char(required=True, readonly=True)
    slip_ids = fields.One2many(
        "hr.payslip",
        "payslip_run_id",
        string="Payslips",
        readonly=True,
    )
    state = fields.Selection(
        [("draft", "Draft"), ("close", "Close")],
        string="Status",
        index=True,
        readonly=True,
        copy=False,
        tracking=1,
        default="draft",
    )
    company_id = fields.Many2one(
        "res.company",
        string="Company",
        required=True,
        copy=False,
        default=lambda self: self.env.company,
    )
    date_start = fields.Date(
        string="Date From",
        required=True,
        default=lambda self: fields.Date.today().replace(day=1),
    )
    date_end = fields.Date(
        string="Date To",
        required=True,
        default=lambda self: fields.Date.today().replace(day=1)
        + relativedelta(months=+1, day=1, days=-1),
    )
    credit_note = fields.Boolean(
        help="If its checked, indicates that all payslips generated from here "
        "are refund payslips.",
    )
    slip_count = fields.Integer(
        compute="_compute_slip_count", string="Number of Payslips"
    )
    struct_id = fields.Many2one(
        "hr.payroll.structure",
        string="Structure",
        help="Defines the rules that have to be applied to this payslip batch, "
        "accordingly to the contract chosen. If you let empty the field "
        "contract, this field isn't mandatory anymore and thus the rules "
        "applied will be all the rules set on the structure of all contracts "
        "of the employee valid for the chosen period",
    )

    currency_id = fields.Many2one(related="company_id.currency_id")
    total_gross = fields.Monetary(
        compute="_compute_totals", help="Gross wage of all the payslips of the batch."
    )
    total_deductions = fields.Monetary(
        compute="_compute_totals", help="Deductions of all the payslips of the batch."
    )
    total_net = fields.Monetary(
        compute="_compute_totals",
        help="What will be paid to all the employees of the batch.",
    )

    # Search box of the payslips shown in the form: the list of an x2many field has
    # no search view, so the visible payslips are computed from these two fields.
    slip_search = fields.Char(
        string="Search", store=False, help="Employee name, ID card or payslip number."
    )
    slip_filter = fields.Selection(
        [
            ("all", "All"),
            ("draft", "Draft"),
            ("verify", "Waiting"),
            ("done", "Done"),
            ("unpaid", "Done, not paid"),
            ("paid", "Paid"),
            ("cancel", "Rejected"),
        ],
        string="Show",
        default="all",
        store=False,
    )
    visible_slip_ids = fields.Many2many(
        "hr.payslip", compute="_compute_visible_slip_ids", string="Payslips"
    )
    employee_count = fields.Integer(
        compute="_compute_slips_to_process",
        help="Number of employees with a payslip in the batch (rejected ones excluded).",
    )
    slips_to_confirm_count = fields.Integer(compute="_compute_slips_to_process")
    slips_to_pay_count = fields.Integer(compute="_compute_slips_to_process")
    total_paid = fields.Monetary(
        compute="_compute_totals", help="Net wage of the payslips already paid."
    )

    @api.depends("slip_ids", "slip_search", "slip_filter")
    def _compute_visible_slip_ids(self):
        filter_domains = {
            "draft": [("state", "=", "draft")],
            "verify": [("state", "=", "verify")],
            "done": [("state", "=", "done")],
            "unpaid": [("state", "=", "done"), ("paid", "=", False)],
            "paid": [("paid", "=", True)],
            "cancel": [("state", "=", "cancel")],
        }
        for run in self:
            # in an onchange the record is a "new" one and its id is not a real id
            run_id = run._origin.id
            if not run_id:
                run.visible_slip_ids = run.slip_ids
                continue
            domain = [("payslip_run_id", "=", run_id)]
            domain += filter_domains.get(run.slip_filter, [])
            text = (run.slip_search or "").strip()
            if text:
                domain += [
                    "|",
                    "|",
                    ("employee_id.name", "ilike", text),
                    ("employee_id.identification_id", "ilike", text),
                    ("number", "ilike", text),
                ]
            run.visible_slip_ids = self.env["hr.payslip"].search(domain)

    @api.depends("slip_ids.state", "slip_ids.paid")
    def _compute_slips_to_process(self):
        for run in self:
            run.employee_count = len(
                run.slip_ids.filtered(lambda slip: slip.state != "cancel").employee_id
            )
            run.slips_to_confirm_count = len(
                run.slip_ids.filtered(lambda slip: slip.state in ("draft", "verify"))
            )
            run.slips_to_pay_count = len(
                run.slip_ids.filtered(lambda slip: slip.state == "done" and not slip.paid)
            )

    @api.depends("slip_ids.state", "slip_ids.net_wage", "slip_ids.paid")
    def _compute_totals(self):
        for run in self:
            slips = run.slip_ids.filtered(lambda slip: slip.state != "cancel")
            run.total_gross = sum(slips.mapped("gross_wage"))
            run.total_deductions = sum(slips.mapped("total_deductions"))
            run.total_net = sum(slips.mapped("net_wage"))
            run.total_paid = sum(slips.filtered("paid").mapped("net_wage"))

    def action_recompute_payslips(self):
        """Compute again all the payslips of the batch that are not confirmed."""
        self.ensure_one()
        slips = self.slip_ids.filtered(lambda slip: slip.state in ("draft", "verify"))
        if not slips:
            raise UserError(_("There are no payslips to compute in this batch."))
        slips.compute_sheet()
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Payslips computed"),
                "message": _("%(count)s payslip(s) computed.", count=len(slips)),
                "type": "success",
                "next": {"type": "ir.actions.client", "tag": "soft_reload"},
            },
        }

    def _notify(self, message, next_action=None):
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Payslip batch"),
                "message": message,
                "type": "success",
                "next": {"type": "ir.actions.client", "tag": "soft_reload"},
            },
        }

    def action_confirm_payslips(self):
        """Confirm all the payslips of the batch that are not confirmed yet."""
        self.ensure_one()
        slips = self.slip_ids.filtered(lambda slip: slip.state in ("draft", "verify"))
        if not slips:
            raise UserError(_("There are no payslips to confirm in this batch."))
        slips.action_payslip_done()
        return self._notify(_("%(count)s payslip(s) confirmed.", count=len(slips)))

    def action_pay_payslips(self):
        """Register as paid all the confirmed payslips of the batch."""
        self.ensure_one()
        pending = self.slip_ids.filtered(lambda slip: slip.state in ("draft", "verify"))
        if pending:
            raise UserError(
                _(
                    "%(count)s payslip(s) of the batch are not confirmed yet. "
                    "Confirm them before paying.",
                    count=len(pending),
                )
            )
        slips = self.slip_ids.filtered(lambda slip: slip.state == "done" and not slip.paid)
        if not slips:
            raise UserError(_("There are no confirmed payslips left to pay."))
        slips.write({"paid": True})
        return self._notify(
            _(
                "%(count)s payslip(s) paid, for a total of %(amount)s.",
                count=len(slips),
                amount=self.currency_id.format(sum(slips.mapped("net_wage"))),
            )
        )

    @api.depends("slip_ids")
    def _compute_slip_count(self):
        for payslip_run in self:
            payslip_run.slip_count = len(payslip_run.slip_ids)

    def action_open_payslips(self):
        self.ensure_one()
        action = self.env["ir.actions.actions"]._for_xml_id("payroll.hr_payslip_action")
        action["name"] = _("Payslips: %s", self.name)
        # The batch is a facet of the search bar (not a fixed domain), so it is
        # visible and the user can combine it with filters and groupings.
        action["context"] = {
            "default_payslip_run_id": self.id,
            "search_default_payslip_run_id": self.id,
        }
        return action

    def draft_payslip_run(self):
        return self.write({"state": "draft"})

    def close_payslip_run(self):
        return self.write({"state": "close"})
