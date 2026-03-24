# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**K Quant Trading Engine** - A quantitative trading analysis system built with strict OOP principles in Python. The system implements Smart Money Concepts (SMC), Inner Circle Trader (ICT), and advanced price action analysis for quantitative trading strategies.

**Architecture Pattern**: Clean Architecture with clear separation between data processing (Analyzers), decision logic (Strategies), and visualization (Visualizers).

**Key Philosophy**: Analyzers are the "eyes" of the system (pattern detection only), Strategies are the "brain" (decision-making), and they must never be mixed.

## Technology Stack

- **Language**: Python 3.13.11
- **Package Manager**: Poetry
- **Data Processing**: Pandas, NumPy
- **Visualization**: Plotly, img2pdf
- **Configuration**: JSON-based config in `core/config.json`
- **Paradigm**: Strict Object-Oriented Programming (OOP)

## Development Commands

### Environment Setup
```bash
# Activate virtual environment
source .venv/bin/activate

# Install dependencies
poetry install
```

### Type Checking
```bash
# Run mypy type checking
mypy .
```

### Running Analysis
```bash
# Main entry point (currently empty, will run FastAPI)
python main.py

# Pipeline testing (development notebooks)
python ipynb/pipeline(alpha)/stable.py
```

## Architecture Layers

### 1. Core Layer (`core/`)
- `config.py`: ConfigManager class loads JSON configuration from `core/config.json`
- `logger.py`: Centralized logging with structlog (currently placeholder)
- `exceptions.py`: Custom exception classes for domain-specific errors

### 2. Domain Layer (`domain/`)

**Data Loading (`domain/loader/`, `domain/data/`)**
- `DataLoader.py`: Loads CSV market data (handles header offset)
- Dummy data for development: `domain/data/data.csv`

**Processors (`domain/processor/`)** - PASSIVE Data Enrichment Only
- **Critical Rule**: Processors ONLY add columns to DataFrame. NO pattern detection. NO decisions.
- Memory bloat handled via pickle/cache in `state_manager.py`
- `base_processor.py`: Abstract base class for all processors
- `TimeProcessor.py`: Timezone conversion, timestamp formatting (adds `ts`, `date` columns)
- `PairProcessor.py`: Add pair/symbol column for multi-pair support (adds `pair` column)
- `SessionProcessor.py`: Classify trading sessions (adds `session`, `overlap` columns)
- `ResolutionProcessor.py`: MTF resampling (5m, 15m, 1H, 4H, 1D)
- `PriceProcessor.py`: Calculate returns, OHLC transforms (adds `returns`, `hl2`, `hlc3`, `ohlc4` columns)
- `DataQualityProcessor.py`: Handle missing data, outliers, gap filling
- `CalendarProcessor.py`: Economic calendar events, holidays (adds `is_holiday`, `is_news_time` flags)
- `VolumeProcessor.py`: VWAP, volume-weighted calculations (adds `vwap`, `vol_weighted_*` columns)
- `FeatureEngineeringProcessor.py`: ATR, volatility, statistical features (adds `atr`, `volatility_*` columns)

**Analyzers (`domain/analyzer/`)** - Modular Low-Level Pattern Detectors
- **Critical Rule**: Analyzers detect patterns and return list of events. They calculate indicators INTERNALLY (not added to DataFrame). They NEVER make trading decisions.
- Each analyzer is a self-contained module that can be independently used by strategies
- `MarketStructureAnalyzer.py`: Detect swing points (HH, HL, LH, LL) on minor/major timeframes
- `FvgAnalyzer.py`: Detect Fair Value Gaps (bullish/bearish FVG zones)
- `ObAnalyzer.py`: Detect Order Blocks from FVG locations
- `SMCAnalyzer.py`: Detect BOS/CHoCH (Break of Structure, Change of Character)
- `AdvanceLiquidityAnalyzer.py`: Detect liquidity sweeps/fakeouts with volume validation
- `FibonacciAnalyzer.py`: Calculate Fibonacci retracement levels from major swing points
- `SessionAnalyzer.py`: Session-specific pattern analysis
- Additional planned analyzers:
  - `VolumeProfileAnalyzer.py`: Detect VPOC, VAH, VAL
  - `RSISignalAnalyzer.py`: Calculate RSI internally + detect overbought/oversold signals
  - `BollingerBandsAnalyzer.py`: Calculate BB internally + detect squeeze/breakout patterns

