# HLC3 Breakout Backtest Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Pine Script v6 strategy that backtests the hypothesis — H4 PDH rejection followed by H4 HLC3 break = breakout continuation, with dual entry (market + limit retrace).

**Architecture:** Single `.pine` strategy file. Trend context from 25-period Daily PDH window. H4 HTF data fetched via `request.security`. Two entries per setup: Entry 1 = market on break, Entry 2 = limit at HLC3 retrace. State managed via `var` variables.

**Tech Stack:** Pine Script v6, TradingView Strategy Tester (no external test runner — verification is visual in TradingView Pine Editor on H1 chart).

---

## File Structure

| File | Action |
|------|--------|
| `pinescript/hlc3-breakout-backtest.pine` | CREATE — entire strategy |

No other files touched. This is a standalone script completely separate from `wrap-indicator-pinescript(alpha).pine`.

---

### Task 1: Script Scaffold + All Inputs

**Files:**
- Create: `pinescript/hlc3-breakout-backtest.pine`

- [ ] **Step 1: Create the file with strategy declaration and all inputs**

```pine
//@version=6
strategy("K Quant — HLC3 Breakout Backtest", overlay=true,
         pyramiding        = 2,
         initial_capital   = 10000,
         default_qty_type  = strategy.percent_of_equity,
         default_qty_value = 50,
         commission_type   = strategy.commission.percent,
         commission_value  = 0.05,
         slippage          = 1)

// ═══════════════════════════════════════════════════════════
// INPUTS
// ═══════════════════════════════════════════════════════════

const string G_TREND = "Trend Filter"
int   pdh_window        = input.int(25,   "PDH Window (Daily bars)",  minval=5,   maxval=50,  group=G_TREND)
float trend_thresh_pct  = input.float(50.0, "Majority Threshold %",   minval=30.0, maxval=80.0, step=5.0, group=G_TREND)

const string G_TRADE = "Trade Settings"
float sl_pct   = input.float(1.0, "SL % from HLC3", minval=0.1, maxval=5.0, step=0.1, group=G_TRADE)
float rr_ratio = input.float(1.0, "RR Ratio",        minval=0.5, maxval=5.0, step=0.5, group=G_TRADE)

const string G_VIS = "Visuals"
bool show_bg = input.bool(true, "Show Context Background", group=G_VIS)
```

- [ ] **Step 2: Paste into TradingView Pine Editor → Add to chart on H1**

Expected: Indicator appears, no errors, inputs panel shows 5 inputs across 3 groups.

- [ ] **Step 3: Commit**

```bash
git add pinescript/hlc3-breakout-backtest.pine
git commit -m "feat(pine): scaffold HLC3 backtest strategy with all inputs"
```

---

### Task 2: HTF Data Fetching

**Files:**
- Modify: `pinescript/hlc3-breakout-backtest.pine`

- [ ] **Step 1: Add HTF data fetching block after inputs**

```pine
// ═══════════════════════════════════════════════════════════
// HTF DATA FETCHING
// ═══════════════════════════════════════════════════════════

// Daily PDH (previous confirmed daily high)
float daily_pdh = request.security(syminfo.tickerid, "D",   high[1],  lookahead=barmerge.lookahead_on)

// H4 previous confirmed values
float h4_hlc3   = request.security(syminfo.tickerid, "240", hlc3[1],  lookahead=barmerge.lookahead_on)
float h4_pdh    = request.security(syminfo.tickerid, "240", high[1],  lookahead=barmerge.lookahead_on)
float h4_pdl    = request.security(syminfo.tickerid, "240", low[1],   lookahead=barmerge.lookahead_on)
int   h4_time   = request.security(syminfo.tickerid, "240", time[1],  lookahead=barmerge.lookahead_on)

// New bar detection
bool new_daily = ta.change(request.security(syminfo.tickerid, "D",   time, lookahead=barmerge.lookahead_on)) != 0
bool new_h4    = ta.change(request.security(syminfo.tickerid, "240", time, lookahead=barmerge.lookahead_on)) != 0
```

- [ ] **Step 2: Quick visual verify — add temporary plot to confirm H4 HLC3 is sensible**

Add below the data block temporarily:
```pine
plot(h4_hlc3, "H4 HLC3 check", color=color.yellow)
```

On H1 chart: line should step in 4-bar intervals (each H4 candle = 4 H1 bars). Remove plot after confirming.

- [ ] **Step 3: Remove the temp plot, commit**

```bash
git add pinescript/hlc3-breakout-backtest.pine
git commit -m "feat(pine): add HTF data fetching — daily PDH, H4 HLC3/PDH/PDL"
```

---

### Task 3: Trend Filter — 25-Period Daily PDH Window

**Files:**
- Modify: `pinescript/hlc3-breakout-backtest.pine`

