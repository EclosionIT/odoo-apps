# Copyright 2026 Eclosion IT
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
from datetime import date
from unittest.mock import patch

from odoo.addons.eclo_trm_colombia.services.trm_providers import (
    MAX_ATTEMPTS,
    DatosGovCoProvider,
    SuperfinancieraProvider,
    TrmProviderError,
)
from odoo.tests import tagged

from .common import (
    DATOS_GOV_CO_HOST,
    SUPERFINANCIERA_HOST,
    TrmCommon,
    datos_row,
    make_response,
    soap_answer,
)

SATURDAY = date(2026, 12, 19)
MONDAY = date(2026, 12, 21)


@tagged("post_install", "-at_install")
class TestTrmProviders(TrmCommon):
    def test_superfinanciera_answer_is_parsed(self):
        self.services.superfinanciera = (3445.69, SATURDAY, MONDAY)

        quote = SuperfinancieraProvider().fetch(date(2026, 12, 20))

        self.assertEqual(
            (quote.value, quote.date_from, quote.date_to), (3445.69, SATURDAY, MONDAY)
        )

    def test_superfinanciera_unusable_answers_are_errors(self):
        answers = {
            "no TRM for the day": soap_answer(0, SATURDAY, SATURDAY, success="false"),
            "value out of range": soap_answer(34.4569, SATURDAY, SATURDAY),
            "other day": soap_answer(3445.69, MONDAY, MONDAY),
            "not XML": make_response(content=b"Service Unavailable"),
        }
        for label, answer in answers.items():
            with self.subTest(label):
                self.services.superfinanciera = answer
                with self.assertRaises(TrmProviderError):
                    SuperfinancieraProvider().fetch(SATURDAY)

    def test_client_errors_are_not_retried_but_server_errors_are(self):
        self.services.superfinanciera = make_response(status=404)
        with self.assertRaises(TrmProviderError):
            SuperfinancieraProvider().fetch(SATURDAY)
        self.assertEqual(self.services.calls[SUPERFINANCIERA_HOST], 1)

        self.services.superfinanciera = make_response(status=502)
        with self.assertRaises(TrmProviderError):
            SuperfinancieraProvider().fetch(SATURDAY)
        self.assertEqual(self.services.calls[SUPERFINANCIERA_HOST], 1 + MAX_ATTEMPTS)

    def test_datos_gov_co_reads_every_page(self):
        self.services.datos_rows = [
            datos_row(3800.0 + day, date(2026, 12, day), date(2026, 12, day))
            for day in range(1, 8)
        ]

        with patch.object(DatosGovCoProvider, "page_size", 3):
            quotes = DatosGovCoProvider().fetch_range(date(2026, 12, 1), date(2026, 12, 7))

        self.assertEqual([quote.value for quote in quotes], [3800.0 + day for day in range(1, 8)])
        self.assertEqual(self.services.calls[DATOS_GOV_CO_HOST], 3)

    def test_datos_gov_co_picks_the_quote_valid_on_the_day(self):
        self.services.datos_rows = [
            datos_row(3840.0, date(2026, 12, 18), date(2026, 12, 18)),
            datos_row(3445.69, SATURDAY, MONDAY),
        ]

        quote = DatosGovCoProvider().fetch(date(2026, 12, 20))

        self.assertEqual(quote.value, 3445.69)
