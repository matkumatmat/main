# Confluence Indicator Suite Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build two companion Pine Script v6 indicators — `confluence-overlay.pine` (BB + VWAP + VP on chart) and `confluence-oscillator.pine` (RSI1000 + MACD + MA of MACD in pane below).

**Architecture:** Two separate `indicator()` files. Overlay uses `plot()` for BB/VWAP and `line.new()` with `xloc.bar_time` for VP. VP redraws every bar (delete + recreate array of lines) so zoom/pan always updates. Oscillator uses `plot()` and `hline()` only — no drawing objects.

**Tech Stack:** Pine Script v6, TradingView Pine Editor (no local test runner — verification is paste-and-compile).

---

## File Structure

| File | Responsibility |
|------|---------------|
| `pinescript/confluence-oscillator.pine` | RSI(1000), MACD(12,26,9), MA of MACD — all `plot()`/`hline()` |
| `pinescript/confluence-overlay.pine` | BB bands (`plot()`+`fill()`), VWAP (`plot()`), VP Visible Range (`line.new()` redrawn every bar) |

---

### Task 1: confluence-oscillator.pine

**Files:**
- Create: `pinescript/confluence-oscillator.pine`

**Context:** This file is `overlay=false` — a separate pane below the chart. It has no drawing objects (`line.new`, `label.new`), only `plot()` and `hline()`. No `xloc.bar_time` needed here. RSI runs on default scale (0–100). MACD + MA(MACD) share the same pane — Pine Script auto-scales.

- [ ] **Step 1: Write the complete file**

Write `pinescript/confluence-oscillator.pine` with this exact content:

```pine
//@version=6
indicator("K Quant — Confluence Oscillator", overlay=false)

// ═══════════════════════════════════════════════════════════
// INPUTS
// ═══════════════════════════════════════════════════════════

const string G_RSI = "RSI"
int   rsi_period = input.int(1000,   "Period",             minval=14, maxval=2000, group=G_RSI)
float rsi_ob     = input.float(70.0, "Overbought Level",   group=G_RSI)
float rsi_os     = input.float(30.0, "Oversold Level",     group=G_RSI)
color rsi_col    = input.color(#4CAF50, "Color",           group=G_RSI)

const string G_MACD = "MACD"
int   macd_fast     = input.int(12, "Fast Length",          minval=2, maxval=50,  group=G_MACD)
int   macd_slow     = input.int(26, "Slow Length",          minval=2, maxval=200, group=G_MACD)
int   macd_signal   = input.int(9,  "Signal Length",        minval=2, maxval=50,  group=G_MACD)
color macd_line_col = input.color(#2196F3, "MACD Line Color",    group=G_MACD)
color macd_sig_col  = input.color(#FF5252, "Signal Line Color",  group=G_MACD)
color macd_up_col   = input.color(#4CAF50, "Histogram Up Color", group=G_MACD)
color macd_dn_col   = input.color(#FF5252, "Histogram Down Color", group=G_MACD)

const string G_MA = "MA(MACD)"
int   ma_period = input.int(1, "Period", minval=1, maxval=200, group=G_MA)
color ma_col    = input.color(#FFD700, "Color",              group=G_MA)

// ═══════════════════════════════════════════════════════════
// CALCULATIONS
// ═══════════════════════════════════════════════════════════

float rsi_val     = ta.rsi(close, rsi_period)
float macd_line   = ta.ema(close, macd_fast) - ta.ema(close, macd_slow)
float signal_line = ta.ema(macd_line, macd_signal)
float histogram   = macd_line - signal_line
float ma_macd     = ta.sma(macd_line, ma_period)

// ═══════════════════════════════════════════════════════════
// PLOTS
// ═══════════════════════════════════════════════════════════

// RSI
plot(rsi_val, "RSI", color=rsi_col, linewidth=1)
hline(rsi_ob, "OB",  color=color.new(color.gray, 50), linestyle=hline.style_dotted)
hline(rsi_os, "OS",  color=color.new(color.gray, 50), linestyle=hline.style_dotted)
hline(50,     "Mid", color=color.new(color.gray, 70), linestyle=hline.style_dotted)

// MACD
plot(histogram,   "Histogram", color=histogram >= 0 ? macd_up_col : macd_dn_col, style=plot.style_histogram, linewidth=2)
plot(macd_line,   "MACD",      color=macd_line_col, linewidth=1)
plot(signal_line, "Signal",    color=macd_sig_col,  linewidth=1)
plot(ma_macd,     "MA(MACD)",  color=ma_col,        linewidth=1)
```