- [ ] **Step 1: Add trend filter logic after HTF data block**

```pine
// ═══════════════════════════════════════════════════════════
// TREND FILTER — 25-period Daily PDH window
// ═══════════════════════════════════════════════════════════

var array<float> pdh_history = array.new<float>()

// Collect daily PDH values — push on each new daily bar
if new_daily and not na(daily_pdh)
    array.push(pdh_history, daily_pdh)
    if array.size(pdh_history) > pdh_window
        array.shift(pdh_history)

// Count lower highs vs higher highs in the window
int lower_high_count  = 0
int higher_high_count = 0
int arr_size = array.size(pdh_history)

if arr_size >= 2
    for i = 0 to arr_size - 2
        curr = array.get(pdh_history, i + 1)
        prev = array.get(pdh_history, i)
        if curr < prev
            lower_high_count  += 1
        else if curr > prev
            higher_high_count += 1

float comparisons = math.max(arr_size - 1, 1)
bool is_bearish = arr_size >= 2 and (lower_high_count  / comparisons) >= (trend_thresh_pct / 100)
bool is_bullish = arr_size >= 2 and (higher_high_count / comparisons) >= (trend_thresh_pct / 100)
```

- [ ] **Step 2: Add temp background to verify context detection**

```pine
bgcolor(is_bearish ? color.new(color.red, 90) : is_bullish ? color.new(color.green, 90) : na)
```

On H1 chart with a few months of history: chart should shift between red/green/neutral as trend evolves. On a clearly trending instrument the background should be mostly one color for extended runs.

- [ ] **Step 3: Remove temp bgcolor (will be re-added properly in Task 7), commit**

```bash
git add pinescript/hlc3-breakout-backtest.pine
git commit -m "feat(pine): add 25-period daily PDH trend filter"
```

---

### Task 4: Setup Conditions — PDH Rejection + HLC3 Break

**Files:**
- Modify: `pinescript/hlc3-backtest-breakout.pine`

- [ ] **Step 1: Add setup state vars and detection logic after trend filter**

```pine
// ═══════════════════════════════════════════════════════════
// SETUP CONDITIONS
// ═══════════════════════════════════════════════════════════

// State: track PDH rejection with 3-bar timeout
var bool pdh_rejected_bear = false
var bool pdh_rejected_bull = false
var int  rejection_bar     = na

// PDH rejection (bearish): prev H1 wick touched H4 PDH but closed below it
bool bear_rejection = high[1] >= h4_pdh and close[1] < h4_pdh
// PDL rejection (bullish): prev H1 wick touched H4 PDL but closed above it
bool bull_rejection = low[1]  <= h4_pdl and close[1] > h4_pdl

// Set rejection flag
if bear_rejection and is_bearish
    pdh_rejected_bear := true
    rejection_bar     := bar_index

if bull_rejection and is_bullish
    pdh_rejected_bull := true
    rejection_bar     := bar_index

// Timeout: reset after 3 bars if no break triggered
if not na(rejection_bar) and bar_index - rejection_bar > 3
    pdh_rejected_bear := false
    pdh_rejected_bull := false
    rejection_bar     := na

// Reset on new H4 bar (reference levels changed)
if new_h4
    pdh_rejected_bear := false
    pdh_rejected_bull := false
    rejection_bar     := na

// HLC3 break detection
bool bear_break = pdh_rejected_bear and close < h4_hlc3 and is_bearish
bool bull_break = pdh_rejected_bull and close > h4_hlc3 and is_bullish
```

- [ ] **Step 2: Add temp labels to verify signal detection**

```pine
if bear_break
    label.new(bar_index, high, "BEAR", style=label.style_label_down,
              color=color.red, textcolor=color.white, size=size.tiny)
if bull_break
    label.new(bar_index, low,  "BULL", style=label.style_label_up,
              color=color.green, textcolor=color.white, size=size.tiny)
```

On H1 chart: BEAR labels should appear after a red background period when H1 wick rejected H4 PDH and then close crossed below H4 HLC3. Should NOT appear in bullish context.

- [ ] **Step 3: Remove temp labels, commit**

```bash
git add pinescript/hlc3-breakout-backtest.pine
git commit -m "feat(pine): add PDH rejection + HLC3 break setup detection"
```

---

### Task 5: Entry 1 — Market Order on Break

**Files:**
- Modify: `pinescript/hlc3-breakout-backtest.pine`

- [ ] **Step 1: Add entry state vars and Entry 1 logic after setup conditions**

