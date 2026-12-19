# Copyright 2026 Eclosion IT
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
"""Shared fixtures. Only the HTTP layer (``requests.request``) is replaced: the providers,
the fallback logic and the ORM run for real."""

import json
import re
from collections import Counter
from datetime import date, timedelta
from unittest.mock import patch
from urllib.parse import urlparse

import requests

from odoo.addons.eclo_trm_colombia.services import trm_providers
from odoo.tests import TransactionCase

SUPERFINANCIERA_HOST = "www.superfinanciera.gov.co"
DATOS_GOV_CO_HOST = "www.datos.gov.co"
WHERE_DATES = re.compile(r"(\d{4}-\d{2}-\d{2})")


def make_response(status=200, content=b"", json_data=None):
    response = requests.Response()
    response.status_code = status
    response._content = json.dumps(json_data).encode() if json_data is not None else content
    return response


def soap_answer(value, date_from, date_to, success="true"):
    """Superfinanciera answer, same shape as the live service."""
    return make_response(
        content=(
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<S:Envelope xmlns:S="http://schemas.xmlsoap.org/soap/envelope/"><S:Body>'
            '<ns2:queryTCRMResponse xmlns:ns2="'
            "http://action.trm.services.generic.action.superfinanciera.nexura.sc.com.co/"
            '"><return><id>1</id><unit>COP</unit>'
            f"<validityFrom>{date_from.isoformat()}T00:00:00-05:00</validityFrom>"
            f"<validityTo>{date_to.isoformat()}T00:00:00-05:00</validityTo>"
            f"<value>{value}</value><success>{success}</success>"
            "</return></ns2:queryTCRMResponse></S:Body></S:Envelope>"
        ).encode()
    )


def datos_row(value, date_from, date_to):
    """datos.gov.co row, same shape as the live dataset."""
    return {
        "valor": str(value),
        "unidad": "COP",
        "vigenciadesde": f"{date_from.isoformat()}T00:00:00.000",
        "vigenciahasta": f"{date_to.isoformat()}T00:00:00.000",
    }


class FakeTrmServices:
    """Stands in for both web services. Each outcome is either data or an exception to raise.

    ``superfinanciera``: ``(value, date_from, date_to)``, a ``requests.Response`` or an exception.
    ``datos_rows``: list of rows (filtered by the requested range like the real API), or an
    exception.
    """

    def __init__(self):
        self.superfinanciera = None
        self.datos_rows = []
        self.calls = Counter()

    def __call__(self, method, url, timeout=None, params=None, **kwargs):
        assert timeout, "every request must have a timeout"
        host = urlparse(url).hostname
        self.calls[host] += 1
        if host == SUPERFINANCIERA_HOST:
            return self._answer(self.superfinanciera, soap_answer)
        if host == DATOS_GOV_CO_HOST:
            if isinstance(self.datos_rows, Exception):
                raise self.datos_rows
            end, start = (date.fromisoformat(d) for d in WHERE_DATES.findall(params["$where"]))
            rows = [
                row
                for row in self.datos_rows
                if row["vigenciadesde"][:10] <= end.isoformat()
                and row["vigenciahasta"][:10] >= start.isoformat()
            ]
            rows.sort(key=lambda row: row["vigenciadesde"])
            offset, limit = params["$offset"], params["$limit"]
            return make_response(json_data=rows[offset : offset + limit])
        raise AssertionError(f"unexpected request to {url}")

    @staticmethod
    def _answer(outcome, build):
        if isinstance(outcome, Exception):
            raise outcome
        if isinstance(outcome, requests.Response):
            return outcome
        if outcome is None:
            raise AssertionError("no answer configured for this service")
        return build(*outcome)


class TrmCommon(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.cop = cls.env.ref("base.COP")
        cls.usd = cls.env.ref("base.USD")
        (cls.cop | cls.usd).active = True
        cls.company = cls.env["res.company"].create(
            {"name": "TRM Test Company", "currency_id": cls.cop.id}
        )
        cls.Rate = cls.env["res.currency.rate"]

    def setUp(self):
        super().setUp()
        self.services = FakeTrmServices()
        self.startPatcher(patch.object(trm_providers.requests, "request", self.services))
        self.startPatcher(patch.object(trm_providers, "RETRY_DELAY", 0))

    def usd_rates(self, company=None):
        return self.Rate.search(
            [("currency_id", "=", self.usd.id), ("company_id", "=", (company or self.company).id)],
            order="name",
        )

    @staticmethod
    def rate_date(day):
        """Date of the rate record that holds the TRM valid on ``day`` (Odoo 20: the day before)."""
        return day - timedelta(days=1)

    def usd_to_cop(self, amount, day, company=None):
        return self.usd._convert(amount, self.cop, company or self.company, day, round=False)
