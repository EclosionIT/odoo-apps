# Copyright 2026 Eclosion IT
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
import logging

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from ..models.res_config_settings import check_trm_manager, trm_notification
from ..services.trm_providers import (
    PROVIDER_DATOS_GOV_CO,
    TrmProviderError,
    colombia_today,
    get_provider,
)

_logger = logging.getLogger(__name__)

# About ten years per load: keeps one request batch and one transaction reasonable.
MAX_HISTORY_DAYS = 3660


class TrmHistoryWizard(models.TransientModel):
    _name = "trm.history.wizard"
    _description = "Load TRM History"

    company_id = fields.Many2one(
        "res.company",
        string="Company",
        required=True,
        default=lambda self: self.env.company.root_id,
        domain="[('parent_id', '=', False), ('id', 'in', allowed_company_ids)]",
        help="Company whose USD rates are loaded. Branches use the rates of their main company.",
    )
    date_from = fields.Date(
        string="From",
        required=True,
        default=lambda self: colombia_today().replace(day=1),
        help="First day to load.",
    )
    date_to = fields.Date(
        string="To",
        required=True,
        default=lambda self: colombia_today(),
        help="Last day to load. Cannot be later than today.",
    )
    overwrite_manual = fields.Boolean(
        string="Overwrite Manual Rates",
        compute="_compute_overwrite_manual",
        store=True,
        readonly=False,
        help="Replace USD rates typed by hand with the official TRM. Rates loaded "
        "automatically are always refreshed.",
    )

    @api.depends("company_id")
    def _compute_overwrite_manual(self):
        for wizard in self:
            wizard.overwrite_manual = wizard.company_id.trm_overwrite_manual

    @api.constrains("date_from", "date_to")
    def _check_dates(self):
        today = colombia_today()
        for wizard in self:
            if wizard.date_from > wizard.date_to:
                raise ValidationError(self.env._("The start date must be before the end date."))
            if wizard.date_to > today:
                raise ValidationError(self.env._("The TRM of a future day is not published yet."))
            if (wizard.date_to - wizard.date_from).days >= MAX_HISTORY_DAYS:
                raise ValidationError(
                    self.env._("Load at most %(days)s days at a time.", days=MAX_HISTORY_DAYS)
                )

    def action_load(self):
        """Download the TRM of every day of the range from datos.gov.co and write it."""
        self.ensure_one()
        check_trm_manager(self.env)
        company = self.company_id
        # The write below runs as superuser: only companies the user is working in are allowed.
        if company not in self.env.companies:
            raise AccessError(
                self.env._("You can only load the TRM of a company you are allowed to work in.")
            )
        if company.currency_id != self.env.ref("base.COP"):
            raise UserError(
                self.env._(
                    "The TRM is only loaded for companies whose currency is the Colombian peso."
                )
            )
        provider = get_provider(PROVIDER_DATOS_GOV_CO)
        try:
            quotes = provider.fetch_range(self.date_from, self.date_to)
        except TrmProviderError as error:
            _logger.warning(
                "TRM history %s..%s failed (company %s): %s",
                self.date_from,
                self.date_to,
                company.id,
                error,
            )
            raise UserError(
                self.env._(
                    "Could not download the TRM history: %(error)s",
                    error=company._trm_error_text(PROVIDER_DATOS_GOV_CO, error),
                )
            ) from error
        # Scoped sudo: the user is an accounting administrator (checked above) and the call
        # only writes USD rates of the selected company, inside the requested range.
        summary = company.sudo()._trm_write_rates(
            quotes,
            PROVIDER_DATOS_GOV_CO,
            start=self.date_from,
            end=self.date_to,
            overwrite_manual=self.overwrite_manual,
        )
        _logger.info(
            "TRM history %s..%s loaded for company %s: %s",
            self.date_from,
            self.date_to,
            company.id,
            summary,
        )
        days = (self.date_to - self.date_from).days + 1
        missing = days - (
            summary.created + summary.updated + summary.unchanged + summary.kept_manual
        )
        counts = {
            "created": summary.created,
            "updated": summary.updated,
            "unchanged": summary.unchanged,
            "kept": summary.kept_manual,
            "missing": missing,
        }
        if missing:
            message = self.env._(
                "Rates created: %(created)s, updated: %(updated)s, unchanged: %(unchanged)s, "
                "manual rates kept: %(kept)s. Days without a published TRM: %(missing)s.",
                **counts,
            )
        else:
            message = self.env._(
                "Rates created: %(created)s, updated: %(updated)s, unchanged: %(unchanged)s, "
                "manual rates kept: %(kept)s.",
                **counts,
            )
        notification = trm_notification(self.env, self.env._("TRM history loaded"), message)
        notification["params"]["next"] = {"type": "ir.actions.act_window_close"}
        return notification
