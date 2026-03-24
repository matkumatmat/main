# @title
# MASTER PIPELINE - SATU SESI = SATU GAMBAR

import os
import plotly.io as pio
import img2pdf
from google.colab import files
from datetime import datetime, time

# Setup folder output
output_folder = "/content/chart_outputs"
os.makedirs(output_folder, exist_ok=True)

# --- MASTER SWITCH VISUAL ---
SHOW_SESSION_BOX = True
SHOW_ORB = True
SHOW_STRUCTURE = True
SHOW_SMC = False
SHOW_FIBO = True
SHOW_FVG = True
SHOW_OB = True
SHOW_LIQUIDITY = True

# --- PARAMETER ---
TEST_OFFSETS = [90]
OFFSET_COLORS = ['#FFD700', '#00FFFF', '#FF00FF']

# 1. Load Config & Data
config_manager = ConfigManager('data.config.json')
app_config = config_manager.load_config()
data_path = app_config.get("DATA_PATH", "")
data_loader = DataLoader(data_path)
df_market = data_loader.load_csv(header_index=1)

# 2. Formatting Waktu
current_timezone = app_config.get("TIMEZONE", "UTC")
time_processor = TimeProcessor(timezone=current_timezone)
df_market = time_processor.add_readable_timestamp(df_market, source_col='timestamp', target_col='ts')
df_market = time_processor.add_date_column(df_market, source_col='ts', target_col='date')
sessions_config = app_config.get("SESSIONS", {})

# 3. Analisis MTF Market Structure
structure_analyzer = MarketStructureAnalyzer(minor_window=5, major_window=30)
df_market = structure_analyzer.analyze(df_market)

# 4. Analisis SMC
smc_analyzer = SMCAnalyzer()
smc_breaks = smc_analyzer.detect_breaks(df_market, target_col='structure_minor')

# 5. Indikator & Liquidity
indicator_processor = IndicatorProcessor()
df_market = indicator_processor.add_indicators(df_market)
liq_analyzer = AdvancedLiquidityAnalyzer(use_volume=True, use_bb=True, use_rsi=False)
liq_sweeps = liq_analyzer.detect_sweeps(df_market, target_col='structure_major')

# FUNGSI CEK JAM SESI DARI CONFIG
def is_within_session(ts, session_config):
    """Cek apakah timestamp masuk dalam jam sesi ini"""
    if not session_config:
        return False

    start_time = datetime.strptime(session_config['start'], '%H:%M').time()
    end_time = datetime.strptime(session_config['end'], '%H:%M').time()

    # Ambil jam dari timestamp
    ts_time = ts.time()

    # Handle overnight session (misal 19:00 - 04:00)
    if session_config.get('overnight', False):
        return ts_time >= start_time or ts_time <= end_time
    else:
        return start_time <= ts_time <= end_time

def filter_by_session(df, session_name, sessions_config):
    """Filter dataframe berdasarkan jam sesi dari config"""
    session_config = sessions_config.get(session_name)
    if not session_config:
        return pd.DataFrame()

    mask = df['ts'].apply(lambda x: is_within_session(x, session_config))
    return df[mask].copy()

# LOOP: SATU SESI = SATU GAMBAR PER TANGGAL
unique_dates = df_market['date'].unique()
session_names = list(sessions_config.keys())  # Asia, London, NY, Sydney, asia,london, dll

print(f"Sessions dari config: {session_names}")
print(f"Total tanggal: {len(unique_dates)}")
print(f"Total chart: {len(unique_dates) * len(session_names)}")

chart_count = 0
saved_images = []

