# Wrap Indicator Pine Script (Alpha) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Pine Script v6 MTF indicator combining HTF structure levels (Daily/4H/1H H&L), midpoints (HL2/HLC3), and classic pivot points — all configurable and visually clean.

**Architecture:** Single script using UDT (`StructureLevel`, `PivotData`), `request.security()` for MTF fetching, and `array<StructureLevel>` for level lifecycle management. Levels draw as dotted lines from formation bar → mitigation bar, with right-edge labels.

**Tech Stack:** Pine Script v6, TradingView chart (no external deps)

**Spec:** `docs/superpowers/specs/2026-03-28-wrap-indicator-pinescript-design.md`

---

## File Map

| File | Action | Responsibility |
|------|--------|---------------|
| `pinescript/wrap-indicator-pinescript(alpha).pine` | Create | Full indicator — UDTs, inputs, MTF fetch, structure levels, midpoints, pivot points |

---

## Task 1: Script Foundation + UDT Definitions

**Files:**
- Create: `pinescript/wrap-indicator-pinescript(alpha).pine`

- [ ] **Step 1: Write the script header and UDT definitions**

```pine
//@version=6
indicator("K Quant — Wrap Indicator [Alpha]", overlay=true,
          max_lines_count=500, max_labels_count=500)

// ═══════════════════════════════════════════════════════════
// UDT DEFINITIONS
// ═══════════════════════════════════════════════════════════

//@type One HTF support/resistance level with its drawn objects
type StructureLevel
    string tf           // "Daily" | "4H" | "1H"
    string direction    // "Support" | "Resistance"
    float  price        // level price
    int    startTime    // bar_time when level was formed (ms)
    bool   mitigated    // true = already mitigated, skip updates
    line   ln           // drawn line reference
    label  lbl          // drawn label reference

//@type OHLC + derived data fetched from one TF via request.security
type PivotData
    float high
    float low
    float close_
    float hl2           // (high + low) / 2
    float hlc3          // (high + low + close) / 3
    float pp            // classic pivot = hlc3
    float r1            // 2*PP - Low
    float r2            // PP + (High - Low)
    float s1            // 2*PP - High
    float s2            // PP - (High - Low)
    int   periodTime    // bar_time of the period that produced this data
```

- [ ] **Step 2: Verify script compiles in TradingView**

Paste into TradingView Pine Editor → click **Add to chart**.
Expected: Indicator loads with no errors (blank chart overlay is fine — no visuals yet).

- [ ] **Step 3: Commit**

```bash
git add "pinescript/wrap-indicator-pinescript(alpha).pine"
git commit -m "feat(pine): scaffold indicator with UDT definitions"
```

---

## Task 2: Input Groups

**Files:**
- Modify: `pinescript/wrap-indicator-pinescript(alpha).pine`

- [ ] **Step 1: Add all input groups after UDT definitions**

```pine
// ═══════════════════════════════════════════════════════════
// INPUTS
// ═══════════════════════════════════════════════════════════

const string G_STRUCT = "MTF Structure"
bool showDaily    = input.bool(true,    "Show Daily Levels",    group=G_STRUCT)
bool show4H       = input.bool(true,    "Show 4H Levels",       group=G_STRUCT)
bool show1H       = input.bool(true,    "Show 1H Levels",       group=G_STRUCT)
color dailyResCol = input.color(#FF5252, "Daily  Res │ Sup",    inline="daily_col", group=G_STRUCT)
color dailySupCol = input.color(#4CAF50, "",                    inline="daily_col", group=G_STRUCT)
color h4ResCol    = input.color(#FF8A65, "4H     Res │ Sup",    inline="h4_col",    group=G_STRUCT)
color h4SupCol    = input.color(#81C784, "",                    inline="h4_col",    group=G_STRUCT)
color h1ResCol    = input.color(#FFD54F, "1H     Res │ Sup",    inline="h1_col",    group=G_STRUCT)
color h1SupCol    = input.color(#4DD0E1, "",                    inline="h1_col",    group=G_STRUCT)
int   structWidth = input.int(1,        "Line Width",           minval=1, maxval=4, group=G_STRUCT)

const string G_MID = "Midpoints"
bool showHL2   = input.bool(true,    "Show HL2",     group=G_MID)
bool showHLC3  = input.bool(true,    "Show HLC3",    group=G_MID)
bool midDaily  = input.bool(true,    "Daily",        inline="mid_tf", group=G_MID)
bool mid4H     = input.bool(true,    "4H",           inline="mid_tf", group=G_MID)
bool mid1H     = input.bool(false,   "1H",           inline="mid_tf", group=G_MID)
color hl2Col   = input.color(#90CAF9, "HL2 │ HLC3",  inline="mid_col", group=G_MID)
color hlc3Col  = input.color(#CE93D8, "",             inline="mid_col", group=G_MID)

const string G_PIV = "Pivot Points"
bool showPivots  = input.bool(true,    "Show Pivot Points", group=G_PIV)
bool showPivLbls = input.bool(true,    "Show Labels",       group=G_PIV)
color ppCol      = input.color(#B0BEC5, "PP │ Res │ Sup",   inline="piv_col", group=G_PIV)
color pivResCol  = input.color(#EF9A9A, "",                  inline="piv_col", group=G_PIV)
color pivSupCol  = input.color(#A5D6A7, "",                  inline="piv_col", group=G_PIV)
```