```pine
// ═══════════════════════════════════════════════════════════
// ENTRY STATE
// ═══════════════════════════════════════════════════════════

var bool  entry1_active = false
var float entry1_sl     = na
var float setup_hlc3    = na

// ═══════════════════════════════════════════════════════════
// ENTRY 1 — MARKET ON BREAK
// ═══════════════════════════════════════════════════════════

if bear_break and not entry1_active
    float sl = h4_hlc3 * (1.0 + sl_pct / 100.0)
    float tp = close - (sl - close) * rr_ratio
    strategy.entry("Short1", strategy.short)
    strategy.exit("Exit1", from_entry="Short1", stop=sl, limit=tp)
    entry1_active := true
    entry1_sl     := sl
    setup_hlc3    := h4_hlc3
    // Reset rejection flag — setup consumed
    pdh_rejected_bear := false
    rejection_bar     := na

if bull_break and not entry1_active
    float sl = h4_hlc3 * (1.0 - sl_pct / 100.0)
    float tp = close + (close - sl) * rr_ratio
    strategy.entry("Long1", strategy.long)
    strategy.exit("Exit1", from_entry="Long1", stop=sl, limit=tp)
    entry1_active := true
    entry1_sl     := sl
    setup_hlc3    := h4_hlc3
    pdh_rejected_bull := false
    rejection_bar     := na
```

- [ ] **Step 2: Open Strategy Tester in TradingView on H1 chart**

Expected:
- Trades appear on the chart at HLC3 break points in the correct trend context
- Each trade has a visible SL (1% from HLC3) and TP (1:1 default)
- No trades during neutral context periods

- [ ] **Step 3: Commit**

```bash
git add pinescript/hlc3-breakout-backtest.pine
git commit -m "feat(pine): add Entry 1 market order on HLC3 break"
```

---

### Task 6: Entry 2 — Limit Order on Retrace + Cancel Logic

**Files:**
- Modify: `pinescript/hlc3-breakout-backtest.pine`

- [ ] **Step 1: Add Entry 2 logic after Entry 1 block**

```pine
// ═══════════════════════════════════════════════════════════
// ENTRY 2 — LIMIT ON RETRACE TO HLC3
// ═══════════════════════════════════════════════════════════

// Place limit order the bar after Entry 1 fires (entry1_active just became true)
// strategy.entry with limit= will queue the order and fill when price returns to level
if entry1_active and not na(setup_hlc3)
    // Bearish: limit to re-enter short at HLC3 if price retraces up
    if strategy.position_size < 0 or (strategy.opentrades > 0 and strategy.opentrades.entry_id(0) == "Short1")
        float sl2 = setup_hlc3 * (1.0 + sl_pct / 100.0)
        float tp2 = setup_hlc3 - (sl2 - setup_hlc3) * rr_ratio
        strategy.entry("Short2", strategy.short, limit=setup_hlc3)
        strategy.exit("Exit2", from_entry="Short2", stop=sl2, limit=tp2)

    // Bullish: limit to re-enter long at HLC3 if price retraces down
    if strategy.position_size > 0 or (strategy.opentrades > 0 and strategy.opentrades.entry_id(0) == "Long1")
        float sl2 = setup_hlc3 * (1.0 - sl_pct / 100.0)
        float tp2 = setup_hlc3 + (setup_hlc3 - sl2) * rr_ratio
        strategy.entry("Long2", strategy.long,  limit=setup_hlc3)
        strategy.exit("Exit2", from_entry="Long2", stop=sl2, limit=tp2)

// ═══════════════════════════════════════════════════════════
// CANCEL LOGIC + STATE RESET
// ═══════════════════════════════════════════════════════════

// Cancel Entry 2 if: new H4 bar (reference changes) OR price invalidates setup
bool bear_invalidated = entry1_active and not na(entry1_sl) and close > entry1_sl and strategy.position_size <= 0
bool bull_invalidated = entry1_active and not na(entry1_sl) and close < entry1_sl and strategy.position_size >= 0

if new_h4 and entry1_active
    strategy.cancel("Short2")
    strategy.cancel("Long2")
    entry1_active := false
    entry1_sl     := na
    setup_hlc3    := na

if bear_invalidated or bull_invalidated
    strategy.cancel("Short2")
    strategy.cancel("Long2")
    entry1_active := false
    entry1_sl     := na
    setup_hlc3    := na

// Reset entry1_active when both positions are fully closed
if entry1_active and strategy.opentrades == 0 and strategy.position_size == 0
    entry1_active := false
    entry1_sl     := na
    setup_hlc3    := na
```

- [ ] **Step 2: Verify in Strategy Tester**

Expected:
- Some trades appear in pairs (Entry 1 + Entry 2) when price retraces to HLC3 after breaking it
- Entry 2 is absent when price doesn't retrace — moves straight to TP
- Entry 2 gets cancelled when new H4 bar starts before retrace happens
- Strategy Tester shows "Short1", "Short2", "Long1", "Long2" in the trade list

- [ ] **Step 3: Commit**

```bash
git add pinescript/hlc3-breakout-backtest.pine
git commit -m "feat(pine): add Entry 2 limit on retrace with cancel logic"
```

