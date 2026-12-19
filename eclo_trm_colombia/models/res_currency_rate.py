# Copyright 2026 Eclosion IT
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
from odoo import fields, models

from .res_company import CTX_TRM_WRITE, TRM_PROVIDER_SELECTION

# Any change to one of these fields changes the value of the rate.
RATE_VALUE_FIELDS = ("rate", "company_rate", "inverse_company_rate")


class ResCurrencyRate(models.Model):
    _inherit = "res.currency.rate"

    trm_source = fields.Selection(
        selection=TRM_PROVIDER_SELECTION,
        string="TRM Source",
        readonly=True,
        copy=False,
        help="Service that provided this rate. Empty when the rate was typed or imported by "
        "hand: such rates are never replaced by the automatic update unless "
        "'Overwrite Manual Rates' is enabled.",
    )

    def write(self, vals):
        # A rate edited by hand stops being an automatic rate, so the next update keeps it.
        if (
            not self.env.context.get(CTX_TRM_WRITE)
            and "trm_source" not in vals
            and any(field in vals for field in RATE_VALUE_FIELDS)
        ):
            vals = dict(vals, trm_source=False)
        return super().write(vals)