- [ ] **Step 2: Verify inputs appear in TradingView settings panel**

Reload indicator → click gear icon → confirm 3 groups visible: "MTF Structure", "Midpoints", "Pivot Points" with correct color pickers.

- [ ] **Step 3: Commit**

```bash
git add "pinescript/wrap-indicator-pinescript(alpha).pine"
git commit -m "feat(pine): add configurable input groups (structure, midpoints, pivots)"
```

---

## Task 3: MTF Data Fetching

**Files:**
- Modify: `pinescript/wrap-indicator-pinescript(alpha).pine`

- [ ] **Step 1: Add helper function + request.security calls after inputs**

```pine
// ═══════════════════════════════════════════════════════════
// MTF DATA FETCHING
// ═══════════════════════════════════════════════════════════

//@function Builds PivotData from the previous completed bar of requested TF.
//          Must be called INSIDE request.security context.
buildPivotData() =>
    h     = high[1]
    l     = low[1]
    c     = close[1]
    hl2_  = (h + l) / 2
    hlc3_ = (h + l + c) / 3
    PivotData.new(
         high       = h,
         low        = l,
         close_     = c,
         hl2        = hl2_,
         hlc3       = hlc3_,
         pp         = hlc3_,
         r1         = 2.0 * hlc3_ - l,
         r2         = hlc3_ + (h - l),
         s1         = 2.0 * hlc3_ - h,
         s2         = hlc3_ - (h - l),
         periodTime = time[1]
     )

// Fetch previous period data — lookahead_on + [1] = previous confirmed candle, no repaint
PivotData dailyData = request.security(syminfo.tickerid, "D",   buildPivotData(), lookahead=barmerge.lookahead_on)
PivotData h4Data    = request.security(syminfo.tickerid, "240", buildPivotData(), lookahead=barmerge.lookahead_on)
PivotData h1Data    = request.security(syminfo.tickerid, "60",  buildPivotData(), lookahead=barmerge.lookahead_on)

// Detect when a new period starts on each TF
bool newDailyBar = ta.change(request.security(syminfo.tickerid, "D",   time, lookahead=barmerge.lookahead_on)) != 0
bool new4HBar    = ta.change(request.security(syminfo.tickerid, "240", time, lookahead=barmerge.lookahead_on)) != 0
bool new1HBar    = ta.change(request.security(syminfo.tickerid, "60",  time, lookahead=barmerge.lookahead_on)) != 0
```

- [ ] **Step 2: Add debug plot to verify data is being fetched (temporary)**

Add at the very end of the script:
```pine
// DEBUG — remove after verification
plot(dailyData.high, "Daily High",  color=color.red,   linewidth=1)
plot(dailyData.low,  "Daily Low",   color=color.green, linewidth=1)
```

- [ ] **Step 3: Verify in TradingView**

Reload on a 1H chart. Expected: two flat horizontal lines that update each day, correctly matching previous day's H/L. Verify against chart manually.

- [ ] **Step 4: Remove debug plots**

Delete the two `plot()` lines added in Step 2.

- [ ] **Step 5: Commit**

```bash
git add "pinescript/wrap-indicator-pinescript(alpha).pine"
git commit -m "feat(pine): add MTF data fetching for Daily/4H/1H via request.security"
```

---

## Task 4: StructureLevel Array + New Level Creation

**Files:**
- Modify: `pinescript/wrap-indicator-pinescript(alpha).pine`

- [ ] **Step 1: Add level array and helper function after MTF fetch block**

