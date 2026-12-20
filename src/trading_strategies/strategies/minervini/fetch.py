"""Fetch the starting list from the TradingView screener and save it as a CSV
that minervini-scan can read, in place of a manual export.

The screener's filters are the web app's request payload, saved in
screener_query.json. To change the filters, edit the screen in the web app, then
copy the new payload from DevTools (Network > standalone-screener/scan) over that file.

    uv run minervini-fetch                  # writes results/screener_<timestamp>.csv
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from trading_strategies.tradingview.screener import fetch_screener, write_screener_csv

HERE = Path(__file__).parent
QUERY_PATH = HERE / "screener_query.json"
RESULTS_DIR = HERE / "results"


def fetch(query_path: Path = QUERY_PATH, out: Path | None = None) -> Path:
    """Run the screener query and write the matches to a CSV. Returns its path."""
    query = json.loads(query_path.read_text())
    rows = fetch_screener(query)
    out = out or RESULTS_DIR / f"screener_{datetime.now():%Y-%m-%d_%H%M%S}.csv"
    write_screener_csv(rows, out)
    print(f"Fetched {len(rows)} symbols from the screener -> {out}")
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--query", type=Path, default=QUERY_PATH,
                        help=f"Screener request payload (default: {QUERY_PATH.name})")
    parser.add_argument("--out", type=Path, help="CSV output path (default: results/screener_<timestamp>.csv)")
    args = parser.parse_args()
    try:
        fetch(args.query, args.out)
    except (RuntimeError, OSError) as e:
        sys.exit(f"Screener fetch failed: {e}")


if __name__ == "__main__":
    main()
