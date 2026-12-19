# Copyright 2026 Eclosion IT
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
"""Sources of the Colombian TRM (Tasa Representativa del Mercado, COP per 1 USD).

Plain Python, no ORM: each provider turns an official web service into ``TrmQuote`` objects, so a
new source (or a new currency) only needs a new ``TrmProvider`` subclass registered in
``PROVIDERS``. Every network failure, HTTP error or unexpected payload is raised as
``TrmProviderError`` so callers can fall back to another source without catching broad exceptions.
"""

from __future__ import annotations

import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import requests
from lxml import etree

_logger = logging.getLogger(__name__)

COLOMBIA_TZ = ZoneInfo("America/Bogota")

# Short timeouts and few retries: the daily cron must never hang on a slow government portal.
REQUEST_TIMEOUT = 10  # seconds, per attempt
MAX_ATTEMPTS = 2
RETRY_DELAY = 1  # seconds between attempts
# Sanity bounds for the TRM. It has stayed between ~1,000 and ~5,100 COP since 1991; anything
# outside this band is a parsing error, not a market move.
MIN_TRM = 500.0
MAX_TRM = 20000.0

PROVIDER_SUPERFINANCIERA = "superfinanciera"
PROVIDER_DATOS_GOV_CO = "datos_gov_co"

# What went wrong, so the user sees a short message and the technical detail stays in the log.
ERROR_CONNECTION = "connection"  # no answer, timeout or HTTP error
ERROR_NO_RATE = "no_rate"  # the source answered but has no TRM for the requested day
ERROR_INVALID = "invalid"  # the answer could not be read


class TrmProviderError(Exception):
    """A provider could not return a valid TRM (network, HTTP status or payload).

    The message carries the technical detail (for the log); ``kind`` says which of the
    ``ERROR_*`` cases it is, so callers can show a short, translated text instead.
    """

    def __init__(self, message: str, kind: str = ERROR_INVALID):
        super().__init__(message)
        self.kind = kind


def colombia_today() -> date:
    """Current date in Colombia: the TRM validity dates are Colombian calendar days."""
    return datetime.now(COLOMBIA_TZ).date()


@dataclass(frozen=True)
class TrmQuote:
    """One published TRM: ``value`` COP per 1 USD, valid every day from ``date_from`` to
    ``date_to`` (both included; a Friday quote usually covers the weekend and holidays)."""

    value: float
    date_from: date
    date_to: date

    def __post_init__(self):
        if not MIN_TRM <= self.value <= MAX_TRM:
            raise TrmProviderError(f"TRM value out of range: {self.value}")
        if self.date_to < self.date_from:
            raise TrmProviderError(f"Invalid validity period: {self.date_from} > {self.date_to}")

    def covers(self, day: date) -> bool:
        return self.date_from <= day <= self.date_to

    def days(self, start: date | None = None, end: date | None = None) -> list[date]:
        """Calendar days of the validity period, optionally clipped to ``[start, end]``."""
        first = max(self.date_from, start) if start else self.date_from
        last = min(self.date_to, end) if end else self.date_to
        return [first + timedelta(days=offset) for offset in range((last - first).days + 1)]


def _parse_trm_value(raw: str | None) -> float:
    try:
        return float((raw or "").strip())
    except ValueError as error:
        raise TrmProviderError(f"Invalid TRM value: {raw!r}") from error


def _parse_date(raw: str | None) -> date:
    """Dates come as ``2026-12-19T00:00:00-05:00`` or ``2026-12-19T00:00:00.000``."""
    try:
        return date.fromisoformat((raw or "")[:10])
    except ValueError as error:
        raise TrmProviderError(f"Invalid date: {raw!r}") from error


class TrmProvider(ABC):
    """A source of the TRM. Subclasses implement ``fetch`` (and ``fetch_range`` if they keep
    a history)."""

    code: str = ""
    label: str = ""
    supports_history: bool = False

    @abstractmethod
    def fetch(self, day: date) -> TrmQuote:
        """Return the TRM valid on ``day`` or raise ``TrmProviderError``."""

    def fetch_range(self, start: date, end: date) -> list[TrmQuote]:
        """Return every TRM whose validity overlaps ``[start, end]``, oldest first."""
        raise TrmProviderError(f"{self.label} does not provide historical rates")

    def _request(self, method: str, url: str, **kwargs) -> requests.Response:
        """HTTP call with a timeout and a bounded retry on network errors and 5xx answers."""
        last_error: Exception | None = None
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                response = requests.request(method, url, timeout=REQUEST_TIMEOUT, **kwargs)
                if response.status_code < 500:
                    response.raise_for_status()
                    return response
                last_error = requests.HTTPError(f"HTTP {response.status_code}")
            except (requests.ConnectionError, requests.Timeout) as error:
                last_error = error
            except requests.RequestException as error:
                # 4xx or an invalid request: retrying will not help.
                raise TrmProviderError(f"{self.label}: {error}", ERROR_CONNECTION) from error
            if attempt < MAX_ATTEMPTS:
                _logger.info(
                    "TRM: %s did not answer (attempt %s/%s): %s",
                    self.label,
                    attempt,
                    MAX_ATTEMPTS,
                    last_error,
                )
                time.sleep(RETRY_DELAY)
        raise TrmProviderError(f"{self.label}: {last_error}", ERROR_CONNECTION) from last_error