for target_date in unique_dates:
    for session_name in session_names:

        # Filter data per tanggal
        df_date = df_market[df_market['date'] == target_date].copy()

        # Filter lagi per JAM SESI dari config
        df_session = filter_by_session(df_date, session_name, sessions_config)

        if df_session.empty:
            continue

        # Ambil range data (padding 300 candle sebelum, 50 setelah)
        first_idx = df_session.index[0]
        last_idx = df_session.index[-1]
        start_idx = max(0, first_idx - 300)
        end_idx = min(len(df_market)-1, last_idx + 50)

        df_plot = df_market.iloc[start_idx:end_idx].copy()
        plot_start_time = df_plot['ts'].min()
        plot_end_time = df_plot['ts'].max()

        # Filter breaks & sweeps untuk frame ini
        plot_breaks = [b for b in smc_breaks if b['end_ts'] >= plot_start_time and b['end_ts'] <= plot_end_time]
        plot_sweeps = [s for s in liq_sweeps if s['end_ts'] >= plot_start_time and s['end_ts'] <= plot_end_time]

        # Analisis Fibo, FVG, OB (lokal per frame)
        fibo_config = app_config.get("FIBONACCI_LEVELS", {})
        fibo_analyzer = FibonacciAnalyzer(fibo_config=fibo_config)
        historical_fibos_major = fibo_analyzer.calculate_historical_levels(df_plot, target_col='structure_major')

        fvg_analyzer = FVGAnalyzer()
        golden_fvgs = fvg_analyzer.detect_golden_fvg(df_plot, historical_fibos_major)

        ob_analyzer = OBAnalyzer()
        valid_obs = ob_analyzer.detect_ob_from_fvg(df_plot, golden_fvgs)

        # Render Visual
        chart_config = app_config.get("CHART_SETTINGS", {})
        visualizer = ChartVisualizer(chart_config=chart_config)
        fig = visualizer.create_base_chart(df_plot, time_col='ts')

        if SHOW_SESSION_BOX:
            filtered_session_config = {session_name: sessions_config.get(session_name)}
            session_box_visualizer = SessionBoxVisualizer(session_config=filtered_session_config)
            fig = session_box_visualizer.draw_session_boxes(fig, df_plot)

        if SHOW_ORB:
            orb_visualizer = ORBVisualizer(orb_config=app_config.get("ORB_SETTINGS", {}), session_config=sessions_config)
            for offset, color in zip(TEST_OFFSETS, OFFSET_COLORS):
                if 'orh_line' in orb_visualizer.orb_config: orb_visualizer.orb_config['orh_line']['color'] = color
                if 'orl_line' in orb_visualizer.orb_config: orb_visualizer.orb_config['orl_line']['color'] = color
                fig = orb_visualizer.add_orb(fig, df_plot, target_session=session_name, offset_minutes=offset)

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

        # Judul Chart (Rapi dan Kaga Dobel Nama)
        fig.update_layout(title=dict(text=f"Market Analysis - {session_name.upper()} ({target_date})", font=dict(size=16)))

        # ========================================================
        # TAMBAHIN BARIS SAKTI INI DI SINI BOS!!!
        # Paksa X-axis cuma nampilin rentang waktu lilin (df_plot)
        # Bodo amat sama garis FVG/Fibo yang kepanjangan!
        # ========================================================
        fig.update_xaxes(range=[plot_start_time, plot_end_time])

        # SAVE IMAGE
        safe_date = str(target_date).replace("/", "-")
        filename = f"chart_{chart_count:03d}_{safe_date}_{session_name}.png"

        # SAVE IMAGE
        safe_date = str(target_date).replace("/", "-")
        safe_session = session_name.replace("/", "_").replace(",", "_")
        filename = f"chart_{chart_count:03d}_{safe_date}_{safe_session}.png"
        filepath = os.path.join(output_folder, filename)

        pio.write_image(fig, filepath)
        saved_images.append(filepath)

        print(f"✓ [{chart_count + 1}] {filename}")
        chart_count += 1

print(f"\n{chart_count} chart berhasil disave!")

# CONVERT KE PDF
print("\nConvert ke PDF...")
pdf_path = os.path.join(output_folder, "all_charts.pdf")

with open(pdf_path, "wb") as f:
    f.write(img2pdf.convert(saved_images))

print(f" PDF: {pdf_path}")
print(f" Total {len(saved_images)} halaman")

# Download
files.download(pdf_path)
print(" Downloading PDF...")