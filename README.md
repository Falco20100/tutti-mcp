# tutti-mcp

A **keyless MCP (Model Context Protocol) server** that lets AI agents search
[tutti.ch](https://www.tutti.ch) — Switzerland's largest classified-ads
marketplace — and get clean, structured JSON back. No browser, no API key,
no Cloudflare wall.

Built as a thin MCP wrapper around the open-source
[`tutti-scraper`](https://github.com/danyk20/tutti-scraper) library. It talks
directly to the same undocumented GraphQL API tutti.ch's own frontend uses, so
searches are fast and server-side-filtered (price range, category, free-only),
with client-side filters for canton, postcode and listing freshness.

```
┌─────────────┐   MCP/stdio   ┌──────────────────┐   GraphQL   ┌──────────┐
│  AI client  │ ───────────►  │  tutti_mcp_server │ ─────────►  │ tutti.ch │
│ (Claude, …) │   tools       │   (this repo)     │   search    │   API    │
└─────────────┘              └──────────────────┘              └──────────┘
```

## Tools

| Tool | Description |
|------|-------------|
| `tutti_search` | Structured search. Returns flattened listings with price, title, url, canton, postcode, category. Filters: `lang`, `max_results`, `detail`, `sort`, `category`, `price_from/to`, `free_only`, `canton`, `postcode`, `max_age_days`, `delay`, `timeout`, `max_retries`. |
| `tutti_search_cli` | Mirror of the `tutti-scraper` CLI. Writes `<out>.csv` + `<out>.json` to disk for full-field export. |
| `tutti_categories` | Lists the filterable category IDs you can pass to `tutti_search(category=...)`. |

### Example — `tutti_search`

```jsonc
{
  "query": "E-Bike Mountainbike",
  "lang": "de",
  "max_results": 20,
  "sort": "timestamp",
  "category": "bicycles",
  "price_from": 500,
  "price_to": 2000,
  "canton": "BE",
  "max_age_days": 7
}
```

Returns:

```json
{
  "query": "E-Bike Mountainbike",
  "lang": "de",
  "total_elements": 142,
  "returned": 20,
  "suggested_categories": ["bicycles"],
  "listings": [
    {
      "id": "84481641",
      "title": "Cannondale Trail Neo E-MTB 29\"",
      "price": "990",
      "url": "https://www.tutti.ch/de/vi/84481641",
      "canton": "ZG",
      "postcode": "6343",
      "categoryKey": "bicycles",
      "sellerType": "private",
      "formattedPrice": "CHF 990.-"
    }
  ]
}
```

## Install & run

### 1. Install dependencies

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

### 2. Run

```bash
# direct
python tutti_mcp_server.py

# or via the installed console script
tutti-mcp
```

The server runs on **stdio** (the default MCP transport), so any MCP client can
launch it. Example client config for Claude Code / Hermes:

```json
{
  "mcpServers": {
    "tutti": {
      "command": "/path/to/.venv/bin/python",
      "args": ["/path/to/tutti_mcp_server.py"]
    }
  }
}
```

## Library & acknowledgements

- **[`danyk20/tutti-scraper`](https://github.com/danyk20/tutti-scraper)** (MIT) —
  the scraping/search library this server wraps.
- **[`modelcontextprotocol/python-sdk`](https://github.com/modelcontextprotocol/python-sdk)** — the MCP framework.

## ⚠️ Disclaimer & fair use

This project uses **undocumented, private GraphQL endpoints** of tutti.ch, and
is **not affiliated with, endorsed by, or sponsored by tutti.ch** (© SMG Swiss
Marketplace Group).

Please use it **responsibly and at your own risk**:

- It is intended for **personal, low-frequency** use (finding a used bike,
  researching a purchase). It is **not** intended for bulk extraction or
  commercial resale of classified data.
- Keep `delay` > 1s and do **not** run concurrent/high-volume scrapes.
  The library is designed to be a polite citizen; hammering the API can get
  IPs blocked and breaks the tool for everyone.
- **Respect tutti.ch's Terms of Service.** Scraping may be against their ToS,
  and service changes or blocks can break this tool at any time. There is **no
  warranty** — use entirely at your own risk.

## Contributing

PRs welcome. Keep the delay-politeness defaults, keep the tool schemas
self-documenting, and don't add anything that increases the scrape load without
strong justification.

## License

MIT © the contributor. See [LICENSE](LICENSE).
