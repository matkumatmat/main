# @title
# =======================================================
# MASTER PIPELINE PDF - SATU SESI = SATU GAMBAR (ULTIMATE REFACTORED)
# =======================================================

import os
import plotly.io as pio
import img2pdf
from google.colab import files
import pandas as pd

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

if df_market.empty:
    print("Data kosong! Cek path lu bos.")
else:
    # 2. Formatting Waktu
    current_timezone = app_config.get("TIMEZONE", "UTC")
    time_processor = TimeProcessor(timezone=current_timezone)
    df_market = time_processor.add_readable_timestamp(df_market, source_col='timestamp', target_col='ts')
    df_market = time_processor.add_date_column(df_market, source_col='ts', target_col='date')
    sessions_config = app_config.get("SESSIONS", {})

    # ==========================================
    # FASE 1: GLOBAL ANALYSIS (HITUNG SEKALI AJA!)
    # ==========================================
    print("\nMelakukan Kalkulasi Global SMC & Indikator...")

    structure_analyzer = MarketStructureAnalyzer(minor_window=5, major_window=30)
    df_market = structure_analyzer.analyze(df_market)

    smc_analyzer = SMCAnalyzer()
    smc_breaks = smc_analyzer.detect_breaks(df_market, target_col='structure_minor')

    indicator_processor = IndicatorProcessor()
    df_market = indicator_processor.add_indicators(df_market)

    liq_analyzer = AdvancedLiquidityAnalyzer(use_volume=True, use_bb=True, use_rsi=False)
    liq_sweeps = liq_analyzer.detect_sweeps(df_market, target_col='structure_major')

    fibo_analyzer = FibonacciAnalyzer(fibo_config=app_config.get("FIBONACCI_LEVELS", {}))
    historical_fibos_major = fibo_analyzer.calculate_historical_levels(df_market, target_col='structure_major')

    fvg_analyzer = FVGAnalyzer(strict_fibo_zone=True)
    golden_fvgs = fvg_analyzer.detect_golden_fvg(df_market, historical_fibos_major)

    ob_analyzer = OBAnalyzer(lookback_window=20)
    valid_obs = ob_analyzer.detect_ob_from_fvg(df_market, golden_fvgs)


# ==========================================
    # FASE 2: LOOPING RENDER PDF (STRICT CAMERA FIX)
    # ==========================================
    # Ngetes 2 hari terakhir aja dulu bos
    unique_dates = df_market['date'].dropna().unique()[-2:]
    tz_info = df_market['ts'].dt.tz
    session_names = list(sessions_config.keys())

    print(f"\nMemulai Generate Gambar...")
    print(f"Sessions dari config: {session_names}")
    print(f"Total tanggal di-render: {len(unique_dates)}")

    chart_count = 0
    saved_images = []

    for target_date in unique_dates:
        for session_name in session_names:
            config = sessions_config.get(session_name)
            if not config: continue

            try:
                # 1. TENTUKIN BATAS WAKTU KAMERA (MURNI SESI INI AJA)
                start_time = pd.Timestamp(f"{target_date} {config['start']}:00").tz_localize(tz_info)
                end_time = pd.Timestamp(f"{target_date} {config['end']}:00").tz_localize(tz_info)

                if config.get('overnight', False):
                    end_time += pd.Timedelta(days=1)
            except Exception:
                continue

            # 2. FILTER DATA MURNI SESI (Buat ngitung Y-Axis Kamera)
            mask_session = (df_market['ts'] >= start_time) & (df_market['ts'] <= end_time)
            df_session = df_market[mask_session]

            if df_session.empty:
                continue

            # 3. BIKIN DATA PADDING 300 CANDLE (Buat Otak Analyzer & Indikator biar ga buta)
            first_idx = df_session.index[0]
            last_idx = df_session.index[-1]
            start_idx = max(0, first_idx - 300)
            end_idx = min(len(df_market)-1, last_idx + 50)

            df_plot = df_market.iloc[start_idx:end_idx].copy()
            plot_start_time = df_plot['ts'].min()
            plot_end_time = df_plot['ts'].max()

            # Filter array global untuk data padded
            plot_breaks = [b for b in smc_breaks if b['end_ts'] >= plot_start_time and b['start_ts'] <= plot_end_time]
            plot_sweeps = [s for s in liq_sweeps if s['end_ts'] >= plot_start_time and s['start_ts'] <= plot_end_time]
            plot_fibos = [f for f in historical_fibos_major if f['end_ts'] >= plot_start_time and f['impulse_start_ts'] <= plot_end_time]
            plot_fvgs = [f for f in golden_fvgs if f['end_ts'] >= plot_start_time and f['start_ts'] <= plot_end_time]
            plot_obs = [o for o in valid_obs if o['ts'] >= plot_start_time and o['ts'] <= plot_end_time]

            # Render Visual pake data padded
            chart_config = app_config.get("CHART_SETTINGS", {})
            visualizer = ChartVisualizer(chart_config=chart_config)
            fig = visualizer.create_base_chart(df_plot, time_col='ts')

            if SHOW_SESSION_BOX:
                filtered_session_config = {session_name: config}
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
                fig = fibo_visualizer.add_historical_fibo(fig, plot_fibos)

            if SHOW_OB:
                ob_visualizer = OBVisualizer()
                fig = ob_visualizer.add_ob_boxes(fig, plot_obs)

            if SHOW_FVG:
                fvg_visualizer = FVGVisualizer()
                fig = fvg_visualizer.add_fvg_boxes(fig, plot_fvgs)

            fig.update_layout(title=dict(text=f"Market Analysis - {session_name.upper()} ({target_date})", font=dict(size=16)))

            # ========================================================
            # STRICT KAMERA FIX (BUANG SEMUA SAMPAH DI LUAR SESI)
            # ========================================================

            # Hitung Y-Axis MURNI dari data sesi (df_session), bukan data padding
            y_min = df_session['low'].min() * 0.998
            y_max = df_session['high'].max() * 1.002

            # Kasih jarak napas dikit di kiri-kanan kamera (opsional, misal 20 menit)
            # Biar candle pembuka dan penutup kaga nempel persis di tembok layar
            visual_start = start_time - pd.Timedelta(minutes=20)
            visual_end = end_time + pd.Timedelta(minutes=20)

            # Kunci Kamera Sumbu X (Waktu)
            fig.update_xaxes(
                range=[str(visual_start), str(visual_end)],
                autorange=False
            )

            # Kunci Kamera Sumbu Y (Harga)
            fig.update_yaxes(
                range=[y_min, y_max],
                autorange=False,
                row=1, col=1
            )

            # SAVE IMAGE
            safe_date = str(target_date).replace("/", "-")
            filename = f"chart_{chart_count:03d}_{safe_date}_{session_name}.png"
            filepath = os.path.join(output_folder, filename)

            pio.write_image(fig, filepath)
            saved_images.append(filepath)

            print(f"✓ [{chart_count + 1}] {filename}")
            chart_count += 1

    print(f"\n{chart_count} chart berhasil disave!")

    if chart_count > 0:
        print("\nConvert ke PDF...")
        pdf_path = os.path.join(output_folder, "all_charts.pdf")

        with open(pdf_path, "wb") as f:
            f.write(img2pdf.convert(saved_images))

        print(f" PDF: {pdf_path}")
        print(f" Total {len(saved_images)} halaman")

        files.download(pdf_path)
        print(" Downloading PDF...")
    else:
        print("Ga ada chart yang ke-generate bro. Cek lagi filter datanya.")