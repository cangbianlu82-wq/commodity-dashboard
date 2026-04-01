"""
技术分析模块
提供K线、移动平均线、RSI、MACD等技术指标
参考 stock-analysis skill 的分析逻辑
"""

import pandas as pd
import numpy as np
from typing import Dict, Optional, Tuple
from dataclasses import dataclass


@dataclass
class TechnicalIndicators:
    """技术指标结果"""
    current_price: float
    sma_20: float
    sma_50: float
    sma_200: float
    ema_12: float
    ema_26: float
    rsi_14: float
    macd: float
    macd_signal: float
    macd_histogram: float
    bb_upper: float
    bb_middle: float
    bb_lower: float
    volatility_20d: float
    price_vs_sma20_pct: float
    price_vs_sma50_pct: float
    trend: str  # bullish, bearish, neutral
    momentum: str  # overbought, oversold, neutral
    recommendation: str  # BUY, SELL, HOLD


def calculate_sma(data: pd.Series, window: int) -> pd.Series:
    """计算简单移动平均线"""
    return data.rolling(window=window).mean()


def calculate_ema(data: pd.Series, window: int) -> pd.Series:
    """计算指数移动平均线"""
    return data.ewm(span=window, adjust=False).mean()


def calculate_rsi(data: pd.Series, window: int = 14) -> pd.Series:
    """计算RSI相对强弱指标"""
    delta = data.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=window).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=window).mean()
    
    rs = gain / loss
    rsi = 100 - (100 / (1 + rs))
    return rsi


