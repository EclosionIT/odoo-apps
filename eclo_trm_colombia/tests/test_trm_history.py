# Copyright 2026 Eclosion IT
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
from datetime import date, timedelta

import requests

from odoo.addons.eclo_trm_colombia.services.trm_providers import colombia_today
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import new_test_user, tagged

from .common import DATOS_GOV_CO_HOST, SUPERFINANCIERA_HOST, TrmCommon, datos_row


@tagged("post_install", "-at_install")
class TestTrmHistory(TrmCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Real-life shape: a weekend quote covers Saturday to Monday.
        cls.history = [
            datos_row(3800.0, date(2026, 11, 28), date(2026, 11, 30)),
            datos_row(3810.0, date(2026, 12, 1), date(2026, 12, 1)),
            datos_row(3820.0, date(2026, 12, 2), date(2026, 12, 2)),
            datos_row(3830.0, date(2026, 12, 3), date(2026, 12, 3)),
            datos_row(3840.0, date(2026, 12, 4), date(2026, 12, 4)),
            datos_row(3850.0, date(2026, 12, 5), date(2026, 12, 9)),
        ]

    def _wizard(self, date_from, date_to, **values):
        return self.env["trm.history.wizard"].create(
            {"company_id": self.company.id, "date_from": date_from, "date_to": date_to, **values}
        )

    def test_history_writes_each_day_of_the_range_only(self):
        self.services.datos_rows = self.history

        self._wizard(date(2026, 11, 30), date(2026, 12, 6)).action_load()

        rates = self.usd_rates()
        expected = {
            date(2026, 11, 30): 3800.0,
            date(2026, 12, 1): 3810.0,
            date(2026, 12, 2): 3820.0,
            date(2026, 12, 3): 3830.0,
            date(2026, 12, 4): 3840.0,
            date(2026, 12, 5): 3850.0,
            date(2026, 12, 6): 3850.0,
        }
        self.assertEqual(rates.mapped("name"), [self.rate_date(day) for day in expected])
        for day, trm in expected.items():
            self.assertAlmostEqual(self.usd_to_cop(1, day), trm, places=6, msg=day)
        self.assertEqual(set(rates.mapped("trm_source")), {"datos_gov_co"})
        self.assertEqual(self.services.calls[SUPERFINANCIERA_HOST], 0)

    def test_history_keeps_manual_rates_unless_asked(self):
        self.services.datos_rows = self.history
        manual = self.Rate.create(
            {
                "currency_id": self.usd.id,
                "company_id": self.company.id,
                "name": self.rate_date(date(2026, 12, 2)),
                "inverse_company_rate": 3700.0,
            }
        )

        self._wizard(date(2026, 12, 1), date(2026, 12, 3)).action_load()
        self.assertAlmostEqual(manual.inverse_company_rate, 3700.0, places=6)

        self._wizard(date(2026, 12, 1), date(2026, 12, 3), overwrite_manual=True).action_load()
        self.assertAlmostEqual(manual.inverse_company_rate, 3820.0, places=6)

    def test_history_rejects_invalid_ranges(self):
        today = colombia_today()
        with self.assertRaises(ValidationError):
            self._wizard(today, today + timedelta(days=1))
        with self.assertRaises(ValidationError):
            self._wizard(date(2026, 12, 3), date(2026, 12, 1))
        with self.assertRaises(ValidationError):
            self._wizard(today - timedelta(days=5000), today)

    def test_history_failure_shows_a_short_message(self):
        self.services.datos_rows = requests.ConnectionError("Max retries exceeded with url")
        with self.assertRaises(UserError) as caught:
            self._wizard(date(2026, 12, 1), date(2026, 12, 3)).action_load()
        self.assertEqual(
            str(caught.exception),
            "Could not download the TRM history: datos.gov.co: connection error",
        )

    def test_history_refuses_non_cop_company(self):
        usd_company = self.env["res.company"].create(
            {"name": "TRM USD Company", "currency_id": self.usd.id}
        )
        wizard = self._wizard(date(2026, 12, 1), date(2026, 12, 3), company_id=usd_company.id)
        with self.assertRaises(UserError):
            wizard.action_load()
        self.assertFalse(self.usd_rates(usd_company))

    def test_history_refuses_a_company_the_user_cannot_access(self):
        """An accounting administrator of company A cannot write the rates of company B, even
        when another group (Access Rights) lets them read every company."""
        self.services.datos_rows = self.history
        other = self.env["res.company"].create(
            {"name": "TRM Other Company", "currency_id": self.cop.id}
        )
        manager = new_test_user(
            self.env,
            login="trm_history_manager_a",
            groups="account.group_account_manager,base.group_erp_manager",
            company_id=self.company.id,
            company_ids=[self.company.id],
        )
        env = self.env(
            user=manager, context=dict(self.env.context, allowed_company_ids=self.company.ids)
        )
        wizard = env["trm.history.wizard"].create(
            {"company_id": other.id, "date_from": date(2026, 12, 1), "date_to": date(2026, 12, 3)}
        )

        with self.assertRaises(AccessError):
            wizard.action_load()
        self.assertFalse(self.usd_rates(other))
        self.assertEqual(self.services.calls[DATOS_GOV_CO_HOST], 0)

    def test_history_is_reserved_to_accounting_administrators(self):
        billing = new_test_user(
            self.env, login="trm_history_billing", groups="account.group_account_invoice"
        )
        wizard = self._wizard(date(2026, 12, 1), date(2026, 12, 3))
        with self.assertRaises(AccessError):
            wizard.with_user(billing).action_load()
