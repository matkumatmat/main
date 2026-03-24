"""
Complete Data Processing Pipeline - All Processors Applied.

Usage:
    python pipeline.py
"""

from domain.data.loader import CSVDataLoader
from domain.processor import (
    TimeProcessor,
    PairProcessor,
    SessionProcessor,
    PriceProcessor,
    DataQualityProcessor,
    ResolutionProcessor,
    CalendarProcessor,
    VolumeProcessor,
    FeatureEngineeringProcessor
)
from core.config import ConfigManager
from domain.visualizer.canvas import ChartBuilder
from domain.analyzer.session import SessionRangeAnalyzer, PowerOf3Analyzer
from domain.visualizer.drawer.session import SessionVisualizer, PowerOf3Visualizer


def main():
    # ========================================
    # FEATURE FLAGS - Enable/Disable Analyzers & Visualizers
    # ========================================
    ENABLE_SESSION = False
    ENABLE_POWEROF3 = True

    # ========================================
    # 1. LOAD CONFIG
    # ========================================
    config_manager = ConfigManager('core/config.json')
    config = config_manager.load_config()

    # ========================================
    # 2. LOAD DATA
    # ========================================
    print("="*70)
    print("LOADING DATA")
    print("="*70)

    loader = CSVDataLoader(source_path='domain/data/data.csv')
    df = loader.load(header_index=1)

    print(f"✅ Loaded: {len(df)} rows, {len(df.columns)} columns")
    print(f"   Columns: {list(df.columns)}")
    print(f"   Date range: {df['timestamp'].min()} → {df['timestamp'].max()}")

    # ========================================
    # 3. APPLY PROCESSORS (PHASE 1)
    # ========================================
    print("\n" + "="*70)
    print("PHASE 1 PROCESSORS")
    print("="*70)

    # TimeProcessor
    print("Processing: TimeProcessor...")
    time_processor = TimeProcessor(timezone=config.get('TIMEZONE', 'America/New_York'))
    df = time_processor.process(df)
    print(f"  ✅ {len(df.columns)} columns")

    # PairProcessor
    print("Processing: PairProcessor...")
    pair_processor = PairProcessor(
        pair='BTC/USDT',
        base_currency=True,
        quote_currency=True,
        exchange='binance'
    )
    df = pair_processor.process(df)
    print(f"  ✅ {len(df.columns)} columns")

    # SessionProcessor
    print("Processing: SessionProcessor...")
    session_processor = SessionProcessor(sessions_config=config.get('SESSIONS'))
    df = session_processor.process(df)
    print(f"  ✅ {len(df.columns)} columns")

    # PriceProcessor
    print("Processing: PriceProcessor...")
    price_processor = PriceProcessor(
        returns=True,
        log_returns=True,
        ohlc_averages=True,
        price_change=True,
        true_range=True
    )
    df = price_processor.process(df)
    print(f"  ✅ {len(df.columns)} columns")

    # DataQualityProcessor
    print("Processing: DataQualityProcessor...")
    quality_processor = DataQualityProcessor(
        fill_method='ffill',
        handle_outliers=True,
        outlier_method='iqr',
        outlier_threshold=3.0,
        track_imputation=True
    )
    df = quality_processor.process(df)
    print(f"  ✅ {len(df.columns)} columns")

    print(f"\n📊 Phase 1 Complete: {len(df)} rows × {len(df.columns)} columns")

    # ========================================
    # 4. APPLY PROCESSORS (PHASE 2)
    # ========================================
    print("\n" + "="*70)
    print("PHASE 2 PROCESSORS")
    print("="*70)

    # CalendarProcessor (skeleton)
    print("Processing: CalendarProcessor...")
    calendar_processor = CalendarProcessor()
    df = calendar_processor.process(df)
    print(f"  ✅ {len(df.columns)} columns")

    # VolumeProcessor
    print("Processing: VolumeProcessor...")
    volume_processor = VolumeProcessor(
        vwap_period=20,
        volume_ma_period=20
    )
    df = volume_processor.process(df)
    print(f"  ✅ {len(df.columns)} columns")

    # FeatureEngineeringProcessor
    print("Processing: FeatureEngineeringProcessor...")
    feature_processor = FeatureEngineeringProcessor(
        atr_period=14,
        volatility_period=20
    )
    df = feature_processor.process(df)
    print(f"  ✅ {len(df.columns)} columns")

    print(f"\n📊 Phase 2 Complete: {len(df)} rows × {len(df.columns)} columns")

    # ========================================
    # 5. FINAL DATA QUALITY CHECK (Phase 2 NaNs)
    # ========================================
    print("\n" + "="*70)
    print("FINAL DATA QUALITY CHECK")
    print("="*70)

    print("Processing: DataQualityProcessor (Phase 2 warmup NaNs)...")
    # Use bfill first for warmup NaNs at start of dataset
    final_quality_processor = DataQualityProcessor(
        fill_method='bfill',  # Backward fill (works for warmup NaNs at start)
        handle_outliers=False,  # Skip outlier detection (already done)
        track_imputation=False  # Don't add more imputation flags
    )
    df = final_quality_processor.process(df)
    print(f"  ✅ {len(df.columns)} columns")

    # Verify no NaNs left
    null_count = df.isnull().sum().sum()
    if null_count == 0:
        print(f"  ✅ ALL NaN VALUES CLEANED ({null_count} nulls remaining)")
    else:
        print(f"  ⚠️  WARNING: {null_count} null values still present")

    print(f"\n📊 Final Quality Check Complete: {len(df)} rows × {len(df.columns)} columns")

    # ========================================
    # 6. RUN ANALYZERS
    # ========================================
    print("\n" + "="*70)
    print("RUNNING ANALYZERS")
    print("="*70)

    # Store events for visualizers
    session_events = []
    po3_events = []

    # 1. SessionRangeAnalyzer
    if ENABLE_SESSION:
        print("Running: SessionRangeAnalyzer...")
        session_analyzer = SessionRangeAnalyzer(
            sessions=config.get('SESSIONS'),
            timezone=config.get('TIMEZONE', 'America/New_York')
        )
        session_events = session_analyzer.analyze(df)
        print(f"  ✅ Detected {len(session_events)} session ranges")

    # 2. PowerOf3Analyzer
    if ENABLE_POWEROF3:
        print("Running: PowerOf3Analyzer...")
        po3_analyzer = PowerOf3Analyzer(
            accumulation_hours=1.5,
            manipulation_hours=1.0,
            max_accumulation_range_pct=0.8,
            min_distribution_pct=0.3,
            session_based=True
        )
        po3_events = po3_analyzer.analyze(df)
        print(f"  ✅ Detected {len(po3_events)} Power of 3 patterns")

    # ========================================
    # 7. FINAL SUMMARY
    # ========================================
    print("\n" + "="*70)
    print("PIPELINE COMPLETE")
    print("="*70)
    print(f"Final Shape: {df.shape}")
    print(f"Total Columns: {len(df.columns)}")
    print(f"\nColumn List:")
    for i, col in enumerate(df.columns, 1):
        print(f"  {i:2d}. {col}")

    # Show sample data
    print("\n" + "="*70)
    print("SAMPLE DATA (Last 5 rows)")
    print("="*70)
    print(df.tail(5).to_string())

    # ========================================
    # 7. SAVE PROCESSED DATA
    # ========================================
    output_path = 'output/processed_data.csv'
    df.to_csv(output_path, index=False)
    print(f"\n✅ Saved to: {output_path}")

    # ========================================
    # 8. VISUALIZATION - Separate Output Per Visualizer
    # ========================================
    print("\n" + "="*70)
    print("GENERATING CHARTS")
    print("="*70)

    # 1. SessionVisualizer
    if ENABLE_SESSION and session_events:
        print("Rendering: SessionVisualizer...")
        builder = ChartBuilder(df, title='SESSION RANGES')
        fig = builder.build()

        session_visualizer = SessionVisualizer(config_manager)
        fig = session_visualizer.render(
            fig=fig,
            events=session_events,
            sessions_filter=['london', 'ny'],
            show_labels=True,
            box_opacity=0.2,
            border_width=2,
            row=1,
            col=1
        )

        fig.update_layout(width=1920, height=1080, template='plotly_dark')
        output_path = 'output/1_SessionVisualizer.png'
        fig.write_image(output_path)
        print(f"  ✅ Saved: {output_path}")

    # 2. PowerOf3Visualizer
    if ENABLE_POWEROF3 and po3_events:
        print("Rendering: PowerOf3Visualizer...")
        builder = ChartBuilder(df, title='POWER OF 3 PATTERNS')
        fig = builder.build()

        po3_visualizer = PowerOf3Visualizer(config_manager)
        fig = po3_visualizer.render(
            fig=fig,
            events=po3_events,
            show_accumulation=True,
            show_manipulation=True,
            show_distribution=True,
            show_labels=True,
            complete_only=False,
            row=1,
            col=1
        )

        fig.update_layout(width=1920, height=1080, template='plotly_dark')
        output_path = 'output/2_PowerOf3Visualizer.png'
        fig.write_image(output_path)
        print(f"  ✅ Saved: {output_path}")

    return df


if __name__ == '__main__':
    df = main()
