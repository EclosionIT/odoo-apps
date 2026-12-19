# Copyright 2026 Eclosion IT
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
import logging
import math
from dataclasses import dataclass
from datetime import date, timedelta

from odoo import api, fields, models

from ..services.trm_providers import (
    ERROR_CONNECTION,
    ERROR_NO_RATE,
    PROVIDER_DATOS_GOV_CO,
    PROVIDER_SUPERFINANCIERA,
    TrmProviderError,
    TrmQuote,
    colombia_today,
    get_provider,
)

_logger = logging.getLogger(__name__)

TRM_PROVIDER_SELECTION = [
    (PROVIDER_SUPERFINANCIERA, "Superfinanciera"),
    (PROVIDER_DATOS_GOV_CO, "datos.gov.co"),
]
# Two rates are "the same" when they differ less than this (relative): avoids rewriting a rate
# only because of float noise in the rate <-> inverse rate round trip.
RATE_REL_TOLERANCE = 1e-9
ERROR_MAX_LENGTH = 500
# Context key set while this module writes rates: any other write is a manual change.
CTX_TRM_WRITE = "trm_auto_write"
# Odoo 20 applies a rate from the day after its date (res.currency._get_rates only uses rates
# dated strictly before the conversion date). The TRM valid on day D is therefore stored on
# D - 1, like the Enterprise rate providers do, so conversions on D use it.
RATE_DATE_SHIFT = timedelta(days=1)


@dataclass
class TrmWriteSummary:
    """What happened to each day of a TRM validity period for one company."""

    created: int = 0
    updated: int = 0
    unchanged: int = 0
    kept_manual: int = 0

    def __iadd__(self, other):
        self.created += other.created
        self.updated += other.updated
        self.unchanged += other.unchanged
        self.kept_manual += other.kept_manual
        return self


