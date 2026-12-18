from odoo import fields, models


class HrEmployee(models.Model):
    _inherit = "hr.employee"

    analytic_account_id = fields.Many2one(
        readonly=False,
        related="version_id.analytic_account_id",
        inherited=True,
        groups="hr.group_hr_user",
    )
    journal_id = fields.Many2one(
        readonly=False,
        related="version_id.journal_id",
        inherited=True,
        groups="hr.group_hr_user",
    )
