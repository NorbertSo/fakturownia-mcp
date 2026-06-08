# Fakturownia MCP

Serwer MCP do polskiej **Fakturowni** dla Claude. Pozwala czytać faktury kosztowe i przychodowe, pobierać szczegóły faktury oraz tworzyć nowe faktury i koszty — prosto z rozmowy z Claude.

**Granica bezpieczeństwa:** serwer **nie wysyła nic do KSeF**. Utworzenie faktury to tylko dokument w Fakturowni do Twojej akceptacji. Wysyłkę do KSeF robisz sam, ręcznie, po sprawdzeniu.

> **Autor:** [Norbert Sobala — Klevio](https://klevio.pl) — wdrażam AI i automatyzację w e-commerce: agenci AI, integracje **Base (BaseLinker)**, dedykowane aplikacje dla sklepów.

## Narzędzia

| Narzędzie | Co robi | Typ |
|---|---|---|
| `list_cost_invoices` | lista faktur kosztowych (wydatków), z zakresem dat | odczyt |
| `list_income_invoices` | lista faktur przychodowych (wystawionych) | odczyt |
| `get_invoice` | pełne szczegóły jednej faktury po ID | odczyt |
| `create_invoice` | tworzy nową fakturę (bez KSeF) | zapis |
| `create_cost_invoice` | tworzy koszt (income=0), np. zagraniczna faktura za AI/serwer | zapis |

## Instalacja (Claude Desktop, rozszerzenie .mcpb)

1. **Zainstaluj `uv`** (jednorazowo). To dzięki niemu rozszerzenie działa na macOS, Windows i Linux bez kombinowania z zależnościami.
   - macOS / Linux: `curl -LsSf https://astral.sh/uv/install.sh | sh`
   - Windows (PowerShell): `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"` lub `winget install astral-sh.uv`
2. **Pobierz plik `fakturownia-mcp.mcpb`** i otwórz go (albo przeciągnij do Claude Desktop → Settings → Extensions).
3. W oknie konfiguracji wpisz **Domenę Fakturowni** (np. `klevio`) i **Token API**.
4. Gotowe. Claude widzi narzędzia Fakturowni.

### Skąd wziąć token i domenę

- **Token API:** Fakturownia → Ustawienia → Ustawienia konta → Integracja → Kod autoryzacyjny API.
- **Domena:** subdomena Twojego konta, np. `klevio` z adresu `klevio.fakturownia.pl`.

## Instalacja ręczna (dla deweloperów)

```bash
git clone https://github.com/NorbertSo/fakturownia-mcp
cd fakturownia-mcp
python3 -m venv .venv && source .venv/bin/activate
pip install -r server/requirements.txt
cp .env.example .env   # wpisz domenę i token
```

Rejestracja w `claude_desktop_config.json`:

```json
"klevio-fakturownia": {
  "command": "/ścieżka/do/.venv/bin/python",
  "args": ["/ścieżka/do/server/server.py"]
}
```

## Bezpieczeństwo

- Token i domena podawane są przy instalacji i zostają na Twoim komputerze. Nie trafiają do rozmowy ani do nikogo poza Fakturownią.
- Tworzenie faktury nie wysyła jej do KSeF. Zawsze sprawdzasz i wysyłasz sam.
- Token przechowuj bezpiecznie — daje dostęp do Twojego konta Fakturowni.

## Licencja

MIT