**Visualizers (`domain/visualizer/`)**
- Render Plotly charts with detected patterns
- `ChartVisualizer.py`: Base candlestick chart with 3 subplots (Price + indicators, Volume, RSI)
- `SMCVisualizer.py`: Overlays BOS/CHoCH markers
- `FvgVisualizer.py`: Renders FVG zones as rectangles
- `ObVisualizer.py`: Renders Order Block zones
- `FibonacciVisualizer.py`: Draws Fibonacci retracement levels
- `LiquidityVisualizer.py`: Marks liquidity sweep events
- `ORBVisualizer.py`: Opening Range Breakout visualization
- `SessionBoxVisualizer.py`: Session time zone boxes

**Generators (`domain/generator/`)**
- `document/`: Generate PDF, XLSX, CSV, JSON reports
- `report/`: DailyReport, WeeklyReport, MonthlyReport, SessionReport, LiveMarketReport

**Strategies (`domain/strategies/`)** - High-Level Decision Engine
- **Critical Rule**: Strategies COMBINE multiple analyzer outputs to generate trading signals (BUY/SELL/HOLD)
- Each strategy wraps specific analyzer modules based on methodology
- `base_strategy.py`: Abstract base class for all strategies
- `ICTStrategy.py`: Inner Circle Trader methodology (combines FVG + OB + Structure + Liquidity + Fibonacci analyzers)
- `SMCStrategy.py`: Smart Money Concepts (combines BOS/CHoCH + OB + FVG analyzers)
- `ORBStrategy.py`: Opening Range Breakout (combines session high/low detection + breakout validation)
- `SNDStrategy.py`: Supply & Demand zones identification and entry logic
- `SNRStrategy.py`: Support & Resistance based entries
- Strategies output trading signals with confidence scores and reasoning for ML training later

### 3. Application Layer (`application/`)

**API (`application/api/`)**
- `dependencies.py`: FastAPI dependency injection (CORS, Auth, DB sessions)
- `routes/`: FastAPI endpoints (not implemented yet)

**Schemas (`application/schema/`)**
- `requests.py`: Pydantic request validation schemas
- `responses.py`: Pydantic response schemas

**CLI (`application/cmd/`)**
- Command-line interface (planned)

### 4. Infrastructure Layer (`infrastucture/`)
- `storage/`: Data persistence layer (planned)
- `utils/Generator.py`: Utility generators

## Configuration System

Configuration is centralized in `core/config.json`:

- `DATA_PATH`: Path to CSV market data
- `TIMEZONE`: Trading timezone (default: America/New_York)
- `SESSIONS`: Trading session definitions (asia, london, ny, sydney) with start/end times, colors, overnight flags
- `FIBONACCI_LEVELS`: Fib ratio definitions with colors (0%, 23.6%, 38.2%, 50%, 61.8%, 100%)
- `CHART_SETTINGS`: Plotly template, height, y-axis range, candle colors
- `SMC_SETTINGS`: BOS, CHoCH, Order Block, FVG visualization settings (labels, colors, opacity)
- `ORB_SETTINGS`: Opening Range Breakout settings (range minutes, line colors, breakout markers)

Access config via:
```python
config_manager = ConfigManager('core/config.json')
app_config = config_manager.load_config()
timezone = app_config.get("TIMEZONE", "UTC")
```

## Data Flow Pattern

Typical analysis pipeline:

1. **Load Data** (`domain/data/loader.py`):
   - Load CSV/Pickle → Returns clean DataFrame with OHLCV + timestamp
   - Example: BTC/USDT 5-minute candles from Binance