```pine
// ═══════════════════════════════════════════════════════════
// STRUCTURE LEVEL MANAGEMENT
// ═══════════════════════════════════════════════════════════

// Persistent array storing all active + historical levels
var array<StructureLevel> levels = array.new<StructureLevel>()

//@function Creates a StructureLevel and pushes it to the levels array.
//@param tf         Timeframe label string
//@param direction  "Resistance" or "Support"
//@param price      Level price
//@param resCol     Color for resistance
//@param supCol     Color for support
createLevel(string tf, string direction, float price, color resCol, color supCol) =>
    col       = direction == "Resistance" ? resCol : supCol
    labelText = tf + " " + direction
    ln        = line.new(bar_time, price, bar_time, price,
                         xloc  = xloc.bar_time,
                         color = col,
                         style = line.style_dotted,
                         width = structWidth)
    lbl       = label.new(bar_time, price, labelText,
                          xloc      = xloc.bar_time,
                          style     = label.style_label_left,
                          color     = color.new(color.black, 100),
                          textcolor = col,
                          size      = size.small)
    lvl = StructureLevel.new(
         tf        = tf,
         direction = direction,
         price     = price,
         startTime = bar_time,
         mitigated = false,
         ln        = ln,
         lbl       = lbl
     )
    array.push(levels, lvl)
```

- [ ] **Step 2: Add new period detection + level creation block after the helper**

```pine
// Create new levels when each TF period opens
if newDailyBar and showDaily and not na(dailyData.high)
    createLevel("Daily", "Resistance", dailyData.high, dailyResCol, dailySupCol)
    createLevel("Daily", "Support",    dailyData.low,  dailyResCol, dailySupCol)

if new4HBar and show4H and not na(h4Data.high)
    createLevel("4H", "Resistance", h4Data.high, h4ResCol, h4SupCol)
    createLevel("4H", "Support",    h4Data.low,  h4ResCol, h4SupCol)

if new1HBar and show1H and not na(h1Data.high)
    createLevel("1H", "Resistance", h1Data.high, h1ResCol, h1SupCol)
    createLevel("1H", "Support",    h1Data.low,  h1ResCol, h1SupCol)
```

- [ ] **Step 3: Verify in TradingView**

Reload. Expected: dotted horizontal lines appear at each Daily/4H/1H period open, correctly placed at previous period's H/L. Labels should read "Daily Resistance", "Daily Support", etc.

- [ ] **Step 4: Commit**

```bash
git add "pinescript/wrap-indicator-pinescript(alpha).pine"
git commit -m "feat(pine): add structure level creation on new HTF periods"
```

---

## Task 5: Mitigation Check + Line Extension Loop

**Files:**
- Modify: `pinescript/wrap-indicator-pinescript(alpha).pine`

- [ ] **Step 1: Add the per-bar update loop after the level creation block**

```pine
// ═══════════════════════════════════════════════════════════
// PER-BAR: UPDATE LINES, CHECK MITIGATION, PRUNE ARRAY
// ═══════════════════════════════════════════════════════════

if array.size(levels) > 0
    for i = array.size(levels) - 1 to 0
        lvl = array.get(levels, i)

        // Skip already-mitigated levels
        if lvl.mitigated
            continue

        // Extend line to current bar
        line.set_x2(lvl.ln, bar_time)

        // Move label to current bar (right edge)
        label.set_x(lvl.lbl, bar_time)

        // Mitigation check: close body crosses the level
        bool mitigated = (lvl.direction == "Resistance" and close > lvl.price) or
                         (lvl.direction == "Support"    and close < lvl.price)

        if mitigated
            line.set_x2(lvl.ln, bar_time)   // freeze line at mitigation bar
            label.delete(lvl.lbl)
            lvl.mitigated := true

// Memory management: prune excess mitigated levels (keep array lean)
if array.size(levels) > 120
    int pruned = 0
    for i = array.size(levels) - 1 to 0
        if pruned >= 20
            break
        lvl = array.get(levels, i)
        if lvl.mitigated
            array.remove(levels, i)
            pruned += 1
```

- [ ] **Step 2: Verify mitigation in TradingView**

Find a historical bar where price closed above a Daily Resistance or below a Daily Support. Expected: the dotted line stops exactly at that bar's time, and the label disappears. Levels not yet mitigated should have lines extending to the current bar with labels visible at right.

- [ ] **Step 3: Commit**

```bash
git add "pinescript/wrap-indicator-pinescript(alpha).pine"
git commit -m "feat(pine): add mitigation logic and per-bar line/label extension"
```

---

