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
from domain.processor.indicator.VWAP import VWAPProcessor
from core.config import ConfigManager
from core.logger import get_logger
from domain.visualizer.canvas import ChartBuilder

# Import Analyzer & Visualizer Structure
from domain.analyzer.structure.BOSAnalyzer import BOSAnalyzer
from domain.visualizer.drawer.structure.BOSVisualizer import BOSVisualizer
from domain.analyzer.structure.CHoCHAnalyzer import CHoCHAnalyzer
from domain.visualizer.drawer.structure.CHoCHVisualizer import CHoCHVisualizer
from domain.analyzer.structure.MSSAnalyzer import MSSAnalyzer
from domain.visualizer.drawer.structure.MSSVisualizer import MSSVisualizer
from domain.analyzer.structure.CISDAnalyzer import CISDAnalyzer
from domain.visualizer.drawer.structure.CISDVisualizer import CISDVisualizer

import pandas as pd

def resolve_structure_conflicts(bos_events, choch_events, mss_events=None, cisd_events=None):
    """
    Resolves overlaps between modular analyzers (BOS vs CHoCH vs MSS vs CISD)
    that occur at the exact same breakout timestamp (end_ts).

    Priority: MSS > CHoCH > CISD > BOS
    """
    if mss_events is None: mss_events = []
    if cisd_events is None: cisd_events = []

    resolved_bos = []
    resolved_choch = []
    resolved_cisd = []

    # 1. Kumpulin semua waktu end_ts dari MSS
    mss_times = {e['end_ts'] for e in mss_events}

    # 2. Filter CHoCH: Kalau ada CHoCH di waktu yang sama dengan MSS, CHoCH ngalah
    for c in choch_events:
        if c['end_ts'] not in mss_times:
            resolved_choch.append(c)

    # 3. Kumpulin semua waktu end_ts dari CHoCH yang survive
    choch_times = {e['end_ts'] for e in resolved_choch}

    # 4. Filter CISD: Kalau ada CISD di waktu yang sama dengan MSS atau CHoCH, CISD ngalah
    for cisd in cisd_events:
        if cisd['end_ts'] not in mss_times and cisd['end_ts'] not in choch_times:
            resolved_cisd.append(cisd)

    # 5. Kumpulin semua waktu end_ts dari CISD yang survive
    cisd_times = {e['end_ts'] for e in resolved_cisd}

    # 6. Filter BOS: Kalau ada BOS di waktu yang sama dengan MSS/CHoCH/CISD, BOS ngalah!
    for b in bos_events:
        if b['end_ts'] not in choch_times and b['end_ts'] not in mss_times and b['end_ts'] not in cisd_times:
            resolved_bos.append(b)

    return resolved_bos, resolved_choch, resolved_cisd, mss_events

