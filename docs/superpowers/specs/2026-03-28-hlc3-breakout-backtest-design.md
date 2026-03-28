# HLC3 Breakout Backtest — Design Spec
**Date:** 2026-03-28
**File:** `pinescript/hlc3-breakout-backtest.pine`
**Pine Script Version:** v6
**Type:** `strategy()` (backtest), separate from wrap-indicator

---

## Overview

Backtest the hypothesis: **when price rejects H4 PDH and subsequently breaks H4 previous HLC3, the move continues in breakout direction.**

Two entries per setup:
1. **Entry 1** — market order at the moment of HLC3 break
2. **Entry 2** — limit order on retrace back to HLC3

Trend context determined by 25-period Daily PDH window (lower highs majority = bearish, higher highs = bullish). Two-directional: short in bearish context, long in bullish context.

---

## Architecture

Single `.pine` file, `strategy()` type.

```pine
strategy("K Quant — HLC3 Breakout Backtest", overlay=true,
         pyramiding=2,
         initial_capital=10000,
         default_qty_type=strategy.percent_of_equity,
         default_qty_value=50,
         commission_type=strategy.commission.percent,
         commission_value=0.05,
         slippage=1)
```

- `pyramiding=2` — allows Entry 1 + Entry 2 same direction
- `default_qty_value=50` — 50% equity per entry (max 100% when both active)
- Commission 0.05% = realistic crypto futures

---

## Feature 1: Trend Filter (25 Daily PDH Window)

**Data source:** `request.security(syminfo.tickerid, "D", high[1])` — previous confirmed daily high

**Logic:**
- Collect last 25 daily PDH values into an array
- Count how many periods are "lower high" (pdh[i] < pdh[i-1])
- `lower_high_count / (window - 1) >= threshold` → **bearish context**
- `higher_high_count / (window - 1) >= threshold` → **bullish context**
- Neither → **neutral, no trades**

**Inputs:**
- `pdh_window` — int, default 25, range 5–50
- `trend_threshold_pct` — float, default 50.0 (%), range 30–80

---

## Feature 2: Setup Conditions

**H4 data (fetched once per bar):**
```
h4_hlc3_prev = request.security(syminfo.tickerid, "240", hlc3[1])
h4_pdh_prev  = request.security(syminfo.tickerid, "240", high[1])
h4_pdl_prev  = request.security(syminfo.tickerid, "240", low[1])
```

**Bearish setup conditions:**
1. **PDH rejection:** `high[1] >= h4_pdh_prev and close[1] < h4_pdh_prev`
   - Previous H1 candle wick touched/exceeded PDH but closed below it
2. **HLC3 break:** `close < h4_hlc3_prev`
   - Current H1 candle close body breaks below HLC3

Sequence: rejection must happen BEFORE break. Implementation:
- `var bool pdh_rejected = false` — set true when condition 1 fires, reset after 3 bars or when HLC3 break triggers entry
- Entry 1 only fires if `pdh_rejected == true` at the time of HLC3 break

**Bullish setup (mirror):**
1. PDL rejection: `low[1] <= h4_pdl_prev and close[1] > h4_pdl_prev`
2. HLC3 break upward: `close > h4_hlc3_prev`

---

## Feature 3: Entry Logic

### Entry 1 — Market on Break

Fires on the bar where HLC3 break is confirmed (close body crosses).

```
Bearish:
  entry_price = close (market, next bar open)
  sl          = h4_hlc3_prev * (1 + sl_pct / 100)
  tp          = entry_price - (sl - entry_price) * rr_ratio

Bullish (mirror):
  sl          = h4_hlc3_prev * (1 - sl_pct / 100)
  tp          = entry_price + (entry_price - sl) * rr_ratio
```

### Entry 2 — Limit on Retrace

After Entry 1 fires, place limit order at HLC3 level.

```
Bearish:
  limit_price = h4_hlc3_prev
  sl          = h4_hlc3_prev * (1 + sl_pct / 100)
  tp          = limit_price - (sl - limit_price) * rr_ratio
```

- Cancel limit if price rises above Entry 1 SL (setup invalidated)
- Cancel limit if new H4 bar starts (HLC3 reference changes)

**State tracking (var variables):**
```pine
var bool  entry1_active   = false
var float entry1_sl       = na
var float setup_hlc3      = na   // HLC3 locked at Entry 1 bar
var int   setup_bar_index = na   // for timeout
```

---

## Feature 4: Position Management

- Each entry (`"Short1"`, `"Short2"` / `"Long1"`, `"Long2"`) managed independently via `strategy.exit()`
- SL and TP set at entry time via `strategy.exit(stop=sl, limit=tp)`
- No trailing stop (keep simple for clean backtest)
- Reset state vars when both positions closed

---

## Feature 5: Visuals

| Element | Spec |
|---------|------|
| H4 HLC3 line | Yellow dotted, spans prev H4 period open → close |
| H4 PDH/PDL line | White solid, spans prev H4 period open → close |
| Labels | "HLC3", "PDH", "PDL" at right end, `size.tiny` |
| Context background | Green tint (bullish) / Red tint (bearish), 90% transparent, togglable |
| Entry arrows | Auto from Pine Script strategy |

---

## Inputs Summary

| Input | Type | Default | Range |
|-------|------|---------|-------|
| PDH Window | int | 25 | 5–50 |
| Trend Threshold % | float | 50.0 | 30–80 |
| SL % from HLC3 | float | 1.0 | 0.1–5.0 |
| RR Ratio | float | 1.0 | 0.5–5.0 |
| Show Context Background | bool | true | — |

---

## Constraints & Assumptions

- Chart must be on H1 (indicator fetches H4 data via `request.security`)
- No repainting: all HTF data uses `high[1]`, `hlc3[1]` inside security context
- `pyramiding=2` — max 2 open positions same direction simultaneously
- Entry 2 limit order auto-cancelled on new H4 bar (via `strategy.cancel`)
- Neutral context (neither majority bullish nor bearish) = no new entries