def calculate_macd(data: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> Tuple[pd.Series, pd.Series, pd.Series]:
    """计算MACD指标"""
    ema_fast = calculate_ema(data, fast)
    ema_slow = calculate_ema(data, slow)
    macd = ema_fast - ema_slow
    macd_signal = calculate_ema(macd, signal)
    macd_histogram = macd - macd_signal
    return macd, macd_signal, macd_histogram


def calculate_bollinger_bands(data: pd.Series, window: int = 20, std_dev: int = 2) -> Tuple[pd.Series, pd.Series, pd.Series]:
    """计算布林带"""
    middle = calculate_sma(data, window)
    std = data.rolling(window=window).std()
    upper = middle + (std * std_dev)
    lower = middle - (std * std_dev)
    return upper, middle, lower


def calculate_atr(high: pd.Series, low: pd.Series, close: pd.Series, window: int = 14) -> pd.Series:
    """计算平均真实波幅(ATR)"""
    high_low = high - low
    high_close = np.abs(high - close.shift())
    low_close = np.abs(low - close.shift())
    
    ranges = pd.concat([high_low, high_close, low_close], axis=1)
    true_range = ranges.max(axis=1)
    
    atr = true_range.rolling(window=window).mean()
    return atr


def calculate_obv(close: pd.Series, volume: pd.Series) -> pd.Series:
    """计算能量潮指标(OBV)"""
    obv = (np.sign(close.diff()) * volume).cumsum()
    return obv


def calculate_stochastic(high: pd.Series, low: pd.Series, close: pd.Series, k_window: int = 14, d_window: int = 3) -> Tuple[pd.Series, pd.Series]:
    """计算随机指标(Stochastic Oscillator)"""
    lowest_low = low.rolling(window=k_window).min()
    highest_high = high.rolling(window=k_window).max()
    
    k_percent = 100 * ((close - lowest_low) / (highest_high - lowest_low))
    d_percent = k_percent.rolling(window=d_window).mean()
    
    return k_percent, d_percent


def analyze_technical(df: pd.DataFrame) -> Optional[TechnicalIndicators]:
    """
    综合分析技术指标
    参考 stock-analysis 的分析逻辑
    """
    if df is None or len(df) < 50:
        return None
    
    # 确保数据格式正确
    if 'close' in df.columns:
        close = df['close']
        high = df.get('high', close)
        low = df.get('low', close)
    elif 'Close' in df.columns:
        close = df['Close']
        high = df.get('High', close)
        low = df.get('Low', close)
    else:
        return None
    
    volume = df.get('volume', df.get('Volume', pd.Series([0] * len(df))))
    
    current_price = close.iloc[-1]
    
    # 移动平均线
    sma_20 = calculate_sma(close, 20).iloc[-1]
    sma_50 = calculate_sma(close, 50).iloc[-1]
    sma_200 = calculate_sma(close, 200).iloc[-1] if len(close) >= 200 else np.nan
    
    ema_12 = calculate_ema(close, 12).iloc[-1]
    ema_26 = calculate_ema(close, 26).iloc[-1]
    
    # RSI
    rsi_14 = calculate_rsi(close, 14).iloc[-1]
    
    # MACD
    macd, macd_signal, macd_histogram = calculate_macd(close)
    macd_val = macd.iloc[-1]
    macd_signal_val = macd_signal.iloc[-1]
    macd_hist_val = macd_histogram.iloc[-1]
    
    # 布林带
    bb_upper, bb_middle, bb_lower = calculate_bollinger_bands(close)
    bb_upper_val = bb_upper.iloc[-1]
    bb_middle_val = bb_middle.iloc[-1]
    bb_lower_val = bb_lower.iloc[-1]
    
    # 波动率 (20日标准差年化)
    volatility_20d = close.pct_change().rolling(20).std() * np.sqrt(252) * 100
    volatility_20d = volatility_20d.iloc[-1]
    
    # 价格相对于移动平均线的位置
    price_vs_sma20_pct = ((current_price - sma_20) / sma_20) * 100
    price_vs_sma50_pct = ((current_price - sma_50) / sma_50) * 100
    
    # 趋势判断
    trend_signals = []
    if current_price > sma_20:
        trend_signals.append(1)
    else:
        trend_signals.append(-1)
    
    if current_price > sma_50:
        trend_signals.append(1)
    else:
        trend_signals.append(-1)
    
    if not np.isnan(sma_200):
        if current_price > sma_200:
            trend_signals.append(1)
        else:
            trend_signals.append(-1)
    
    trend_score = sum(trend_signals)
    if trend_score >= 2:
        trend = "bullish"
    elif trend_score <= -2:
        trend = "bearish"
    else:
        trend = "neutral"
    
    # 动量判断
    if rsi_14 > 70:
        momentum = "overbought"
    elif rsi_14 < 30:
        momentum = "oversold"
    else:
        momentum = "neutral"
    
    # 综合推荐
    recommendation = generate_recommendation(
        current_price, sma_20, sma_50, rsi_14, macd_val, macd_signal_val, trend
    )
    
    return TechnicalIndicators(
        current_price=round(current_price, 4),
        sma_20=round(sma_20, 4),
        sma_50=round(sma_50, 4),
        sma_200=round(sma_200, 4) if not np.isnan(sma_200) else None,
        ema_12=round(ema_12, 4),
        ema_26=round(ema_26, 4),
        rsi_14=round(rsi_14, 2),
        macd=round(macd_val, 4),
        macd_signal=round(macd_signal_val, 4),
        macd_histogram=round(macd_hist_val, 4),
        bb_upper=round(bb_upper_val, 4),
        bb_middle=round(bb_middle_val, 4),
        bb_lower=round(bb_lower_val, 4),
        volatility_20d=round(volatility_20d, 2),
        price_vs_sma20_pct=round(price_vs_sma20_pct, 2),
        price_vs_sma50_pct=round(price_vs_sma50_pct, 2),
        trend=trend,
        momentum=momentum,
        recommendation=recommendation
    )


def generate_recommendation(price: float, sma20: float, sma50: float, 
                          rsi: float, macd: float, macd_signal: float,
                          trend: str) -> str:
    """
    生成交易建议
    参考 stock-analysis 的评分逻辑
    """
    score = 0
    
    # 价格位置 (相对移动平均线)
    if price > sma20:
        score += 1
    else:
        score -= 1
    
    if price > sma50:
        score += 1
    else:
        score -= 1
    
    # RSI (避免超买/超卖区域)
    if rsi < 30:
        score += 2  # 超卖，买入机会
    elif rsi > 70:
        score -= 2  # 超买，卖出信号
    elif 40 < rsi < 60:
        score += 0.5  # 中性区域
    
    # MACD
    if macd > macd_signal:
        score += 1
    else:
        score -= 1
    
    # 趋势
    if trend == "bullish":
        score += 1
    elif trend == "bearish":
        score -= 1
    
    # 生成建议
    if score >= 2:
        return "BUY"
    elif score <= -2:
        return "SELL"
    else:
        return "HOLD"


def calculate_support_resistance(df: pd.DataFrame, window: int = 20) -> Dict:
    """计算支撑位和阻力位"""
    if 'high' in df.columns:
        high = df['high']
        low = df['low']
        close = df['close']
    elif 'High' in df.columns:
        high = df['High']
        low = df['Low']
        close = df['Close']
    else:
        return {}
    
    # 最近window天的数据
    recent_high = high.tail(window)
    recent_low = low.tail(window)
    
    resistance = recent_high.max()
    support = recent_low.min()
    
    # 枢轴点
    pivot = (recent_high.max() + recent_low.min() + close.iloc[-1]) / 3
    
    return {
        'resistance': round(resistance, 4),
        'support': round(support, 4),
        'pivot': round(pivot, 4),
        'resistance_1': round(2 * pivot - recent_low.min(), 4),
        'support_1': round(2 * pivot - recent_high.max(), 4),
    }


def get_candlestick_patterns(df: pd.DataFrame) -> list:
    """识别常见K线形态"""
    if len(df) < 3:
        return []
    
    patterns = []
    
    if 'open' in df.columns:
        open_price = df['open']
        high = df['high']
        low = df['low']
        close = df['close']
    elif 'Open' in df.columns:
        open_price = df['Open']
        high = df['High']
        low = df['Low']
        close = df['Close']
    else:
        return []
    
    # 获取最近3根K线
    o1, o2, o3 = open_price.iloc[-3], open_price.iloc[-2], open_price.iloc[-1]
    h1, h2, h3 = high.iloc[-3], high.iloc[-2], high.iloc[-1]
    l1, l2, l3 = low.iloc[-3], low.iloc[-2], low.iloc[-1]
    c1, c2, c3 = close.iloc[-3], close.iloc[-2], close.iloc[-1]
    
    # 锤子线 (Hammer)
    body = abs(c3 - o3)
    lower_shadow = min(o3, c3) - l3
    upper_shadow = h3 - max(o3, c3)
    
    if lower_shadow > 2 * body and upper_shadow < body * 0.5 and c3 > o3:
        patterns.append("锤子线 (看涨)")
    
    # 上吊线 (Hanging Man) - 下跌趋势后的锤子线
    if lower_shadow > 2 * body and upper_shadow < body * 0.5 and c2 < c1:
        patterns.append("上吊线 (看跌)")
    
    # 吞没形态 (Engulfing)
    if (c2 < o2 and c3 > o3 and  # 前阴后阳
        c3 > o2 and o3 < c2):     # 后K线吞没前K线
        patterns.append("看涨吞没")
    elif (c2 > o2 and c3 < o3 and  # 前阳后阴
          c3 < o2 and o3 > c2):     # 后K线吞没前K线
        patterns.append("看跌吞没")
    
    # 十字星 (Doji)
    if body < (h3 - l3) * 0.1:
        patterns.append("十字星")
    
    # 启明星 (Morning Star)
    if (c1 > o1 and  # 第一天阳线
        abs(c2 - o2) < abs(c1 - o1) * 0.3 and  # 第二天小实体
        c3 < o3 and c3 < c2):  # 第三天阴线跌破
        patterns.append("黄昏之星 (看跌)")
    
    if (c1 < o1 and  # 第一天阴线
        abs(c2 - o2) < abs(c1 - o1) * 0.3 and  # 第二天小实体
        c3 > o3 and c3 > c2):  # 第三天阳线突破
        patterns.append("启明星 (看涨)")
    
    return patterns


if __name__ == "__main__":
    # 测试技术指标
    import yfinance as yf
    
    print("=== 技术指标测试 ===")
    ticker = yf.Ticker("GC=F")
    hist = ticker.history(period="3mo")
    
    if not hist.empty:
        # 准备数据
        df = pd.DataFrame({
            'open': hist['Open'],
            'high': hist['High'],
            'low': hist['Low'],
            'close': hist['Close'],
            'volume': hist['Volume']
        })
        
        # 分析
        indicators = analyze_technical(df)
        if indicators:
            print(f"\n当前价格: ${indicators.current_price}")
            print(f"SMA20: ${indicators.sma_20}")
            print(f"SMA50: ${indicators.sma_50}")
            print(f"RSI(14): {indicators.rsi_14}")
            print(f"MACD: {indicators.macd}")
            print(f"趋势: {indicators.trend}")
            print(f"动量: {indicators.momentum}")
            print(f"建议: {indicators.recommendation}")
            
            # 支撑阻力
            sr = calculate_support_resistance(df)
            print(f"\n支撑位: ${sr.get('support')}")
            print(f"阻力位: ${sr.get('resistance')}")
            
            # K线形态
            patterns = get_candlestick_patterns(df)
            if patterns:
                print(f"\nK线形态: {', '.join(patterns)}")