2. **Process Data** (Passive Enrichment - `domain/processor/`):

   **Transformation Chain (6 → 26 columns):**

   a. **TimeProcessor** (+2 cols = 8 total)
      - Adds: `ts` (timezone-aware datetime), `date`
      - Example: `ts: 2026-03-01 19:00:00-05:00`, `date: 2026-03-01`

   b. **PairProcessor** (+4 cols = 12 total)
      - Adds: `pair`, `base`, `quote`, `exchange`
      - Example: `pair: BTC/USDT`, `base: BTC`, `quote: USDT`, `exchange: binance`

   c. **SessionProcessor** (+2 cols = 14 total)
      - Adds: `session`, `overlap`
      - Example: `session: asia, sydney`, `overlap: True`

   d. **PriceProcessor** (+8 cols = 22 total)
      - Adds: `returns`, `log_returns`, `hl2`, `hlc3`, `ohlc4`, `price_change`, `price_change_pct`, `true_range`
      - Example: `returns: 0.001643` (0.16%), `hl2: 65907.55`, `true_range: 231.7`

   e. **DataQualityProcessor** (+4 cols = 26 total)
      - Fills missing values: 'ffill', 'bfill', 'interpolate', 'mean' (NO 'drop')
      - Handles outliers: IQR, z-score, clip methods
      - Validates OHLC integrity (high >= low, etc)
      - Adds: `{column}_imputed` tracking columns
      - **CRITICAL**: NEVER drops rows (preserves time series continuity)
      - Example: Row 0 has `returns_imputed: True` (first candle has no previous return)

   f. **ResolutionProcessor** (MTF resampling - optional)
      - Resamples to different timeframes: 5m, 15m, 1H, 4H, 1D, 1W, 1M
      - OHLC aggregation: open=first, high=max, low=min, close=last, volume=sum

   **Output (Phase 1): Enriched DataFrame (26 columns)**
   - Original (6): timestamp, open, high, low, close, volume
   - Time (2): ts, date
   - Pair/Exchange (4): pair, base, quote, exchange
   - Session (2): session, overlap
   - Price Features (8): returns, log_returns, hl2, hlc3, ohlc4, price_change, price_change_pct, true_range
   - Data Quality (4): {column}_imputed flags

   g. **CalendarProcessor** (+3 cols = 29 total) - OPTIONAL
      - Adds: `is_holiday`, `is_news_time`, `event_impact`
      - Example: `is_holiday: False`, `event_impact: 'none'`
      - **NOTE:** Currently SKELETON only - returns placeholder data

   h. **VolumeProcessor** (+4 cols = 33 total) - OPTIONAL
      - Adds: `vwap`, `volume_ma`, `rel_volume`, `volume_trend`
      - Example: `vwap: 65945.32`, `rel_volume: 1.45`, `volume_trend: 'increasing'`

   i. **FeatureEngineeringProcessor** (+8 cols = 41 total) - OPTIONAL
      - Adds: `atr`, `atr_pct`, `volatility`, `rolling_mean`, `price_zscore`, `candle_body_pct`, `upper_wick_pct`, `lower_wick_pct`
      - Example: `atr: 195.4`, `atr_pct: 0.296%`, `candle_body_pct: 79.2%`, `upper_wick_pct: 12.4%`

   **Output (Phase 1 + Phase 2): Fully Enriched DataFrame (41 columns)**
   - Original (6): timestamp, open, high, low, close, volume
   - Time (2): ts, date
   - Pair/Exchange (4): pair, base, quote, exchange
   - Session (2): session, overlap
   - Price Features (8): returns, log_returns, hl2, hlc3, ohlc4, price_change, price_change_pct, true_range
   - Data Quality (4): {column}_imputed flags
   - Calendar (3): is_holiday, is_news_time, event_impact
   - Volume (4): vwap, volume_ma, rel_volume, volume_trend
   - Features (8): atr, atr_pct, volatility, rolling_mean, price_zscore, candle_body_pct, upper_wick_pct, lower_wick_pct

3. **Analyze Patterns** (`domain/analyzer/`):
   - MarketStructureAnalyzer → detect HH/HL/LH/LL → returns list of swing points
   - SMCAnalyzer → detect BOS/CHoCH → returns list of breaks
   - FVGAnalyzer → detect FVG zones → returns list of FVG events
   - OBAnalyzer → detect Order Blocks → returns list of OB zones
   - FibonacciAnalyzer → calculate Fib levels → returns list of Fib retracements
   - LiquidityAnalyzer → detect sweeps → returns list of liquidity events
   - Output: **Multiple event lists** (not added to DataFrame)

