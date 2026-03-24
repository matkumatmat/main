Architecture Documentation: Quantitative Trading Engine
project name : K quant trading engine
owner : K
github: https://github.com/matkumatmat
instagram : https://instagram.com/kayeeeey
tiktok : https://www.tiktok.com/@kaayeeyyy
license : mit license


1. System Overview

Dokumen ini mendefinisikan arsitektur untuk sistem Quant Trading Engine. Sistem ini dibangun menggunakan Python, FastAPI (sebagai framework API), dan Pydantic (untuk validasi data). Arsitektur ini mengadopsi prinsip Clean Architecture dan modularitas tingkat tinggi untuk memisahkan antara ekstraksi fitur data (Analyzer) dan logika pengambilan keputusan (Strategy).

2. Technology Stack

Language: Python 3.10+ | 3.13.11

API Framework: FastAPI

Data Validation: Pydantic

Data Processing: Pandas, Numpy

Visualization: Plotly, Img2Pdf

Paradigm: Object-Oriented Programming (OOP)

3. Directory Structure

Struktur direktori memisahkan tanggung jawab (Separation of Concerns) secara tegas:

quant_engine/
├── main.py                     # Entry point FastAPI aplikasi
├── application/api/            # Input Layer (Routing)
│   ├── dependencies.py         # Dependency injection (CORS, Auth, DB session)
│   ├── routes/                 # Endpoint FastAPI
├── application/cmd/            # cmd command for CLI
├── application/schema/            # schema definitions
│   ├── requests.py             # Schema input API
│   └── responses.py            # Schema output API
├── application/services/       # Orchestrator Layer (Business Logic)
│   ├── analysis_service.py     # Menggabungkan data, processor, dan analyzer
│   └── signal_service.py       # Menjalankan strategi untuk menghasilkan signal
├── core/                       # Core Configuration & Cross-Cutting Concerns
│   ├── config.py               # Pydantic BaseSettings untuk environment variables
│   ├── exceptions.py           # Custom exception classes
│   └── logger.py               # Konfigurasi logging terpusat dengan structlog dan json logging format
├── domain/                       # Data Ingestion Layer
├── domain/data/                       # Data Ingestion Layer
│   ├── loader.py               # Modul untuk load CSV, Pickle, atau Database
│   └── state_manager.py        # Pengelola state data continuous (Pickle/Redis)
├── domain/processor/                  # Processor Layer (Passive Data Enrichment)
│   ├── base_processor.py       # Abstract Base Class
│   ├── TimeProcessor.py        # Timezone conversion, timestamp formatting
│   ├── PairProcessor.py        # Add pair/symbol column (multi-pair support)
│   ├── ResolutionProcessor.py  # MTF resampling (1m → 5m, 15m, 1H, 4H, 1D)
│   ├── PriceProcessor.py       # Returns, OHLC transformations (HL2, HLC3, OHLC4)
│   ├── SessionProcessor.py     # Trading session classification
│   ├── DataQualityProcessor.py # Missing data, outliers, gap filling
│   ├── CalendarProcessor.py    # Event/holiday flags
│   ├── VolumeProcessor.py      # VWAP, volume-weighted calculations
│   └── FeatureEngineeringProcessor.py # ATR, volatility, statistical features
├── domain/analyzer/            # Analyzer Layer (Modular Pattern Detectors)
│   ├── base_analyzer.py        # Abstract Base Class
│   ├── MarketStructureAnalyzer.py  # Detect swing points (HH, HL, LH, LL)
│   ├── FvgAnalyzer.py          # Detect Fair Value Gaps
│   ├── ObAnalyzer.py           # Detect Order Blocks
│   ├── SMCAnalyzer.py          # Detect BOS/CHoCH (Break of Structure)
│   ├── AdvanceLiquidityAnalyzer.py # Detect liquidity sweeps/fakeouts
│   ├── FibonacciAnalyzer.py    # Calculate Fibonacci levels
│   ├── SessionAnalyzer.py      # Session-specific pattern analysis
│   ├── VolumeProfileAnalyzer.py # Detect VPOC, VAH, VAL
│   ├── RSISignalAnalyzer.py    # RSI-based signal detection
│   └── BollingerBandsAnalyzer.py # BB squeeze/breakout detection
├── domain/strategies/          # Strategy Layer (High-Level Decision Engine)
│   ├── base_strategy.py        # Abstract Base Class
│   ├── ICTStrategy.py          # Inner Circle Trader (FVG + OB + Structure + Liquidity + Fib)
│   ├── SMCStrategy.py          # Smart Money Concepts (BOS/CHoCH + OB + FVG)
│   ├── ORBStrategy.py          # Opening Range Breakout (session high/low + breakout)
│   ├── SNDStrategy.py          # Supply & Demand zones
│   └── SNRStrategy.py          # Support & Resistance based entries
└── domain/visualizers/                # Output/Visualizer Layer
    ├── chart_visualizer.py     # Modul Plotly
    ├── components/             # Sub-modul visualisasi (Fibo, FVG, SMC lines)
    └── pdf_generator.py        # Modul kompilasi PDF
    └── csv_generator.py        # Modul kompilasi CSV
    └── xlsx_generator.py        # Modul kompilasi XLSX
    └── JSON_generator.py        # Modul kompilasi JSON




