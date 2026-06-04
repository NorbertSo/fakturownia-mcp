"""
Serwer MCP — Fakturownia (faktury kosztowe + tworzenie faktur).

Co robi:
- czyta faktury KOSZTOWE (income=no) i przychodowe,
- pobiera szczegóły pojedynczej faktury,
- TWORZY nową fakturę w Fakturowni (jako dokument do akceptacji użytkownika).

Czego NIE robi:
- NIE wysyła nic do KSeF. Tworzenie faktury w Fakturowni nie równa się wysłaniu do KSeF —
  wysyłkę do KSeF robisz sam, ręcznie, po sprawdzeniu.

Autoryzacja: token API z Ustawienia -> Ustawienia konta -> Integracja -> Kod autoryzacyjny API.
Token i domena podawane są jako zmienne środowiskowe (FAKTUROWNIA_DOMAIN, FAKTUROWNIA_API_TOKEN).
Przy instalacji jako rozszerzenie Claude Desktop wpisujesz je w oknie konfiguracji — nie trafiają do rozmowy.
"""

import os
import ssl
import json
import urllib.request
import urllib.parse
import urllib.error

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

# python-dotenv jest opcjonalny: przydaje się przy uruchamianiu lokalnie z pliku .env.
# Przy instalacji jako rozszerzenie zmienne podaje Claude Desktop, więc .env nie jest potrzebny.
try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

# macOS + Python stdlib bywa, że nie znajduje systemowych CA. Używamy certyfikatów certifi, jeśli są.
try:
    import certifi
    _SSL_CTX = ssl.create_default_context(cafile=certifi.where())
except Exception:
    _SSL_CTX = ssl.create_default_context()

_DOMAIN = (os.getenv("FAKTUROWNIA_DOMAIN") or "").strip()
_TOKEN = (os.getenv("FAKTUROWNIA_API_TOKEN") or "").strip()


def _base_url() -> str:
    # Domena może być podana jako "klevio" albo pełna "klevio.fakturownia.pl".
    if not _DOMAIN:
        raise ValueError("Brak FAKTUROWNIA_DOMAIN")
    host = _DOMAIN if "." in _DOMAIN else f"{_DOMAIN}.fakturownia.pl"
    return f"https://{host}"


mcp = FastMCP("klevio-fakturownia")


def _request(method: str, path: str, params: dict | None = None, body: dict | None = None):
    if not _TOKEN:
        raise ValueError("Brak FAKTUROWNIA_API_TOKEN")
    url = _base_url() + path
    params = dict(params or {})
    if method == "GET":
        params["api_token"] = _TOKEN
        url = url + "?" + urllib.parse.urlencode(params)
        data = None
        headers = {"Accept": "application/json"}
    else:
        payload = dict(body or {})
        payload["api_token"] = _TOKEN
        data = json.dumps(payload).encode("utf-8")
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30, context=_SSL_CTX) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"Fakturownia API {e.code}: {detail}")


def _slim(inv: dict) -> dict:
    """Skraca fakturę do najważniejszych pól (do list)."""
    return {
        "id": inv.get("id"),
        "number": inv.get("number"),
        "kind": inv.get("kind"),
        "issue_date": inv.get("issue_date"),
        "sell_date": inv.get("sell_date"),
        "seller_name": inv.get("seller_name"),
        "buyer_name": inv.get("buyer_name"),
        "price_net": inv.get("price_net"),
        "price_gross": inv.get("price_gross"),
        "currency": inv.get("currency"),
        "status": inv.get("status"),
        "paid": inv.get("paid"),
    }


@mcp.tool(annotations=ToolAnnotations(title="Lista faktur kosztowych", readOnlyHint=True, openWorldHint=True))
def list_cost_invoices(date_from: str | None = None, date_to: str | None = None,
                       page: int = 1, per_page: int = 25) -> list[dict]:
    """
    Lista faktur KOSZTOWYCH (wydatków) z Fakturowni.
    date_from / date_to: zakres dat w formacie YYYY-MM-DD (opcjonalnie).
    Zwraca skrócone dane; po szczegóły użyj get_invoice(id).
    """
    params = {"income": "no", "page": page, "per_page": per_page}
    if date_from and date_to:
        params["period"] = "more"
        params["date_from"] = date_from
        params["date_to"] = date_to
    data = _request("GET", "/invoices.json", params=params)
    items = data if isinstance(data, list) else data.get("invoices", data)
    if not isinstance(items, list):
        return []
    return [_slim(x) for x in items]


@mcp.tool(annotations=ToolAnnotations(title="Lista faktur przychodowych", readOnlyHint=True, openWorldHint=True))
def list_income_invoices(date_from: str | None = None, date_to: str | None = None,
                         page: int = 1, per_page: int = 25) -> list[dict]:
    """Lista faktur PRZYCHODOWYCH (wystawionych przez Ciebie). Zakres dat YYYY-MM-DD opcjonalny."""
    params = {"income": "yes", "page": page, "per_page": per_page}
    if date_from and date_to:
        params["period"] = "more"
        params["date_from"] = date_from
        params["date_to"] = date_to
    data = _request("GET", "/invoices.json", params=params)
    items = data if isinstance(data, list) else data.get("invoices", data)
    if not isinstance(items, list):
        return []
    return [_slim(x) for x in items]


