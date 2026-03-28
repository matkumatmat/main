# Confluence Indicator Suite — Design Spec
**Date:** 2026-03-29
**Files:**
- `pinescript/confluence-overlay.pine`
- `pinescript/confluence-oscillator.pine`
**Pine Script Version:** v6
**Type:** Two-file `indicator()` suite

---

## Overview

A two-file Pine Script v6 indicator suite for confluence analysis. Designed to be added together to a single TradingView chart as companion indicators.

- **`confluence-overlay.pine`** — `overlay=true` — Bollinger Bands, VWAP, Volume Profile (Visible Range) rendered directly on candlestick chart
- **`confluence-oscillator.pine`** — `overlay=false` — RSI(1000), MACD, MA(MACD) rendered in a separate pane below

**Key constraint:** All drawing uses `xloc.bar_time` exclusively. No `xloc.bar_index`. VP redraws every bar (delete + recreate). This ensures zoom/pan always updates correctly — no static artifacts.

---

## File 1: `confluence-overlay.pine`

### Strategy Declaration
```pine
//@version=6
indicator("K Quant — Confluence Overlay", overlay=true,
          max_lines_count=500, max_labels_count=500)
```

### Inputs

| Group | Input | Type | Default | Range |
|-------|-------|------|---------|-------|
| Bollinger Bands | Period | int | 20 | 5–200 |
| Bollinger Bands | StdDev Multiplier | float | 2.0 | 0.5–5.0, step 0.5 |
| Bollinger Bands | Show Middle Band | bool | true | — |
| Bollinger Bands | Upper/Lower Color | color | #90CAF9 | — |
| Bollinger Bands | Middle Color | color | #B0BEC5 | — |
| VWAP | Show VWAP | bool | true | — |
| VWAP | Timeframe | string | "D" | "D"/"W"/"M" via input.timeframe |
| VWAP | Color | color | #00BCD4 | — |
| Volume Profile | Bins | int | 50 | 10–200 |
| Volume Profile | POC Color | color | #FFD700 | — |
| Volume Profile | Value Area Color | color | #42A5F5 | — |
| Volume Profile | Other Bins Color | color | #546E7A | — |
| Volume Profile | Bar Width % | int | 15 | 5–30 |

### Feature 1: Bollinger Bands

- **Basis:** `ta.sma(close, bb_period)`
- **Upper:** `basis + bb_mult * ta.stdev(close, bb_period)`
- **Lower:** `basis - bb_mult * ta.stdev(close, bb_period)`
- **Visuals:**
  - Upper and Lower: solid lines, `bb_upper_lower_col`
  - Fill between upper and lower: same color, 85% transparent
  - Middle: dotted line, `bb_middle_col`, only shown if `show_middle` = true

### Feature 2: VWAP

- **Anchor detection:** `request.security(syminfo.tickerid, vwap_tf, time, lookahead=barmerge.lookahead_on)` — detect new period via `ta.change()`
- **Accumulation:** Reset `cum_vol` and `cum_pv` on each new anchor period. Each bar: `cum_pv += hlc3 * volume`, `cum_vol += volume`, `vwap = cum_pv / cum_vol`
- **Visuals:** Single solid line, `vwap_col`

### Feature 3: Volume Profile (Visible Range)

**Architecture:** Redraw-every-bar approach.
- Delete all existing VP lines on each bar
- Recalculate using all visible bars
- Redraw from scratch

**Calculation:**
1. Determine visible range: `chart.left_visible_bar_time` to `chart.right_visible_bar_time`
2. Find price range: `highest_high` and `lowest_low` across all visible bars
3. Divide price range into `vp_bins` equal-height buckets
4. For each visible candle: assign its volume to the bucket containing its `hlc3`
5. POC = bucket with highest volume
6. VAH/VAL: iterate from POC outward (up and down) until 70% of total visible volume is captured

