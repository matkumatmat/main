# Analyzer Layer Documentation

**Purpose**: Pattern detection modules that analyze processed data and return event coordinates for visualization and strategy decision-making.

---

## 🎯 Core Principles

1. **Detect Patterns Only** - NO trading decisions (Buy/Sell/Hold)
2. **Return Coordinates** - Output event lists with x/y coordinates for visualizers
3. **Calculate Indicators Internally** - NO columns added to DataFrame
4. **Modular & Independent** - Each analyzer can be used standalone
5. **Stateless** - Pure functions that process DataFrame → Events

---

## 📁 Folder Structure (11 Categories, 32 Analyzers)

```
domain/analyzer/
├── base_analyzer.py                 # Abstract base class
├── __init__.py                      # Clean exports
├── AnalyzerLayer.md                 # This documentation
│
├── structure/                       # Market Structure (4 analyzers)
│   ├── SwingPointAnalyzer.py       # HH, HL, LH, LL detection
│   ├── BOSAnalyzer.py              # Break of Structure (MODULAR)
│   ├── CHoCHAnalyzer.py            # Change of Character (MODULAR)
│   └── MSSAnalyzer.py              # Market Structure Shift (MODULAR)
│
├── liquidity/                       # Liquidity Analysis (4 analyzers)
│   ├── InternalLiquidityAnalyzer.py   # Equal highs/lows inside range
│   ├── ExternalLiquidityAnalyzer.py   # Swing highs/lows outside range
│   ├── LiquiditySweepAnalyzer.py      # Stop hunts, liquidity grabs
│   └── LiquidityVoidAnalyzer.py       # No liquidity zones
│
├── orderblock/                      # Order Block Analysis (3 analyzers)
│   ├── OrderBlockAnalyzer.py       # Bullish/Bearish OB
│   ├── BreakerBlockAnalyzer.py     # Failed OB flip
│   └── RejectionBlockAnalyzer.py   # Strong rejection zones
│
├── imbalance/                       # Price Imbalances (3 analyzers)
│   ├── FVGAnalyzer.py              # Fair Value Gaps
│   ├── SIPPAnalyzer.py             # Single Institutional Price Point
│   └── GapAnalyzer.py              # Overnight/weekend gaps
│
├── pattern/                         # Price Patterns (3 analyzers)
│   ├── DropBaseDropAnalyzer.py     # DBD/RBR continuation
│   ├── DropBaseRallyAnalyzer.py    # DBR/RBD reversal
│   └── TurtleSoupAnalyzer.py       # False breakout traps
│
├── trendline/                       # Trendline Analysis (3 analyzers)
│   ├── ITLAnalyzer.py              # Internal Trendline
│   ├── ETLAnalyzer.py              # External Trendline
│   └── ChannelAnalyzer.py          # Parallel trendlines
│
├── zone/                            # Supply/Demand Zones (2 analyzers)
│   ├── SupplyZoneAnalyzer.py       # Fresh supply zones
│   └── DemandZoneAnalyzer.py       # Fresh demand zones
│
├── session/                         # Session/Time Analysis (3 analyzers)
│   ├── SessionRangeAnalyzer.py     # Session high/low
│   ├── KillzoneAnalyzer.py         # ICT killzones
│   └── PowerOf3Analyzer.py         # Accumulation, Manipulation, Distribution
│
├── fibonacci/                       # Fibonacci Analysis (2 analyzers)
│   ├── FibonacciAnalyzer.py        # Fib retracements
│   └── PremiumDiscountAnalyzer.py  # Premium/Discount zones
│
├── volume/                          # Volume Analysis (3 analyzers)
│   ├── VolumeProfileAnalyzer.py    # VPOC, VAH, VAL
│   ├── VolumeImbalanceAnalyzer.py  # Volume spikes
│   └── VolatilityExpansionAnalyzer.py # ATR expansion
│
└── smartmoney/                      # Smart Money Analysis (2 analyzers)
    ├── InstitutionalCandleAnalyzer.py # Large institutional candles
    └── WickAnalyzer.py                # Rejection wicks
```

---

## 📊 Standard Output Format

All analyzers return `List[Dict[str, Any]]` with coordinates:

### Box-based Patterns (FVG, OB, Session, Zones)
```python
[
    {
        'type': 'bullish',           # Pattern type
        'start_ts': pd.Timestamp,    # X start (time)
        'end_ts': pd.Timestamp,      # X end (time)
        'top': 65400.0,              # Y top (price)
        'bottom': 65200.0,           # Y bottom (price)
        'is_mitigated': False,       # Status flag
        # ... additional metadata
    }
]
```