4. **Generate Signals** (`domain/strategies/` - future):
   - Strategy combines analyzer outputs
   - Apply business logic and scoring
   - Output: Trading signals (BUY/SELL/HOLD) with confidence

5. **Visualize** (`domain/visualizer/`):
   - Create base chart from DataFrame
   - Overlay analyzer results (SMC, FVG, OB, Fibo, Liquidity)
   - Generate PDF/HTML reports

6. **State Management** (optional for continuous mode):
   - Use `state_manager.py` to persist/cache processed DataFrames
   - Avoid recalculation on streaming data updates

## Critical Architectural Rules

1. **Separation of Concerns**:
   - **Processors**: PASSIVE transformations only - add columns to DataFrame (timezone, returns, session labels, OHLC transforms). NO pattern detection. Memory bloat solved by pickle/cache.
   - **Analyzers**: ACTIVE pattern detection - calculate indicators INTERNALLY (not added to DataFrame), detect patterns, return list of events/coordinates. Self-contained modules.
   - **Strategies**: High-level decision engine - COMBINE multiple analyzer outputs, apply business logic, generate trading signals (BUY/SELL/HOLD) with confidence scores.
   - **Visualizers**: Render patterns on charts from analyzer results.

2. **Processors Must**:
   - ONLY add columns to DataFrame
   - NEVER detect patterns or make decisions
   - Keep DataFrame clean (OHLCV + essential enrichments only)
   - Use `base_processor.py` abstract class pattern

3. **Analyzers Must**:
   - Calculate indicators INTERNALLY (RSI, BB, etc) - NOT added to DataFrame
   - Return list of events/patterns (NOT DataFrame columns)
   - Be modular and independently usable
   - Use `base_analyzer.py` abstract class pattern

4. **Analyzers Must NOT**:
   - Make trading decisions (Buy/Sell/Hold)
   - Add columns to DataFrame
   - Contain business logic beyond pattern detection

5. **Strategies Must**:
   - Wrap multiple analyzer modules based on methodology
   - ICT = FVG + OB + Structure + Liquidity + Fib
   - SMC = BOS/CHoCH + OB + FVG
   - Use `base_strategy.py` abstract class pattern

6. **Time Series Integrity** (CRITICAL):
   - **NEVER drop rows from time series data** - preserves timeline continuity
   - Missing 1 row = timeline shift (1min lost × 30 days = 30min shift)
   - Affects MTF alignment, session detection, and resampling accuracy
   - DataQualityProcessor: Only 'ffill', 'bfill', 'interpolate', 'mean' allowed
   - Duplicate removal OK (corrupted data, keep='first')
   - Track data quality via `{column}_imputed` flags, not by dropping rows

   **Why This Matters:**
   ```python
   # ❌ WRONG: Dropping rows breaks timeline
   df_clean = df.dropna()  # 1 NaN per day × 30 days = 30 rows gone
   # Result: 30-minute timeline shift, MTF misalignment, session detection broken

   # ✅ CORRECT: Fill missing values, track quality
   processor = DataQualityProcessor(fill_method='ffill', track_imputation=True)
   df_clean = processor.process(df)
   # Result: All rows preserved, quality tracked via {column}_imputed flags
   ```

   **Fill Method Selection Guide:**
   - `ffill` (forward fill): Best for price data (assume price stays constant)
   - `bfill` (backward fill): Use when future data is available
   - `interpolate`: Good for smooth transitions (linear interpolation)
   - `mean`: Last resort for critical missing values (statistical average)

3. **Strict Typing**:
   - All functions use Python type hints
   - Pydantic models for all API request/response schemas
   - No `Any` types allowed

4. **OOP Principles**:
   - Each component is a class
   - Abstract Base Classes for common interfaces (e.g., `base_analyzer.py`, `base_strategy.py`)
   - Single Responsibility Principle enforced