@mcp.tool(annotations=ToolAnnotations(title="Szczegóły faktury", readOnlyHint=True, openWorldHint=True))
def get_invoice(invoice_id: int) -> dict:
    """Pełne szczegóły jednej faktury po jej ID (w tym pozycje, kwoty, kontrahent)."""
    return _request("GET", f"/invoices/{invoice_id}.json")


@mcp.tool(annotations=ToolAnnotations(title="Utwórz fakturę", readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=True))
def create_invoice(buyer_name: str, positions: list[dict], kind: str = "vat",
                   sell_date: str | None = None, issue_date: str | None = None,
                   buyer_tax_no: str | None = None, payment_to: str | None = None,
                   currency: str = "PLN", number: str | None = None) -> dict:
    """
    TWORZY nową fakturę w Fakturowni (dokument do akceptacji użytkownika).
    WAŻNE: to NIE wysyła faktury do KSeF — wysyłkę robisz sam, ręcznie, po sprawdzeniu.
    Zawsze potwierdź wszystkie dane z użytkownikiem PRZED utworzeniem.

    buyer_name: nazwa nabywcy.
    positions: lista pozycji, każda: {"name": str, "tax": liczba np. 23, "total_price_gross": liczba, "quantity": liczba}.
    kind: typ faktury (domyślnie "vat").
    sell_date / issue_date: daty YYYY-MM-DD (domyślnie dzisiaj po stronie Fakturowni).
    buyer_tax_no: NIP nabywcy (opcjonalnie). payment_to: termin płatności YYYY-MM-DD.
    """
    invoice: dict = {"kind": kind, "buyer_name": buyer_name, "positions": positions, "currency": currency}
    if sell_date: invoice["sell_date"] = sell_date
    if issue_date: invoice["issue_date"] = issue_date
    if buyer_tax_no: invoice["buyer_tax_no"] = buyer_tax_no
    if payment_to: invoice["payment_to"] = payment_to
    if number: invoice["number"] = number
    created = _request("POST", "/invoices.json", body={"invoice": invoice})
    return {
        "utworzono": True,
        "uwaga": "Faktura utworzona w Fakturowni. NIE wysłano do KSeF — zrób to ręcznie po sprawdzeniu.",
        "id": created.get("id"),
        "number": created.get("number"),
        "price_gross": created.get("price_gross"),
        "view_url": f"{_base_url()}/invoices/{created.get('id')}" if created.get("id") else None,
    }


@mcp.tool(annotations=ToolAnnotations(title="Utwórz koszt", readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=True))
def create_cost_invoice(vendor_name: str, positions: list[dict], currency: str = "PLN",
                        kind: str = "vat", issue_date: str | None = None, sell_date: str | None = None,
                        vendor_tax_no: str | None = None, number: str | None = None,
                        payment_to: str | None = None, description: str | None = None) -> dict:
    """
    TWORZY KOSZT (fakturę wydatkową, income=0) w Fakturowni — np. zagraniczna faktura za AI, serwer.
    To są faktury SPOZA KSeF (zagraniczne), więc KSeF ich nie dotyczy.
    ZAWSZE potwierdź wyciągnięte z PDF dane (zwłaszcza kwoty i walutę) z użytkownikiem PRZED utworzeniem.

    UWAGA (model Fakturowni): przy koszcie sprzedawcą jesteś Ty (firma z konta podstawia się sama),
    a DOSTAWCA trafia w pole nabywcy. Podajesz dostawcę przez vendor_name/vendor_tax_no — serwer
    mapuje je na buyer_name/buyer_tax_no i ustawia income=0. NIE ustawiaj seller.

    vendor_name: nazwa DOSTAWCY, np. "Hetzner Online GmbH".
    vendor_tax_no: NIP/VAT dostawcy (opcjonalnie).
    positions: lista pozycji: {"name": str, "tax": liczba lub "np"/"zw"/"oo", "total_price_gross": liczba, "quantity": liczba}.
    currency: waluta faktury (np. "USD", "EUR", "PLN"). number: numer faktury dostawcy.
    description: notatka, np. nazwa pliku oryginału ("oryginał: 2026-06_OpenAI.pdf").
    """
    invoice: dict = {
        "kind": kind,
        "income": "0",
        "buyer_name": vendor_name,
        "positions": positions,
        "currency": currency,
    }
    if vendor_tax_no: invoice["buyer_tax_no"] = vendor_tax_no
    if issue_date: invoice["issue_date"] = issue_date
    if sell_date: invoice["sell_date"] = sell_date
    if number: invoice["number"] = number
    if payment_to: invoice["payment_to"] = payment_to
    if description: invoice["description"] = description
    created = _request("POST", "/invoices.json", body={"invoice": invoice})
    return {
        "utworzono_koszt": True,
        "uwaga": "Koszt utworzony w Fakturowni (income=0). Faktura zagraniczna — KSeF nie dotyczy.",
        "id": created.get("id"),
        "number": created.get("number"),
        "vendor_name": created.get("buyer_name"),
        "price_gross": created.get("price_gross"),
        "currency": created.get("currency"),
        "view_url": f"{_base_url()}/invoices/{created.get('id')}" if created.get("id") else None,
    }


if __name__ == "__main__":
    mcp.run()
