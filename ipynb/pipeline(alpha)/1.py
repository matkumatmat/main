# @title
# ==========================================
# MASTER PIPELINE EKSEKUSI (THE ULTIMATE SMC)
# ==========================================

# --- MASTER SWITCH VISUAL ---
SHOW_SESSION_BOX = True
SHOW_ORB = True
SHOW_STRUCTURE = True
SHOW_SMC = False
SHOW_FIBO = True
SHOW_FVG = True
SHOW_OB = True         # NYALAIN OB
SHOW_LIQUIDITY = True  # NYALAIN SWEEP DETECTOR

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

# 2. Formatting Waktu & Session
current_timezone = app_config.get("TIMEZONE", "UTC")
time_processor = TimeProcessor(timezone=current_timezone)
df_market = time_processor.add_readable_timestamp(df_market, source_col='timestamp', target_col='ts')
df_market = time_processor.add_date_column(df_market, source_col='ts', target_col='date')
sessions_config = app_config.get("SESSIONS", {})
session_processor = SessionProcessor(sessions_config=sessions_config)
df_market = session_processor.detect_sessions(df_market, time_col='ts')

# 3. Analisis MTF Market Structure (Major & Minor)
structure_analyzer = MarketStructureAnalyzer(minor_window=5, major_window=30)
df_market = structure_analyzer.analyze(df_market)

# 4. Analisis SMC (BOS/CHoCH Pake Minor)
smc_analyzer = SMCAnalyzer()
smc_breaks = smc_analyzer.detect_breaks(df_market, target_col='structure_minor')


indicator_processor = IndicatorProcessor()
df_market = indicator_processor.add_indicators(df_market)
liq_analyzer = AdvancedLiquidityAnalyzer(use_volume=True, use_bb=True, use_rsi=False)
liq_sweeps = liq_analyzer.detect_sweeps(df_market, target_col='structure_major')

# --- POTONG DATA BUAT VISUALISASI ---
df_plot = df_market.head(500).copy()
plot_start_time = df_plot['ts'].min()

# Filter list biar visualnya ga ngelag
plot_breaks = [b for b in smc_breaks if b['end_ts'] >= plot_start_time]
plot_sweeps = [s for s in liq_sweeps if s['end_ts'] >= plot_start_time]

# 6. Analisis Fibo Historis, FVG, & OB (Di Data Plot Aja)
fibo_config = app_config.get("FIBONACCI_LEVELS", {})
fibo_analyzer = FibonacciAnalyzer(fibo_config=fibo_config)
historical_fibos_major = fibo_analyzer.calculate_historical_levels(df_plot, target_col='structure_major')

fvg_analyzer = FVGAnalyzer()
golden_fvgs = fvg_analyzer.detect_golden_fvg(df_plot, historical_fibos_major)

ob_analyzer = OBAnalyzer()
valid_obs = ob_analyzer.detect_ob_from_fvg(df_plot, golden_fvgs)

# 7. Render Visual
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
    fig = fibo_visualizer.add_historical_fibo(fig, historical_fibos_major)

if SHOW_OB:
    ob_visualizer = OBVisualizer()
    fig = ob_visualizer.add_ob_boxes(fig, valid_obs)

if SHOW_FVG:
    fvg_visualizer = FVGVisualizer()
    fig = fvg_visualizer.add_fvg_boxes(fig, golden_fvgs)

# 8. Tembak ke Layar
fig.show()