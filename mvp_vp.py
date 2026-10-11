#!/usr/bin/env python3
"""
MVP: Live Volume Profile Monitor
Real-time volume profile visualization from WebSocket tick data
"""

import json
import time
import webbrowser
from pathlib import Path
from datetime import datetime, timedelta
from collections import defaultdict, deque
from typing import Dict, List, Optional, Tuple
import websocket
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# ==================== CONFIGURATION ====================
WS_URL = "ws://localhost:12300/ws"
CANDLE_INTERVAL_MINUTES = 1  # 1, 5, 15, 60
LOOKBACK_CANDLES = 50  # how many candles to display
VP_BINS = 40  # volume profile price resolution
UPDATE_CHART_EVERY_N_TICKS = 20  # chart update frequency
CHART_OUTPUT_PATH = "output/live_vp.html"  # Static HTML output
CHART_AUTO_REFRESH_SECONDS = 3  # Browser auto-refresh interval (0 = manual refresh only)


# ==================== TICK AGGREGATOR ====================
class TickAggregator:
    """Aggregate tick data into OHLC candles"""

    def __init__(self, interval_minutes: int = 5):
        self.interval = timedelta(minutes=interval_minutes)
        self.current_window_start: Optional[datetime] = None
        self.current_candle: Optional[Dict] = None
        self.ticks_in_candle: List[Dict] = []
        self.last_cumulative_volume: int = 0  # Track cumulative volume

    def _round_to_interval(self, dt: datetime) -> datetime:
        """Round timestamp down to interval boundary"""
        total_seconds = self.interval.total_seconds()
        minutes = int((dt.minute * 60 + dt.second) // total_seconds * total_seconds / 60)
        return dt.replace(minute=minutes, second=0, microsecond=0)

    def add_tick(self, price: float, cumulative_volume: int, timestamp: int) -> Optional[Dict]:
        """
        Add tick and return completed candle if window closed
        NOTE: cumulative_volume is total volume, we calculate delta
        Returns: completed candle dict or None
        """
        # Calculate volume delta
        if self.last_cumulative_volume == 0:
            volume_delta = 1  # First tick, use 1 as placeholder
        else:
            volume_delta = max(cumulative_volume - self.last_cumulative_volume, 1)

        self.last_cumulative_volume = cumulative_volume

        tick_time = datetime.fromtimestamp(timestamp)
        window_start = self._round_to_interval(tick_time)

        # Initialize first candle
        if self.current_window_start is None:
            self.current_window_start = window_start
            self.current_candle = {
                'timestamp': window_start,
                'open': price,
                'high': price,
                'low': price,
                'close': price,
                'volume': volume_delta,
                'tick_count': 1
            }
            self.ticks_in_candle = [{'price': price, 'volume': volume_delta}]
            return None

        # New candle window detected
        if window_start > self.current_window_start:
            completed = self.current_candle.copy()
            completed['ticks'] = self.ticks_in_candle.copy()

            # Start new candle
            self.current_window_start = window_start
            self.current_candle = {
                'timestamp': window_start,
                'open': price,
                'high': price,
                'low': price,
                'close': price,
                'volume': volume_delta,
                'tick_count': 1
            }
            self.ticks_in_candle = [{'price': price, 'volume': volume_delta}]
            return completed

        # Update current candle
        self.current_candle['high'] = max(self.current_candle['high'], price)
        self.current_candle['low'] = min(self.current_candle['low'], price)
        self.current_candle['close'] = price
        self.current_candle['volume'] += volume_delta
        self.current_candle['tick_count'] += 1
        self.ticks_in_candle.append({'price': price, 'volume': volume_delta})

        return None


# ==================== VOLUME PROFILE ====================
class VolumeProfileCalculator:
    """Calculate volume profile metrics"""

    def __init__(self, num_bins: int = 40):
        self.num_bins = num_bins

    def calculate(self, candles: List[Dict]) -> Optional[Dict]:
        """
        Calculate volume profile from candle list
        Returns: {profile: [(price, volume)], poc: float, vah: float, val: float}
        """
        if not candles:
            return None

        # Collect all ticks from candles
        all_ticks = []
        for candle in candles:
            if 'ticks' in candle:
                all_ticks.extend(candle['ticks'])

        if not all_ticks:
            return None

        prices = np.array([t['price'] for t in all_ticks])
        volumes = np.array([t.get('volume', 1) for t in all_ticks])

        min_price = prices.min()
        max_price = prices.max()
        price_range = max_price - min_price

        if price_range == 0:
            return None

        # Create price bins
        bin_edges = np.linspace(min_price, max_price, self.num_bins + 1)
        bin_centers = (bin_edges[:-1] + bin_edges[1:]) / 2

        # Aggregate volume by price bin
        volume_profile = np.zeros(self.num_bins)
        for price, vol in zip(prices, volumes):
            bin_idx = int((price - min_price) / price_range * self.num_bins)
            bin_idx = min(bin_idx, self.num_bins - 1)
            volume_profile[bin_idx] += 1  # tick count

        # Point of Control (POC) - price level with highest volume
        poc_idx = volume_profile.argmax()
        poc_price = bin_centers[poc_idx]

        # Value Area (VA) - 70% of volume around POC
        total_volume = volume_profile.sum()
        target_volume = total_volume * 0.70

        # Expand from POC until 70% captured
        sorted_indices = np.argsort(volume_profile)[::-1]
        cumulative_volume = 0
        value_area_indices = []

        for idx in sorted_indices:
            cumulative_volume += volume_profile[idx]
            value_area_indices.append(idx)
            if cumulative_volume >= target_volume:
                break

        vah = bin_centers[max(value_area_indices)]  # Value Area High
        val = bin_centers[min(value_area_indices)]  # Value Area Low

        # Format profile for plotting
        profile_data = [(bin_centers[i], volume_profile[i]) for i in range(self.num_bins)]

        return {
            'profile': profile_data,
            'poc': poc_price,
            'vah': vah,
            'val': val,
            'total_ticks': len(all_ticks)
        }


# ==================== LIVE CHART ====================
class LiveVolumeProfileChart:
    """Real-time Plotly chart with candlesticks + volume profile"""

    def __init__(self, lookback: int = 50, output_path: str = "output/live_vp.html"):
        self.lookback = lookback
        self.output_path = Path(output_path)
        self.update_count = 0
        self.browser_opened = False

        # Ensure output directory exists
        self.output_path.parent.mkdir(parents=True, exist_ok=True)

    def render(self, candles: List[Dict], vp_data: Optional[Dict]) -> None:
        """Render/update the chart"""
        if not candles:
            print("[WARN] No candles to render")
            return

        # Prepare data
        df = pd.DataFrame(candles[-self.lookback:])

        # Create subplots: [Price Chart | Volume Profile]
        fig = make_subplots(
            rows=1, cols=2,
            column_widths=[0.75, 0.25],
            subplot_titles=("Price Action (OHLC)", "Volume Profile"),
            horizontal_spacing=0.03,
            shared_yaxes=True
        )

        # === LEFT: Candlestick Chart ===
        fig.add_trace(
            go.Candlestick(
                x=df['timestamp'],
                open=df['open'],
                high=df['high'],
                low=df['low'],
                close=df['close'],
                name='XAUUSD',
                increasing_line_color='#00ff88',
                decreasing_line_color='#ff4444',
                increasing_fillcolor='#00ff88',
                decreasing_fillcolor='#ff4444'
            ),
            row=1, col=1
        )

        # === RIGHT: Volume Profile (horizontal bars) ===
        if vp_data:
            profile = vp_data['profile']
            prices = [p for p, v in profile]
            volumes = [v for p, v in profile]

            fig.add_trace(
                go.Bar(
                    y=prices,
                    x=volumes,
                    orientation='h',
                    name='Volume',
                    marker=dict(
                        color=volumes,
                        colorscale='Blues',
                        showscale=False
                    ),
                    showlegend=False
                ),
                row=1, col=2
            )

            # POC line (Point of Control)
            fig.add_hline(
                y=vp_data['poc'],
                line=dict(color='yellow', width=2, dash='solid'),
                annotation_text=f"POC: {vp_data['poc']:.2f}",
                annotation_position="right",
                row=1, col=1
            )

            # VAH line (Value Area High)
            fig.add_hline(
                y=vp_data['vah'],
                line=dict(color='cyan', width=1, dash='dot'),
                annotation_text=f"VAH: {vp_data['vah']:.2f}",
                annotation_position="right",
                row=1, col=1
            )

            # VAL line (Value Area Low)
            fig.add_hline(
                y=vp_data['val'],
                line=dict(color='magenta', width=1, dash='dot'),
                annotation_text=f"VAL: {vp_data['val']:.2f}",
                annotation_position="right",
                row=1, col=1
            )

            # Value Area shading
            fig.add_hrect(
                y0=vp_data['val'], y1=vp_data['vah'],
                fillcolor="rgba(100, 200, 255, 0.1)",
                line_width=0,
                row=1, col=1
            )

        # === Layout styling ===
        last_update = datetime.now().strftime('%H:%M:%S')
        fig.update_layout(
            title={
                'text': f"Live Volume Profile - XAUUSD ({CANDLE_INTERVAL_MINUTES}m) | Last Update: {last_update}",
                'x': 0.5,
                'xanchor': 'center',
                'font': {'size': 20, 'color': 'white'}
            },
            template='plotly_dark',
            height=900,
            showlegend=True,
            xaxis_rangeslider_visible=False,
            hovermode='x unified'
        )

        fig.update_xaxes(title_text="Time", row=1, col=1)
        fig.update_yaxes(title_text="Price", row=1, col=1)
        fig.update_xaxes(title_text="Tick Count", row=1, col=2)

        # Write to HTML file with optional auto-refresh
        html_string = fig.to_html(
            config={'displayModeBar': True, 'scrollZoom': True},
            include_plotlyjs='cdn'
        )

        # Inject auto-refresh meta tag if configured
        if CHART_AUTO_REFRESH_SECONDS > 0:
            html_string = html_string.replace(
                '<head>',
                f'<head><meta http-equiv="refresh" content="{CHART_AUTO_REFRESH_SECONDS}">'
            )

        with open(self.output_path, 'w') as f:
            f.write(html_string)

        self.update_count += 1

        # Open browser only once
        if not self.browser_opened:
            abs_path = self.output_path.resolve()
            webbrowser.open(f'file://{abs_path}')
            self.browser_opened = True
            print(f"\n[CHART] Browser opened at: file://{abs_path}")
            if CHART_AUTO_REFRESH_SECONDS > 0:
                print(f"[INFO] Chart auto-refreshes every {CHART_AUTO_REFRESH_SECONDS} seconds.")
            else:
                print(f"[INFO] Manual refresh only. Press F5 in browser after each candle.")

        print(f"[CHART] Updated (#{self.update_count}) - {len(candles)} candles, {vp_data['total_ticks'] if vp_data else 0} ticks")


# ==================== WEBSOCKET CLIENT ====================
class LiveDataStream:
    """WebSocket client for TradingView tick stream"""

    def __init__(self):
        self.aggregator = TickAggregator(interval_minutes=CANDLE_INTERVAL_MINUTES)
        self.vp_calculator = VolumeProfileCalculator(num_bins=VP_BINS)
        self.chart = LiveVolumeProfileChart(lookback=LOOKBACK_CANDLES, output_path=CHART_OUTPUT_PATH)

        self.candles: deque = deque(maxlen=LOOKBACK_CANDLES)
        self.tick_count = 0
        self.last_chart_update = 0

    def on_message(self, ws, message):
        """Handle incoming WebSocket message"""
        try:
            # Parse JSON message
            data = json.loads(message)

            # Extract tick data (field mapping from actual WS message)
            symbol = data.get('symbol')
            price = data.get('last_price')  # NOTE: field is "last_price", not "price"
            volume = data.get('volume')
            timestamp = data.get('timestamp')

            # Skip metadata messages (no volume or price=0)
            if not volume or price == 0 or not timestamp:
                return  # Silently skip metadata

            # Validate required fields
            if not all([symbol, price, volume, timestamp]):
                return

            self.tick_count += 1

            # Show tick status with current candle info
            current_candle = self.aggregator.current_candle
            candle_info = ""
            if current_candle:
                candle_info = f"| Candle: O:{current_candle['open']:.2f} H:{current_candle['high']:.2f} L:{current_candle['low']:.2f} C:{current_candle['close']:.2f} ({current_candle['tick_count']} ticks)"

            print(f"[TICK #{self.tick_count}] {symbol} @ {price:.2f} | Vol: {volume:,} | {datetime.fromtimestamp(timestamp).strftime('%H:%M:%S')} {candle_info}", end='\r')

            # Aggregate tick into candle
            completed_candle = self.aggregator.add_tick(price, volume, timestamp)

            if completed_candle:
                self.candles.append(completed_candle)
                ts = completed_candle['timestamp'].strftime('%H:%M:%S')
                print(f"\n[CANDLE] {ts} | O:{completed_candle['open']:.2f} H:{completed_candle['high']:.2f} "
                      f"L:{completed_candle['low']:.2f} C:{completed_candle['close']:.2f} | "
                      f"Vol:{completed_candle['volume']:,} | Ticks:{completed_candle['tick_count']}")

                # Calculate volume profile
                vp = self.vp_calculator.calculate(list(self.candles))
                if vp:
                    print(f"[VP] POC:{vp['poc']:.2f} | VAH:{vp['vah']:.2f} | VAL:{vp['val']:.2f} | "
                          f"Total Ticks:{vp['total_ticks']}")

                    # Volume Profile explanation
                    if len(self.candles) == 1:  # First candle completed
                        print("\n" + "="*60)
                        print("VOLUME PROFILE GUIDE:")
                        print("="*60)
                        print("POC (Yellow line)   = Price with HIGHEST volume (strongest acceptance)")
                        print("VAH (Cyan line)     = Value Area High (top 70% volume)")
                        print("VAL (Magenta line)  = Value Area Low (bottom 70% volume)")
                        print("Blue shaded area    = Value Area (70% volume traded here)")
                        print("\nLIQUIDITY INTERPRETATION:")
                        print("- Horizontal bars = Volume at each price level")
                        print("- Longer bars = MORE liquidity (support/resistance)")
                        print("- Price rejection from POC = Strong level")
                        print("- Price above VAH = Bullish (seeking higher liquidity)")
                        print("- Price below VAL = Bearish (seeking lower liquidity)")
                        print("="*60 + "\n")

                # Update chart (opens in browser)
                self.chart.render(list(self.candles), vp)
                self.last_chart_update = self.tick_count

        except json.JSONDecodeError:
            # Ignore non-JSON (connection messages, pings, etc)
            pass
        except Exception as e:
            print(f"[ERROR] Processing message: {e}")

    def on_error(self, ws, error):
        print(f"[ERROR] WebSocket: {error}")

    def on_close(self, ws, close_status_code, close_msg):
        print(f"\n[DISCONNECTED] Status: {close_status_code} | Message: {close_msg}")

    def on_open(self, ws):
        print(f"[CONNECTED] {WS_URL}")
        print(f"[CONFIG] Candle Interval: {CANDLE_INTERVAL_MINUTES}m | Lookback: {LOOKBACK_CANDLES} | VP Bins: {VP_BINS}")
        print(f"[CONFIG] Chart Output: {CHART_OUTPUT_PATH}")
        if CHART_AUTO_REFRESH_SECONDS > 0:
            print(f"[CONFIG] Auto-Refresh: Every {CHART_AUTO_REFRESH_SECONDS} seconds")
        else:
            print(f"[CONFIG] Auto-Refresh: Disabled (manual F5 only)")
        print(f"[INFO] Waiting for tick data...\n")

    def run(self):
        """Start WebSocket connection"""
        ws = websocket.WebSocketApp(
            WS_URL,
            on_open=self.on_open,
            on_message=self.on_message,
            on_error=self.on_error,
            on_close=self.on_close
        )

        ws.run_forever()


# ==================== MAIN ====================
if __name__ == "__main__":
    print("=" * 60)
    print("   LIVE VOLUME PROFILE MONITOR (MVP)")
    print("=" * 60)
    print(f"WebSocket: {WS_URL}")
    print(f"Symbol: XAUUSD")
    print(f"Candle Interval: {CANDLE_INTERVAL_MINUTES} minutes")
    print(f"Volume Profile Bins: {VP_BINS}")
    print(f"Chart Output: {CHART_OUTPUT_PATH}")
    if CHART_AUTO_REFRESH_SECONDS > 0:
        print(f"Auto-Refresh: Every {CHART_AUTO_REFRESH_SECONDS} seconds (LIVE MODE)")
    else:
        print(f"Auto-Refresh: Disabled (manual F5)")
    print("=" * 60)
    print("\nStarting stream...\n")

    stream = LiveDataStream()

    try:
        stream.run()
    except KeyboardInterrupt:
        print("\n\n[STOPPED] User interrupted (Ctrl+C)")
    except Exception as e:
        print(f"\n[FATAL] {e}")