class ResCompany(models.Model):
    _inherit = "res.company"

    trm_auto_update = fields.Boolean(
        string="Automatic TRM Update",
        default=True,
        help="Every day, write the official Colombian TRM as the USD rate of this company. "
        "Only applies to companies whose currency is the Colombian peso (COP).",
    )
    trm_primary_provider = fields.Selection(
        selection=TRM_PROVIDER_SELECTION,
        string="Main TRM Source",
        default=PROVIDER_SUPERFINANCIERA,
        required=True,
        help="Service queried first to get the TRM. Superfinanciera: official web service of the "
        "Superintendencia Financiera de Colombia, which certifies the TRM. datos.gov.co: Colombian "
        "open data portal, which republishes the same series.",
    )
    trm_use_fallback = fields.Boolean(
        string="Use Backup Source",
        default=True,
        help="If the main source fails (timeout, HTTP error or unexpected answer), "
        "query the other source before giving up.",
    )
    trm_overwrite_manual = fields.Boolean(
        string="Overwrite Manual Rates",
        default=False,
        help="By default a USD rate typed by hand for a day is kept. Enable this to replace it "
        "with the official TRM.",
    )
    trm_last_update = fields.Datetime(
        string="Last TRM Update",
        readonly=True,
        copy=False,
        help="When the TRM was last fetched successfully.",
    )
    trm_last_provider = fields.Selection(
        selection=TRM_PROVIDER_SELECTION,
        string="Last TRM Source",
        readonly=True,
        copy=False,
        help="Source that answered the last successful update.",
    )
    trm_last_rate = fields.Float(
        string="Last TRM",
        digits=(16, 2),
        readonly=True,
        copy=False,
        help="Colombian pesos per US dollar received in the last successful update.",
    )
    trm_last_error = fields.Char(
        string="Last TRM Error",
        readonly=True,
        copy=False,
        help="Why the last update failed. Cleared on the next successful update.",
    )

    # ------------------------------------------------------------------
    # Fetching
    # ------------------------------------------------------------------

    def _trm_error_text(self, code: str, error: TrmProviderError, day: date | None = None) -> str:
        """Short, translated reason why source ``code`` failed, for the user. The technical
        detail of ``error`` (exception text, HTTP status, payload) only goes to the log."""
        # Not ``source=``: that is the name of the message argument of ``env._``.
        provider = dict(TRM_PROVIDER_SELECTION).get(code, code)
        if error.kind == ERROR_CONNECTION:
            return self.env._("%(provider)s: connection error", provider=provider)
        if error.kind == ERROR_NO_RATE and day:
            return self.env._(
                "%(provider)s: no rate published for %(day)s",
                provider=provider,
                day=day.isoformat(),
            )
        return self.env._("%(provider)s: unexpected answer", provider=provider)

    def _trm_provider_codes(self) -> list[str]:
        """Sources to query, in order: the main one, then the backup if enabled."""
        self.ensure_one()
        codes = [self.trm_primary_provider]
        if self.trm_use_fallback:
            codes += [code for code, _label in TRM_PROVIDER_SELECTION if code not in codes]
        return codes

    def _trm_fetch_quote(self, day: date, cache: dict | None = None) -> tuple[TrmQuote, str]:
        """TRM valid on ``day`` and the code of the source that answered.

        ``cache`` (provider code -> quote or error, for this ``day`` only) lets one cron run
        query each source once for all companies. Raises ``TrmProviderError`` when every
        source failed, with a short message for the user (the detail is logged here).
        """
        self.ensure_one()
        cache = {} if cache is None else cache
        errors = []
        for code in self._trm_provider_codes():
            if code not in cache:
                try:
                    cache[code] = get_provider(code).fetch(day)
                except TrmProviderError as error:
                    cache[code] = error
            result = cache[code]
            if isinstance(result, TrmQuote):
                return result, code
            _logger.warning("TRM: %s failed for %s: %s", code, day, result)
            errors.append(self._trm_error_text(code, result, day))
        raise TrmProviderError("; ".join(errors))

    # ------------------------------------------------------------------
    # Writing
    # ------------------------------------------------------------------

    def _trm_write_rates(
        self,
        quotes: list[TrmQuote],
        provider_code: str,
        start: date | None = None,
        end: date | None = None,
        overwrite_manual: bool | None = None,
    ) -> TrmWriteSummary:
        """Write the USD rate of every day covered by ``quotes`` (clipped to ``[start, end]``).

        Odoo stores ``rate`` as units of the currency per 1 unit of the company currency, so a
        TRM of 4,000 COP/USD is stored as ``inverse_company_rate`` = 4,000 (rate = 1/4,000),
        exactly as a user would type it. The TRM valid on day D is stored on D - 1 (see
        ``RATE_DATE_SHIFT``). Existing rates with the same value are left alone
        (idempotent); rates typed by hand are kept unless ``overwrite_manual`` (default: the
        company's ``trm_overwrite_manual``) is set.
        """
        self.ensure_one()
        if overwrite_manual is None:
            overwrite_manual = self.trm_overwrite_manual
        usd = self.env.ref("base.USD")
        value_by_day = {}
        for quote in quotes:
            for day in quote.days(start, end):
                value_by_day[day - RATE_DATE_SHIFT] = quote.value
        summary = TrmWriteSummary()
        if not value_by_day:
            return summary

        Rate = self.env["res.currency.rate"].with_context(**{CTX_TRM_WRITE: True})
        existing = {
            rate.name: rate
            for rate in Rate.search(
                [
                    ("currency_id", "=", usd.id),
                    ("company_id", "=", self.id),
                    ("name", "in", list(value_by_day)),
                ]
            )
        }
        to_create = []
        for day, value in sorted(value_by_day.items()):
            rate = existing.get(day)
            if not rate:
                to_create.append(
                    {
                        "currency_id": usd.id,
                        "company_id": self.id,
                        "name": day,
                        "inverse_company_rate": value,
                        "trm_source": provider_code,
                    }
                )
                summary.created += 1
            elif math.isclose(rate.inverse_company_rate, value, rel_tol=RATE_REL_TOLERANCE):
                summary.unchanged += 1
            elif rate.trm_source or overwrite_manual:
                rate.write({"inverse_company_rate": value, "trm_source": provider_code})
                summary.updated += 1
            else:
                summary.kept_manual += 1
        if to_create:
            Rate.create(to_create)
        return summary

    def _trm_update_rates(self, day: date | None = None, cache: dict | None = None):
        """Fetch the TRM valid on ``day`` (default: today in Colombia) and write it for this
        company. Never raises on provider errors: the error is logged and stored on the company,
        and ``None`` is returned so a cron run continues with the next company."""
        self.ensure_one()
        day = day or colombia_today()
        try:
            quote, code = self._trm_fetch_quote(day, cache)
        except TrmProviderError as error:
            # A warning, not an error: a government portal being down is an operational event
            # that the next run usually solves, not a bug in the database.
            _logger.warning("TRM: no source answered for %s (company %s): %s", day, self.id, error)
            self.write({"trm_last_error": str(error)[:ERROR_MAX_LENGTH]})
            return None
        summary = self._trm_write_rates([quote], code)
        self.write(
            {
                "trm_last_update": fields.Datetime.now(),
                "trm_last_provider": code,
                "trm_last_rate": quote.value,
                "trm_last_error": False,
            }
        )
        _logger.info(
            "TRM: %s COP/USD valid %s..%s from %s for company %s (%s)",
            quote.value,
            quote.date_from,
            quote.date_to,
            code,
            self.id,
            summary,
        )
        return quote, code, summary

    @api.model
    def _trm_companies_to_update(self):
        """Root companies in Colombian pesos with the automatic update on. Branches share the
        rates of their root company, so they are never updated on their own."""
        return self.search(
            [
                ("trm_auto_update", "=", True),
                ("parent_id", "=", False),
                ("currency_id", "=", self.env.ref("base.COP").id),
            ]
        )

    @api.model
    def _cron_trm_update(self):
        """Daily job. Runs as the cron user (superuser): it only touches the USD rates and the
        TRM status fields of the companies selected above."""
        cache = {}
        for company in self._trm_companies_to_update():
            company._trm_update_rates(cache=cache)