**Visuals:**
- Horizontal lines drawn from right edge of chart, width proportional to bucket volume
- `xloc.bar_time` — anchored to current bar time on right edge
- Line lengths scaled: `(bucket_vol / max_bucket_vol) * max_width_bars`
- POC line: `vp_poc_col`
- VAH/VAL bucket lines: `vp_va_col`
- All other buckets: `vp_other_col`
- Redrawn every bar — automatically updates on zoom/pan

---

## File 2: `confluence-oscillator.pine`

### Indicator Declaration
```pine
//@version=6
indicator("K Quant — Confluence Oscillator", overlay=false)
```

### Inputs

| Group | Input | Type | Default | Range |
|-------|-------|------|---------|-------|
| RSI | Period | int | 1000 | 14–2000 |
| RSI | Overbought | float | 70 | — |
| RSI | Oversold | float | 30 | — |
| RSI | Color | color | #4CAF50 | — |
| MACD | Fast Length | int | 12 | 2–50 |
| MACD | Slow Length | int | 26 | 2–200 |
| MACD | Signal Length | int | 9 | 2–50 |
| MACD | MACD Line Color | color | #2196F3 | — |
| MACD | Signal Line Color | color | #FF5252 | — |
| MACD | Histogram Up Color | color | #4CAF50 | — |
| MACD | Histogram Down Color | color | #FF5252 | — |
| MA(MACD) | Period | int | 1 | 1–200 |
| MA(MACD) | Color | color | #FFD700 | — |

### Feature 1: RSI

- **Calculation:** `ta.rsi(close, rsi_period)`
- **Visuals:**
  - RSI: solid line, `rsi_col`
  - OB level: horizontal dotted line at `rsi_ob` value
  - OS level: horizontal dotted line at `rsi_os` value
  - OB/OS lines: `color.new(color.gray, 50)`, `line.style_dotted`
- **Scale:** RSI plotted on its own scale (0–100)

### Feature 2: MACD

- **Calculation:**
  - `macd_line = ta.ema(close, macd_fast) - ta.ema(close, macd_slow)`
  - `signal_line = ta.ema(macd_line, macd_signal)`
  - `histogram = macd_line - signal_line`
- **Visuals:**
  - Histogram: `plot.style_histogram`, green if `histogram >= 0` else red
  - MACD line: solid line, `macd_line_col`
  - Signal line: solid line, `macd_signal_col`

### Feature 3: MA of MACD

- **Calculation:** `ta.sma(macd_line, ma_period)`
- **Visuals:** Solid line, `ma_macd_col` (default yellow)
- When `ma_period = 1`: MA(MACD) = MACD line itself (period 1 SMA = identity)

---

## Constraints & Assumptions

- Chart TF: no restriction — works on any TF
- VP Visible Range: performance scales with visible bar count × bins. 50 bins is safe default.
- `max_lines_count=500` in overlay — VP with 50 bins uses 50 lines, leaving 450 for future
- No `xloc.bar_index` anywhere — prevents static rendering bug from wrap-alpha session
- VWAP resets on configurable TF anchor — user picks D/W/M via `input.timeframe`
- RSI(1000) functions as trend gauge (above/below 50), not momentum signal — by design

---

## Visual Summary

### confluence-overlay.pine (on chart)
```
┌─────────────────────────────────────────────────┐
│  BB Upper ────────────────────────────────────  │
│  [fill]                                          │
│  BB Middle · · · · · · · · · · · · · · · · · ·  │
│  VWAP ──────────────────────────────────────    │
│  [candles]                                       │
│  [fill]                                          │
│  BB Lower ────────────────────────────────────  │
│                                          │VP bars│
└─────────────────────────────────────────────────┘
```

### confluence-oscillator.pine (pane below)
```
┌─────────────────────────────────────────────────┐
│  OB · · · · · · · · · · · · · · · · · · · · ·   │
│  RSI ──────────────────────────────────────     │
│  OS · · · · · · · · · · · · · · · · · · · · ·   │
│  ────────────────── zero ───────────────────    │
│  [MACD histogram]  MA(MACD) ───  MACD ──        │
│                              Signal ──           │
└─────────────────────────────────────────────────┘
```