1. Layer Definitions

4.1. Input Layer (api/ & schemas/)

Menerima request HTTP. Routing dikelola oleh FastAPI. Semua payload request dan response wajib divalidasi secara ketat menggunakan model Pydantic di dalam folder schemas/. Layer ini tidak boleh berisi logika bisnis.

4.2. Exception Handling (core/exceptions.py)

Semua error ditangani menggunakan custom exception yang diwariskan dari HTTPException atau custom class murni. Contoh kelas exception:

DataLoadError: Gagal memuat data sumber.

AnalyzerError: Kegagalan pada perhitungan matematis indikator.

ConfigurationError: Kesalahan parameter pada config.

4.3. Data Ingestion & Processor Layer (data/ & processors/)

Bertanggung jawab menyiapkan Pandas DataFrame. Processor memodifikasi DataFrame mentah dengan data-data PASIF (passive transformations only):
- TimeProcessor: Timezone conversion, timestamp formatting
- PairProcessor: Add pair/symbol column untuk multi-pair support
- ResolutionProcessor: MTF (Multi-Timeframe) resampling (5m, 15m, 1H)
- PriceProcessor: Calculate returns (simple/log), OHLC transformations (HL2, HLC3, OHLC4)
- SessionProcessor: Trading session classification (Asia, London, NY, Sydney)
- DataQualityProcessor: Handle missing data (ffill/bfill/interpolate/mean), outliers (IQR/z-score/clip), OHLC validation
  - **CRITICAL**: NEVER drops rows (preserves time series continuity)
  - Adds `{column}_imputed` tracking columns (e.g., `low_imputed=True` if was NaN)
  - Methods: 'ffill', 'bfill', 'interpolate', 'mean' (NO 'drop' - would break timeline)
- CalendarProcessor: Add event/holiday flags (is_holiday, is_news_time)
- VolumeProcessor: VWAP, volume-weighted calculations
- FeatureEngineeringProcessor: ATR, volatility metrics, statistical features

CRITICAL RULES:
- Processor ONLY adds columns to DataFrame. NEVER detects patterns or makes decisions
- **NEVER drop rows from time series** - 1 row lost = timeline shift (breaks MTF, sessions, resampling)
- Memory bloat handled via pickle/cache di state_manager
- Data quality tracked via imputation flags, not by removing data

4.4. Analyzer Layer (analyzers/)

Merupakan "Mata" dari sistem - modular low-level pattern detectors. Setiap analyzer adalah class terisolasi yang:
- Menerima DataFrame (dari Processor)
- Menghitung indicator internally (if needed) - TIDAK add to DataFrame
- Mendeteksi pattern/signal
- Mengembalikan list of events (dictionaries dengan koordinat/metadata)

Analyzer Modules (Modular Components):
- MarketStructureAnalyzer: Detect swing points (HH, HL, LH, LL)
- FVGAnalyzer: Detect Fair Value Gaps (bullish/bearish FVG zones)
- OrderBlockAnalyzer: Detect Order Blocks dari FVG locations
- LiquidityAnalyzer: Detect liquidity sweeps/fakeouts
- FibonacciAnalyzer: Calculate Fibonacci retracement levels
- VolumeProfileAnalyzer: Detect VPOC, VAH, VAL dari volume distribution
- RSISignalAnalyzer: Calculate RSI + detect overbought/oversold signals
- BollingerBandsAnalyzer: Calculate BB + detect squeeze/breakout patterns
- SessionAnalyzer: Analyze session-specific patterns (Asia range, London sweep, etc)

Analyzer TIDAK menghasilkan keputusan trading (Buy/Sell). Output = raw pattern data untuk Strategy layer.

4.5. Strategy Layer (strategies/)

