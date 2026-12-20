# Minervini

Picks stocks using Mark Minervini's trend template plus some earnings and
liquidity checks. The **Minervini Metrics** TradingView indicator
([minervini_metrics.pine](minervini_metrics.pine)) checks each stock against the
criteria. A Python scan loads each stock from a starting list into TradingView,
reads the indicator's results, and keeps the stocks that pass every mandatory
criterion.

## Prerequisites

- TradingView Desktop running and connected through
  [tradingview-mcp](https://github.com/tradesdontlie/tradingview-mcp), cloned to
  `~/Repos/tradingview-mcp`. Set the `TV_CLI` environment variable if it lives elsewhere.
  - The scan uses a `--no-wait` option on `tv symbol` that is a local change to
    that clone, not in the upstream repo yet. Without it the scan fails with an
    unknown-option error.
- The **Minervini Metrics** indicator added to the active chart and visible.
- [uv](https://docs.astral.sh/uv/) installed.

## Process

### Daily run

```sh
uv run minervini-run              # fetch the starting list, then scan it (steps 1-2)
uv run minervini-run --limit 5    # quick test on the first 5 stocks
```

The fetched list and the scan results share a timestamp in `results/`:
`screener_<ts>.csv`, `scan_<ts>.jsonl` and `scan_<ts>_watchlist.txt`/`.json`.

### 1. Get the starting list from the TradingView screener

A TradingView stock screener narrows the market down to candidates. Its filters
are in [screener_query.json](screener_query.json):

- US stocks, primary listings only
- Price above MA 50, MA 50 above MA 150, MA 150 above MA 200
- Diluted EPS up more than 19.99% year over year (latest quarter)
- Revenue growth above 0% year over year (latest quarter)
- 30-day average volume above 200K shares

Fetch the matches straight from the screener:

```sh
uv run minervini-fetch            # writes results/screener_<timestamp>.csv
```

This calls the undocumented endpoint behind TradingView's web screener
(`SCREENER_URL` in [tradingview/screener.py](../../tradingview/screener.py)), so it
can break without notice. No login needed; prices are delayed 15 minutes.

`screener_query.json` is exactly the payload the web app sends. To change the
filters, edit the screen in the web app, then open DevTools > Network, find the
request to `standalone-screener/scan`, and paste its payload over the file. If
requests start failing, also check that request's URL against `SCREENER_URL`.
The URL includes a `version` number that may change.

Alternatively, export the screen as CSV from the web app into `data/` (create the
folder if it doesn't exist; git ignores it) and scan that, as in step 2.

### 2. Scan and filter

```sh
uv run minervini-scan                       # uses the newest CSV in data/
uv run minervini-scan path/to/export.csv    # or a specific export (or fetched results/screener_*.csv)
uv run minervini-scan --limit 5             # quick test on the first 5 stocks
```

This loads each stock on the chart (about 1 second each) and reads the
indicator's table. The chart goes back to its original stock when the scan
finishes.

**Keep the mouse off the chart while the scan runs.** Pass/fail comes from the
table, which is unaffected. But the data-window values saved with each stock
follow the crosshair, and a stock is flagged if they don't match the table.

When the scan finishes, it keeps only the stocks that pass all of the mandatory
criteria, which are rows 1-9 of the indicator's table:

1. MA 150 above MA 200
2. MA 50 above MA 150
3. Price above MA 50
4. MA 200 rising every day for at least 22 days in a row (1 month)
5. Price at least 25% above its 52-week low
6. Price within 25% of its 52-week high
7. Weighted RS vs SPY at least 10%
8. Diluted EPS up at least 20% year over year (latest quarter)
9. 30-day average volume at least 200K shares

Rows 10-15 are not mandatory. Instead they rank the stocks that pass: the
more of them a stock meets, the higher it goes. In order of priority:

10. EPS growth trending up
11. Revenue growth trending up
12. Net margin growth trending up
13. Latest quarter's EPS beat the analysts' estimate
14. Latest quarter's diluted EPS is positive (a profit, not a loss)
15. Latest quarter's revenue up at least 15% year over year

Ties are broken one row at a time, from 10 down to 15. A stock that meets the
row ranks above one that doesn't. When two stocks both meet it, or both miss
it, the stronger result ranks higher:

- 10-12: how many quarters in a row the trend has gone up. Up 2 quarters beats
  up 1, and down 1 beats down 3.
- 13: the earnings surprise %. A beat by 5% ranks above a beat by 2%, and a
  2% miss ranks above a 6% miss.
- 14: the latest quarter's diluted EPS, in dollars.
- 15: the latest quarter's YoY revenue growth %.

A row with no value (not enough quarters of data, no analyst estimate) ranks
below any value. Only stocks still tied on every row keep their order from the
CSV.

The criteria lists are `MANDATORY_CRITERIA` and `OPTIONAL_CRITERIA` (in
priority order) in [watchlist.py](watchlist.py).

To rebuild the watchlist from an existing scan without loading the stocks again
(for example after an interrupted run):

```sh
uv run minervini-watchlist                          # newest scan in results/
uv run minervini-watchlist results/scan_<timestamp>.jsonl
```

### 3. Review the results

Both files go to [results/](results/), which git ignores:

- `scan_<timestamp>.jsonl` has one line per stock: the indicator's table rows,
  its data-window values, and the original CSV row.
- `scan_<timestamp>_watchlist.txt` lists the stocks that passed, comma-separated
  and best ranked first. Import it into TradingView as a watchlist.
- `scan_<timestamp>_watchlist.json` has the same stocks in the same order, as
  an array with each stock's rank, which optional criteria it meets, the
  measured values used to break ties (`optional_measures`), and its
  full scan record (table rows, data-window values and CSV row).

The scan also prints the passing stocks in rank order with the optional
criteria each one meets, and how many stocks failed each mandatory criterion.