class SuperfinancieraProvider(TrmProvider):
    """Official SOAP service of the Superintendencia Financiera de Colombia, the entity that
    certifies the TRM every business day."""

    code = PROVIDER_SUPERFINANCIERA
    label = "Superintendencia Financiera"
    url = (
        "https://www.superfinanciera.gov.co/SuperfinancieraWebServiceTRM/"
        "TCRMServicesWebService/TCRMServicesWebService"
    )
    namespace = "http://action.trm.services.generic.action.superfinanciera.nexura.sc.com.co/"
    envelope = (
        '<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/" '
        'xmlns:act="{namespace}"><soapenv:Header/><soapenv:Body><act:queryTCRM>'
        "<tcrmQueryAssociatedDate>{day}</tcrmQueryAssociatedDate>"
        "</act:queryTCRM></soapenv:Body></soapenv:Envelope>"
    )

    def fetch(self, day: date) -> TrmQuote:
        body = self.envelope.format(namespace=self.namespace, day=day.isoformat())
        response = self._request(
            "POST",
            self.url,
            data=body.encode(),
            headers={"Content-Type": "text/xml; charset=utf-8", "SOAPAction": '""'},
        )
        quote = self._parse(response.content)
        if not quote.covers(day):
            raise TrmProviderError(
                f"{self.label} returned the TRM of {quote.date_from}..{quote.date_to}, not {day}",
                ERROR_NO_RATE,
            )
        return quote

    def _parse(self, content: bytes) -> TrmQuote:
        # Hardened parser: no entity expansion, no DTD or network access (XXE-safe).
        parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)
        try:
            root = etree.fromstring(content, parser=parser)  # nosec B320
        except etree.XMLSyntaxError as error:
            raise TrmProviderError(f"{self.label}: the answer is not XML") from error
        result = root.find(f".//{{{self.namespace}}}queryTCRMResponse/return")
        if result is None:
            raise TrmProviderError(f"{self.label}: the answer has no TRM")
        if (result.findtext("success") or "").strip().lower() != "true":
            raise TrmProviderError(
                f"{self.label}: the service reported no TRM for that date", ERROR_NO_RATE
            )
        return TrmQuote(
            value=_parse_trm_value(result.findtext("value")),
            date_from=_parse_date(result.findtext("validityFrom")),
            date_to=_parse_date(result.findtext("validityTo")),
        )


class DatosGovCoProvider(TrmProvider):
    """Colombian open-data portal (datos.gov.co), dataset "Tasa de Cambio Representativa del
    Mercado - Historico". Keeps every TRM since 1991, so it also serves historical loads."""

    code = PROVIDER_DATOS_GOV_CO
    label = "datos.gov.co"
    url = "https://www.datos.gov.co/resource/32sa-8pi3.json"
    supports_history = True
    page_size = 1000
    max_pages = 20  # 20,000 quotes: far more than the whole history

    def fetch(self, day: date) -> TrmQuote:
        for quote in self.fetch_range(day, day):
            if quote.covers(day):
                return quote
        raise TrmProviderError(f"{self.label} has no TRM valid on {day}", ERROR_NO_RATE)

    def fetch_range(self, start: date, end: date) -> list[TrmQuote]:
        where = (
            f"vigenciadesde <= '{end.isoformat()}T00:00:00' "
            f"AND vigenciahasta >= '{start.isoformat()}T00:00:00'"
        )
        quotes: list[TrmQuote] = []
        for page in range(self.max_pages):
            response = self._request(
                "GET",
                self.url,
                params={
                    "$where": where,
                    "$order": "vigenciadesde ASC",
                    "$limit": self.page_size,
                    "$offset": page * self.page_size,
                },
            )
            rows = self._json(response)
            quotes.extend(self._parse_row(row) for row in rows)
            if len(rows) < self.page_size:
                return quotes
        raise TrmProviderError(f"{self.label}: too many rows for {start}..{end}")

    def _json(self, response: requests.Response) -> list[dict]:
        try:
            rows = response.json()
        except ValueError as error:
            raise TrmProviderError(f"{self.label}: the answer is not JSON") from error
        if not isinstance(rows, list):
            raise TrmProviderError(f"{self.label}: unexpected answer")
        return rows

    def _parse_row(self, row: dict) -> TrmQuote:
        if not isinstance(row, dict):
            raise TrmProviderError(f"{self.label}: unexpected row {row!r}")
        return TrmQuote(
            value=_parse_trm_value(row.get("valor")),
            date_from=_parse_date(row.get("vigenciadesde")),
            date_to=_parse_date(row.get("vigenciahasta")),
        )


PROVIDERS: dict[str, TrmProvider] = {
    provider.code: provider for provider in (SuperfinancieraProvider(), DatosGovCoProvider())
}


def get_provider(code: str) -> TrmProvider:
    try:
        return PROVIDERS[code]
    except KeyError as error:
        raise TrmProviderError(f"Unknown TRM provider: {code}") from error