5. **State Management**:
   - API mode: Stateless processing preferred
   - Continuous mode: State managed separately via `state_manager.py` (planned)

## Implementation Status

### ✅ COMPLETED (Production-Ready)

**Core Infrastructure:**
- ✅ `core/logger.py` - Structlog with JSON logging, auto-detect mode (JSON for prod, console for dev)
- ✅ `core/exceptions.py` - Hierarchical exception classes (20+ domain-specific exceptions)
- ✅ `core/config.py` - Singleton ConfigManager with dot notation support, path validation
- ✅ `core/config.json` - Complete configuration (sessions, visualizers, paths)

**Data Layer:**
- ✅ `domain/data/loader.py` - BaseDataLoader, CSVDataLoader, PickleDataLoader, DataLoaderFactory
- ✅ `domain/data/state_manager.py` - InMemoryStateManager, PickleStateManager, ContinuousDataManager

**Processor Layer (Phase 1):**
- ✅ `domain/processor/base_processor.py` - Abstract base class with logging, validation helpers
- ✅ `domain/processor/TimeProcessor.py` - Timezone conversion, timestamp formatting
- ✅ `domain/processor/PairProcessor.py` - Multi-pair support, base/quote currency extraction
- ✅ `domain/processor/SessionProcessor.py` - Trading sessions (Asia, London, NY, Sydney)
- ✅ `domain/processor/PriceProcessor.py` - Returns, OHLC averages, true range
- ✅ `domain/processor/DataQualityProcessor.py` - Missing data handling, outliers, OHLC validation, imputation tracking
- ✅ `domain/processor/ResolutionProcessor.py` - MTF resampling (5m→15m, 1H, 4H, 1D, 1W, 1M)

**Processor Layer (Phase 2):**
- ✅ `domain/processor/CalendarProcessor.py` - Economic events, holidays (SKELETON - placeholder only, future API integration)
- ✅ `domain/processor/VolumeProcessor.py` - VWAP, volume analysis, relative volume, volume trend detection
- ✅ `domain/processor/FeatureEngineeringProcessor.py` - ATR, volatility, Z-scores, candle body/wick metrics

**Testing:**
- ✅ `test_processors.py` - Integration test for Phase 1 processors
- ✅ `test_data_quality_improvements.py` - Unit tests for DataQualityProcessor improvements
- ✅ `test_head_all_processors.py` - Visual transformation test (Phase 1 only)
- ✅ `test_phase2_processors.py` - Integration test for Phase 2 processors (calendar, volume, features)

### ⏳ PLANNED (Not Yet Implemented)

**Analyzer Layer:**
- ⏳ `base_analyzer.py` - Abstract base class
- ⏳ `MarketStructureAnalyzer.py` - Swing points (HH/HL/LH/LL)
- ⏳ `FVGAnalyzer.py` - Fair Value Gaps
- ⏳ `OBAnalyzer.py` - Order Blocks
- ⏳ `SMCAnalyzer.py` - BOS/CHoCH detection
- ⏳ `LiquidityAnalyzer.py` - Liquidity sweeps
- ⏳ `FibonacciAnalyzer.py` - Fibonacci retracements

**Strategy Layer:**
- ⏳ `base_strategy.py` - Abstract base class
- ⏳ `ICTStrategy.py` - Inner Circle Trader
- ⏳ `SMCStrategy.py` - Smart Money Concepts
- ⏳ `ORBStrategy.py` - Opening Range Breakout

**API Layer:**
- ⏳ `main.py` - FastAPI entry point
- ⏳ `application/api/routes/` - REST endpoints
- ⏳ `application/schemas/` - Pydantic models

## Processor Usage Examples