---

### Task 7: Visuals — H4 Lines, Labels, Context Background

**Files:**
- Modify: `pinescript/hlc3-breakout-backtest.pine`

- [ ] **Step 1: Add visuals block at the end of the file**

```pine
// ═══════════════════════════════════════════════════════════
// VISUALS
// ═══════════════════════════════════════════════════════════

// Context background
bgcolor(show_bg and is_bearish ? color.new(color.red,   90) : na)
bgcolor(show_bg and is_bullish ? color.new(color.green, 90) : na)

// H4 HLC3 line — yellow dotted, spans prev H4 period
drawH4Line(float price, int startTs, int endTs, color col, string style_, string txt) =>
    line.new(startTs, price, endTs, price,
             xloc=xloc.bar_time, color=col,
             style=style_ == "dotted" ? line.style_dotted : line.style_solid,
             width=1)
    label.new(endTs, price, txt,
              xloc=xloc.bar_time, style=label.style_label_left,
              color=color.new(color.black, 100), textcolor=col, size=size.tiny)

if new_h4 and not na(h4_hlc3) and not na(h4_time)
    drawH4Line(h4_hlc3, h4_time, time, color.yellow, "dotted", "HLC3")
    drawH4Line(h4_pdh,  h4_time, time, color.white,  "solid",  "PDH")
    drawH4Line(h4_pdl,  h4_time, time, color.white,  "solid",  "PDL")
```

- [ ] **Step 2: Verify visuals on H1 chart**

Expected:
- Yellow dotted HLC3 line spanning each 4-hour block
- White solid PDH/PDL lines spanning each 4-hour block
- Labels "HLC3", "PDH", "PDL" at right end of each line
- Red background during bearish trend context, green during bullish

- [ ] **Step 3: Commit**

```bash
git add pinescript/hlc3-breakout-backtest.pine
git commit -m "feat(pine): add H4 HLC3/PDH/PDL visuals and context background"
```

---

### Task 8: Final Polish — TF Guard + max_lines_count

**Files:**
- Modify: `pinescript/hlc3-breakout-backtest.pine`

- [ ] **Step 1: Add max_lines/labels limits and H1 chart guard to strategy declaration**

Replace the strategy declaration at the top:
```pine
//@version=6
strategy("K Quant — HLC3 Breakout Backtest", overlay=true,
         pyramiding         = 2,
         initial_capital    = 10000,
         default_qty_type   = strategy.percent_of_equity,
         default_qty_value  = 50,
         commission_type    = strategy.commission.percent,
         commission_value   = 0.05,
         slippage           = 1,
         max_lines_count    = 500,
         max_labels_count   = 500)
```

- [ ] **Step 2: Add TF warning label after inputs**

```pine
// TF Guard — intended for H1 chart
if timeframe.in_seconds() != 3600 and barstate.isfirst
    label.new(bar_index, high,
              "⚠ This strategy is designed for H1 chart.\nCurrent TF: " + timeframe.period,
              style=label.style_label_down, color=color.orange,
              textcolor=color.white, size=size.normal)
```

- [ ] **Step 3: Final end-to-end check in Strategy Tester**

On H1 BTCUSDT or XAUUSD with 1Y+ history:
- Trades fire correctly in trend context
- Pairs of entries visible when retrace happens
- No errors in Pine Editor
- Strategy Tester shows Win Rate, Profit Factor visible in Overview tab

- [ ] **Step 4: Final commit**

```bash
git add pinescript/hlc3-breakout-backtest.pine
git commit -m "feat(pine): add TF guard and max_lines/labels limits — strategy complete"
```

---

## Self-Review Checklist

- [x] **Feature 1 (Trend Filter):** Task 3 — 25-period PDH array, lower/higher high counting, `is_bearish`/`is_bullish`
- [x] **Feature 2 (Setup Conditions):** Task 4 — PDH rejection with 3-bar timeout, HLC3 break detection, new H4 reset
- [x] **Feature 3 (Entry 1 market):** Task 5 — SL from HLC3, TP from close × RR
- [x] **Feature 3 (Entry 2 limit):** Task 6 — limit at HLC3, cancel on new H4 bar, cancel on invalidation, state reset
- [x] **Feature 4 (Position mgmt):** Task 6 — `strategy.exit()` per entry, state reset when opentrades == 0
- [x] **Feature 5 (Visuals):** Task 7 — HLC3 dotted yellow, PDH/PDL solid white, labels, context bg
- [x] **Inputs:** Task 1 — all 5 inputs present with correct defaults and ranges
- [x] **No repainting:** `high[1]`, `hlc3[1]` used inside security context throughout
- [x] **Type consistency:** `setup_hlc3`, `entry1_sl`, `entry1_active` used consistently Tasks 5→6
