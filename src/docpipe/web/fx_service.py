from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from urllib.parse import quote, urlencode
from urllib.request import urlopen
from xml.etree import ElementTree as ET


TRM_DATASET_URL = "https://www.datos.gov.co/resource/32sa-8pi3.json"
ECB_DAILY_XML_URL = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"


@dataclass
class FxSummary:
    target_currency: str
    supported: bool
    rate_date: str | None
    usd_to_target: Decimal | None
    eur_to_target: Decimal | None
    source_label: str
    source_urls: list[str]
    notes: list[str]

    def to_dict(self) -> dict[str, object]:
        return {
            "target_currency": self.target_currency,
            "supported": self.supported,
            "rate_date": self.rate_date,
            "usd_to_target": _decimal_to_string(self.usd_to_target),
            "eur_to_target": _decimal_to_string(self.eur_to_target),
            "source_label": self.source_label,
            "source_urls": self.source_urls,
            "notes": self.notes,
        }


def _decimal_to_string(value: Decimal | None) -> str | None:
    if value is None:
        return None
    return format(value.normalize(), "f")


def fetch_fx_summary(target_currency: str = "COP", for_date: date | None = None) -> FxSummary:
    target = (target_currency or "COP").upper().strip()
    effective_date = for_date or date.today()
    trm_record = _fetch_trm_record(effective_date)
    ecb_record = _fetch_ecb_reference_rates()
    eur_usd = ecb_record["usd_per_eur"]
    trm_usd_cop = trm_record["usd_to_cop"]

    notes: list[str] = []
    usd_to_target: Decimal | None = None
    eur_to_target: Decimal | None = None
    supported = True

    if target == "COP":
        usd_to_target = trm_usd_cop
        eur_to_target = eur_usd * trm_usd_cop
        notes.append("USD/COP se toma de la TRM oficial diaria; EUR/COP se deriva con EUR/USD oficial del ECB y la TRM del día.")
    elif target == "USD":
        usd_to_target = Decimal("1")
        eur_to_target = eur_usd
        notes.append("EUR/USD proviene del ECB. USD/USD se muestra como 1 por referencia.")
    elif target == "EUR":
        usd_to_target = Decimal("1") / eur_usd if eur_usd else None
        eur_to_target = Decimal("1")
        notes.append("EUR/USD proviene del ECB. USD/EUR se deriva desde esa tasa oficial.")
    else:
        supported = False
        notes.append("Por ahora las conversiones visibles solo están soportadas oficialmente para COP, USD y EUR.")

    rate_date = trm_record.get("rate_date") or ecb_record.get("rate_date")
    return FxSummary(
        target_currency=target,
        supported=supported,
        rate_date=rate_date,
        usd_to_target=usd_to_target,
        eur_to_target=eur_to_target,
        source_label="Superfinanciera de Colombia / Datos Abiertos + ECB",
        source_urls=[
            "https://www.datos.gov.co/resource/32sa-8pi3.json",
            "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml",
        ],
        notes=notes,
    )


def _fetch_trm_record(for_date: date) -> dict[str, object]:
    day = for_date.isoformat()
    where_clause = (
        f"vigenciadesde <= '{day}T00:00:00.000' AND vigenciahasta >= '{day}T00:00:00.000'"
    )
    query = "?" + urlencode(
        {
            "$limit": "1",
            "$where": where_clause,
            "$order": "vigenciadesde DESC",
        },
        quote_via=quote,
    )
    with urlopen(TRM_DATASET_URL + query, timeout=30) as response:
        payload = json.loads(response.read().decode("utf-8"))
    if not payload:
        fallback_query = "?" + urlencode(
            {
                "$limit": "1",
                "$order": "vigenciadesde DESC",
            },
            quote_via=quote,
        )
        with urlopen(TRM_DATASET_URL + fallback_query, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
    if not payload:
        raise ValueError("No fue posible obtener la TRM oficial.")
    record = payload[0]
    try:
        value = Decimal(str(record["valor"]))
    except (KeyError, InvalidOperation) as exc:
        raise ValueError("La respuesta oficial de TRM no trae un valor utilizable.") from exc
    return {
        "usd_to_cop": value,
        "rate_date": str(record.get("vigenciadesde", ""))[:10] or None,
        "valid_until": str(record.get("vigenciahasta", ""))[:10] or None,
    }


def _fetch_ecb_reference_rates() -> dict[str, object]:
    with urlopen(ECB_DAILY_XML_URL, timeout=30) as response:
        payload = response.read()
    root = ET.fromstring(payload)
    ns = {"def": "http://www.ecb.int/vocabulary/2002-08-01/eurofxref"}
    time_cube = root.find(".//def:Cube/def:Cube", ns)
    if time_cube is None:
        raise ValueError("No fue posible leer la fecha oficial del ECB.")
    usd_per_eur: Decimal | None = None
    for cube in time_cube.findall("def:Cube", ns):
        if cube.attrib.get("currency") == "USD":
            usd_per_eur = Decimal(cube.attrib["rate"])
            break
    if usd_per_eur is None:
        raise ValueError("No fue posible leer la tasa EUR/USD oficial del ECB.")
    return {
        "rate_date": time_cube.attrib.get("time"),
        "usd_per_eur": usd_per_eur,
    }