### Basic Pipeline Example (Phase 1)
```python
from domain.data.loader import CSVDataLoader
from domain.processor import (
    TimeProcessor,
    PairProcessor,
    SessionProcessor,
    PriceProcessor,
    DataQualityProcessor
)

# Load data
loader = CSVDataLoader(source_path='domain/data/data.csv')
df = loader.load(header_index=1)  # Skip metadata row

# Build Phase 1 processor pipeline
processors = [
    TimeProcessor(timezone='America/New_York'),
    PairProcessor(pair='BTC/USDT', base_currency=True, quote_currency=True, exchange='binance'),
    SessionProcessor(sessions_config=config.get('SESSIONS')),
    PriceProcessor(returns=True, log_returns=True, ohlc_averages=True, true_range=True),
    DataQualityProcessor(fill_method='ffill', track_imputation=True)
]

# Process data
for processor in processors:
    df = processor.process(df)

# Result: 6 → 26 columns enriched
print(f"Final shape: {df.shape}")
print(f"Columns: {list(df.columns)}")
```

### Full Pipeline Example (Phase 1 + Phase 2)
```python
from domain.processor import (
    CalendarProcessor,
    VolumeProcessor,
    FeatureEngineeringProcessor
)

# Add Phase 2 processors
phase2_processors = [
    CalendarProcessor(),  # Skeleton - placeholder only
    VolumeProcessor(vwap_period=20, volume_ma_period=20),
    FeatureEngineeringProcessor(atr_period=14, volatility_period=20)
]

for processor in phase2_processors:
    df = processor.process(df)

# Result: 6 → 41 columns fully enriched
print(f"Final shape: {df.shape}")  # (5713, 41)
print(f"Total columns: {len(df.columns)}")  # 41

# Access Phase 2 features
print(f"VWAP: {df['vwap'].iloc[-1]}")
print(f"ATR: {df['atr'].iloc[-1]}")
print(f"Candle body %: {df['candle_body_pct'].iloc[-1]}")
```

### Multi-Timeframe Analysis
```python
from domain.processor import ResolutionProcessor

# Original 5-minute data
df_5m = df.copy()

# Resample to 5m, 15m, 1H
df_5m = ResolutionProcessor(target_timeframe='5m').process(df_5m)
df_15m = ResolutionProcessor(target_timeframe='15m').process(df_5m)
df_1h = ResolutionProcessor(target_timeframe='1H').process(df_5m)

# Analyze on multiple timeframes
# Example: 1H trend, 15m structure, 5m entry, 1m confirmation
```

### Data Quality Management
```python
# Track data quality
quality_processor = DataQualityProcessor(
    fill_method='mean',  # Use mean for critical missing values
    handle_outliers=True,
    outlier_method='iqr',
    outlier_threshold=3.0,
    track_imputation=True
)
df_clean = quality_processor.process(df_raw)

# Check imputation flags
imputed_cols = [col for col in df_clean.columns if '_imputed' in col]
for col in imputed_cols:
    imputed_count = df_clean[col].sum()
    total = len(df_clean)
    quality_pct = ((total - imputed_count) / total) * 100
    print(f"{col}: {quality_pct:.2f}% quality")

# Filter high-quality data only
df_high_quality = df_clean[~df_clean['close_imputed']]
```

## Common Pitfalls and Solutions

### ❌ Pitfall 1: Dropping Rows from Time Series
```python
# WRONG - breaks timeline
df = df.dropna()  # Removes rows with missing values
df = df[df['volume'] > 0]  # Filters out low-volume candles
```
**Solution:** Use DataQualityProcessor with fill methods, track quality via flags
```python
# CORRECT - preserves timeline
processor = DataQualityProcessor(fill_method='ffill', track_imputation=True)
df = processor.process(df)
# Filter later for analysis if needed: df_filtered = df[~df['close_imputed']]
```

### ❌ Pitfall 2: Adding Pattern Detection to Processors
```python
# WRONG - processors should be passive only
class MyProcessor(BaseProcessor):
    def process(self, df):
        df['support_level'] = self.detect_support(df)  # ❌ Pattern detection!
        df['buy_signal'] = df['close'] > df['support_level']  # ❌ Decision making!
        return df
```
**Solution:** Move pattern detection to Analyzer layer
```python
# CORRECT - analyzers detect patterns, processors transform data
class SupportResistanceAnalyzer(BaseAnalyzer):
    def analyze(self, df):
        support_levels = self.detect_support(df)
        return [{'type': 'support', 'price': level, 'index': idx} for idx, level in support_levels]
```