- [ ] **Step 2: Verify in Pine Editor**

Paste the file contents into TradingView Pine Editor (pine.tradingview.com or directly on chart → Pine Editor tab).

Expected: **Compiles with 0 errors.** You may see a warning about RSI period 1000 being unusually large — that is expected and intentional.

- [ ] **Step 3: Add to chart and verify visuals**

Add to a BTCUSDT or XAUUSD H1 chart. Expected in the pane below:
- Green solid RSI line (very slow-moving, 0-100 range)
- Gray dotted horizontal lines at 70 and 30
- MACD histogram (green/red bars around zero)
- Blue MACD line + red Signal line
- Yellow MA(MACD) line (with default period 1, it overlaps MACD line exactly — this is correct)

- [ ] **Step 4: Commit**

```bash
git add pinescript/confluence-oscillator.pine
git commit -m "feat(pine): add confluence oscillator — RSI1000, MACD, MA(MACD)"
```

---

### Task 2: confluence-overlay.pine — Scaffold + Bollinger Bands

**Files:**
- Create: `pinescript/confluence-overlay.pine`

**Context:** This file is `overlay=true`. BB uses `plot()` for lines and `fill()` for the shaded area. `plot()` calls do NOT consume `max_lines_count` — only `line.new()` does. So BB is free from the 500-line budget.

- [ ] **Step 1: Write the scaffold + BB section**

Write `pinescript/confluence-overlay.pine` with this content:

```pine
//@version=6
indicator("K Quant — Confluence Overlay", overlay=true,
          max_lines_count=500, max_labels_count=500)

// ═══════════════════════════════════════════════════════════
// INPUTS
// ═══════════════════════════════════════════════════════════

const string G_BB = "Bollinger Bands"
int   bb_period   = input.int(20,    "Period",             minval=5,   maxval=200,            group=G_BB)
float bb_mult     = input.float(2.0, "StdDev Multiplier",  minval=0.5, maxval=5.0, step=0.5, group=G_BB)
bool  bb_show_mid = input.bool(true, "Show Middle Band",                                      group=G_BB)
color bb_band_col = input.color(#90CAF9, "Upper/Lower Color",                                 group=G_BB)
color bb_mid_col  = input.color(#B0BEC5, "Middle Color",                                      group=G_BB)

// ═══════════════════════════════════════════════════════════
// BOLLINGER BANDS
// ═══════════════════════════════════════════════════════════

float bb_basis = ta.sma(close, bb_period)
float bb_dev   = bb_mult * ta.stdev(close, bb_period)
float bb_upper = bb_basis + bb_dev
float bb_lower = bb_basis - bb_dev

p_upper = plot(bb_upper, "BB Upper", color=bb_band_col, linewidth=1)
p_lower = plot(bb_lower, "BB Lower", color=bb_band_col, linewidth=1)
plot(bb_show_mid ? bb_basis : na, "BB Middle",
     color=bb_mid_col, linewidth=1, style=plot.style_line)
fill(p_upper, p_lower, color=color.new(bb_band_col, 85))
```

- [ ] **Step 2: Verify in Pine Editor**

Paste into Pine Editor. Expected: **Compiles with 0 errors.**

- [ ] **Step 3: Verify visuals on chart**

Add to H1 chart (overlay). Expected:
- Light blue BB upper and lower lines hugging candles
- Light blue fill (85% transparent) between bands
- Gray dotted middle band (toggle off in inputs to verify hide works)

- [ ] **Step 4: Commit**

```bash
git add pinescript/confluence-overlay.pine
git commit -m "feat(pine): scaffold confluence overlay — BB bands"
```

---

### Task 3: confluence-overlay.pine — VWAP

**Files:**
- Modify: `pinescript/confluence-overlay.pine`

**Context:** VWAP anchors to a configurable timeframe (D/W/M). Detect new period via `ta.change()` on `request.security()` time. Reset `cum_pv` and `cum_vol` on each new period. `cum_pv` = cumulative `hlc3 * volume`, `cum_vol` = cumulative volume. VWAP = `cum_pv / cum_vol`. Uses `var` to persist accumulator values across bars.

- [ ] **Step 1: Add VWAP inputs + calculation + plot**

After the existing BB inputs block, add the VWAP input group. After the BB section, add the VWAP section. The complete updated file:

```pine
//@version=6
indicator("K Quant — Confluence Overlay", overlay=true,
          max_lines_count=500, max_labels_count=500)

// ═══════════════════════════════════════════════════════════
// INPUTS
// ═══════════════════════════════════════════════════════════

const string G_BB = "Bollinger Bands"
int   bb_period   = input.int(20,    "Period",             minval=5,   maxval=200,            group=G_BB)
float bb_mult     = input.float(2.0, "StdDev Multiplier",  minval=0.5, maxval=5.0, step=0.5, group=G_BB)
bool  bb_show_mid = input.bool(true, "Show Middle Band",                                      group=G_BB)
color bb_band_col = input.color(#90CAF9, "Upper/Lower Color",                                 group=G_BB)
color bb_mid_col  = input.color(#B0BEC5, "Middle Color",                                      group=G_BB)

const string G_VWAP = "VWAP"
bool          vwap_show = input.bool(true,  "Show VWAP",   group=G_VWAP)
simple string vwap_tf   = input.timeframe("D", "Timeframe", group=G_VWAP)
color         vwap_col  = input.color(#00BCD4, "Color",    group=G_VWAP)

// ═══════════════════════════════════════════════════════════
// BOLLINGER BANDS
// ═══════════════════════════════════════════════════════════

float bb_basis = ta.sma(close, bb_period)
float bb_dev   = bb_mult * ta.stdev(close, bb_period)
float bb_upper = bb_basis + bb_dev
float bb_lower = bb_basis - bb_dev

p_upper = plot(bb_upper, "BB Upper", color=bb_band_col, linewidth=1)
p_lower = plot(bb_lower, "BB Lower", color=bb_band_col, linewidth=1)
plot(bb_show_mid ? bb_basis : na, "BB Middle",
     color=bb_mid_col, linewidth=1, style=plot.style_line)
fill(p_upper, p_lower, color=color.new(bb_band_col, 85))

// ═══════════════════════════════════════════════════════════
// VWAP
// ═══════════════════════════════════════════════════════════

bool  new_vwap_period = ta.change(request.security(syminfo.tickerid, vwap_tf, time, lookahead=barmerge.lookahead_on)) != 0

var float cum_pv  = 0.0
var float cum_vol = 0.0

if new_vwap_period
    cum_pv  := 0.0
    cum_vol := 0.0

cum_pv  += hlc3 * volume
cum_vol += volume

float vwap_val = cum_vol > 0 ? cum_pv / cum_vol : na

plot(vwap_show ? vwap_val : na, "VWAP", color=vwap_col, linewidth=1)
```

- [ ] **Step 2: Verify in Pine Editor**

Paste the complete updated file into Pine Editor. Expected: **Compiles with 0 errors.**

- [ ] **Step 3: Verify visuals on chart**

Add to H1 chart. Expected:
- Cyan VWAP line on chart, resets daily
- Change input timeframe to "W" — VWAP should reset weekly (fewer resets visible on chart)
- BB bands still visible and unchanged

- [ ] **Step 4: Commit**

```bash
git add pinescript/confluence-overlay.pine
git commit -m "feat(pine): add VWAP with configurable TF anchor to confluence overlay"
```

---

### Task 4: confluence-overlay.pine — Volume Profile (Visible Range)

**Files:**
- Modify: `pinescript/confluence-overlay.pine`

**Context:** VP uses `line.new()` with `xloc.bar_time`. Every bar: delete all old VP lines, recalculate from visible bars, redraw. This is the pattern that ensures VP updates on zoom/pan. A `var array<line>` stores all active VP lines so they can be bulk-deleted.

VP algorithm:
1. Scan back up to 500 bars, keep those within `chart.left_visible_bar_time` to `chart.right_visible_bar_time`
2. Find `vis_high` / `vis_low` across visible bars
3. Build `vp_bins` buckets, accumulate `volume[i]` into bucket based on `hlc3[i]`
4. Find POC (max volume bucket)
5. Find VAH/VAL: expand outward from POC until ≥70% of total volume is covered
6. Draw each bucket as a horizontal line at bucket center price, width = `(bucket_vol / max_vol) * max_width_time`

Lines are drawn from the right edge of the visible chart (`time` = current bar) extending left.

- [ ] **Step 1: Write the complete final file with VP added**

Write the complete `pinescript/confluence-overlay.pine`:

