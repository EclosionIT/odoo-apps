# Copyright 2026 Eclosion IT
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
from datetime import date

import requests

from odoo.addons.eclo_trm_colombia.services.trm_providers import colombia_today
from odoo.exceptions import AccessError
from odoo.tests import new_test_user, tagged

from .common import DATOS_GOV_CO_HOST, SUPERFINANCIERA_HOST, TrmCommon, datos_row, make_response

FRIDAY = date(2026, 12, 18)
SATURDAY = date(2026, 12, 19)
MONDAY = date(2026, 12, 21)


@tagged("post_install", "-at_install")
class TestTrmUpdate(TrmCommon):
    def test_trm_is_written_as_cop_per_usd(self):
        """A TRM of 4,000.50 means 100 USD = 400,050 COP on that day."""
        self.services.superfinanciera = (4000.50, FRIDAY, FRIDAY)

        __, code, summary = self.company._trm_update_rates(FRIDAY)

        rate = self.usd_rates()
        self.assertEqual(len(rate), 1)
        self.assertEqual(rate.name, self.rate_date(FRIDAY))
        self.assertAlmostEqual(rate.inverse_company_rate, 4000.50, places=6)
        self.assertAlmostEqual(self.usd_to_cop(100, FRIDAY), 400050.0, places=4)
        self.assertEqual(rate.trm_source, "superfinanciera")
        self.assertEqual((code, summary.created), ("superfinanciera", 1))
        self.assertEqual(self.company.trm_last_provider, "superfinanciera")
        self.assertAlmostEqual(self.company.trm_last_rate, 4000.50)
        self.assertTrue(self.company.trm_last_update)
        self.assertFalse(self.company.trm_last_error)
        self.assertEqual(self.services.calls[DATOS_GOV_CO_HOST], 0)

    def test_weekend_validity_writes_every_calendar_day(self):
        """The TRM published on Friday is valid Saturday to Monday: one rate per day."""
        self.services.superfinanciera = (3445.69, SATURDAY, MONDAY)

        self.company._trm_update_rates(SATURDAY)

        rates = self.usd_rates()
        days = [SATURDAY, date(2026, 12, 20), MONDAY]
        self.assertEqual(rates.mapped("name"), [self.rate_date(day) for day in days])
        for day in days:
            self.assertAlmostEqual(self.usd_to_cop(1, day), 3445.69, places=6)

    def test_running_twice_changes_nothing(self):
        self.services.superfinanciera = (3445.69, SATURDAY, MONDAY)
        self.company._trm_update_rates(SATURDAY)
        before = self.usd_rates()

        __, __, summary = self.company._trm_update_rates(SATURDAY)

        self.assertEqual(self.usd_rates(), before)
        self.assertEqual((summary.created, summary.updated, summary.unchanged), (0, 0, 3))

    def test_corrected_trm_replaces_automatic_rate(self):
        self.services.superfinanciera = (4000.0, FRIDAY, FRIDAY)
        self.company._trm_update_rates(FRIDAY)
        self.services.superfinanciera = (4010.0, FRIDAY, FRIDAY)

        __, __, summary = self.company._trm_update_rates(FRIDAY)

        self.assertEqual(summary.updated, 1)
        self.assertAlmostEqual(self.usd_rates().inverse_company_rate, 4010.0, places=6)

    def test_manual_rate_is_kept_unless_overwrite_is_enabled(self):
        manual = self.Rate.create(
            {
                "currency_id": self.usd.id,
                "company_id": self.company.id,
                "name": self.rate_date(FRIDAY),
                "inverse_company_rate": 3900.0,
            }
        )
        self.assertFalse(manual.trm_source)
        self.services.superfinanciera = (4000.0, FRIDAY, FRIDAY)

        __, __, summary = self.company._trm_update_rates(FRIDAY)

        self.assertEqual(summary.kept_manual, 1)
        self.assertAlmostEqual(manual.inverse_company_rate, 3900.0, places=6)
        self.assertFalse(manual.trm_source)

        self.company.trm_overwrite_manual = True
        __, __, summary = self.company._trm_update_rates(FRIDAY)

        self.assertEqual(summary.updated, 1)
        self.assertAlmostEqual(manual.inverse_company_rate, 4000.0, places=6)
        self.assertEqual(manual.trm_source, "superfinanciera")

    def test_editing_an_automatic_rate_by_hand_protects_it(self):
        self.services.superfinanciera = (4000.0, FRIDAY, FRIDAY)
        self.company._trm_update_rates(FRIDAY)
        rate = self.usd_rates()

        rate.inverse_company_rate = 3950.0

        self.assertFalse(rate.trm_source)
        self.company._trm_update_rates(FRIDAY)
        self.assertAlmostEqual(rate.inverse_company_rate, 3950.0, places=6)

    def test_backup_source_is_used_when_the_main_one_fails(self):
        failures = {
            "timeout": requests.Timeout("read timed out"),
            "server error": make_response(status=503),
            "html page": make_response(content=b"<html><body>Mantenimiento</body></html>"),
        }
        for label, failure in failures.items():
            with self.subTest(label):
                self.services.superfinanciera = failure
                self.services.datos_rows = [datos_row(3445.69, SATURDAY, MONDAY)]

                __, code, __ = self.company._trm_update_rates(SATURDAY)

                self.assertEqual(code, "datos_gov_co")
                self.assertEqual(self.company.trm_last_provider, "datos_gov_co")
                self.assertEqual(len(self.usd_rates()), 3)
                self.assertEqual(self.usd_rates().mapped("trm_source"), ["datos_gov_co"] * 3)

    def test_backup_source_is_not_queried_when_disabled(self):
        self.company.trm_use_fallback = False
        self.services.superfinanciera = requests.ConnectionError("unreachable")
        self.services.datos_rows = [datos_row(3445.69, SATURDAY, MONDAY)]

        self.assertIsNone(self.company._trm_update_rates(SATURDAY))

        self.assertFalse(self.usd_rates())
        self.assertEqual(self.services.calls[DATOS_GOV_CO_HOST], 0)

    def test_nothing_is_written_when_every_source_fails(self):
        self.services.superfinanciera = (4000.0, FRIDAY, FRIDAY)
        self.company._trm_update_rates(FRIDAY)
        last_update = self.company.trm_last_update
        self.services.superfinanciera = requests.Timeout("read timed out")
        self.services.datos_rows = requests.ConnectionError("unreachable")

        self.assertIsNone(self.company._trm_update_rates(SATURDAY))

        self.assertEqual(self.usd_rates().mapped("name"), [self.rate_date(FRIDAY)])
        # A short message per source for the user; the exception text stays in the log.
        self.assertEqual(
            self.company.trm_last_error,
            "Superfinanciera: connection error; datos.gov.co: connection error",
        )
        self.assertNotIn("timed out", self.company.trm_last_error)
        self.assertEqual(self.company.trm_last_update, last_update)
        # Bounded retries: two attempts per source, never more.
        self.assertEqual(self.services.calls[SUPERFINANCIERA_HOST], 1 + 2)
        self.assertEqual(self.services.calls[DATOS_GOV_CO_HOST], 2)

    def test_missing_rate_is_reported_per_source_with_the_day(self):
        """Both sources answer, but none has the TRM of the requested day."""
        self.services.superfinanciera = (4000.0, FRIDAY, FRIDAY)
        self.services.datos_rows = []

        self.assertIsNone(self.company._trm_update_rates(SATURDAY))

        self.assertFalse(self.usd_rates())
        self.assertEqual(
            self.company.trm_last_error,
            "Superfinanciera: no rate published for 2026-12-19; "
            "datos.gov.co: no rate published for 2026-12-19",
        )

    def test_unreadable_answer_is_reported_without_its_content(self):
        self.company.trm_use_fallback = False
        self.services.superfinanciera = make_response(content=b"<html>Service down</html")

        self.assertIsNone(self.company._trm_update_rates(SATURDAY))

        self.assertEqual(self.company.trm_last_error, "Superfinanciera: unexpected answer")

    def test_cron_updates_cop_companies_only_and_queries_each_source_once(self):
        today = colombia_today()
        second_cop = self.env["res.company"].create(
            {"name": "TRM Second Company", "currency_id": self.cop.id}
        )
        disabled_cop = self.env["res.company"].create(
            {"name": "TRM Disabled", "currency_id": self.cop.id, "trm_auto_update": False}
        )
        usd_company = self.env["res.company"].create(
            {"name": "TRM USD Company", "currency_id": self.usd.id}
        )
        self.services.superfinanciera = (4000.0, today, today)

        self.env["res.company"]._cron_trm_update()

        self.assertEqual(len(self.usd_rates()), 1)
        self.assertEqual(len(self.usd_rates(second_cop)), 1)
        self.assertFalse(self.usd_rates(disabled_cop))
        self.assertFalse(self.usd_rates(usd_company))
        self.assertFalse(usd_company.trm_last_update)
        self.assertEqual(self.services.calls[SUPERFINANCIERA_HOST], 1)

    def test_cron_survives_when_every_source_fails(self):
        self.services.superfinanciera = requests.Timeout("read timed out")
        self.services.datos_rows = requests.Timeout("read timed out")

        self.env["res.company"]._cron_trm_update()

        self.assertFalse(self.usd_rates())
        self.assertTrue(self.company.trm_last_error)


