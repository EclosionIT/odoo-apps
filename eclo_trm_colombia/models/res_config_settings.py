# Copyright 2026 Eclosion IT
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

# Only accounting administrators may configure the TRM or fetch it on demand.
TRM_MANAGER_GROUP = "account.group_account_manager"


def check_trm_manager(env):
    """Raise ``AccessError`` unless the current user is an accounting administrator."""
    if not env.user.has_group(TRM_MANAGER_GROUP):
        raise AccessError(env._("Only accounting administrators can update the TRM."))


def trm_notification(env, title, message, notification_type="success", sticky=False):
    """Client action that shows a notification and keeps the current view."""
    return {
        "type": "ir.actions.client",
        "tag": "display_notification",
        "params": {
            "title": title,
            "message": message,
            "type": notification_type,
            "sticky": sticky,
            "next": {"type": "ir.actions.client", "tag": "soft_reload"},
        },
    }


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    # Rates belong to the root company, so the TRM settings live there too.
    trm_auto_update = fields.Boolean(related="company_id.root_id.trm_auto_update", readonly=False)
    trm_primary_provider = fields.Selection(
        related="company_id.root_id.trm_primary_provider", readonly=False
    )
    trm_use_fallback = fields.Boolean(
        related="company_id.root_id.trm_use_fallback", readonly=False
    )
    trm_overwrite_manual = fields.Boolean(
        related="company_id.root_id.trm_overwrite_manual", readonly=False
    )
    trm_last_update = fields.Datetime(related="company_id.root_id.trm_last_update")
    trm_last_provider = fields.Selection(related="company_id.root_id.trm_last_provider")
    trm_last_rate = fields.Float(related="company_id.root_id.trm_last_rate")
    trm_last_error = fields.Char(related="company_id.root_id.trm_last_error")
    trm_is_cop_company = fields.Boolean(
        string="Company in Colombian Pesos",
        compute="_compute_trm_is_cop_company",
        help="The TRM is only written for companies whose currency is the Colombian peso.",
    )

    @api.depends("company_id")
    def _compute_trm_is_cop_company(self):
        cop = self.env.ref("base.COP")
        for settings in self:
            settings.trm_is_cop_company = settings.company_id.root_id.currency_id == cop

    def action_trm_update_now(self):
        """Fetch today's TRM for the current (root) company and write it."""
        self.ensure_one()
        check_trm_manager(self.env)
        company = self.company_id.root_id
        if company.currency_id != self.env.ref("base.COP"):
            raise UserError(
                self.env._(
                    "The TRM is only updated for companies whose currency is the Colombian peso."
                )
            )
        # Scoped sudo: the user is an accounting administrator (checked above) and the call
        # only writes the USD rates and the TRM status fields of this company.
        result = company.sudo()._trm_update_rates()
        if not result:
            # Not a UserError: raising would roll back the error stored on the company.
            return trm_notification(
                self.env,
                self.env._("TRM not updated"),
                self.env._(
                    "No source answered. Nothing was written. Details: %(error)s",
                    error=company.trm_last_error,
                ),
                notification_type="danger",
                sticky=True,
            )
        quote, _code, summary = result
        return trm_notification(
            self.env,
            self.env._("TRM updated"),
            self.env._(
                "TRM %(value)s COP/USD valid from %(date_from)s to %(date_to)s. "
                "Rates created: %(created)s, updated: %(updated)s, unchanged: %(unchanged)s, "
                "manual rates kept: %(kept)s.",
                value=quote.value,
                date_from=quote.date_from,
                date_to=quote.date_to,
                created=summary.created,
                updated=summary.updated,
                unchanged=summary.unchanged,
                kept=summary.kept_manual,
            ),
        )
