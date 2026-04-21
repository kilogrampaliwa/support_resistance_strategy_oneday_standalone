# Support & Resistance Strategy — Standalone Backtest

A self-contained backtesting engine for a support/resistance Forex trading strategy.
No database required — runs from a single CSV file and writes results to a CSV output.

> Part of a larger bachelor's thesis project:
> [support_resistance_strategy_analysis_datapart](https://github.com/kilogrampaliwa/support_resistance_strategy_analysis_datapart)
> — full pipeline with PostgreSQL storage, batch processing, and statistical analysis.

---

## What it does

At every candle in the dataset the pipeline:

1. **Detects S/R levels** — combines pivot high/low detection with price-frequency histograms
   across four lookback windows (50, 100, 200, all bars), merges nearby zones, and deduplicates.
2. **Estimates trend direction** — three independent algorithms each return `UP` / `DOWN` / `NEUTRAL`:
   - `linear` — slope of a fitted line over the last 20 `weighted_avg` bars
   - `quadratic` — derivative of a fitted parabola at the last point
   - `candle` — cumulative score of recognised candlestick patterns (Doji, Engulfing, Hammer, Morning Star, …)
3. **Sets TP/SL targets** — assigns Take Profit and Stop Loss at the 3rd S/R level above and below price.
4. **Validates outcomes** — scans forward to find whether each trade hits TP, SL, or expires after 7 days.

All three direction methods run at every cutoff point so their results can be compared directly.

---

## Quickstart

```bash
pip install -r requirements.txt

python run.py path/to/EURUSD_H1.txt
```

Sample output:

```
Loading EURUSD_H1.txt...
  148 032 rows | 2003-05-05 → 2024-01-12

Backtesting 2952 cutoff points (step=50, timeframe=H1)...
    295/2952 | 2004-02-10 06:00:00 | lin=TAKE_PROFIT   quad=STOP_LOSS    cnd=TAKE_PROFIT
   ...

Results saved → results.csv  (2952 rows)

── Win rates (TAKE_PROFIT / decided trades) ───────────────
  linear        58.3%   (1243/2132 decided)
  quadratic     55.1%   (1198/2174 decided)
  candle        52.7%   ( 891/1690 decided)
```

---

## Options

```bash
python run.py <csv_file> [--timeframe H1|D1] [--step N] [--start-bar N] [--output FILE]

  --timeframe   H1 or D1 — selects S/R detection parameters (default: H1)
  --step        analyze every Nth candle (default: 50; use 1 for full backtest)
  --start-bar   first candle index to use as cutoff (default: 400)
  --output      output CSV path (default: results.csv)
```

---

## Input format

CSV or TXT, **no header**, comma-separated:

```
20010102,000000,0.56170,0.56220,0.56140,0.56220,0.56190
date,    time,  open,   high,   low,    close,  weighted_avg
```

- `date` — `YYYYMMDD`
- `time` — `HHMMSS` (zero-padded to 6 digits)
- `weighted_avg` — used by the linear and quadratic direction methods

Typical source: MetaTrader 4/5 history export, ForexTester, Dukascopy.

---

## Output columns

One row per cutoff candle, columns prefixed `lin_` / `quad_` / `cnd_` per method:

| Column | Description |
|--------|-------------|
| `open_price` | Close price at the cutoff candle |
| `open_datetime` | Cutoff timestamp |
| `lin_direction` | `UP` / `DOWN` / `NEUTRAL` (linear method) |
| `lin_tp_long` / `lin_sl_long` | TP and SL levels for a LONG trade |
| `lin_outcome` | `TAKE_PROFIT` / `STOP_LOSS` / `MAX_DURATION` / `INVALID` / `NO_FUTURE_DATA` |
| `lin_close_date` | Date the trade closed or expired |
| *(same columns for `quad_` and `cnd_`)* | |

---

## Project structure

```
run.py                          ← CLI entry point (~115 lines)
one_day_proceeding/
  one_day_proceeding.py         ← Orchestrator: splits data, runs all three methods
  levels_finder/                ← Pivot + frequency-based S/R detection
  levels_handler/               ← Multi-window merge, dedup, mirror fill
  direction_guesser/            ← linear / quadratic / candle algorithms
  trade_maker/                  ← TP/SL assignment from level list
  trade_finalizer/              ← Forward scan for TP/SL hit
  one_day_output/               ← Flatten all-methods result to a flat dict
settings_jsons/
  level_finder_settings.json    ← Detection sensitivity per timeframe
  trade_maker_settings.json     ← TP/SL indices, max duration, padding
```

---

## Configuration

`settings_jsons/level_finder_settings.json` — detection sensitivity per timeframe:

```json
"H1": {
  "back_window_size": 336,
  "pivot_window":     48,
  "strong_freq_bin":  0.00015,
  "simple_freq_bin":  0.0005,
  "merge_margin":     0.002
}
```

`settings_jsons/trade_maker_settings.json` — trade signal parameters:

```json
"trade_maker": {
  "tp_level_index":  3,
  "sl_level_index": -3,
  "max_duration":   {"value": 7, "unit": "days"}
}
```

---

## Dependencies

```
pandas >= 1.5
numpy  >= 1.23
```

No database. No external API calls.
