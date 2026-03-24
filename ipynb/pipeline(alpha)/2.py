# @title
# ==========================================
# ALL-SESSION RENDERER (MASSIVE BATCH MODE)
# ==========================================

print("Buset, siap-siap browser lu ngeden bos! Mulai nge-scan seluruh data...")

# 1. Ambil semua tanggal unik dari awal sampe akhir data lu
unique_dates = df_market['date'].unique()

# 2. Cari tau sesi apa aja yang ada di data lu (buang yang bukan sesi, misal 'None' atau kosong)
available_sessions = [s for s in df_market['session'].unique() if pd.notna(s) and s != 'None' and s != '']

print(f"Ketemu {len(unique_dates)} hari dan {len(available_sessions)} jenis sesi. Gas render semua!")

chart_count = 0

for target_date in unique_dates:
    for current_session in available_sessions:

        # 3. Cari index awal dan akhir dari sesi INI di hari INI
        df_target_session = df_market[(df_market['date'] == target_date) & (df_market['session'] == current_session)]

        if df_target_session.empty:
            continue # Kalo kebetulan ga ada data sesi ini di hari tersebut, skip aja

        first_idx = df_target_session.index[0]
        last_idx = df_target_session.index[-1]

        # 4. CONTEXTUAL PADDING: Mundur 300 candle, Maju 50 candle biar ga buta arah
        start_idx = max(0, first_idx - 300)
        end_idx = min(len(df_market)-1, last_idx + 50)

        df_plot = df_market.iloc[start_idx:end_idx].copy()
        plot_start_time = df_plot['ts'].min()
        plot_end_time = df_plot['ts'].max()

        # 5. Filter SMC & Liq Sweeps Global
        plot_breaks = [b for b in smc_breaks if b['start_ts'] <= plot_end_time and b['end_ts'] >= plot_start_time]
        plot_sweeps = [s for s in liq_sweeps if s['end_ts'] >= plot_start_time and s['end_ts'] <= plot_end_time]

        # 6. Run Analyzer lokal buat frame ini doang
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
            # Pastiin boxnya ngerender sesuai sesi yang lagi di-loop
            filtered_session_config = {current_session: sessions_config.get(current_session)} if current_session in sessions_config else {}
            session_box_visualizer = SessionBoxVisualizer(session_config=filtered_session_config)
            fig = session_box_visualizer.draw_session_boxes(fig, df_plot)

        if SHOW_ORB:
            orb_visualizer = ORBVisualizer(orb_config=app_config.get("ORB_SETTINGS", {}), session_config=sessions_config)
            for offset, color in zip(TEST_OFFSETS, OFFSET_COLORS):
                if 'orh_line' in orb_visualizer.orb_config: orb_visualizer.orb_config['orh_line']['color'] = color
                if 'orl_line' in orb_visualizer.orb_config: orb_visualizer.orb_config['orl_line']['color'] = color
                # Penting: Target session ORB ngikutin sesi yang lagi di-loop
                fig = orb_visualizer.add_orb(fig, df_plot, target_session=current_session, offset_minutes=offset)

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

        # 8. Kasih Judul Chart Biar Lu Kaga Bingung
        fig.update_layout(title=dict(text=f"Market Analysis - Sesi {current_session.upper()} ({target_date})", font=dict(size=16)))

        # 9. Tembak ke Layar
        fig.show()
        chart_count += 1

print(f"\n✅ Gila lu ndro, {chart_count} chart berhasil dirender semua!")