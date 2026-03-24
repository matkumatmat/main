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
    ENABLE_SESSION = False
    ENABLE_POWEROF3 = False

    CONFIG_PATH = 'core/config.json'
    config_manager = ConfigManager(CONFIG_PATH)
    config = config_manager.load_config()
    div = "="*70

    ### DATA LOADER
    loader = CSVDataLoader(source_path='domain/data/data.csv')
    df = loader.load(header_index=1)
    print(div)
    print("DATA LOADING AND SUMMARY")
    print(div)
    print(f"data loaded with {len(df)} rows and {len(df.columns)} columns")
    print(f"columns: {list(df.columns)}")
    print(f"date range: {df['timestamp'].min()} to {df['timestamp'].max()}")
    print(div)

    ### DATA PRE-PROCESSING'
    print(div)
    print("TIME PROCESSOR APPLIED")
    print(div)  
    time_processor = TimeProcessor(timezone=config.get('TIMEZONE', 'America/New_York'))
    df = time_processor.process(df)
    print(df)
    print(div)
    print(div)

    print("PAIR PROCESSOR APPLIED")
    print(div)
    pair_processor = PairProcessor(
        pair='BTC/USDT',
        base_currency=True,
        quote_currency=True,
        exchange='binance'
    )
    df = pair_processor.process(df)    
    print(df)
    print(div)

    print("SESSION PROCESSOR APPLIED")
    print(div)
    session_processor = SessionProcessor(sessions_config=config.get('SESSIONS'))
    df = session_processor.process(df)   
    print(df)
    print(div)

    print("PRICE PROCESSOR APPLIED")
    print(div)
    price_processor = PriceProcessor(
        returns=True,
        log_returns=True,
        ohlc_averages=True,
        price_change=True,
        true_range=True
    )
    df = price_processor.process(df)
    print(df)
    print(div)

    print("DATA QUALITY PROCESSOR APPLIED")
    print(div)
    quality_processor = DataQualityProcessor(
        fill_method='ffill',
        handle_outliers=True,
        outlier_method='iqr',
        outlier_threshold=3.0,
        track_imputation=True
    )
    df = quality_processor.process(df)
    print(df)
    print(div)

    print("CALENDAR PROCESSOR APPLIED")
    print(div)
    calendar_processor = CalendarProcessor()
    df = calendar_processor.process(df)
    print(df)
    print(div)

    print("VOLUME PROCESSOR APPLIED")
    print(div)
    volume_processor = VolumeProcessor(
        vwap_period=20,
        volume_ma_period=20
    )
    df = volume_processor.process(df)
    print(df)
    print(div)

    print("FEATURE PROCESSOR APPLIED")
    print(div)
    feature_processor = FeatureEngineeringProcessor(
        atr_period=14,
        volatility_period=20
    )
    df = feature_processor.process(df)
    print(df)
    print(div)

    print("FINAL DATA QUALITY PROCESSOR APPLIED")
    print(div)
    final_quality_processor = DataQualityProcessor(
        fill_method='bfill',  # Backward fill (works for warmup NaNs at start)
        handle_outliers=False,  # Skip outlier detection (already done)
        track_imputation=False  # Don't add more imputation flags
    )
    df = final_quality_processor.process(df)
    print(df)
    print(div)

    print("FINAL DATA QUALITY PROCESSOR APPLIED")
    print(div)
    processor = ResolutionProcessor(
        source_timeframe='5m',
        target_timeframe='1H',
        timestamp_column='ts',
        label='right',
        closed='right'
    )
    df_1h = processor.process(df)
    print(df_1h)
    print(div)

    print(df['ts'].head())
    print(df_1h['ts'].head())


    ### ANALYZER (optional)
    session_events = []
    if ENABLE_SESSION:
        print("Running: SessionRangeAnalyzer...")
        session_analyzer = SessionRangeAnalyzer(
            sessions=config.get('SESSIONS'),
            timezone=config.get('TIMEZONE', 'America/New_York')
        )
        session_events = session_analyzer.analyze(df_1h)
        print(f"Detected {len(session_events)} session ranges")

    ### VISUALIZATION
    session_viz = SessionVisualizer(config_manager)

    # Example 1: Zoom to last 2 days (with session overlay if enabled)
    chart_last = ChartBuilder(df_1h, title="1H - Last 2 Days", height=800, timeframe='1H')
    chart_last.zoom_last(days=2)
    fig_last = chart_last.build()
    if session_events:
        fig_last = session_viz.render(fig_last, session_events)
    fig_last.update_layout(width=1920)
    fig_last.write_image('output/1h_last_2_days.png')

    # Example 2: Zoom to specific date
    chart_date = ChartBuilder(df_1h, title="1H - Mar 10", height=800, timeframe='1H')
    chart_date.zoom_date('2026-03-10')
    fig_date = chart_date.build()
    if session_events:
        fig_date = session_viz.render(fig_date, session_events)
    fig_date.update_layout(width=1920)
    fig_date.write_image('output/1h_mar_10.png')

    # Example 3: Full overview (no zoom)
    chart_full = ChartBuilder(df_1h, title="1H - Full Overview", height=800, timeframe='1H')
    fig_full = chart_full.build()
    if session_events:
        fig_full = session_viz.render(fig_full, session_events)
    fig_full.update_layout(width=1920)
    fig_full.write_image('output/1h_full_overview.png')

    print("Charts saved to output/")


if __name__ == "__main__":
    main()