### Line-based Patterns (Fibonacci, Trendlines, Support/Resistance)
```python
# Horizontal lines
[
    {
        'type': 'fibonacci_618',
        'x0': pd.Timestamp,          # X start
        'x1': pd.Timestamp,          # X end
        'y': 65300.0,                # Y price level
        'label': '61.8%'
    }
]

# Diagonal lines
[
    {
        'type': 'itl',
        'x0': pd.Timestamp,          # X start
        'y0': 65100.0,               # Y start
        'x1': pd.Timestamp,          # X end
        'y1': 65700.0,               # Y end
        'slope': 0.0023
    }
]
```

### Point-based Patterns (Structure, BOS, CHoCH, Liquidity)
```python
[
    {
        'type': 'HH',                # Pattern type
        'structure_level': 'minor',  # minor/major
        'ts': pd.Timestamp,          # X coordinate
        'price': 65500.0,            # Y coordinate
        'index': 42                  # DataFrame index
    }
]
```

---

## 🔄 Data Flow

```
Processors (enriched data)
    ↓
┌─────────────────────┐
│ ResolutionProcessor │  ← MTF resampling (optional)
│   (5m → 15m, 1H)    │
└──────────┬──────────┘
           ↓
┌─────────────────────┐
│    Analyzers        │  ← Detect patterns
│  (modular layers)   │
│                     │
│  1. Structure       │  SwingPoint → BOS → CHoCH → MSS
│  2. Liquidity       │  Internal/External → Sweep → Void
│  3. OrderBlock      │  OB → BreakerBlock → Rejection
│  4. Imbalance       │  FVG → SIPP → Gap
│  5. Pattern         │  DBD → DBR → TurtleSoup
│  6. Trendline       │  ITL → ETL → Channel
│  7. Zone            │  Supply → Demand
│  8. Session         │  SessionRange → Killzone → PowerOf3
│  9. Fibonacci       │  Fib → Premium/Discount
│  10. Volume         │  Profile → Imbalance → Expansion
│  11. SmartMoney     │  Institutional → Wick
└──────────┬──────────┘
           ↓
    Event Lists (coordinates)
           ↓
┌─────────────────────┐
│     Strategies      │  ← Combine analyzer outputs
│   (ICT, SMC, ORB)   │     Generate signals
└──────────┬──────────┘
           ↓
┌─────────────────────┐
│    Visualizers      │  ← Render via components
│   (BoxComponent,    │
│    LineComponent)   │
└─────────────────────┘
```

---

## 🧩 Analyzer Categories

### 1. Structure (Foundation)
**Purpose**: Market structure detection - foundation for all other analyzers

- **SwingPointAnalyzer**: HH, HL, LH, LL swing detection
- **BOSAnalyzer**: Break of Structure (trend continuation)
- **CHoCHAnalyzer**: Change of Character (reversal warning)
- **MSSAnalyzer**: Market Structure Shift (confirmed reversal)

**CRITICAL**: BOS, CHoCH, MSS are SEPARATE/MODULAR analyzers!

### 2. Liquidity
**Purpose**: Identify where institutional liquidity sits and gets swept

- **InternalLiquidityAnalyzer**: Equal highs/lows inside range
- **ExternalLiquidityAnalyzer**: Swing highs/lows outside range
- **LiquiditySweepAnalyzer**: Stop hunts, liquidity grabs
- **LiquidityVoidAnalyzer**: Areas with no liquidity

### 3. OrderBlock
**Purpose**: Institutional order zones

- **OrderBlockAnalyzer**: Last candle before FVG
- **BreakerBlockAnalyzer**: Failed OB that flips
- **RejectionBlockAnalyzer**: Strong rejection zones (long wicks)

### 4. Imbalance
**Purpose**: Price inefficiencies that need filling

- **FVGAnalyzer**: Fair Value Gaps (3-candle pattern)
- **SIPPAnalyzer**: Single Institutional Price Point (1-candle gap)
- **GapAnalyzer**: Overnight/weekend gaps

### 5. Pattern
**Purpose**: Continuation and reversal price patterns

- **DropBaseDropAnalyzer**: DBD/RBR continuation patterns
- **DropBaseRallyAnalyzer**: DBR/RBD reversal patterns
- **TurtleSoupAnalyzer**: False breakout traps

### 6. Trendline
**Purpose**: Dynamic support/resistance lines

- **ITLAnalyzer**: Internal Trendline (connects internal swings)
- **ETLAnalyzer**: External Trendline (connects external swings)
- **ChannelAnalyzer**: Parallel trendlines (upper + lower bounds)

### 7. Zone
**Purpose**: Static supply/demand zones

- **SupplyZoneAnalyzer**: Fresh supply zones (sell areas)
- **DemandZoneAnalyzer**: Fresh demand zones (buy areas)

### 8. Session
**Purpose**: Time-based analysis

