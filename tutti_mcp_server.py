#!/usr/bin/env python3
"""MCP server wrapping the tutti-scraper library (https://github.com/danyk20/tutti-scraper).

Exposes tutti.ch classified-ads searching as MCP tools so the agent can run
keyless searches against tutti.ch without touching a browser.

Run:  <venv>/bin/python tutti_mcp_server.py   (or install via the console script)
"""
from __future__ import annotations

import importlib
import json
import logging
from typing import Any

# --- minimal logging so scrape() progress is visible on stderr for debugging ---
logging.basicConfig(level=logging.WARNING)
logger = logging.getLogger("tutti_mcp")

# Import the library lazily so the server still starts (and reports a clear
# error) even if the dependency is missing.
try:
    from tutti_scraper import TuttiError, scrape  # type: ignore
except Exception as exc:  # pragma: no cover - defensive
    scrape = None
    TuttiError = None
    _IMPORT_ERROR = str(exc)
else:
    _IMPORT_ERROR = None

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("tutti-scraper")

# Description of all valid filterable category IDs. The full mapping lives in
# the installed package (tutti_scraper reference), but the most common consumer
# category for this agent is bicycles, so we surface the relevant subset.
CATEGORY_HELP = {
    "bicycles": "Velos / Bicycles / Biciclette — bikes & e-bikes (the relevant one for e-MTB searches)",
    "sportOutdoor": "Sport & Freizeit / Sport & loisirs / Sport e tempo libero",
}


def _val(key: str, value: Any, default: Any = None) -> Any:
    if value is None:
        return default
    return value


@mcp.tool()
def tutti_search(
    query: str,
    lang: str = "de",
    max_results: int | None = None,
    detail: bool = False,
    sort: str = "timestamp",
    category: str | None = None,
    price_from: int | None = None,
    price_to: int | None = None,
    free_only: bool = False,
    canton: str | None = None,
    postcode: str | None = None,
    max_age_days: int | None = None,
    delay: float = 1.0,
    timeout: float = 30.0,
    max_retries: int = 5,
) -> str:
    """Search tutti.ch classified ads, keyless, via the tutti-scraper library.

    Examples:
      - tutti_search("E-Bike Trail 29 Zoll", max_results=20)
      - tutti_search("Mountainbike", category="bicycles", price_from=500, price_to=2000, canton="BE")
      - tutti_search("e mtb", lang="de", max_age_days=7, sort="price")

    Args:
        query: free-text search phrase (required), e.g. "e-bike mountainbike".
        lang: listing URL locale — "de" (default), "fr", or "it".
        max_results: stop after this many unique *matching* listings.
        detail: when True, visit each listing individually for full fields
            (GPS, full-res images, structured attributes) — slower. Default False
            keeps the fast summary fields.
        sort: "timestamp" (default), "price", or "relevance".
        category: pin to a tutti.ch categoryID, e.g. "bicycles". Skips auto
            category-split. (Group IDs raise ValueError.)
        price_from / price_to: price in CHF, inclusive (server-side).
        free_only: only free listings; cannot be combined with price_from/price_to.
        canton: 2-letter canton code, e.g. "BE", "TI" (client-side).
        postcode: only listings whose postcode starts with this value.
        max_age_days: only listings posted within the last N days.
        delay: seconds between HTTP requests (default 1.0; raise if rate-limited).
        timeout: seconds per HTTP response before retrying.
        max_retries: max attempts per request before giving up.

    Returns:
        JSON string of matched listings (flattened rows) plus result metadata.
    """
    if scrape is None:
        return json.dumps({"error": f"tutti-scraper failed to import: {_IMPORT_ERROR}"})

    try:
        result = scrape(
            query,
            lang=lang,
            detail=detail,
            sort=sort,
            max_results=max_results,
            delay=delay,
            timeout=timeout,
            max_retries=max_retries,
            category=category,
            price_from=price_from,
            price_to=price_to,
            free_only=free_only,
            canton=canton,
            postcode=postcode,
            max_age_days=max_age_days,
            verbose=False,
        )
    except ValueError as e:
        return json.dumps({"error": f"Invalid arguments: {e}"})
    except TuttiError as e:
        return json.dumps({"error": f"tutti.ch API error: {e}"})
    except Exception as e:  # noqa: BLE001 - surface any scrape failure as JSON
        return json.dumps({"error": f"Scrape failed: {type(e).__name__}: {e}"})

    # Trim rows to keep the tool response digestible: price, title, url, canton,
    # postcode, categoryKey, plus a couple of useful attributes if present.
    keys = [
        "id",
        "title",
        "price",
        "url",
        "canton",
        "postcode",
        "categoryKey",
        "sellerType",
        "formattedPrice",
        "maxAgeDays",
    ]
    flat: list[dict[str, Any]] = []
    for row in result.rows:
        entry = {k: row.get(k) for k in keys if k in row}
        flat.append(entry)

    return json.dumps(
        {
            "query": result.query,
            "lang": result.lang,
            "total_elements": result.total_elements,
            "returned": len(result.rows),
            "suggested_categories": result.suggested_categories,
            "listings": flat,
        },
        ensure_ascii=False,
    )