```pine
//@version=6
indicator("K Quant — Confluence Overlay", overlay=true,
          max_lines_count=500, max_labels_count=500)

// ═══════════════════════════════════════════════════════════
// INPUTS
// ═══════════════════════════════════════════════════════════

const string G_BB = "Bollinger Bands"
int   bb_period   = input.int(20,    "Period",             minval=5,   maxval=200,            group=G_BB)
float bb_mult     = input.float(2.0, "StdDev Multiplier",  minval=0.5, maxval=5.0, step=0.5, group=G_BB)
bool  bb_show_mid = input.bool(true, "Show Middle Band",                                      group=G_BB)
color bb_band_col = input.color(#90CAF9, "Upper/Lower Color",                                 group=G_BB)
color bb_mid_col  = input.color(#B0BEC5, "Middle Color",                                      group=G_BB)

const string G_VWAP = "VWAP"
bool          vwap_show = input.bool(true,  "Show VWAP",   group=G_VWAP)
simple string vwap_tf   = input.timeframe("D", "Timeframe", group=G_VWAP)
color         vwap_col  = input.color(#00BCD4, "Color",    group=G_VWAP)

const string G_VP = "Volume Profile"
bool  vp_show      = input.bool(true,   "Show Volume Profile",    group=G_VP)
int   vp_bins      = input.int(50,      "Bins",   minval=10, maxval=200, group=G_VP)
int   vp_width_pct = input.int(15,      "Bar Width %", minval=5, maxval=30, group=G_VP)
color vp_poc_col   = input.color(#FFD700, "POC Color",            group=G_VP)
color vp_va_col    = input.color(#42A5F5, "Value Area Color",     group=G_VP)
color vp_other_col = input.color(#546E7A, "Other Bins Color",     group=G_VP)

// ═══════════════════════════════════════════════════════════
// BOLLINGER BANDS
// ═══════════════════════════════════════════════════════════

float bb_basis = ta.sma(close, bb_period)
float bb_dev   = bb_mult * ta.stdev(close, bb_period)
float bb_upper = bb_basis + bb_dev
float bb_lower = bb_basis - bb_dev

p_upper = plot(bb_upper, "BB Upper", color=bb_band_col, linewidth=1)
p_lower = plot(bb_lower, "BB Lower", color=bb_band_col, linewidth=1)
plot(bb_show_mid ? bb_basis : na, "BB Middle",
     color=bb_mid_col, linewidth=1, style=plot.style_line)
fill(p_upper, p_lower, color=color.new(bb_band_col, 85))

// ═══════════════════════════════════════════════════════════
// VWAP
// ═══════════════════════════════════════════════════════════

bool  new_vwap_period = ta.change(request.security(syminfo.tickerid, vwap_tf, time, lookahead=barmerge.lookahead_on)) != 0

var float cum_pv  = 0.0
var float cum_vol = 0.0

if new_vwap_period
    cum_pv  := 0.0
    cum_vol := 0.0

cum_pv  += hlc3 * volume
cum_vol += volume

float vwap_val = cum_vol > 0 ? cum_pv / cum_vol : na

plot(vwap_show ? vwap_val : na, "VWAP", color=vwap_col, linewidth=1)

// ═══════════════════════════════════════════════════════════
// VOLUME PROFILE (VISIBLE RANGE)
// ═══════════════════════════════════════════════════════════

var array<line> vp_lines = array.new<line>()

if vp_show
    // — Delete all old VP lines —
    for l in vp_lines
        line.delete(l)
    array.clear(vp_lines)

    // — Find visible bars —
    int   left_ts  = chart.left_visible_bar_time
    int   right_ts = chart.right_visible_bar_time
    int   lookback = math.min(bar_index, 499)

    int   n_vis    = 0
    float vis_high = na
    float vis_low  = na
    float total_vol = 0.0

    for i = 0 to lookback
        if time[i] >= left_ts and time[i] <= right_ts
            n_vis     += 1
            vis_high  := na(vis_high) ? high[i]   : math.max(vis_high, high[i])
            vis_low   := na(vis_low)  ? low[i]    : math.min(vis_low,  low[i])
            total_vol += volume[i]

    // — Build bins (only if we have visible bars with non-zero price range) —
    if n_vis >= 2 and not na(vis_high) and not na(vis_low) and vis_high > vis_low and total_vol > 0
        float price_range = vis_high - vis_low
        float bin_size    = price_range / vp_bins

        float[] bin_vols  = array.new<float>(vp_bins, 0.0)

        // Accumulate volume into bins
        for i = 0 to lookback
            if time[i] >= left_ts and time[i] <= right_ts
                float p   = hlc3[i]
                int   idx = int(math.floor((p - vis_low) / bin_size))
                idx       := math.max(0, math.min(idx, vp_bins - 1))
                array.set(bin_vols, idx, array.get(bin_vols, idx) + volume[i])

        // — POC —
        float max_vol = array.max(bin_vols)
        int   poc_idx = array.indexof(bin_vols, max_vol)

        // — Value Area (70%) —
        float va_target = total_vol * 0.70
        float va_accum  = array.get(bin_vols, poc_idx)
        int   vah_idx   = poc_idx
        int   val_idx   = poc_idx

        while va_accum < va_target
            float above = vah_idx + 1 < vp_bins ? array.get(bin_vols, vah_idx + 1) : 0.0
            float below = val_idx  - 1 >= 0      ? array.get(bin_vols, val_idx  - 1) : 0.0
            if above >= below and vah_idx + 1 < vp_bins
                vah_idx  += 1
                va_accum += above
            else if below > 0 and val_idx - 1 >= 0
                val_idx  -= 1
                va_accum += below
            else
                break

        // — Draw VP lines —
        // Width: max_vol bucket fills (n_vis * vp_width_pct / 100) bars
        int   tf_ms        = timeframe.in_seconds() * 1000
        float max_width_ms = n_vis * vp_width_pct / 100.0 * tf_ms

        for idx = 0 to vp_bins - 1
            float bvol    = array.get(bin_vols, idx)
            if bvol <= 0
                continue
            float width_ms = (bvol / max_vol) * max_width_ms
            float bin_price = vis_low + (idx + 0.5) * bin_size

            color col = idx == poc_idx              ? vp_poc_col   :
                        idx >= val_idx and idx <= vah_idx ? vp_va_col    :
                        vp_other_col

            ln = line.new(
                 x1    = time - int(width_ms),
                 y1    = bin_price,
                 x2    = time,
                 y2    = bin_price,
                 xloc  = xloc.bar_time,
                 color = col,
                 width = 2)
            array.push(vp_lines, ln)
```

