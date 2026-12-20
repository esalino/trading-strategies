"""Read stock screener CSV exports downloaded from TradingView, or fetch the same
results straight from the screener's backend.

The fetch uses the undocumented endpoint behind TradingView's web screener, so
it can change or break without notice. The query is the JSON payload the web app
sends: open the screener, open DevTools > Network, find the request to
`standalone-screener/scan`, and copy its payload.
"""

import csv
import json
import urllib.error
import urllib.request
from pathlib import Path

# The `version` parameter is the web app's own; if requests start failing, copy
# the current Request URL from DevTools.
SCREENER_URL = (
    "https://screener-facade.tradingview.com/screener-facade/api/v1/"
    "standalone-screener/scan?screener_key=stock&version=67"
)
PAGE_SIZE = 500


def read_screener_csv(path: Path) -> list[dict[str, str]]:
    """Return one dict per row, keyed by the CSV's column headers.

    Every export has a 'Symbol' column; the other columns depend on how the
    screener was set up.
    """
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if rows and "Symbol" not in rows[0]:
        raise ValueError(f"{path} has no 'Symbol' column; is it a TradingView screener export?")
    return rows


def fetch_screener(query: dict, url: str = SCREENER_URL) -> list[dict]:
    """Run a screener query and return every matching row.

    The query's own `range` is ignored: all results are fetched, a page at a
    time. Rows are keyed like a CSV export where it matters: the ticker column
    becomes 'Symbol' (bare, e.g. 'MSFT'), 'Exchange' and 'Description'. Other
    columns are keyed by their id plus any params, e.g. 'Change (TimeResolution1D)'.
    """
    rows: list[dict] = []
    total = None
    while total is None or len(rows) < total:
        page = _post(url, {**query, "range": [len(rows), len(rows) + PAGE_SIZE]})
        total = page["totalCount"]
        page_rows = _rows_from_columns(page["data"], query["columns"])
        if not page_rows:
            break
        rows.extend(page_rows)
    if len(rows) != total:
        raise RuntimeError(f"screener reported {total} matches but returned {len(rows)}")
    return rows


def write_screener_csv(rows: list[dict], path: Path) -> None:
    """Write fetched rows in the same shape read_screener_csv() reads."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = list(rows[0]) if rows else ["Symbol"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def _post(url: str, payload: dict) -> dict:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={
            "Content-Type": "application/json",
            "Origin": "https://www.tradingview.com",
            "Referer": "https://www.tradingview.com/",
            "User-Agent": "Mozilla/5.0",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            body = json.load(response)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"screener request failed: HTTP {e.code}: {e.read()[:500]!r}") from e
    if body.get("error"):
        raise RuntimeError(f"screener request failed: {body['error']}")
    return body


def _rows_from_columns(columns: list[dict], requested: list[dict]) -> list[dict]:
    """The response is column-major: one entry per requested column, in request
    order, each with a value per row. Turn it into one dict per row."""
    if [c["id"] for c in columns] != [c["id"] for c in requested]:
        raise RuntimeError("screener response columns don't match the query's columns")
    rows: list[dict] = []
    for column, spec in zip(columns, requested):
        name = _column_name(spec)
        for i, value in enumerate(column["rawValues"]):
            if i == len(rows):
                rows.append({})
            if column["id"] == "TickerUniversal":
                rows[i].update({
                    "Symbol": value["name"],
                    "Exchange": value["exchange"],
                    "Description": value["description"],
                })
            else:
                rows[i][name] = json.dumps(value) if isinstance(value, (dict, list)) else value
    return rows


def _column_name(column: dict) -> str:
    params = column.get("params") or {}
    return f"{column['id']} ({', '.join(map(str, params.values()))})" if params else column["id"]
