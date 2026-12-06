"""Built-in strategy templates for Phase 9.

Each template returns a dict with the strategy definition (name, description,
direction, entry_logic, exit_logic, tags) plus a list of rule dicts.  The
caller (strategy service) uses these to seed a Strategy + StrategyRule records.

8 templates required by the brief:
  1. ema_crossover       — 50/200 EMA crossover
  2. rsi_mean_reversion  — RSI oversold/overbought with SMA filter
  3. macd_momentum       — MACD line/signal crossover
  4. bollinger_breakout  — price crosses above upper Bollinger Band
  5. trend_following     — price above 200 EMA + ADX > 25 + RSI > 50
  6. gap_and_go          — gap up >2% with high relative volume
  7. volatility_contraction — historical volatility percentile < 25
  8. dual_momentum       — price > 52-week high with positive ROC
"""

from typing import Any, Dict, List


def _rule(
    rule_type: str,
    left: str,
    op: str,
    right_type: str = "value",
    right_value: float = None,
    right_indicator: str = None,
    left_params: Dict = None,
    right_params: Dict = None,
    label: str = "",
    seq: int = 0,
) -> Dict[str, Any]:
    return {
        "rule_type": rule_type,
        "seq": seq,
        "left_indicator": left,
        "left_params": left_params or {},
        "operator": op,
        "right_type": right_type,
        "right_value": right_value,
        "right_indicator": right_indicator,
        "right_params": right_params or {},
        "label": label,
    }


