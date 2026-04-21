#!/usr/bin/env python3
"""
run.py — S/R strategy backtest runner (no database required)

Loads an OHLC CSV, iterates over candle cutoff points, and runs the full
support/resistance pipeline at each one. All three direction methods
(linear regression, quadratic regression, candlestick patterns) are evaluated
in parallel at every cutoff. Results are written to a CSV file.

Usage:
    python run.py data/EURUSD_H1.txt
    python run.py data/EURUSD_H1.txt --timeframe D1
    python run.py data/EURUSD_H1.txt --step 10 --start-bar 500 --output out.csv

Input CSV format (no header, comma-separated):
    20010102,000000,0.56170,0.56220,0.56140,0.56220,0.56190
    date,    time,  open,   high,   low,    close,  weighted_avg
"""

import argparse
import sys
from pathlib import Path

import pandas as pd

from one_day_proceeding.one_day_proceeding import OneDayProceeding
from one_day_proceeding.one_day_output.one_day_output import OneDayOutput

LEVEL_SETTINGS = "settings_jsons/level_finder_settings.json"
TRADE_SETTINGS = "settings_jsons/trade_maker_settings.json"


def load_ohlc(path: Path) -> pd.DataFrame:
    df = pd.read_csv(
        path,
        names=["date", "hour", "open", "high", "low", "close", "w_avre"],
        header=None,
    )
    df["datetime"] = pd.to_datetime(
        df["date"].astype(str) + df["hour"].astype(str).str.zfill(6),
        format="%Y%m%d%H%M%S",
    )
    df.set_index("datetime", inplace=True)
    return df


def run_backtest(
    df: pd.DataFrame,
    timeframe: str,
    step: int,
    start_bar: int,
    output_path: str,
) -> pd.DataFrame:
    cutoff_bars = list(range(start_bar, len(df) - 1, step))
    total = len(cutoff_bars)
    rows = []

    print(f"Backtesting {total} cutoff points (step={step}, timeframe={timeframe})...")

    for i, bar_idx in enumerate(cutoff_bars):
        cutoff = df.index[bar_idx]
        try:
            processor = OneDayProceeding(
                df=df,
                cutoff_datetime=cutoff,
                timeframe=timeframe,
                level_finder_settings_path=LEVEL_SETTINGS,
                trade_maker_settings_path=TRADE_SETTINGS,
            )
            results = processor.run_all_methods()
            row = OneDayOutput.from_all_methods(results)
            rows.append(row)
        except Exception as e:
            print(f"  [WARN] bar {bar_idx} ({cutoff}): {e}", file=sys.stderr)
            continue

        if (i + 1) % max(1, total // 10) == 0 or i == total - 1:
            r = rows[-1]
            print(
                f"  {i + 1:>5}/{total} | {cutoff} "
                f"| lin={r.get('lin_outcome', '?'):<12} "
                f"quad={r.get('quad_outcome', '?'):<12} "
                f"cnd={r.get('cnd_outcome', '?')}"
            )

    results_df = pd.DataFrame(rows)
    results_df.to_csv(output_path, index=False)
    return results_df


def print_summary(results_df: pd.DataFrame) -> None:
    print("\n── Win rates (TAKE_PROFIT / decided trades) ───────────────")
    for method, prefix in [("linear", "lin"), ("quadratic", "quad"), ("candle", "cnd")]:
        col = f"{prefix}_outcome"
        if col not in results_df.columns:
            continue
        decided = results_df[col].isin(["TAKE_PROFIT", "STOP_LOSS"])
        wins = (results_df[col] == "TAKE_PROFIT").sum()
        total = decided.sum()
        pct = 100 * wins / total if total > 0 else 0.0
        print(f"  {method:<12}  {pct:5.1f}%   ({wins}/{total} decided)")
    print()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="S/R strategy backtest — run all three direction methods, output to CSV"
    )
    parser.add_argument("csv_file", help="Path to OHLC CSV/TXT file")
    parser.add_argument("--timeframe", default="H1", choices=["H1", "D1"],
                        help="Timeframe label used for S/R settings lookup (default: H1)")
    parser.add_argument("--step", type=int, default=50,
                        help="Analyze every Nth candle (default: 50)")
    parser.add_argument("--start-bar", type=int, default=400,
                        help="First candle index to use as cutoff (default: 400)")
    parser.add_argument("--output", default="results.csv",
                        help="Output CSV path (default: results.csv)")
    args = parser.parse_args()

    path = Path(args.csv_file)
    if not path.exists():
        print(f"[ERROR] File not found: {path}", file=sys.stderr)
        sys.exit(1)

    print(f"Loading {path.name}...")
    df = load_ohlc(path)
    print(f"  {len(df):,} rows | {df.index[0]} → {df.index[-1]}\n")

    results_df = run_backtest(df, args.timeframe, args.step, args.start_bar, args.output)

    print(f"\nResults saved → {args.output}  ({len(results_df)} rows)")
    print_summary(results_df)


if __name__ == "__main__":
    main()