@tagged("post_install", "-at_install")
class TestTrmUpdateNow(TrmCommon):
    def _settings_as(self, user):
        # The user's own environment, limited to the test company: switching user on an
        # environment that still allows the superuser's companies is refused in Odoo 20.
        env = self.env(
            user=user, context=dict(self.env.context, allowed_company_ids=self.company.ids)
        )
        return env["res.config.settings"].sudo().create({}).sudo(False)

    def test_update_now_is_reserved_to_accounting_administrators(self):
        billing = new_test_user(
            self.env,
            login="trm_billing",
            groups="account.group_account_invoice",
            company_id=self.company.id,
            company_ids=[self.company.id],
        )
        self.services.superfinanciera = (4000.0, colombia_today(), colombia_today())

        with self.assertRaises(AccessError):
            self._settings_as(billing).action_trm_update_now()
        self.assertFalse(self.usd_rates())
        self.assertEqual(self.services.calls[SUPERFINANCIERA_HOST], 0)

    def test_update_now_writes_todays_rate(self):
        manager = new_test_user(
            self.env,
            login="trm_manager",
            groups="account.group_account_manager",
            company_id=self.company.id,
            company_ids=[self.company.id],
        )
        self.services.superfinanciera = (4000.0, colombia_today(), colombia_today())

        action = self._settings_as(manager).action_trm_update_now()

        self.assertEqual(action["params"]["type"], "success")
        self.assertEqual(self.usd_rates().name, self.rate_date(colombia_today()))

    def test_update_now_reports_failure_without_losing_the_error(self):
        manager = new_test_user(
            self.env,
            login="trm_manager_fail",
            groups="account.group_account_manager",
            company_id=self.company.id,
            company_ids=[self.company.id],
        )
        self.services.superfinanciera = requests.Timeout("read timed out")
        self.services.datos_rows = requests.Timeout("read timed out")

        action = self._settings_as(manager).action_trm_update_now()

        self.assertEqual(action["params"]["type"], "danger")
        self.assertTrue(self.company.trm_last_error)
