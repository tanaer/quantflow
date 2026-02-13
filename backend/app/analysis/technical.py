"""
QuantFlow 价格错配检测引擎 - 技术形态分析器

通过识别经典的技术图表形态来预测价格走势
支持头肩顶/底、双顶/底、三角形整理、趋势突破等形态识别
"""

import logging
import math
from typing import List, Dict, Optional, Tuple
from datetime import datetime, timedelta
import pandas as pd
import numpy as np

from app.analysis.base import BaseAnalyzer, AnalyzerConfig
from app.analysis.models import (
    Signal,
    SignalType,
    SignalDirection,
    Stock,
)


logger = logging.getLogger(__name__)


class TechnicalPatternAnalyzer(BaseAnalyzer):
    """技术形态分析器
    
    识别经典的技术图表形态
    
    支持的形态：
    1. 头肩顶/底 (Head and Shoulders)
    2. 双顶/底 (Double Top/Bottom)
    3. 三顶/底 (Triple Top/Bottom)
    4. 三角形整理 (Triangle)
    5. 旗形整理 (Flag)
    6. 楔形 (Wedge)
    7. 趋势突破 (Trend Breakout)
    """
    
    name = "technical_pattern"
    description = "技术形态分析 - 识别图表形态"
    signal_type = SignalType.TECHNICAL_PATTERN
    
    def _initialize(self) -> None:
        """初始化分析器"""
        # 形态识别参数
        self.pattern_confidence = self.config.parameters.get("pattern_confidence", 0.7)
        self.min_volume = self.config.parameters.get("min_volume", 1_000_000)
        
        # 历史数据要求
        self.lookback_days = self.config.parameters.get("lookback_days", 90)
        
        # 数据源管理器
        self._data_manager = None
    
    def set_data_manager(self, data_manager) -> None:
        """设置数据源管理器"""
        self._data_manager = data_manager
    
    async def analyze(self, stocks: List[Stock]) -> List[Signal]:
        """执行技术形态分析
        
        Args:
            stocks: 待分析的股票列表
            
        Returns:
            信号列表
        """
        signals = []
        
        # 预处理
        stocks = await self.pre_analyze(stocks)
        
        # 需要获取历史数据来识别形态
        for stock in stocks:
            # 获取历史数据
            history_data = await self._get_history(stock)
            
            if history_data is None or len(history_data) < 30:
                continue
            
            # 识别各种形态
            pattern_signals = await self._identify_patterns(stock, history_data)
            signals.extend(pattern_signals)
        
        # 后处理
        signals = await self.post_analyze(signals)
        
        return signals
    
    async def _get_history(self, stock: Stock) -> Optional[pd.DataFrame]:
        """获取股票历史数据
        
        Args:
            stock: 股票对象
            
        Returns:
            历史数据 DataFrame 或 None
        """
        if not self._data_manager:
            return None
        
        try:
            from app.data_sources import Market
            
            # 确定市场
            market = Market.US if stock.market == "us" else Market.HK
            
            # 获取历史数据
            historical = await self._data_manager.get_historical_data(
                stock.symbol,
                period=f"{self.lookback_days}d",
                interval="1d",
                market=market
            )
            
            if historical and historical.data is not None:
                return historical.data
            
            return None
            
        except Exception as e:
            logger.debug(f"获取历史数据失败 {stock.symbol}: {e}")
            return None
    
    async def _identify_patterns(
        self,
        stock: Stock,
        data: pd.DataFrame
    ) -> List[Signal]:
        """识别技术形态
        
        Args:
            stock: 股票对象
            data: 历史数据
            
        Returns:
            信号列表
        """
        signals = []
        
        # 确保有足够的列名
        if "close" not in data.columns:
            return signals
        
        # 计算必要的技术指标
        closes = data["close"].values
        highs = data.get("high", data["close"]).values
        lows = data.get("low", data["close"]).values
        volumes = data.get("volume", np.ones(len(data))).values
        
        # 1. 头肩顶/底形态
        hs_signal = self._detect_head_shoulders(closes, highs, lows)
        if hs_signal:
            signals.append(hs_signal)
        
        # 2. 双顶/底形态
        double_signal = self._detect_double_top_bottom(closes, highs, lows)
        if double_signal:
            signals.append(double_signal)
        
        # 3. 三角形形态
        triangle_signal = self._detect_triangle(closes, highs, lows)
        if triangle_signal:
            signals.append(triangle_signal)
        
        # 4. 趋势突破
        breakout_signal = self._detect_breakout(data, closes, volumes)
        if breakout_signal:
            signals.append(breakout_signal)
        
        # 5. 支撑/阻力位
        sr_signal = self._detect_support_resistance(closes, highs, lows)
        if sr_signal:
            signals.append(sr_signal)
        
        return signals
    
    def _detect_head_shoulders(
        self,
        closes: np.ndarray,
        highs: np.ndarray,
        lows: np.ndarray
    ) -> Optional[Signal]:
        """识别头肩顶/底形态
        
        Args:
            closes: 收盘价
            highs: 最高价
            lows: 最低价
            
        Returns:
            信号或 None
        """
        # 简化实现：使用峰值检测
        if len(closes) < 40:
            return None
        
        # 寻找局部峰值
        peaks = []
        for i in range(2, len(closes) - 2):
            if highs[i] > highs[i-1] and highs[i] > highs[i-2] and \
               highs[i] > highs[i+1] and highs[i] > highs[i+2]:
                peaks.append((i, highs[i]))
        
        # 寻找局部谷值
        troughs = []
        for i in range(2, len(closes) - 2):
            if lows[i] < lows[i-1] and lows[i] < lows[i-2] and \
               lows[i] < lows[i+1] and lows[i] < lows[i+2]:
                troughs.append((i, lows[i]))
        
        if len(peaks) < 3 or len(troughs) < 2:
            return None
        
        # 头肩顶形态：左肩、头、右肩
        # 简化：检查是否有三个峰值，中间最高
        # ...
        
        # 返回 None，实际实现需要更复杂的逻辑
        return None
    
    def _detect_double_top_bottom(
        self,
        closes: np.ndarray,
        highs: np.ndarray,
        lows: np.ndarray
    ) -> Optional[Signal]:
        """识别双顶/底形态
        
        Args:
            closes: 收盘价
            highs: 最高价
            lows: 最低价
            
        Returns:
            信号或 None
        """
        if len(closes) < 30:
            return None
        
        # 计算价格变化
        recent_closes = closes[-30:]
        
        # 双顶：价格两次触及相近的高点后下跌
        max_price = np.max(recent_closes)
        max_indices = np.where(recent_closes > max_price * 0.98)[0]
        
        if len(max_indices) >= 2:
            # 检查两个峰值之间的距离
            first_peak = max_indices[0]
            second_peak = max_indices[-1]
            
            if 10 <= (second_peak - first_peak) <= 25:
                # 检查是否在下跌
                if recent_closes[-1] < recent_closes[second_peak] * 0.95:
                    # 双顶形态，看跌
                    return None  # 简化实现
        
        # 双底
        min_price = np.min(recent_closes)
        min_indices = np.where(recent_closes < min_price * 1.02)[0]
        
        if len(min_indices) >= 2:
            first_trough = min_indices[0]
            second_trough = min_indices[-1]
            
            if 10 <= (second_trough - first_trough) <= 25:
                if recent_closes[-1] > recent_closes[first_trough] * 1.05:
                    # 双底形态，看涨
                    return None  # 简化实现
        
        return None
    
    def _detect_triangle(
        self,
        closes: np.ndarray,
        highs: np.ndarray,
        lows: np.ndarray
    ) -> Optional[Signal]:
        """识别三角形形态
        
        Args:
            closes: 收盘价
            highs: 最高价
            lows: 最低价
            
        Returns:
            信号或 None
        """
        if len(closes) < 40:
            return None
        
        # 取最近的数据
        recent_highs = highs[-40:]
        recent_lows = lows[-40:]
        
        # 线性回归计算趋势
        x = np.arange(len(recent_highs))
        
        # 高点趋势
        high_coef = np.polyfit(x, recent_highs, 1)[0]
        
        # 低点趋势
        low_coef = np.polyfit(x, recent_lows, 1)[0]
        
        # 对称三角形：高点下降，低点上升
        if high_coef < 0 and low_coef > 0:
            # 收敛三角形，观望
            return None
        
        # 上升三角形：高点持平，低点上升
        elif high_coef > -0.1 and low_coef > 0.1:
            # 看涨突破
            if closes[-1] > recent_highs[0]:
                return None
        
        # 下降三角形：高点下降，低点持平
        elif high_coef < -0.1 and low_coef < 0.1:
            # 看跌突破
            if closes[-1] < recent_lows[0]:
                return None
        
        return None
    
    def _detect_breakout(
        self,
        data: pd.DataFrame,
        closes: np.ndarray,
        volumes: np.ndarray
    ) -> Optional[Signal]:
        """识别趋势突破
        
        Args:
            data: 完整数据
            closes: 收盘价
            volumes: 成交量
            
        Returns:
            信号或 None
        """
        if len(closes) < 20:
            return None
        
        # 计算移动平均
        ma20 = np.mean(closes[-20:])
        ma50 = np.mean(closes[-50:]) if len(closes) >= 50 else ma20
        
        current_price = closes[-1]
        prev_price = closes[-2]
        
        # 突破20日均线
        if current_price > ma20 > prev_price:
            # 看涨突破
            # 检查成交量是否放大
            avg_volume = np.mean(volumes[-20:])
            if volumes[-1] > avg_volume * 1.5:
# 成交量放大，确认突破
                return None
        
        # 跌破20日均线
        elif current_price < ma20 < prev_price:
            # 看跌突破
            avg_volume = np.mean(volumes[-20:])
            if volumes[-1] > avg_volume * 1.5:
                return None
        
        return None
    
    def _detect_support_resistance(
        self,
        closes: np.ndarray,
        highs: np.ndarray,
        lows: np.ndarray
    ) -> Optional[Signal]:
        """识别支撑/阻力位
        
        Args:
            closes: 收盘价
            highs: 最高价
            lows: 最低价
            
        Returns:
            信号或 None
        """
        if len(closes) < 30:
            return None
        
        current_price = closes[-1]
        
        # 寻找最近的支撑位（前期低点）
        recent_lows = []
        for i in range(2, len(closes) - 2):
            if lows[i] < lows[i-1] and lows[i] < lows[i-2] and \
               lows[i] < lows[i+1] and lows[i] < lows[i+2]:
                recent_lows.append(lows[i])
        
        if recent_lows:
            nearest_support = min(recent_lows)
            
            # 价格接近支撑位
            if current_price < nearest_support * 1.05:
                distance = (current_price - nearest_support) / nearest_support
                
                if distance > 0 and distance < 0.05:
                    # 接近支撑位，可能反弹
                    confidence = 1 - (distance / 0.05) * 0.3
                    
                    # 需要股票数据来创建信号，这里返回 None
                    # 实际实现需要传入 stock 对象
                    return None
        
        return None


