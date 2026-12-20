"""Full daily workflow: fetch a fresh starting list from the TradingView screener,
then scan it and build the watchlist.

Same requirements as minervini-scan (TradingView Desktop running with the
"Minervini Metrics" indicator visible). The screener CSV and the scan results
share a timestamp in results/: screener_<ts>.csv, scan_<ts>.jsonl,
scan_<ts>_watchlist.txt/.json.

    uv run minervini-run
    uv run minervini-run --limit 5          # quick test on the first 5 symbols
"""

import argparse
import sys

from trading_strategies.strategies.minervini.fetch import fetch
from trading_strategies.strategies.minervini.scan import add_scan_options, run_scan


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    add_scan_options(parser)
    args = parser.parse_args()

    try:
        csv_path = fetch()
    except (RuntimeError, OSError) as e:
        sys.exit(f"Screener fetch failed: {e}")
    scan_path = csv_path.with_name(csv_path.stem.replace("screener_", "scan_", 1) + ".jsonl")
    run_scan(csv_path, scan_path, args.limit, args.timeout, args.poll)


if __name__ == "__main__":
    main()