def main():
    logger = get_logger("MainPipeline")
    config_manager = ConfigManager('core/config.json')
    config = config_manager.load_config()
    
    # Feature Toggle
    ENABLE_STRUCTURE = True

    # Switcher buat milih apa aja yang mau di-render
    RENDER_BOS = True
    RENDER_CHOCH = True
    RENDER_CISD = True
    RENDER_MSS = True

    logger.info("=== STARTING PIPELINE ===")

    # 1. LOAD DATA & PRE-PROCESSING DASAR
    logger.info("-> Loading and Pre-processing Data (Base 5m)")
    loader = CSVDataLoader(source_path='domain/data/data.csv')
    df = loader.load(header_index=1)
    
    time_proc = TimeProcessor(timezone=config.get('TIMEZONE', 'America/New_York'))
    df = time_proc.process(df)
    
    pair_proc = PairProcessor(pair='BTC/USDT', base_currency=True, quote_currency=True, exchange='binance')
    df = pair_proc.process(df)    
    
    price_proc = PriceProcessor(returns=True, ohlc_averages=True, true_range=True)
    df = price_proc.process(df)
    
    dq_proc = DataQualityProcessor(fill_method='ffill', handle_outliers=False)
    df = dq_proc.process(df)

    # 1.5. CALCULATE VWAP (daily reset)
    vwap_proc = VWAPProcessor(reset_on='daily', price_source='hlc3')
    df = vwap_proc.process(df)

    # 2. MULTI-TIMEFRAME STRUCTURE ANALYSIS & RENDER
    if ENABLE_STRUCTURE:
        logger.info("-> Running Structural MTF Analysis")
        
        bos_analyzer = BOSAnalyzer(pivot_window=5)
        bos_viz = BOSVisualizer(config_manager)

        choch_analyzer = CHoCHAnalyzer(pivot_window=5)
        choch_viz = CHoCHVisualizer(config_manager)

        cisd_analyzer = CISDAnalyzer(pivot_window=5, lookback_swings=2)
        cisd_viz = CISDVisualizer(config_manager)

        mss_analyzer = MSSAnalyzer(pivot_window=5)
        mss_viz = MSSVisualizer(config_manager)

        # ==========================================
        # TAHAP 1: HIGH TIMEFRAME (4H)
        # ==========================================
        logger.info("   Processing HTF (4H)")
        resample_4h = ResolutionProcessor(source_timeframe='5m', target_timeframe='4H', timestamp_column='ts', label='right', closed='right')
        df_4h = resample_4h.process(df)

        # Recalculate VWAP for 4H timeframe
        vwap_4h = VWAPProcessor(reset_on='daily', price_source='hlc3')
        df_4h = vwap_4h.process(df_4h)

        bos_events_4h = bos_analyzer.analyze(df_4h)
        for b in bos_events_4h: b['tf'] = '4H'

        choch_events_4h = choch_analyzer.analyze(df_4h)
        for c in choch_events_4h: c['tf'] = '4H'

        cisd_events_4h = cisd_analyzer.analyze(df_4h)
        for cisd in cisd_events_4h: cisd['tf'] = '4H'

        mss_events_4h = mss_analyzer.analyze(df_4h)
        for m in mss_events_4h: m['tf'] = '4H'

        # PERUBAHAN: Beresin pertengkaran antar analyzer di 4H
        bos_events_4h, choch_events_4h, cisd_events_4h, mss_events_4h = resolve_structure_conflicts(
            bos_events_4h, choch_events_4h, mss_events_4h, cisd_events_4h
        )

        chart_4h = ChartBuilder(df_4h, title="Structure 4H - High Timeframe", height=900, timeframe='4H')
        fig_4h = chart_4h.build()
        if RENDER_BOS: fig_4h = bos_viz.render(fig_4h, bos_events_4h)
        if RENDER_CHOCH: fig_4h = choch_viz.render(fig_4h, choch_events_4h)
        if RENDER_CISD: fig_4h = cisd_viz.render(fig_4h, cisd_events_4h)
        if RENDER_MSS: fig_4h = mss_viz.render(fig_4h, mss_events_4h)
        
        fig_4h.update_layout(width=1920)
        fig_4h.write_image('output/structure_4h.png')

        # ==========================================
        # TAHAP 2: MEDIUM TIMEFRAME (1H)
        # ==========================================
        logger.info("   Processing MTF (1H) and merging with HTF")
        resample_1h = ResolutionProcessor(source_timeframe='5m', target_timeframe='1H', timestamp_column='ts', label='right', closed='right')
        df_1h = resample_1h.process(df)

        # Recalculate VWAP for 1H timeframe
        vwap_1h = VWAPProcessor(reset_on='daily', price_source='hlc3')
        df_1h = vwap_1h.process(df_1h)

        bos_events_1h = bos_analyzer.analyze(df_1h)
        for b in bos_events_1h: b['tf'] = '1H'

        choch_events_1h = choch_analyzer.analyze(df_1h)
        for c in choch_events_1h: c['tf'] = '1H'

        cisd_events_1h = cisd_analyzer.analyze(df_1h)
        for cisd in cisd_events_1h: cisd['tf'] = '1H'

        mss_events_1h = mss_analyzer.analyze(df_1h)
        for m in mss_events_1h: m['tf'] = '1H'

        # PERUBAHAN: Beresin pertengkaran antar analyzer di 1H
        bos_events_1h, choch_events_1h, cisd_events_1h, mss_events_1h = resolve_structure_conflicts(
            bos_events_1h, choch_events_1h, mss_events_1h, cisd_events_1h
        )

        combined_bos_1h = bos_events_4h + bos_events_1h
        combined_choch_1h = choch_events_4h + choch_events_1h
        combined_cisd_1h = cisd_events_4h + cisd_events_1h
        combined_mss_1h = mss_events_4h + mss_events_1h

        chart_1h = ChartBuilder(df_1h, title="Structure 1H (Overlaid with 4H HTF)", height=900, timeframe='1H')
        chart_1h.zoom_last(days=14)
        fig_1h = chart_1h.build()
        if RENDER_BOS: fig_1h = bos_viz.render(fig_1h, combined_bos_1h)
        if RENDER_CHOCH: fig_1h = choch_viz.render(fig_1h, combined_choch_1h)
        if RENDER_CISD: fig_1h = cisd_viz.render(fig_1h, combined_cisd_1h)
        if RENDER_MSS: fig_1h = mss_viz.render(fig_1h, combined_mss_1h)
        
        fig_1h.update_layout(width=1920)
        fig_1h.write_image('output/structure_1h.png')

        # ==========================================
        # TAHAP 3: LOW TIMEFRAME (5m MURNI) - CROPPING & ZOOM
        # ==========================================
        logger.info("   Cropping LTF (5m) data for analyzer to reduce computation load...")
        
        CROP_DAYS = 3
        cutoff_ts = df['ts'].max() - pd.Timedelta(days=CROP_DAYS)
        
        df_5m_cropped = df[df['ts'] >= cutoff_ts].copy().reset_index(drop=True)

        bos_events_5m = bos_analyzer.analyze(df_5m_cropped)
        for b in bos_events_5m: b['tf'] = '5m'

        choch_events_5m = choch_analyzer.analyze(df_5m_cropped)
        for c in choch_events_5m: c['tf'] = '5m'

        cisd_events_5m = cisd_analyzer.analyze(df_5m_cropped)
        for cisd in cisd_events_5m: cisd['tf'] = '5m'

        mss_events_5m = mss_analyzer.analyze(df_5m_cropped)
        for m in mss_events_5m: m['tf'] = '5m'

        # PERUBAHAN: Beresin pertengkaran antar analyzer di 5m
        bos_events_5m, choch_events_5m, cisd_events_5m, mss_events_5m = resolve_structure_conflicts(
            bos_events_5m, choch_events_5m, mss_events_5m, cisd_events_5m
        )

        # Filter event masa lalu biar kaga nyampah di visualizer
        filtered_bos_4h = [e for e in bos_events_4h if e['end_ts'] >= cutoff_ts]
        filtered_bos_1h = [e for e in bos_events_1h if e['end_ts'] >= cutoff_ts]
        combined_bos_5m = filtered_bos_4h + filtered_bos_1h + bos_events_5m

        filtered_choch_4h = [e for e in choch_events_4h if e['end_ts'] >= cutoff_ts]
        filtered_choch_1h = [e for e in choch_events_1h if e['end_ts'] >= cutoff_ts]
        combined_choch_5m = filtered_choch_4h + filtered_choch_1h + choch_events_5m

        filtered_cisd_4h = [e for e in cisd_events_4h if e['end_ts'] >= cutoff_ts]
        filtered_cisd_1h = [e for e in cisd_events_1h if e['end_ts'] >= cutoff_ts]
        combined_cisd_5m = filtered_cisd_4h + filtered_cisd_1h + cisd_events_5m

        filtered_mss_4h = [e for e in mss_events_4h if e['end_ts'] >= cutoff_ts]
        filtered_mss_1h = [e for e in mss_events_1h if e['end_ts'] >= cutoff_ts]
        combined_mss_5m = filtered_mss_4h + filtered_mss_1h + mss_events_5m

        logger.info(f"   Building 5m chart using zoom_last({CROP_DAYS})")
        chart_5m = ChartBuilder(df, title=f"Structure 5m (Last {CROP_DAYS} Days Internal Structure + MTF/HTF)", height=900, timeframe='5m')

        chart_5m.zoom_last(days=CROP_DAYS)

        fig_5m = chart_5m.build()
        if RENDER_BOS: fig_5m = bos_viz.render(fig_5m, combined_bos_5m)
        if RENDER_CHOCH: fig_5m = choch_viz.render(fig_5m, combined_choch_5m)
        if RENDER_CISD: fig_5m = cisd_viz.render(fig_5m, combined_cisd_5m)
        if RENDER_MSS: fig_5m = mss_viz.render(fig_5m, combined_mss_5m)
        
        fig_5m.update_layout(width=1920)
        fig_5m.write_image('output/structure_5m.png')
        fig_5m.write_html('output/structure_5m.html')
        
    logger.info("=== PIPELINE FINISHED ===")

if __name__ == "__main__":
    main()