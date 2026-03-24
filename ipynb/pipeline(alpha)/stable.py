# @title
# ==========================================
# MASTER PIPELINE EKSEKUSI (THE ULTIMATE SMC)
# ==========================================

# --- MASTER SWITCH VISUAL ---
SHOW_SESSION_BOX = False
SHOW_ORB = False
SHOW_STRUCTURE = True
SHOW_SMC = True
SHOW_FIBO = True
SHOW_FVG = True
SHOW_OB = True
SHOW_LIQUIDITY = False

# --- PARAMETER EKSPERIMEN ---
TARGET_SESSION = 'ny'
TEST_OFFSETS = [90]
OFFSET_COLORS = ['#FFD700', '#00FFFF', '#FF00FF']

# 1. Load Config & Data
config_manager = ConfigManager('data.config.json')
app_config = config_manager.load_config()
data_path = app_config.get("DATA_PATH", "")
data_loader = DataLoader(data_path)
df_market = data_loader.load_csv(header_index=1)

if not df_market.empty:
    # 2. Formatting Waktu & Session
    current_timezone = app_config.get("TIMEZONE", "UTC")
    time_processor = TimeProcessor(timezone=current_timezone)
    df_market = time_processor.add_readable_timestamp(df_market, source_col='timestamp', target_col='ts')
    df_market = time_processor.add_date_column(df_market, source_col='ts', target_col='date')
    sessions_config = app_config.get("SESSIONS", {})
    session_processor = SessionProcessor(sessions_config=sessions_config)
    df_market = session_processor.detect_sessions(df_market, time_col='ts')

    # ==========================================
    # FASE 1: GLOBAL ANALYSIS (DI SELURUH DATA)
    # ==========================================

    # 3. Analisis MTF Market Structure
    structure_analyzer = MarketStructureAnalyzer(minor_window=5, major_window=30)
    df_market = structure_analyzer.analyze(df_market)

    # 4. Analisis SMC (BOS/CHoCH)
    smc_analyzer = SMCAnalyzer()
    smc_breaks = smc_analyzer.detect_breaks(df_market, target_col='structure_minor')

    # 5. Suntik Indikator untuk Liquidity Validator
    indicator_processor = IndicatorProcessor()
    df_market = indicator_processor.add_indicators(df_market)

    # 6. Analisis Liquidity Sweep
    liq_analyzer = AdvancedLiquidityAnalyzer(use_volume=True, use_bb=True, use_rsi=False)
    liq_sweeps = liq_analyzer.detect_sweeps(df_market, target_col='structure_major')

    # 7. Analisis Fibonacci Historis
    fibo_analyzer = FibonacciAnalyzer(fibo_config=app_config.get("FIBONACCI_LEVELS", {}))
    historical_fibos_major = fibo_analyzer.calculate_historical_levels(df_market, target_col='structure_major')

    # 8. Analisis FVG di Area Golden Zone
    fvg_analyzer = FVGAnalyzer(strict_fibo_zone=False)
    golden_fvgs = fvg_analyzer.detect_golden_fvg(df_market, historical_fibos_major)

    # 9. Analisis Order Block dari FVG (Lookback 20 candle)
    ob_analyzer = OBAnalyzer(lookback_window=20)
    valid_obs = ob_analyzer.detect_ob_from_fvg(df_market, golden_fvgs)


    # ==========================================
    # FASE 2: DATA SLICING BUAT VISUALISASI
    # ==========================================

    # Potong data sesuai kebutuhan layar (pake head atau tail terserah lu)
    df_plot = df_market.tail(300).copy()
    plot_start_time = df_plot['ts'].min()
    plot_end_time = df_plot['ts'].max()

    # Filter hasil array global biar visualizer ga nge-render objek di luar layar
    plot_breaks = [b for b in smc_breaks if b['end_ts'] >= plot_start_time and b['start_ts'] <= plot_end_time]
    plot_sweeps = [s for s in liq_sweeps if s['end_ts'] >= plot_start_time and s['start_ts'] <= plot_end_time]
    plot_fibos = [f for f in historical_fibos_major if f['end_ts'] >= plot_start_time and f['start_ts'] <= plot_end_time]
    plot_fvgs = [f for f in golden_fvgs if f['end_ts'] >= plot_start_time and f['start_ts'] <= plot_end_time]
    plot_obs = [o for o in valid_obs if o['ts'] >= plot_start_time and o['ts'] <= plot_end_time]


    # ==========================================
    # FASE 3: RENDERING KE PLOTLY
    # ==========================================

    chart_config = app_config.get("CHART_SETTINGS", {})
    visualizer = ChartVisualizer(chart_config=chart_config)
    fig = visualizer.create_base_chart(df_plot, time_col='ts')

    if SHOW_SESSION_BOX:
        filtered_session_config = {TARGET_SESSION: sessions_config.get(TARGET_SESSION)} if TARGET_SESSION in sessions_config else {}
        session_box_visualizer = SessionBoxVisualizer(session_config=filtered_session_config)
        fig = session_box_visualizer.draw_session_boxes(fig, df_plot)

    if SHOW_ORB:
        orb_visualizer = ORBVisualizer(orb_config=app_config.get("ORB_SETTINGS", {}), session_config=sessions_config)
        for offset, color in zip(TEST_OFFSETS, OFFSET_COLORS):
            if 'orh_line' in orb_visualizer.orb_config: orb_visualizer.orb_config['orh_line']['color'] = color
            if 'orl_line' in orb_visualizer.orb_config: orb_visualizer.orb_config['orl_line']['color'] = color
            fig = orb_visualizer.add_orb(fig, df_plot, target_session=TARGET_SESSION, offset_minutes=offset)

    if SHOW_STRUCTURE:
        struct_visualizer = StructureVisualizer()
        fig = struct_visualizer.add_structure_markers(fig, df_plot, target_col='structure_major')

    if SHOW_SMC:
        smc_visualizer = SMCVisualizer(smc_config=app_config.get("SMC_SETTINGS", {}))
        fig = smc_visualizer.add_smc_lines(fig, plot_breaks)

    if SHOW_LIQUIDITY:
        liq_visualizer = LiquidityVisualizer()
        fig = liq_visualizer.add_sweep_markers(fig, plot_sweeps)

    if SHOW_FIBO:
        fibo_visualizer = FibonacciVisualizer()
        fig = fibo_visualizer.add_historical_fibo(fig, plot_fibos)

    if SHOW_OB:
        ob_visualizer = OBVisualizer()
        fig = ob_visualizer.add_ob_boxes(fig, plot_obs)

    if SHOW_FVG:
        fvg_visualizer = FVGVisualizer()
        fig = fvg_visualizer.add_fvg_boxes(fig, plot_fvgs)

    # Tembak ke Layar
    fig.show()
else:
    print("Data kosong. Cek path file CSV lu bos.")