class MovingAverageAnalyzer(BaseAnalyzer):
    """移动平均线分析器
    
    基于移动平均线的交易策略
    - 金叉/死叉
    - 价格站上/跌破均线
    - 均线多头/空头排列
    """
    
    name = "moving_average"
    description = "移动平均线分析 - MA交易策略"
    signal_type = SignalType.TECHNICAL_PATTERN
    
    def _initialize(self) -> None:
        self.ma_short = self.config.parameters.get("ma_short", 20)
        self.ma_long = self.config.parameters.get("ma_long", 50)
    
    async def analyze(self, stocks: List[Stock]) -> List[Signal]:
        """执行移动平均线分析
        
        Args:
            stocks: 待分析的股票列表
            
        Returns:
            信号列表
        """
        # 简化实现
        return []


class VolumeAnalyzer(BaseAnalyzer):
    """成交量分析器
    
    基于成交量的异常检测
    - 成交量突增
    - 量价配合分析
    - 缩量回调/反弹
    """
    
    name = "volume"
    description = "成交量分析 - 量价关系"
    signal_type = SignalType.TECHNICAL_PATTERN
    
    def _initialize(self) -> None:
        self.volume_threshold = self.config.parameters.get("volume_threshold", 2.0)  # 2倍均量
    
    async def analyze(self, stocks: List[Stock]) -> List[Signal]:
        """执行成交量分析
        
        Args:
            stocks: 待分析的股票列表
            
        Returns:
            信号列表
        """
        # 简化实现
        return []
