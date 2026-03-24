"""
Visualizer Quick Start - Simple usage examples.

This file demonstrates how to use the Visualizer Layer
to render analyzer outputs on charts.
"""

import pandas as pd
from domain.data.loader import CSVDataLoader
from domain.processor import TimeProcessor, PairProcessor, SessionProcessor
from domain.visualizer.canvas import ChartBuilder
from domain.visualizer.overlays import (
    StructureOverlay,
    BOSOverlay,
    ImbalanceOverlay,
    OBOverlay,
    SessionOverlay
)

# NOTE: This is a template - you'll need actual analyzer outputs
# to use these overlays in production


def example_1_single_overlay():
    """Example 1: Single overlay (BOS markers only)."""
    print("\n=== Example 1: Single Overlay ===")

    # Load and process data
    df = CSVDataLoader('domain/data/data.csv').load(header_index=1)
    df = TimeProcessor(timezone='America/New_York').process(df)

    # Mock BOS events (in production, use SMCAnalyzer)
    bos_events = [
        {
            'break_type': 'BOS',
            'direction': 'bullish',
            'break_ts': df.iloc[100]['ts'],
            'break_price': df.iloc[100]['close']
        },
        {
            'break_type': 'CHoCH',
            'direction': 'bearish',
            'break_ts': df.iloc[200]['ts'],
            'break_price': df.iloc[200]['close']
        }
    ]

    # Create chart with BOS overlay
    chart = ChartBuilder(df, title="BTC/USDT - BOS Analysis")
    chart.add_overlay(BOSOverlay(bos_events))
    fig = chart.build()

    # Save or show
    fig.write_html('output/example_1_bos.html')
    print("✅ Saved to: output/example_1_bos.html")


def example_2_combined_overlays():
    """Example 2: Multiple overlays (Structure + BOS + FVG)."""
    print("\n=== Example 2: Combined Overlays ===")

    # Load data
    df = CSVDataLoader('domain/data/data.csv').load(header_index=1)
    df = TimeProcessor(timezone='America/New_York').process(df)

    # Mock events (in production, use actual analyzers)
    structure_events = [
        {
            'type': 'HH',
            'ts': df.iloc[50]['ts'],
            'price': df.iloc[50]['high'],
            'structure_level': 'major'
        }
    ]

    bos_events = [
        {
            'break_type': 'BOS',
            'direction': 'bullish',
            'break_ts': df.iloc[100]['ts'],
            'break_price': df.iloc[100]['close']
        }
    ]

    fvg_events = [
        {
            'type': 'bullish',
            'start_ts': df.iloc[80]['ts'],
            'end_ts': df.iloc[90]['ts'],
            'top': df.iloc[80:90]['high'].max(),
            'bottom': df.iloc[80:90]['low'].min(),
            'is_filled': False,
            'is_inverted': False
        }
    ]

    # Create chart with multiple overlays
    chart = ChartBuilder(df, title="BTC/USDT - Multi-Pattern Analysis", height=1000)
    chart.add_overlay(StructureOverlay(structure_events))
    chart.add_overlay(BOSOverlay(bos_events))
    chart.add_overlay(ImbalanceOverlay(fvg_events))
    fig = chart.build()

    fig.write_html('output/example_2_combined.html')
    print("✅ Saved to: output/example_2_combined.html")


def example_3_session_filtering():
    """Example 3: Session-filtered chart (London only)."""
    print("\n=== Example 3: Session Filtering ===")

    # Load and process data
    df = CSVDataLoader('domain/data/data.csv').load(header_index=1)
    df = TimeProcessor(timezone='America/New_York').process(df)

    # Session config
    from core.config import ConfigManager
    config_manager = ConfigManager('core/config.json')
    app_config = config_manager.load_config()
    sessions_config = app_config.get('SESSIONS', {})

    df = SessionProcessor(sessions_config=sessions_config).process(df)

    # Get London session time range (first London session in data)
    london_rows = df[df['session'].str.contains('london', na=False)]
    if len(london_rows) > 0:
        london_start = london_rows.iloc[0]['ts']
        london_end = london_rows.iloc[-1]['ts']

        # Mock events
        bos_events = [
            {
                'break_type': 'BOS',
                'direction': 'bullish',
                'break_ts': london_rows.iloc[len(london_rows)//2]['ts'],
                'break_price': london_rows.iloc[len(london_rows)//2]['close']
            }
        ]

        # Create London-only chart
        chart = ChartBuilder(
            df,
            title="London Session - BOS Analysis",
            start_ts=london_start,
            end_ts=london_end,
            session='london',
            height=600
        )
        chart.add_overlay(BOSOverlay(bos_events))
        fig = chart.build()

        fig.write_html('output/example_3_london.html')
        print("✅ Saved to: output/example_3_london.html")
    else:
        print("⚠️  No London session data found in dataset")


def example_4_production_workflow():
    """Example 4: Production workflow with real analyzers."""
    print("\n=== Example 4: Production Workflow ===")
    print("NOTE: This requires analyzers to be implemented")
    print("\nTypical workflow:")
    print("1. Load data (CSVDataLoader)")
    print("2. Process data (TimeProcessor, PairProcessor, etc)")
    print("3. Run analyzers (SMCAnalyzer, FVGAnalyzer, OBAnalyzer, etc)")
    print("4. Visualize results (ChartBuilder + Overlays)")
    print("\nExample code:")
    print("""
    # Load & process
    df = CSVDataLoader('data.csv').load()
    df = TimeProcessor().process(df)

    # Run analyzers
    bos_events = SMCAnalyzer().analyze(df)
    fvg_events = FVGAnalyzer().analyze(df)
    ob_events = OBAnalyzer().analyze(df)

    # Visualize
    chart = ChartBuilder(df, title="Complete Analysis")
    chart.add_overlay(BOSOverlay(bos_events))
    chart.add_overlay(ImbalanceOverlay(fvg_events))
    chart.add_overlay(OBOverlay(ob_events))
    fig = chart.build()
    fig.show()
    """)


def main():
    """Run all examples."""
    print("="*60)
    print("VISUALIZER QUICK START EXAMPLES")
    print("="*60)

    # Create output directory
    import os
    os.makedirs('output', exist_ok=True)

    # Run examples
    example_1_single_overlay()
    example_2_combined_overlays()
    example_3_session_filtering()
    example_4_production_workflow()

    print("\n" + "="*60)
    print("EXAMPLES COMPLETE")
    print("="*60)
    print("\n📊 Check output/ folder for HTML files")
    print("🚀 Visualizer Layer is ready to use!")


if __name__ == '__main__':
    main()
