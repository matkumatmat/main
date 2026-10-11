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
from core.logger import get_logger
from domain.visualizer.canvas import ChartBuilder
from domain.analyzer.session import SessionRangeAnalyzer, PowerOf3Analyzer
from domain.visualizer.drawer.session import SessionVisualizer, PowerOf3Visualizer

def main():
    logger = get_logger("MainPipeline")

    CONFIG_PATH = 'core/config.json'
    config_manager = ConfigManager(CONFIG_PATH)
    config = config_manager.load_config()
    
    # Ambil flag dari config, jangan hardcode di sini
    ENABLE_SESSION = config.get('ENABLE_SESSION', False) 
    ENABLE_POWEROF3 = config.get('ENABLE_POWEROF3', True)

    logger.info("=== STARTING PIPELINE ===")

    ### DATA LOADER
    logger.info("-> Loading Data")
    loader = CSVDataLoader(source_path='domain/data/data.csv')
    df = loader.load(header_index=1)
    logger.info(f"Data loaded: {len(df)} rows, {len(df.columns)} columns")
    logger.info(f"Date range: {df['timestamp'].min()} to {df['timestamp'].max()}")

    ### DATA PRE-PROCESSING (Lower Timeframe)
    logger.info("-> Applying Time Processor")
    time_processor = TimeProcessor(timezone=config.get('TIMEZONE', 'America/New_York'))
    df = time_processor.process(df)

    logger.info("-> Applying Pair Processor")
    pair_processor = PairProcessor(
        pair='BTC/USDT',
        base_currency=True,
        quote_currency=True,
        exchange='binance'
    )
    df = pair_processor.process(df)    

    logger.info("-> Applying Session Processor")
    session_processor = SessionProcessor(sessions_config=config.get('SESSIONS'))
    df = session_processor.process(df)   

    logger.info("-> Applying Price Processor")
    price_processor = PriceProcessor(
        returns=True,
        log_returns=True,
        ohlc_averages=True,
        price_change=True,
        true_range=True
    )
    df = price_processor.process(df)

    logger.info("-> Applying First Data Quality Processor")
    quality_processor = DataQualityProcessor(
        fill_method='ffill',
        handle_outliers=True,
        outlier_method='iqr',
        outlier_threshold=3.0,
        track_imputation=True
    )
    df = quality_processor.process(df)

    logger.info("-> Applying Calendar Processor")
    calendar_processor = CalendarProcessor()
    df = calendar_processor.process(df)

    logger.info("-> Applying Volume Processor")
    volume_processor = VolumeProcessor(
        vwap_period=20,
        volume_ma_period=20
    )
    df = volume_processor.process(df)

    logger.info("-> Applying Feature Engineering Processor")
    feature_processor = FeatureEngineeringProcessor(
        atr_period=14,
        volatility_period=20
    )
    df = feature_processor.process(df)

    logger.info("-> Applying Final Data Quality Processor")
    final_quality_processor = DataQualityProcessor(
        fill_method='bfill',  
        handle_outliers=False,  
        track_imputation=False  
    )
    df = final_quality_processor.process(df)

    ### ANALYZER (Lakukan di Lower Timeframe sebelum di-resample)
    # Ini krusial buat akurasi level harga dari sesi tersebut.
    session_events = []
    if ENABLE_SESSION:
        logger.info("-> Running SessionRangeAnalyzer on Base Timeframe")
        session_analyzer = SessionRangeAnalyzer(
            sessions=config.get('SESSIONS'),
            timezone=config.get('TIMEZONE', 'America/New_York')
        )
        # Analisa pake df original (misal 5m), bukan df_1h
        session_events = session_analyzer.analyze(df)
        logger.info(f"Detected {len(session_events)} session ranges")
        
    powerof3_events = []
    if ENABLE_POWEROF3:
        logger.info("-> Running PowerOf3Analyzer on Base Timeframe")
        po3_analyzer = PowerOf3Analyzer(
             session_based=True
        )
        powerof3_events = po3_analyzer.analyze(df)
        logger.info(f"Detected {len(powerof3_events)} PO3 events")

    ### RESAMPLING
    logger.info("-> Applying Resolution Processor (Resampling to 1H)")
    resample_processor = ResolutionProcessor(
        source_timeframe='5m',
        target_timeframe='30m',
        timestamp_column='ts',
        label='right',
        closed='right'
    )
    df_1h = resample_processor.process(df)
    logger.info(f"Resampled data length: {len(df_1h)} rows")

    ### VISUALIZATION
    logger.info("-> Building Visualizations")
    session_viz = SessionVisualizer(config_manager)
    
    if ENABLE_POWEROF3:
         po3_viz = PowerOf3Visualizer(config_manager)

    # Example 1: Zoom to last 2 days 
    logger.info("   Generating 1H - Last 2 Days Chart")
    chart_last = ChartBuilder(df_1h, title="1H - Last 2 Days", height=800, timeframe='1H')
    
    # Panggil fungsi zoom lu dari ChartBuilder
    chart_last.zoom_last(days=2) 
    
    fig_last = chart_last.build()
    if session_events:
        fig_last = session_viz.render(fig_last, session_events)
    if ENABLE_POWEROF3 and powerof3_events:
        fig_last = po3_viz.render(fig_last, powerof3_events)
        
    fig_last.update_layout(width=1920)
    fig_last.write_image('output/1h_last_2_days.png')

    # Example 2: Zoom to specific date
    logger.info("   Generating 1H - Mar 18 Chart")
    chart_date = ChartBuilder(df_1h, title="1H - Mar 18", height=800, timeframe='1H')
    
    # Panggil fungsi zoom lu dari ChartBuilder
    chart_date.zoom_date('2026-03-18') 
    
    fig_date = chart_date.build()
    if session_events:
        fig_date = session_viz.render(fig_date, session_events)
    if ENABLE_POWEROF3 and powerof3_events:
        fig_date = po3_viz.render(fig_date, powerof3_events)
        
    fig_date.update_layout(width=1920)
    fig_date.write_image('output/1h_mar_10.png')

    # Example 3: Full overview
    logger.info("   Generating 1H - Full Overview Chart")
    chart_full = ChartBuilder(df_1h, title="1H - Full Overview", height=800, timeframe='1H')
    fig_full = chart_full.build()
    if session_events:
        fig_full = session_viz.render(fig_full, session_events)
    if ENABLE_POWEROF3 and powerof3_events:
        fig_full = po3_viz.render(fig_full, powerof3_events)
        
    fig_full.update_layout(width=1920)
    fig_full.write_image('output/1h_full_overview.png')

    logger.info("=== PIPELINE FINISHED. Charts saved to output/ ===")


if __name__ == "__main__":
    main()