### ❌ Pitfall 3: Adding Indicator Columns to DataFrame
```python
# WRONG - bloats DataFrame memory
df['rsi'] = self.calculate_rsi(df['close'], period=14)
df['bb_upper'] = self.calculate_bollinger_upper(df['close'])
df['macd'] = self.calculate_macd(df['close'])
# Result: 100+ columns, memory bloat, slow processing
```
**Solution:** Calculate indicators internally in Analyzers
```python
# CORRECT - indicators calculated internally, not stored
class RSIAnalyzer(BaseAnalyzer):
    def analyze(self, df):
        rsi = self._calculate_rsi_internal(df['close'])  # Internal only
        signals = self._detect_overbought_oversold(rsi)
        return signals  # Return events, not indicator values
```

### ❌ Pitfall 4: Mixing Timeframes Without Proper Resampling
```python
# WRONG - comparing 1m and 1H data directly
df_1m = load_data('1m.csv')
df_1h = load_data('1h.csv')
df_merged = pd.merge(df_1m, df_1h, on='timestamp')  # ❌ Timestamp mismatch!
```
**Solution:** Use ResolutionProcessor for consistent resampling
```python
# CORRECT - resample from common base timeframe
df_1m = load_data('1m.csv')
df_5m = ResolutionProcessor(target_timeframe='5m').process(df_1m)
df_15m = ResolutionProcessor(target_timeframe='15m').process(df_1m)
df_1h = ResolutionProcessor(target_timeframe='1H').process(df_1m)
# Now all timeframes aligned
```

### ❌ Pitfall 5: Hardcoding Configuration Values
```python
# WRONG - magic numbers scattered in code
class MyProcessor(BaseProcessor):
    def process(self, df):
        df['session'] = self.classify_session(df, start_time='09:30', end_time='16:00')
        return df
```
**Solution:** Use config.json for all configuration
```python
# CORRECT - configuration externalized
class SessionProcessor(BaseProcessor):
    def __init__(self, sessions_config: dict):
        self.sessions_config = sessions_config  # From config.json

    def process(self, df):
        for session_name, session_info in self.sessions_config.items():
            # Use configured values
            start = session_info['start']
            end = session_info['end']
```

## Development Workflow

1. Data exploration and algorithm prototyping happens in `ipynb/` notebooks
2. Stable algorithms are extracted into domain classes (`analyzer/`, `processor/`, `visualizer/`)
3. Pipeline orchestration tested via `test_processors.py` and `run_pipeline.py`
4. Use `poetry run python test_head_all_processors.py` to see transformation steps visually
5. Future: FastAPI endpoints will expose functionality via `application/api/routes/`

## Quick Reference: When to Use Each Layer

| Task | Layer | Example |
|------|-------|---------|
| Convert timezone | Processor | TimeProcessor |
| Calculate returns | Processor | PriceProcessor |
| Add pair/symbol | Processor | PairProcessor |
| Resample timeframe | Processor | ResolutionProcessor |
| Calculate VWAP | Processor | VolumeProcessor |
| Calculate ATR/volatility | Processor | FeatureEngineeringProcessor |
| Analyze candle strength | Processor | FeatureEngineeringProcessor (candle_body_pct) |
| Add calendar events | Processor | CalendarProcessor (skeleton) |
| Detect FVG | Analyzer | FVGAnalyzer |
| Detect Order Blocks | Analyzer | OBAnalyzer |
| Find swing points | Analyzer | MarketStructureAnalyzer |
| Generate BUY/SELL signals | Strategy | ICTStrategy, SMCStrategy |
| Combine multiple patterns | Strategy | ICTStrategy (FVG+OB+Structure+Liquidity) |
| Plot chart with overlays | Visualizer | ChartVisualizer |

## Naming Conventions

- Classes: PascalCase (e.g., `MarketStructureAnalyzer`)
- Files: Match class names (e.g., `MarketStructureAnalyzer.py`)
- Methods: snake_case (e.g., `detect_breaks()`)
- Dataframe columns: snake_case (e.g., `structure_minor`, `bb_upper`, `vol_ma`)

## Author & License

- **Owner**: K
- **GitHub**: https://github.com/matkumatmat
- **License**: MIT