## Task 6: Midpoints (HL2 / HLC3)

**Files:**
- Modify: `pinescript/wrap-indicator-pinescript(alpha).pine`

- [ ] **Step 1: Add midpoint drawing helper + drawing calls after the mitigation block**

```pine
// ═══════════════════════════════════════════════════════════
// MIDPOINTS (HL2 / HLC3)
// ═══════════════════════════════════════════════════════════

//@function Draws a single-period midpoint line with optional label.
//@param price      Midpoint price
//@param startTs    Period open time (ms)
//@param endTs      Period close time — next period open (ms)
//@param col        Line color
//@param labelText  Label string
drawMidpoint(float price, int startTs, int endTs, color col, string labelText) =>
    line.new(startTs, price, endTs, price,
             xloc  = xloc.bar_time,
             color = col,
             style = line.style_dotted,
             width = 1)
    label.new(endTs, price, labelText,
              xloc      = xloc.bar_time,
              style     = label.style_label_left,
              color     = color.new(color.black, 100),
              textcolor = col,
              size      = size.tiny)

// Daily midpoints — draw when new daily period starts
if newDailyBar and not na(dailyData.hl2) and midDaily
    int nextDailyTs = bar_time  // current bar_time = start of new daily = end of previous daily period
    if showHL2
        drawMidpoint(dailyData.hl2,  dailyData.periodTime, nextDailyTs, hl2Col,  "Daily HL2")
    if showHLC3
        drawMidpoint(dailyData.hlc3, dailyData.periodTime, nextDailyTs, hlc3Col, "Daily HLC3")

// 4H midpoints
if new4HBar and not na(h4Data.hl2) and mid4H
    int nextH4Ts = bar_time
    if showHL2
        drawMidpoint(h4Data.hl2,  h4Data.periodTime, nextH4Ts, hl2Col,  "4H HL2")
    if showHLC3
        drawMidpoint(h4Data.hlc3, h4Data.periodTime, nextH4Ts, hlc3Col, "4H HLC3")

// 1H midpoints
if new1HBar and not na(h1Data.hl2) and mid1H
    int nextH1Ts = bar_time
    if showHL2
        drawMidpoint(h1Data.hl2,  h1Data.periodTime, nextH1Ts, hl2Col,  "1H HL2")
    if showHLC3
        drawMidpoint(h1Data.hlc3, h1Data.periodTime, nextH1Ts, hlc3Col, "1H HLC3")
```

- [ ] **Step 2: Verify in TradingView**

Enable "Midpoints" group. Expected: dotted lines appear within each period (from period open to close), at exactly (H+L)/2 and (H+L+C)/3. Lines should NOT extend beyond the period boundary. Labels "Daily HL2", "Daily HLC3" visible at right edge of each period.

- [ ] **Step 3: Commit**

```bash
git add "pinescript/wrap-indicator-pinescript(alpha).pine"
git commit -m "feat(pine): add HL2/HLC3 midpoint drawing per TF period"
```

---

## Task 7: Classic Pivot Points

**Files:**
- Modify: `pinescript/wrap-indicator-pinescript(alpha).pine`

- [ ] **Step 1: Add pivot point drawing at end of script**

```pine
// ═══════════════════════════════════════════════════════════
// CLASSIC PIVOT POINTS (Daily only)
// ═══════════════════════════════════════════════════════════

//@function Draws one pivot level line + optional label.
drawPivotLevel(float price, int startTs, int endTs, color col, string labelText, bool showLabel) =>
    if not na(price)
        line.new(startTs, price, endTs, price,
                 xloc  = xloc.bar_time,
                 color = col,
                 style = line.style_dotted,
                 width = 1)
        if showLabel
            label.new(endTs, price, labelText,
                      xloc      = xloc.bar_time,
                      style     = label.style_label_left,
                      color     = color.new(color.black, 100),
                      textcolor = col,
                      size      = size.tiny)

// Draw pivot points when new daily period opens
if newDailyBar and showPivots and not na(dailyData.pp)
    int pivStart = dailyData.periodTime   // previous period start
    int pivEnd   = bar_time               // current bar = previous period end

    // Use a lighter shade for R2/S2
    color r2col = color.new(pivResCol, 30)
    color s2col = color.new(pivSupCol, 30)

    drawPivotLevel(dailyData.pp, pivStart, pivEnd, ppCol,     "PP",  showPivLbls)
    drawPivotLevel(dailyData.r1, pivStart, pivEnd, pivResCol, "R1",  showPivLbls)
    drawPivotLevel(dailyData.r2, pivStart, pivEnd, r2col,     "R2",  showPivLbls)
    drawPivotLevel(dailyData.s1, pivStart, pivEnd, pivSupCol, "S1",  showPivLbls)
    drawPivotLevel(dailyData.s2, pivStart, pivEnd, s2col,     "S2",  showPivLbls)
```