Merupakan "Otak" dari sistem - high-level decision engine. Strategy COMBINES multiple analyzer outputs dengan logika bisnis untuk generate trading signals:
- ICTStrategy: Combine FVG + OrderBlock + Structure + Liquidity + Fibonacci (Inner Circle Trader methodology)
- SMCStrategy: Combine BOS/CHoCH detection + OrderBlock + FVG (Smart Money Concepts)
- ORBStrategy: Opening Range Breakout logic (session high/low + breakout validation)
- SNDStrategy: Supply & Demand zone identification and entry logic
- SNRStrategy: Support & Resistance based entries

Strategy dikemas dalam class modular. System dapat run multiple strategies simultaneously pada data yang sama. Strategy output = trading signals (BUY/SELL/HOLD) dengan confidence scores dan reasoning.

4.6. Service Layer (services/)

Bertindak sebagai konduktor/orkestrator. Endpoint FastAPI memanggil Service Layer. Service Layer kemudian mengambil data, mengirimkannya ke Processor, melemparkannya ke Analyzer, mengeksekusinya di Strategy Layer, dan akhirnya memformat kembalian data ke dalam skema Pydantic Response.

4.7. Visualizer & Output Layer (visualizers/)

Bertanggung jawab melakukan rendering visual ke format Plotly HTML atau PDF untuk konsumsi manusia, serta export file (Excel/CSV) untuk signal reporting.

5. Design Principles

Single Responsibility Principle (SRP): Setiap class hanya memiliki satu tugas. Analyzer hanya mencari pola, Strategy hanya mengambil keputusan.

Dependency Injection: FastAPI Depends digunakan untuk menyuntikkan konfigurasi dan koneksi database/data state.

Stateless Processing: Dalam mode API, perhitungan diusahakan se-stateless mungkin. Jika mode Continuous berjalan, state akan dikelola terpisah di state_manager.py untuk menghindari memory leak.

Strong Typing: Semua argumen fungsi dan pengembalian metode (return type) wajib menggunakan Python Type Hints dan Pydantic models.

6. Data Transformation Pipeline (Processor Layer Detail)

Data mengalir melalui processor chain dengan transformasi incremental. Setiap processor menambah columns baru tanpa menghapus yang lama.

**Example: BTC/USDT 5-minute data transformation (head 5 rows)**

**Raw Data (6 columns):**
```
timestamp, open, high, low, close, volume
1772409600, 65771.2, 65920.1, 65757.5, 65900.0, 18.027830
```

**After TimeProcessor (+2 columns = 8 total):**
```
ts: 2026-03-01 19:00:00-05:00 (timezone-aware datetime)
date: 2026-03-01
```

**After PairProcessor (+4 columns = 12 total):**
```
pair: BTC/USDT
base: BTC
quote: USDT
exchange: binance
```

**After SessionProcessor (+2 columns = 14 total):**
```
session: asia, sydney
overlap: True (multiple sessions active)
```

**After PriceProcessor (+8 columns = 22 total):**
```
returns: 0.001643 (0.16% gain)
log_returns: 0.001642
hl2: 65907.55 ((high+low)/2)
hlc3: 65941.13 ((high+low+close)/3)
ohlc4: 65930.85 ((open+high+low+close)/4)
price_change: 108.3 (absolute change)
price_change_pct: 0.164% (percentage change)
true_range: 231.7 (max(H-L, |H-Cp|, |L-Cp|))
```

**After DataQualityProcessor (+4 columns = 26 total):**
```
returns_imputed: True/False (flag if value was NaN and filled)
log_returns_imputed: True/False
price_change_imputed: True/False
price_change_pct_imputed: True/False
```

**Final Output (Phase 1): 6 → 26 columns**
- Original: timestamp, open, high, low, close, volume
- Time: ts, date
- Pair/Exchange: pair, base, quote, exchange
- Session: session, overlap
- Price Features: returns, log_returns, hl2, hlc3, ohlc4, price_change, price_change_pct, true_range
- Data Quality: {column}_imputed tracking flags

**Final Output (Phase 1 + Phase 2): 6 → 41 columns**
- Phase 1: 26 columns (as above)
- Calendar: is_holiday, is_news_time, event_impact (+3)
- Volume: vwap, volume_ma, rel_volume, volume_trend (+4)
- Features: atr, atr_pct, volatility, rolling_mean, price_zscore, candle_body_pct, upper_wick_pct, lower_wick_pct (+8)

**CRITICAL: Timeline Integrity**
- All 5 rows preserved → 5 rows output (NO rows dropped)
- Missing values filled with ffill/bfill/interpolate/mean
- Row deletion would cause timeline shift: 1 row/day × 30 days = 30 minutes drift
- Breaks Multi-Timeframe alignment, session detection, and resampling accuracy