- **SessionRangeAnalyzer**: Session high/low detection
- **KillzoneAnalyzer**: ICT killzone timeframes
- **PowerOf3Analyzer**: Accumulation, Manipulation, Distribution phases

### 9. Fibonacci
**Purpose**: Retracement and extension levels

- **FibonacciAnalyzer**: Fib retracement from swing points
- **PremiumDiscountAnalyzer**: Premium (>50%) vs Discount (<50%) zones

### 10. Volume
**Purpose**: Volume-based analysis

- **VolumeProfileAnalyzer**: VPOC, VAH, VAL detection
- **VolumeImbalanceAnalyzer**: Volume spikes + price movement
- **VolatilityExpansionAnalyzer**: ATR expansion detection

### 11. SmartMoney
**Purpose**: Institutional footprint

- **InstitutionalCandleAnalyzer**: Large body candles
- **WickAnalyzer**: Rejection wicks, engineered liquidity

---

## 🎯 Usage Examples

### Single Analyzer
```python
from domain.analyzer.structure import SwingPointAnalyzer

# Detect swing points
swing_analyzer = SwingPointAnalyzer(minor_left_bars=5, minor_right_bars=5)
swing_events = swing_analyzer.analyze(df)

# Output: [{'type': 'HH', 'ts': ..., 'price': 65500, ...}]
```

### Chained Analyzers
```python
from domain.analyzer.structure import SwingPointAnalyzer, BOSAnalyzer
from domain.analyzer.imbalance import FVGAnalyzer
from domain.analyzer.orderblock import OrderBlockAnalyzer

# 1. Detect swings (foundation)
swing_events = SwingPointAnalyzer().analyze(df)

# 2. Detect BOS using swing data
bos_events = BOSAnalyzer().analyze(df, swing_points=swing_events)

# 3. Detect FVG
fvg_events = FVGAnalyzer().analyze(df)

# 4. Detect OB from FVG
ob_events = OrderBlockAnalyzer().analyze(df, fvg_events=fvg_events)
```

### Multi-Timeframe Analysis (Strategy Level)
```python
from domain.processor import ResolutionProcessor
from domain.analyzer.structure import SwingPointAnalyzer, BOSAnalyzer

# Resample to different timeframes
df_15m = ResolutionProcessor('15m').process(df_5m)
df_1h = ResolutionProcessor('1H').process(df_5m)

# Analyze on each timeframe
swing_1h = SwingPointAnalyzer().analyze(df_1h)   # Higher TF trend
bos_15m = BOSAnalyzer().analyze(df_15m)          # Mid TF structure
fvg_5m = FVGAnalyzer().analyze(df_5m)            # Lower TF entry

# Strategy combines all signals
signals = strategy.combine(swing_1h, bos_15m, fvg_5m)
```

---

## ⚙️ Implementation Status

### ✅ Phase 1 - Market Structure (4/4 completed)
- [x] SwingPointAnalyzer (FULL)
- [x] BOSAnalyzer (FULL - MODULAR)
- [x] CHoCHAnalyzer (FULL - MODULAR)
- [x] MSSAnalyzer (FULL - MODULAR)

### ✅ Phase 2 - Liquidity (4/4 completed)
- [x] InternalLiquidityAnalyzer (FULL)
- [x] ExternalLiquidityAnalyzer (FULL)
- [x] LiquiditySweepAnalyzer (FULL)
- [x] LiquidityVoidAnalyzer (FULL)

### ✅ Phase 3 - OrderBlock (3/3 completed)
- [x] OrderBlockAnalyzer (FULL)
- [x] BreakerBlockAnalyzer (FULL)
- [x] RejectionBlockAnalyzer (FULL)

### ✅ Phase 4 - Imbalance (3/3 completed)
- [x] FVGAnalyzer (FULL)
- [x] SIPPAnalyzer (FULL)
- [x] GapAnalyzer (FULL)

### ✅ Phase 5 - Pattern (3/3 completed)
- [x] DropBaseDropAnalyzer (FULL)
- [x] DropBaseRallyAnalyzer (FULL)
- [x] TurtleSoupAnalyzer (FULL)

### ✅ Phase 6 - Trendline (3/3 completed)
- [x] ITLAnalyzer (FULL)
- [x] ETLAnalyzer (FULL)
- [x] ChannelAnalyzer (FULL)

### ✅ Phase 7 - Zone (2/2 completed)
- [x] SupplyZoneAnalyzer (FULL)
- [x] DemandZoneAnalyzer (FULL)

### ✅ Phase 8 - Session (3/3 completed)
- [x] SessionRangeAnalyzer (FULL)
- [x] KillzoneAnalyzer (FULL)
- [x] PowerOf3Analyzer (FULL)