- [ ] **Step 2: Verify in TradingView**

Enable "Pivot Points" group. Expected: 5 dotted lines per daily period — PP (grey), R1/R2 (red shades), S1/S2 (green shades). Labels PP/R1/R2/S1/S2 visible at right of each period. PP should be exactly at HLC3 of previous day.

Manual verification: take any previous daily candle, compute `(H+L+C)/3` and confirm the PP line sits at that exact price.

- [ ] **Step 3: Commit**

```bash
git add "pinescript/wrap-indicator-pinescript(alpha).pine"
git commit -m "feat(pine): add classic daily pivot points (PP, R1, R2, S1, S2)"
```

---

## Task 8: Final Visual Polish + Guard for Lower TF Conflict

**Files:**
- Modify: `pinescript/wrap-indicator-pinescript(alpha).pine`

- [ ] **Step 1: Add TF guard warning at top of logic section (after inputs)**

```pine
// ═══════════════════════════════════════════════════════════
// GUARDS
// ═══════════════════════════════════════════════════════════

// Warn if chart TF is higher than 1H — 1H levels won't load
bool chartAbove1H = timeframe.in_seconds() > 3600
if chartAbove1H and show1H and barstate.isfirst
    label.new(bar_index, high, "⚠ 1H levels unavailable on this TF.\nSwitch chart to ≤ 1H.",
              style=label.style_label_down, color=color.orange, textcolor=color.white, size=size.normal)

bool chartAbove4H = timeframe.in_seconds() > 14400
if chartAbove4H and show4H and barstate.isfirst
    label.new(bar_index, high * 1.001, "⚠ 4H levels unavailable on this TF.\nSwitch chart to ≤ 4H.",
              style=label.style_label_down, color=color.orange, textcolor=color.white, size=size.normal)
```

- [ ] **Step 2: Verify complete indicator end-to-end**

On a 1H chart, enable ALL features. Verify:
- Daily H/L dotted lines visible, labeled "Daily Resistance" / "Daily Support"
- 4H H/L dotted lines visible, labeled "4H Resistance" / "4H Support"
- 1H H/L dotted lines visible, labeled "1H Resistance" / "1H Support"
- Mitigated levels (where price close crossed) have no labels and lines stop at mitigation bar
- Daily HL2 / HLC3 dotted lines appear within each daily candle range
- PP/R1/R2/S1/S2 dotted lines appear per daily period with correct values
- Scroll left → historical levels generate correctly
- Toggle each group off → respective visuals disappear

On a Daily chart, verify the 1H and 4H warning labels appear.

- [ ] **Step 3: Final commit**

```bash
git add "pinescript/wrap-indicator-pinescript(alpha).pine"
git commit -m "feat(pine): add TF guard warnings, complete alpha wrap indicator"
```

---

## Self-Review

**Spec coverage:**
- ✅ MTF Structure Levels (Daily/4H/1H H&L) — Tasks 4, 5
- ✅ Mitigation via close body — Task 5
- ✅ Dotted lines from formation → mitigation/current bar — Tasks 4, 5
- ✅ Labels at right, text format "Daily Resistance" etc — Task 4
- ✅ Historical scroll generates all levels — `var array<StructureLevel>` persists across bars
- ✅ HL2/HLC3 per TF, single-period width — Task 6
- ✅ Classic PP/R1/R2/S1/S2 from previous Daily — Task 7
- ✅ All features configurable via input groups — Task 2
- ✅ Memory management (prune > 120 entries) — Task 5
- ✅ No repainting (`lookahead_on` + `[1]`) — Task 3
- ✅ TF conflict guard — Task 8

**Placeholder scan:** None found — all steps contain complete Pine Script code.

**Type consistency:**
- `StructureLevel.mitigated` used consistently (Tasks 4, 5)
- `PivotData.close_` (underscore avoids Pine reserved word conflict) used consistently
- `buildPivotData()` defined once in Task 3, referenced in Task 3 only (no drift)
- `createLevel()` defined in Task 4, called in Task 4
- `drawMidpoint()` defined in Task 6, called in Task 6
- `drawPivotLevel()` defined in Task 7, called in Task 7