7. Implementation Status

**Phase 1 Processors: ✅ COMPLETED**
- ✅ base_processor.py (Abstract Base Class)
- ✅ TimeProcessor.py (timezone conversion, timestamp formatting)
- ✅ PairProcessor.py (multi-pair support, base/quote extraction)
- ✅ SessionProcessor.py (trading sessions: Asia, London, NY, Sydney)
- ✅ PriceProcessor.py (returns, OHLC averages, true range)
- ✅ DataQualityProcessor.py (missing data, outliers, OHLC validation, imputation tracking)
- ✅ ResolutionProcessor.py (MTF resampling: 5m→15m, 1H, 4H, 1D, 1W, 1M)

**Phase 2 Processors: ✅ COMPLETED**
- ✅ CalendarProcessor.py (economic events, holidays - SKELETON only, future API integration)
- ✅ VolumeProcessor.py (VWAP, volume analysis, relative volume, volume trend)
- ✅ FeatureEngineeringProcessor.py (ATR, volatility, Z-scores, candle body/wick metrics)

8. Processor Specifications Reference

**Phase 1 Processors:**

| Processor | Input Cols | Added Cols | Purpose | Configuration |
|-----------|-----------|------------|---------|---------------|
| **TimeProcessor** | timestamp | ts, date | Timezone conversion | timezone='America/New_York' |
| **PairProcessor** | - | pair, base, quote, exchange | Multi-pair support | pair='BTC/USDT', base_currency=True |
| **SessionProcessor** | ts | session, overlap | Trading session detection | sessions_config from config.json |
| **PriceProcessor** | OHLC | returns, log_returns, hl2, hlc3, ohlc4, price_change, price_change_pct, true_range | Price-derived features | returns=True, ohlc_averages=True |
| **DataQualityProcessor** | Any | {column}_imputed flags | Missing data handling, outliers, OHLC validation | fill_method='ffill', track_imputation=True |
| **ResolutionProcessor** | All | None (resamples existing) | MTF resampling | target_timeframe='5m' |

**Phase 2 Processors:**

| Processor | Input Cols | Added Cols | Purpose | Configuration |
|-----------|-----------|------------|---------|---------------|
| **CalendarProcessor** | - | is_holiday, is_news_time, event_impact | Economic calendar events | SKELETON - returns placeholder data only |
| **VolumeProcessor** | OHLCV | vwap, volume_ma, rel_volume, volume_trend | VWAP & volume analysis | vwap_period=20, volume_ma_period=20 |
| **FeatureEngineeringProcessor** | OHLC | atr, atr_pct, volatility, rolling_mean, price_zscore, candle_body_pct, upper_wick_pct, lower_wick_pct | ATR, volatility, candle metrics | atr_period=14, volatility_period=20 |

**DataQualityProcessor Fill Methods:**
- `ffill`: Forward fill (best for price data - assume price stays constant)
- `bfill`: Backward fill (use when future data available)
- `interpolate`: Linear interpolation (smooth transitions)
- `mean`: Column mean (last resort for critical missing values)
- ~~`drop`~~: **REMOVED** (would break timeline continuity)

**DataQualityProcessor Outlier Methods:**
- `iqr`: Inter-Quartile Range (clips to Q1-1.5×IQR and Q3+1.5×IQR)
- `zscore`: Z-score threshold (replaces outliers with mean)
- `clip`: Percentile clipping (clips to 1st and 99th percentile)

**Analyzer Layer: ⏳ PLANNED**
- ⏳ base_analyzer.py (Abstract Base Class)
- ⏳ MarketStructureAnalyzer.py (swing points detection)
- ⏳ FVGAnalyzer.py (Fair Value Gaps)
- ⏳ OBAnalyzer.py (Order Blocks)
- ⏳ SMCAnalyzer.py (BOS/CHoCH detection)
- ⏳ LiquidityAnalyzer.py (liquidity sweeps)
- ⏳ FibonacciAnalyzer.py (Fib retracements)

**Strategy Layer: ⏳ PLANNED**
- ⏳ base_strategy.py (Abstract Base Class)
- ⏳ ICTStrategy.py (Inner Circle Trader)
- ⏳ SMCStrategy.py (Smart Money Concepts)
- ⏳ ORBStrategy.py (Opening Range Breakout)

for dummy data for dev is on /home/k/PROJECT/TRADING/main/domain/data/data.csv