- [ ] **Step 2: Verify in Pine Editor**

Paste the complete file into Pine Editor. Expected: **Compiles with 0 errors.**

If you get a compile error on the `while` loop — Pine Script v6 supports `while`. If you get a `max_bars_back` error on dynamic indexing inside the loop, add this line right after the inputs section (before BB calculation):

```pine
max_bars_back(time,   500)
max_bars_back(high,   500)
max_bars_back(low,    500)
max_bars_back(hlc3,   500)
max_bars_back(volume, 500)
```

- [ ] **Step 3: Verify VP visuals on chart**

Add to H1 chart. Expected:
- VP bars appear on the right side of the chart as horizontal lines
- Yellow bar = POC (highest volume price level)
- Blue bars = Value Area High/Low range (70% volume)
- Dark teal bars = remaining bins
- **Zoom in/out** — bars should redraw and update their price range automatically
- **Pan left/right** — bars should redraw to reflect newly visible candles

- [ ] **Step 4: Commit**

```bash
git add pinescript/confluence-overlay.pine
git commit -m "feat(pine): add VP visible range to confluence overlay — suite complete"
```

---

## Spec Coverage Self-Review

| Spec Requirement | Covered By |
|-----------------|-----------|
| confluence-overlay.pine, overlay=true | Task 2 scaffold |
| BB period, mult, middle toggle, colors | Task 2 |
| VWAP show toggle, configurable TF, color | Task 3 |
| VP bins configurable (default 50) | Task 4 inputs |
| VP bar width % configurable | Task 4 inputs |
| VP POC / VA / other colors | Task 4 inputs |
| VP visible range, redraw every bar | Task 4 calculation |
| VP POC = max volume bin | Task 4 algorithm |
| VP VAH/VAL = 70% value area | Task 4 algorithm |
| No xloc.bar_index anywhere | All tasks — only xloc.bar_time used |
| confluence-oscillator.pine, overlay=false | Task 1 |
| RSI period 1000 adjustable (14–2000) | Task 1 inputs |
| RSI OB/OS configurable levels + dotted lines | Task 1 |
| MACD fast/slow/signal configurable | Task 1 inputs |
| MACD histogram green/red + line + signal line | Task 1 plots |
| MA(MACD) period configurable (default 1) | Task 1 inputs |
| MA(MACD) = SMA of MACD line | Task 1 calculation |
| All colors configurable | All tasks |