TEMPLATES: Dict[str, Dict[str, Any]] = {

    "ema_crossover": {
        "name": "EMA Crossover (50/200)",
        "description": "Enter long when the 50-day EMA crosses above the 200-day EMA. Exit when it crosses back below.",
        "direction": "long",
        "entry_logic": "AND",
        "exit_logic": "AND",
        "tags": ["trend", "ema"],
        "rules": [
            _rule("entry", "ema", "crosses_above",
                  right_type="indicator", right_indicator="ema",
                  left_params={"period": 50}, right_params={"period": 200},
                  label="50 EMA crosses above 200 EMA", seq=0),
            _rule("filter", "ema", ">",
                  right_type="value", right_value=0,
                  left_params={"period": 200},
                  label="200 EMA is positive (trend sanity)", seq=0),
            _rule("exit", "ema", "crosses_below",
                  right_type="indicator", right_indicator="ema",
                  left_params={"period": 50}, right_params={"period": 200},
                  label="50 EMA crosses below 200 EMA", seq=0),
        ],
    },

    "rsi_mean_reversion": {
        "name": "RSI Mean Reversion",
        "description": "Buy when RSI(14) < 30 and price is above 50-day SMA. Exit when RSI > 60.",
        "direction": "long",
        "entry_logic": "AND",
        "exit_logic": "AND",
        "tags": ["mean_reversion", "rsi"],
        "rules": [
            _rule("entry", "rsi", "<",
                  right_type="value", right_value=30,
                  left_params={"period": 14},
                  label="RSI(14) oversold < 30", seq=0),
            _rule("entry", "price_close", ">",
                  right_type="indicator", right_indicator="sma",
                  right_params={"period": 50},
                  label="Price above 50-day SMA", seq=1),
            _rule("exit", "rsi", ">",
                  right_type="value", right_value=60,
                  left_params={"period": 14},
                  label="RSI recovers above 60", seq=0),
        ],
    },

    "macd_momentum": {
        "name": "MACD Momentum",
        "description": "Enter when MACD line crosses above signal line and histogram is positive.",
        "direction": "long",
        "entry_logic": "AND",
        "exit_logic": "AND",
        "tags": ["momentum", "macd"],
        "rules": [
            _rule("entry", "macd_line", "crosses_above",
                  right_type="indicator", right_indicator="macd_signal",
                  label="MACD line crosses above signal", seq=0),
            _rule("entry", "macd_hist", ">",
                  right_type="value", right_value=0,
                  label="MACD histogram positive", seq=1),
            _rule("exit", "macd_line", "crosses_below",
                  right_type="indicator", right_indicator="macd_signal",
                  label="MACD line crosses below signal", seq=0),
        ],
    },

    "bollinger_breakout": {
        "name": "Bollinger Band Breakout",
        "description": "Enter when close crosses above the upper Bollinger Band (20, 2σ). Exit at mid-band.",
        "direction": "long",
        "entry_logic": "AND",
        "exit_logic": "AND",
        "tags": ["breakout", "bollinger"],
        "rules": [
            _rule("entry", "price_close", "crosses_above",
                  right_type="indicator", right_indicator="bb_upper",
                  right_params={"period": 20, "std": 2.0},
                  label="Close crosses above upper Bollinger Band", seq=0),
            _rule("filter", "relative_volume", ">",
                  right_type="value", right_value=1.5,
                  label="Relative volume > 1.5×", seq=0),
            _rule("exit", "price_close", "<",
                  right_type="indicator", right_indicator="bb_mid",
                  right_params={"period": 20, "std": 2.0},
                  label="Close falls below mid Bollinger Band", seq=0),
        ],
    },

    "trend_following": {
        "name": "Multi-Filter Trend Following",
        "description": "Enter when price > 200 EMA, ADX > 25 (strong trend), RSI > 50 (bullish momentum).",
        "direction": "long",
        "entry_logic": "AND",
        "exit_logic": "AND",
        "tags": ["trend", "multi_filter"],
        "rules": [
            _rule("entry", "price_close", ">",
                  right_type="indicator", right_indicator="ema",
                  right_params={"period": 200},
                  label="Price above 200 EMA", seq=0),
            _rule("entry", "adx", ">",
                  right_type="value", right_value=25,
                  left_params={"period": 14},
                  label="ADX(14) > 25 (strong trend)", seq=1),
            _rule("entry", "rsi", ">",
                  right_type="value", right_value=50,
                  left_params={"period": 14},
                  label="RSI(14) > 50 (bullish)", seq=2),
            _rule("exit", "price_close", "<",
                  right_type="indicator", right_indicator="ema",
                  right_params={"period": 200},
                  label="Price drops below 200 EMA", seq=0),
        ],
    },

    "gap_and_go": {
        "name": "Gap and Go",
        "description": "Enter on gap up > 2% with relative volume > 2×. Exit if gap filled or end of day.",
        "direction": "long",
        "entry_logic": "AND",
        "exit_logic": "AND",
        "tags": ["gap", "volume"],
        "rules": [
            _rule("entry", "gap_pct", ">",
                  right_type="value", right_value=2.0,
                  label="Gap up > 2%", seq=0),
            _rule("entry", "relative_volume", ">",
                  right_type="value", right_value=2.0,
                  left_params={"period": 20},
                  label="Relative volume > 2×", seq=1),
            _rule("exit", "price_close", "<",
                  right_type="indicator", right_indicator="sma",
                  right_params={"period": 5},
                  label="Close below 5-day SMA (momentum lost)", seq=0),
        ],
    },

    "volatility_contraction": {
        "name": "Volatility Contraction Breakout",
        "description": "Enter when historical volatility is in the bottom 25th percentile (squeeze) and RSI > 50.",
        "direction": "long",
        "entry_logic": "AND",
        "exit_logic": "AND",
        "tags": ["volatility", "breakout"],
        "rules": [
            _rule("entry", "percentile_rank", "<",
                  right_type="value", right_value=25,
                  left_params={"period": 52},
                  label="HV in bottom 25th percentile (squeeze)", seq=0),
            _rule("entry", "rsi", ">",
                  right_type="value", right_value=50,
                  left_params={"period": 14},
                  label="RSI > 50 (not oversold)", seq=1),
            _rule("exit", "rsi", ">",
                  right_type="value", right_value=70,
                  left_params={"period": 14},
                  label="RSI overbought > 70", seq=0),
        ],
    },

    "dual_momentum": {
        "name": "Dual Momentum",
        "description": "Enter when price is at 52-week high and 10-period ROC > 5%. Exit on ROC < 0.",
        "direction": "long",
        "entry_logic": "AND",
        "exit_logic": "AND",
        "tags": ["momentum", "breakout"],
        "rules": [
            _rule("entry", "percentile_rank", ">=",
                  right_type="value", right_value=90,
                  left_params={"period": 52},
                  label="Price near 52-week high (top 10th percentile)", seq=0),
            _rule("entry", "roc", ">",
                  right_type="value", right_value=5.0,
                  left_params={"period": 10},
                  label="10-period ROC > 5% (momentum)", seq=1),
            _rule("exit", "roc", "<",
                  right_type="value", right_value=0,
                  left_params={"period": 10},
                  label="10-period ROC turns negative", seq=0),
        ],
    },
}