@mcp.tool()
def tutti_search_cli(
    query: str,
    lang: str = "de",
    out: str | None = None,
    no_detail: bool = False,
    sort: str = "timestamp",
    max_: int | None = None,
    delay: float = 1.0,
    timeout: float = 30.0,
    max_retries: int = 5,
    dry_run: bool = False,
    category: str | None = None,
    price_from: int | None = None,
    price_to: int | None = None,
    free_only: bool = False,
    canton: str | None = None,
    postcode: str | None = None,
    max_age_days: int | None = None,
    highlighted_only: bool = False,
) -> str:
    """Mirror of the tutti-scraper CLI: writes <out>.csv and <out>.json to disk.

    This is a convenience wrapper around the CLI for full-field export workflows.
    Default output base name is a slug of the query; files are written to the
    server's CWD. Returns the produced file paths.

    Args mirror the `tutti-scraper` CLI flags (see the project README).
    """
    import os
    import subprocess
    import sys

    script = os.path.join(os.path.dirname(__file__), "tutti_scraper.py")
    if not os.path.exists(script):
        # Fall back to the installed console entry point.
        cmd = [sys.executable, "-m", "tutti_scraper"]
        # (there is no -m entry; the packaged CLI is the `tutti-scraper` script)
        return json.dumps(
            {"error": f"CLI script not found at {script}; use the library `tutti_search` instead for this install"}
        )

    argv = [script, query, "--lang", lang]
    if out:
        argv += ["--out", out]
    if no_detail:
        argv += ["--no-detail"]
    if sort:
        argv += ["--sort", sort]
    if max_ is not None:
        argv += ["--max", str(max_)]
    argv += ["--delay", str(delay), "--timeout", str(timeout), "--max-retries", str(max_retries)]
    if dry_run:
        argv += ["--dry-run"]
    if category:
        argv += ["--category", category]
    if price_from is not None:
        argv += ["--price-from", str(price_from)]
    if price_to is not None:
        argv += ["--price-to", str(price_to)]
    if free_only:
        argv += ["--free-only"]
    if canton:
        argv += ["--canton", canton]
    if postcode:
        argv += ["--postcode", postcode]
    if max_age_days:
        argv += ["--max-age-days", str(max_age_days)]
    if highlighted_only:
        argv += ["--highlighted-only"]

    cp = subprocess.run(argv, capture_output=True, text=True)
    if cp.returncode != 0:
        return json.dumps({"error": f"CLI failed (rc={cp.returncode}): {cp.stderr[-2000:]}"})
    base = out or "".join(c if c.isalnum() else "_" for c in query).strip("_").lower()
    return json.dumps({"csv": os.path.abspath(base + ".csv"), "json": os.path.abspath(base + ".json")})


@mcp.tool()
def tutti_categories() -> str:
    """List tutti.ch categories relevant to this agent's searches (cars, bikes, etc.).

    Returns a curated subset of the valid filterable category IDs that can be
    passed to `tutti_search(category=...)`. The full mapping is in the
    tutti-scraper package reference.
    """
    curated = {k: v for k, v in CATEGORY_HELP.items()}
    return json.dumps(
        {
            "note": "Group IDs are NOT accepted as a filter. For full list see tutti-scraper docs.",
            "categories": curated,
        },
        ensure_ascii=False,
    )


def main() -> None:
    """Console entry point for the `tutti-mcp` script."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
