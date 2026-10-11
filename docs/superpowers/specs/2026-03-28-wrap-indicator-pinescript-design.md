# Wrap Indicator Pine Script (Alpha) — Design Spec
**Date:** 2026-03-28
**File:** `pinescript/wrap-indicator-pinescript(alpha).pine`
**Pine Script Version:** v6
**Architecture:** Single Script + UDT (User-Defined Types)

---

## Overview

A comprehensive TradingView indicator combining:
1. **MTF Structure Levels** — Previous period High/Low for Daily, 4H, 1H as Support/Resistance
2. **Midpoints** — HL2 and HLC3 per TF as reference price levels
3. **Classic Pivot Points** — PP, R1, R2, S1, S2 from previous Daily period

Features are fully configurable via input groups with per-TF toggles and color customization.

---

## Architecture

### Pattern: Single Script + UDT (Pine Script v6)

One `.pine` file, all features managed via UDT arrays and input toggles.

```
indicator("K Quant — Wrap Indicator [Alpha]", overlay=true,
          max_lines_count=500, max_labels_count=500)
```

### UDT Definitions

**`StructureLevel`** — represents one HTF support/resistance level:
```
type StructureLevel
    string   tf          // "Daily" | "4H" | "1H"
    string   direction   // "Support" | "Resistance"
    float    price       // level price
    int      startTime   // bar_time when level was formed
    int      endTime     // bar_time when mitigated (na if still active)
    bool     mitigated   // false = still active
    line     ln          // reference to drawn line
    label    lbl         // reference to drawn label
```

**`PivotData`** — raw data fetched per TF via `request.security()`:
```
type PivotData
    float    high
    float    low
    float    close
    float    hl2         // (high + low) / 2
    float    hlc3        // (high + low + close) / 3
    float    pp          // classic pivot = hlc3
    float    r1          // 2*PP - Low
    float    r2          // PP + (High - Low)
    float    s1          // 2*PP - High
    float    s2          // PP - (High - Low)
    int      startTime   // bar_time of period open
```

---

## Feature 1: MTF Structure Levels

### Detection Logic

Fetch previous **completed** period per TF using `request.security()` with `lookahead=barmerge.lookahead_off` (no repainting):

- `high[1]` in Daily context → previous daily candle high → **Resistance**
- `low[1]` in Daily context → previous daily candle low → **Support**
- Same logic for 4H and 1H

New `StructureLevel` object created each time a new period opens.
All levels stored in `var array<StructureLevel> levels`.

### Mitigation Logic

- **Resistance mitigated:** `close > level.price` (candle body close above)
- **Support mitigated:** `close < level.price` (candle body close below)

When mitigated:
- `line.set_x2(level.ln, bar_time)` — terminate line at mitigation bar
- `label.delete(level.lbl)` — remove label
- `level.mitigated := true` — skip in future iterations

### Visual Spec

| Element | Spec |
|---------|------|
| Line style | `line.style_dotted` |
| Line x-coord | `xloc.bar_time` |
| Line extend | from `startTime` → `endTime` (current bar_time if active) |
| Label style | `label.style_label_left` (text appears to the right of anchor) |
| Label position | updated each bar to `bar_time` current, `yloc.price` |
| Label text | `"Daily Resistance"` / `"Daily Support"` / `"4H Resistance"` etc. |

### Default Colors (all configurable)

| TF | Resistance | Support |
|----|-----------|---------|
| Daily | `#FF5252` | `#4CAF50` |
| 4H | `#FF8A65` | `#81C784` |
| 1H | `#FFD54F` | `#4DD0E1` |

### Memory Management

- If `array.size(levels) > 100` → delete oldest mitigated entries
- Prevents hitting the 500 line/label limit on long historical charts

---

## Feature 2: Midpoints (HL2 / HLC3)

Calculated from `PivotData` per TF:

- `HL2 = (high + low) / 2` → midpoint of previous period range
- `HLC3 = (high + low + close) / 3` → "true" weighted pivot price

### Visual Spec

- Horizontal dotted line from period open → period close (single period width, not extended)
- Optional label at right end: `"Daily HL2"`, `"Daily HLC3"`, `"4H HL2"`, etc.
- Toggleable per TF and per type (HL2 / HLC3 independently)

### Default Colors (configurable)

- HL2: `#90CAF9` (light blue)
- HLC3: `#CE93D8` (light purple)

---

## Feature 3: Classic Pivot Points

Calculated from **previous Daily** period only (standard convention):

```
PP = HLC3
R1 = (2 × PP) − Low
R2 = PP + (High − Low)
S1 = (2 × PP) − High
S2 = PP − (High − Low)
```

### Visual Spec

- 5 horizontal lines extending right from Daily open bar
- Labels at right: `"PP"`, `"R1"`, `"R2"`, `"S1"`, `"S2"`
- Lines extend until next Daily period (not indefinitely)

### Default Colors (configurable)

| Level | Color |
|-------|-------|
| PP | `#B0BEC5` |
| R1 | `#EF9A9A` |
| R2 | `#E57373` |
| S1 | `#A5D6A7` |
| S2 | `#66BB6A` |

---

## Input Groups

```
Group: "MTF Structure"
  ├─ Show Daily Levels        [bool, default: true]
  ├─ Show 4H Levels           [bool, default: true]
  ├─ Show 1H Levels           [bool, default: true]
  ├─ Daily Resistance Color   [color, default: #FF5252]
  ├─ Daily Support Color      [color, default: #4CAF50]
  ├─ 4H Resistance Color      [color, default: #FF8A65]
  ├─ 4H Support Color         [color, default: #81C784]
  ├─ 1H Resistance Color      [color, default: #FFD54F]
  └─ 1H Support Color         [color, default: #4DD0E1]

Group: "Midpoints"
  ├─ Show HL2                 [bool, default: true]
  ├─ Show HLC3                [bool, default: true]
  ├─ Show on Daily            [bool, default: true]
  ├─ Show on 4H               [bool, default: true]
  ├─ Show on 1H               [bool, default: false]
  ├─ HL2 Color                [color, default: #90CAF9]
  └─ HLC3 Color               [color, default: #CE93D8]

Group: "Pivot Points"
  ├─ Show Pivot Points        [bool, default: true]
  ├─ Show Labels              [bool, default: true]
  ├─ PP Color                 [color, default: #B0BEC5]
  ├─ Resistance Color         [color, default: #EF9A9A]
  └─ Support Color            [color, default: #A5D6A7]
```

---

## Data Flow

```
On each bar:
  1. request.security("D")  → PivotData → detect new Daily H/L
  2. request.security("4H") → PivotData → detect new 4H H/L
  3. request.security("1H") → PivotData → detect new 1H H/L
  4. For each active StructureLevel → check mitigation
  5. Draw/update lines and labels for active levels
  6. Draw midpoints (HL2/HLC3) per period
  7. Draw pivot points from Daily PivotData
```

---

## Constraints & Limitations

- `max_lines_count=500, max_labels_count=500` — max Pine Script allows
- Memory management: prune mitigated levels > 100 entries
- Mitigation uses **candle close** (body), not wick — consistent with SMC/ICT principles
- No repainting: all HTF data uses `lookahead=barmerge.lookahead_off`
- HTF levels always display regardless of chart TF (request.security fetches higher TF data from any chart)
- Constraint: cannot display levels for TFs **lower** than the current chart TF (Pine Script limitation)
- On very low TFs (1m/3m), 1H may generate many lines — use the "Show 1H Levels" toggle to manage visual density
