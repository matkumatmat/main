# Visualizer Components

Reusable Plotly rendering components for consistent chart visualization.

## Philosophy

Components follow **React-like** design patterns:
- **Config-first**: Default styles from `config.json`
- **Override via kwargs**: Strategy-level customization like React props
- **Composable**: Mix and match components
- **DRY**: No repetitive plotly code in visualizers

## Available Components

### 1. BoxComponent

Rectangular zones for FVG, OB, Sessions, Supply/Demand.

```python
from domain.visualizer.components import BoxComponent
from core import get_config_manager

config_manager = get_config_manager()
box = BoxComponent(config_manager)

# Draw FVG zone (config-driven)
fig = box.draw(
    fig=fig,
    x0=start_ts, y0=bottom,
    x1=end_ts, y1=top,
    config_key='FVG_SETTINGS.bullish'
)

# Draw Order Block with override
fig = box.draw(
    fig=fig,
    x0=start_ts, y0=bottom,
    x1=end_ts, y1=top,
    config_key='OB_SETTINGS',
    fillcolor='#FF0000',  # Override config color
    opacity=0.5
)
```

### 2. LineComponent

Horizontal and diagonal lines for Fibonacci, S/R, Trendlines.

```python
from domain.visualizer.components import LineComponent

line = LineComponent(config_manager)

# Horizontal line (Fibonacci level)
fig = line.draw_horizontal(
    fig=fig,
    x0=start_ts, x1=end_ts,
    y=price,
    config_key='FIBONACCI_SETTINGS',
    color='#FFD700',
    dash='dot'
)

# Diagonal line (ITL trendline)
fig = line.draw_diagonal(
    fig=fig,
    x0=ts1, y0=price1,
    x1=ts2, y1=price2,
    config_key='TRENDLINE_SETTINGS.itl',
    width=2
)

# Ray (infinite line from one point)
fig = line.draw_ray(
    fig=fig,
    x0=start_ts, y0=price,
    angle=slope,
    x_end=end_ts,
    config_key='RAY_SETTINGS.support'
)
```

### 3. LabelComponent

Text annotations for all chart labels.

```python
from domain.visualizer.components import LabelComponent

label = LabelComponent(config_manager)

# Draw FVG label
fig = label.draw(
    fig=fig,
    x=ts, y=price,
    text="FVG",
    config_key='FVG_SETTINGS.bullish',
    yshift=20
)

# Draw structure label with arrow
fig = label.draw(
    fig=fig,
    x=ts, y=price,
    text="HH",
    config_key='STRUCTURE_SETTINGS.minor.HH',
    showarrow=True,
    ay=-40
)
```

### 4. MarkerComponent

Symbols and markers for special events.

```python
from domain.visualizer.components import MarkerComponent

marker = MarkerComponent(config_manager)

# Draw liquidity sweep marker
fig = marker.draw(
    fig=fig,
    x=ts, y=price,
    config_key='LIQUIDITY_SETTINGS.sweep_sell',
    text='$$$'
)

# Draw scatter plot markers
fig = marker.draw_scatter(
    fig=fig,
    x_values=[ts1, ts2, ts3],
    y_values=[price1, price2, price3],
    config_key='CUSTOM_SETTINGS',
    marker_symbol='triangle-up',
    marker_size=10
)
```

### 5. VolumeBarComponent

Volume bars with conditional coloring.

```python
from domain.visualizer.components import VolumeBarComponent

volume = VolumeBarComponent(config_manager)

# Draw volume bars
fig = volume.draw(
    fig=fig,
    df=df,
    time_col='ts',
    volume_col='volume',
    open_col='open',
    close_col='close',
    row=2,  # Subplot row
    config_key='CHART_SETTINGS.candle_colors'
)

# Draw volume bars with MA overlay
fig = volume.draw_with_ma(
    fig=fig,
    df=df,
    time_col='ts',
    volume_col='volume',
    volume_ma_col='volume_ma',
    row=2,
    config_key='CHART_SETTINGS.candle_colors',
    ma_color='#FFD700'
)
```

## Config Structure

Components read from `core/config.json`:

```json
{
  "FVG_SETTINGS": {
    "bullish": {
      "color": "#00FF00",
      "opacity_active": 0.4,
      "label": "FVG",
      "font_size": 9
    }
  },
  "TRENDLINE_SETTINGS": {
    "itl": {
      "color": "#00FF00",
      "width": 2,
      "dash": "solid",
      "opacity": 0.8
    }
  },
  "COMPONENT_DEFAULTS": {
    "box": {
      "opacity": 0.3,
      "line_width": 0,
      "layer": "below"
    },
    "line": {
      "width": 1,
      "dash": "solid",
      "opacity": 0.8
    }
  }
}
```

## Refactoring Visualizers

### Before (Repetitive)

```python
# FVGVisualizer.py
fig.add_shape(
    type="rect",
    x0=fvg['start_ts'], y0=fvg['bottom'],
    x1=fvg['end_ts'], y1=fvg['top'],
    fillcolor='#00FF00',
    line=dict(width=0),
    opacity=0.4,
    layer="below"
)

fig.add_annotation(
    x=mid_ts, y=fvg['top'],
    text="FVG",
    showarrow=False,
    yshift=10,
    font=dict(color='#00FF00', size=9, family="Arial Black")
)
```

### After (Component-based)

```python
# FVGVisualizer.py
from domain.visualizer.components import BoxComponent, LabelComponent

class FVGVisualizer:
    def __init__(self, config_manager):
        self.box = BoxComponent(config_manager)
        self.label = LabelComponent(config_manager)

    def add_fvg_boxes(self, fig, fvgs):
        for fvg in fvgs:
            # Draw box
            fig = self.box.draw(
                fig=fig,
                x0=fvg['start_ts'], y0=fvg['bottom'],
                x1=fvg['end_ts'], y1=fvg['top'],
                config_key=f'FVG_SETTINGS.{fvg["type"]}'
            )

            # Draw label
            if not fvg['is_mitigated']:
                fig = self.label.draw(
                    fig=fig,
                    x=mid_ts, y=fvg['top'],
                    text="FVG",
                    config_key=f'FVG_SETTINGS.{fvg["type"]}'
                )
        return fig
```

## Benefits

1. **No duplicate plotly code** - all rendering logic in components
2. **Config-driven styling** - change colors in one place
3. **Strategy-level override** - customize without touching config
4. **Type safety** - all parameters documented
5. **Testable** - components can be unit tested
6. **Maintainable** - fix bugs in one place, affects all visualizers

## Next Steps

Refactor existing visualizers to use components:
1. FVGVisualizer → BoxComponent + LabelComponent
2. OBVisualizer → BoxComponent + LabelComponent
3. FibonacciVisualizer → LineComponent + LabelComponent
4. SessionBoxVisualizer → BoxComponent
5. LiquidityVisualizer → MarkerComponent
6. StructureVisualizer → LabelComponent
7. ORBVisualizer → LineComponent + MarkerComponent
8. ChartVisualizer → VolumeBarComponent
