# Copyright (C) 2021 Nimarosa (Nicolas Rodriguez) (<nicolasrsande@gmail.com>).
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

{
    "name": "Payroll Public Holidays",
    "version": "20.0.0.0.0",
    "category": "Payroll",
    "website": "https://github.com/OCA/payroll",
    "summary": "Integration between payroll and hr_public_holidays",
    "license": "AGPL-3",
    "author": "Nimarosa, Odoo Community Association (OCA)",
    "depends": ["payroll", "hr_holidays", "calendar_public_holiday"],
    "data": [],
    # Not installable in Odoo 20: the "calendar_public_holiday" dependency is not
    # available and the public holidays are now global resource.calendar.leaves,
    # which payroll already reports as leave days in the worked days lines.
    "installable": False,
    "maintainers": ["nimarosa"],
}