### ✅ Phase 9 - Fibonacci (2/2 completed)
- [x] FibonacciAnalyzer (FULL)
- [x] PremiumDiscountAnalyzer (FULL)

### ✅ Phase 10 - Volume (3/3 completed)
- [x] VolumeProfileAnalyzer (FULL)
- [x] VolumeImbalanceAnalyzer (FULL)
- [x] VolatilityExpansionAnalyzer (FULL)

### ✅ Phase 11 - SmartMoney (2/2 completed) 🎉
- [x] InstitutionalCandleAnalyzer (FULL)
- [x] WickAnalyzer (FULL)

---

## 🔑 Key Architectural Rules

1. **Modular Design**
   - BOS, CHoCH, MSS = 3 SEPARATE analyzers
   - Each can be refactored independently without affecting others

2. **Output Coordinates**
   - ALL analyzers return coordinates for visualization
   - NO DataFrame columns added

3. **Processors Feed Analyzers**
   - Analyzers use enriched data from processors (VWAP, ATR, sessions)
   - NO recalculation - processors are cacheable

4. **Strategies Combine Analyzers**
   - ICTStrategy = SwingPoint + BOS + FVG + OB + Liquidity + Fib
   - SMCStrategy = SwingPoint + BOS + CHoCH + OB + FVG
   - Each strategy selects relevant analyzers

5. **Visualizers Use Coordinates**
   - Analyzer outputs → Component inputs
   - BoxComponent for zones (FVG, OB, Sessions)
   - LineComponent for levels (Fib, Trendlines)
   - LabelComponent for markers (Structure, BOS, CHoCH)

---

## 📝 Notes

- **base_analyzer.py**: All analyzers inherit from BaseAnalyzer
- **Logging**: Structured logging via `get_logger()`
- **Validation**: `_validate_required_columns()` ensures DataFrame has needed data
- **Stateless**: Analyzers are pure functions (no internal state)
- **Testable**: Each analyzer can be unit tested independently

---

## 🚀 Post-Launch Enhancements (v1.1)

After initial 32 analyzer completion, following enhancements were added based on ICT/SMC advanced concepts:

### 1. **FVGAnalyzer** - Inversion Tracking (iFVG)
- Added `is_inverted: bool`, `inversion_ts`, `inversion_type`
- Detects when FVG fails and flips to opposite S/R
- Method: `_check_inversion()` - tracks FVG that break through

### 2. **BreakerBlockAnalyzer** - Liquidity Sweep Detection
- Added `has_sweep: bool` flag
- Differentiates true Breaker Block (with sweep) vs Mitigation Block (no sweep)
- Method: `_check_liquidity_sweep()` - validates stop hunt before OB break

### 3. **InternalLiquidityAnalyzer** - Explicit EQH/EQL Classification
- Added `is_eqh: bool`, `is_eql: bool`, `pattern_type: str`
- Pattern types: 'double_top', 'double_bottom', 'triple_top', 'triple_bottom', 'multiple_touch'
- Method: `_classify_pattern()` - classifies equal level patterns

### 4. **FeatureEngineeringProcessor** - Bollinger Bands (Processor Layer)
- Added `bb_middle`, `bb_upper`, `bb_lower`, `bb_width`, `bb_pct`
- Standard BB implementation: SMA ± (2 × Standard Deviation)
- Method: `_calculate_bollinger_bands()` - volatility envelope

### 5. **FibonacciAnalyzer** - ICT Standard Deviation Projection
- Added `sd_levels: Dict[str, float]` with -1SD, -2SD, -2.5SD, -4SD levels
- ICT price targets projected BEYOND range extremes (TP targets)
- Method: `_calculate_ict_sd_levels()` - SD = swing_size / 4

### 6. **KillzoneAnalyzer** - ICT Macro Time Windows
- Added `is_macro: bool`, `macro_type: str`
- Precision 20-minute windows: london_macro_1, ny_am_macro_1, ny_pm_macro (Silver Bullet)
- Method: `_default_macros()`, `_check_macro_overlap()` - algorithmic liquidity hunt windows

### 7. **SessionRangeAnalyzer** - CBDR Flag
- Added `is_cbdr: bool`, `cbdr_importance: str` ('high', 'medium', 'low')
- CBDR (Central Bank Dealers Range) = Asian session high/low
- Method: `_classify_cbdr_importance()` - classifies based on range size (>150 = high, 75-150 = medium, <75 = low)

**Enhancement Philosophy**: Analyzers remain SENSORS (pattern detection), not BRAIN (decision making). All enhancements output coordinates/flags for Strategy Layer to consume.

---

**Last Updated**: 2026-03-23
**Total Analyzers**: 32 (32 completed, 0 pending) 🎉
**Status**: ALL ANALYZERS COMPLETED + ENHANCED ✅✅✅
