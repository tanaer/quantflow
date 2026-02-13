"""
QuantFlow 价格错配检测引擎 - 相对价值分析器

通过比较同类公司的估值指标来发现被低估或高估的股票
"""

import logging
from typing import List, Dict, Optional
from datetime import datetime

from app.analysis.base import BaseAnalyzer, AnalyzerConfig
from app.analysis.models import (
    Signal,
    SignalType,
    SignalDirection,
    Stock,
    IndustryBenchmark,
)


logger = logging.getLogger(__name__)


class RelativeValueAnalyzer(BaseAnalyzer):
    """相对价值分析器
    
    通过比较同类公司的估值指标来发现被低估或高估的股票
    
    分析维度：
    1. 行业均值比较：将目标公司与所属行业均值进行比较
    2. 历史区间比较：将当前估值与历史估值区间进行比较
    3. 成长性调整比较：考虑成长因素后的估值比较
    """
    
    name = "relative_value"
    description = "相对价值分析 - 比较同类公司估值"
    signal_type = SignalType.RELATIVE_VALUE
    
    def _initialize(self) -> None:
        """初始化分析器"""
        # 估值阈值配置
        self.pe_threshold = self.config.parameters.get("pe_threshold", 0.7)  # PE低于行业均值30%触发
        self.pb_threshold = self.config.parameters.get("pb_threshold", 0.8)    # PB低于行业均值20%触发
        self.ps_threshold = self.config.parameters.get("ps_threshold", 0.7)    # PS低于行业均值30%触发
        self.ev_ebitda_threshold = self.config.parameters.get("ev_ebitda_threshold", 0.8)
        
        # 历史区间配置
        self.history_percentile_low = self.config.parameters.get("history_percentile_low", 20)  # 历史低位
        self.history_percentile_high = self.config.parameters.get("history_percentile_high", 80)  # 历史高位
        
        # 成长性调整
        self.growth_discount = self.config.parameters.get("growth_discount", 0.9)  # 成长股折价系数
    
    async def analyze(self, stocks: List[Stock]) -> List[Signal]:
        """执行相对价值分析
        
        Args:
            stocks: 待分析的股票列表
            
        Returns:
            信号列表
        """
        signals = []
        
        # 预处理
        stocks = await self.pre_analyze(stocks)
        
        # 按行业分组
        industry_stocks: Dict[str, List[Stock]] = {}
        for stock in stocks:
            if stock.industry:
                if stock.industry not in industry_stocks:
                    industry_stocks[stock.industry] = []
                industry_stocks[stock.industry].append(stock)
        
        logger.info(f"相对价值分析: 共 {len(industry_stocks)} 个行业")
        
        # 分析每个行业
        for industry, industry_stocks_list in industry_stocks.items():
            # 获取行业基准
            benchmark = self.get_benchmark(industry)
            
            if not benchmark:
                logger.warning(f"无行业基准数据: {industry}")
                continue
            
            # 分析行业内每只股票
            for stock in industry_stocks_list:
                stock_signals = await self._analyze_stock(stock, benchmark)
                signals.extend(stock_signals)
        
        # 后处理
        signals = await self.post_analyze(signals)
        
        return signals
    
    async def _analyze_stock(
        self,
        stock: Stock,
        benchmark: IndustryBenchmark
    ) -> List[Signal]:
        """分析单只股票
        
        Args:
            stock: 股票对象
            benchmark: 行业基准
            
        Returns:
            信号列表
        """
        signals = []
        
        # 1. PE 分析
        if stock.pe_ratio and benchmark.avg_pe and benchmark.avg_pe > 0:
            pe_ratio_to_industry = stock.pe_ratio / benchmark.avg_pe
            
            if pe_ratio_to_industry < self.pe_threshold:
                # 被低估
                discount = 1 - pe_ratio_to_industry
                confidence = min(1.0, discount * 2)  # 折价越大置信度越高
                
                signal = self.create_signal(
                    stock=stock,
                    direction=SignalDirection.BULLISH,
                    confidence=confidence,
                    title=f"{stock.symbol} - PE估值偏低",
                    description=f"当前PE ({stock.pe_ratio:.2f}) 低于行业均值 ({benchmark.avg_pe:.2f}) {discount*100:.1f}%",
                    reason=f"PE相对价值: {pe_ratio_to_industry:.2f} (行业: {benchmark.avg_pe:.2f})",
                    current_value=stock.pe_ratio,
                    target_value=benchmark.avg_pe * self.pe_threshold,
                    discount=discount,
                )
                signals.append(signal)
            
            elif pe_ratio_to_industry > 1.5:
                # 被高估
                premium = pe_ratio_to_industry - 1
                confidence = min(1.0, premium * 1.5)
                
                signal = self.create_signal(
                    stock=stock,
                    direction=SignalDirection.BEARISH,
                    confidence=confidence,
                    title=f"{stock.symbol} - PE估值偏高",
                    description=f"当前PE ({stock.pe_ratio:.2f}) 高于行业均值 ({benchmark.avg_pe:.2f}) {premium*100:.1f}%",
                    reason=f"PE相对价值: {pe_ratio_to_industry:.2f} (行业: {benchmark.avg_pe:.2f})",
                    current_value=stock.pe_ratio,
                    target_value=benchmark.avg_pe,
                    premium=premium,
                )
                signals.append(signal)
        
        # 2. PB 分析
        if stock.pb_ratio and benchmark.avg_pb and benchmark.avg_pb > 0:
            pb_ratio_to_industry = stock.pb_ratio / benchmark.avg_pb
            
            if pb_ratio_to_industry < self.pb_threshold:
                # 被低估
                discount = 1 - pb_ratio_to_industry
                confidence = min(1.0, discount * 2)
                
                signal = self.create_signal(
                    stock=stock,
                    direction=SignalDirection.BULLISH,
                    confidence=confidence,
                    title=f"{stock.symbol} - PB估值偏低",
                    description=f"当前PB ({stock.pb_ratio:.2f}) 低于行业均值 ({benchmark.avg_pb:.2f}) {discount*100:.1f}%",
                    reason=f"PB相对价值: {pb_ratio_to_industry:.2f} (行业: {benchmark.avg_pb:.2f})",
                    current_value=stock.pb_ratio,
                    target_value=benchmark.avg_pb * self.pb_threshold,
                    discount=discount,
                )
                signals.append(signal)
        
        # 3. PS 分析
        if stock.ps_ratio and benchmark.avg_ps and benchmark.avg_ps > 0:
            ps_ratio_to_industry = stock.ps_ratio / benchmark.avg_ps
            
            if ps_ratio_to_industry < self.ps_threshold:
                # 被低估
                discount = 1 - ps_ratio_to_industry
                confidence = min(1.0, discount * 2)
                
                signal = self.create_signal(
                    stock=stock,
                    direction=SignalDirection.BULLISH,
                    confidence=confidence,
                    title=f"{stock.symbol} - PS估值偏低",
                    description=f"当前PS ({stock.ps_ratio:.2f}) 低于行业均值 ({benchmark.avg_ps:.2f}) {discount*100:.1f}%",
                    reason=f"PS相对价值: {ps_ratio_to_industry:.2f} (行业: {benchmark.avg_ps:.2f})",
                    current_value=stock.ps_ratio,
                    target_value=benchmark.avg_ps * self.ps_threshold,
                    discount=discount,
                )
                signals.append(signal)
        
        # 4. EV/EBITDA 分析
        if stock.ev_ebitda and benchmark.avg_ev_ebitda and benchmark.avg_ev_ebitda > 0:
            ev_ebitda_ratio = stock.ev_ebitda / benchmark.avg_ev_ebitda
            
            if ev_ebitda_ratio < self.ev_ebitda_threshold:
                # 被低估
                discount = 1 - ev_ebitda_ratio
                confidence = min(1.0, discount * 2)
                
                signal = self.create_signal(
                    stock=stock,
                    direction=SignalDirection.BULLISH,
                    confidence=confidence,
                    title=f"{stock.symbol} - EV/EBITDA估值偏低",
                    description=f"当前EV/EBITDA ({stock.ev_ebitda:.2f}) 低于行业均值 ({benchmark.avg_ev_ebitda:.2f}) {discount*100:.1f}%",
                    reason=f"EV/EBITDA相对价值: {ev_ebitda_ratio:.2f}",
                    current_value=stock.ev_ebitda,
                    target_value=benchmark.avg_ev_ebitda * self.ev_ebitda_threshold,
                    discount=discount,
                )
                signals.append(signal)
        
        return signals


class PEGAnalyzer(BaseAnalyzer):
    """PEG 分析器
    
    通过比较 PE 和盈利增长率来发现被低估或高估的股票
    
    PEG = PE / Earnings Growth Rate
    PEG < 1: 被低估
    PEG > 2: 被高估
    """
    
    name = "peg"
    description = "PEG分析 - 市盈率相对盈利增长比率"
    signal_type = SignalType.RELATIVE_VALUE
    
    def _initialize(self) -> None:
        self.peg_undervalued = self.config.parameters.get("peg_undervalued", 1.0)
        self.peg_overvalued = self.config.parameters.get("peg_overvalued", 2.0)
    
    async def analyze(self, stocks: List[Stock]) -> List[Signal]:
        """执行 PEG 分析
        
        Args:
            stocks: 待分析的股票列表
            
        Returns:
            信号列表
        """
        signals = []
        
        # 预处理
        stocks = await self.pre_analyze(stocks)
        
        for stock in stocks:
            # 需要 PE 和增长率数据
            if not stock.pe_ratio or stock.pe_ratio <= 0:
                continue
            
            # 从 metadata 获取增长率
            growth_rate = stock.metadata.get("earnings_growth_rate")
            
            if not growth_rate or growth_rate <= 0:
                continue
            
            peg = stock.pe_ratio / growth_rate
            
            if peg < self.peg_undervalued:
# 被低估
                discount = 1 - (peg / self.peg_undervalued)
                confidence = min(1.0, discount * 2 + 0.3)
                
                signal = self.create_signal(
                    stock=stock,
                    direction=SignalDirection.BULLISH,
                    confidence=confidence,
                    title=f"{stock.symbol} - PEG偏低",
                    description=f"PEG ({peg:.2f}) < {self.peg_undervalued}，可能被低估",
                    reason=f"PEG = {peg:.2f} (PE: {stock.pe_ratio:.2f}, Growth: {growth_rate*100:.1f}%)",
                    current_value=peg,
                    target_value=self.peg_undervalued,
                    discount=discount,
                )
                signals.append(signal)
            
            elif peg > self.peg_overvalued:
                # 被高估
                premium = (peg - self.peg_overvalued) / self.peg_overvalued
                confidence = min(1.0, premium * 1.5 + 0.3)
                
                signal = self.create_signal(
                    stock=stock,
                    direction=SignalDirection.BEARISH,
                    confidence=confidence,
                    title=f"{stock.symbol} - PEG偏高",
                    description=f"PEG ({peg:.2f}) > {self.peg_overvalued}，可能被高估",
                    reason=f"PEG = {peg:.2f} (PE: {stock.pe_ratio:.2f}, Growth: {growth_rate*100:.1f}%)",
                    current_value=peg,
                    target_value=self.peg_overvalued,
                    premium=premium,
                )
                signals.append(signal)
        
        # 后处理
        signals = await self.post_analyze(signals)
        
        return signals


class DividendYieldAnalyzer(BaseAnalyzer):
    """股息率分析器
    
    通过比较股息率与行业均值和市场均值来发现高股息机会
    """
    
    name = "dividend_yield"
    description = "股息率分析 - 高股息股票筛选"
    signal_type = SignalType.RELATIVE_VALUE
    
    def _initialize(self) -> None:
        self.min_yield = self.config.parameters.get("min_yield", 0.03)  # 最小股息率 3%
        self.market_avg_yield = self.config.parameters.get("market_avg_yield", 0.02)  # 市场平均股息率
    
    async def analyze(self, stocks: List[Stock]) -> List[Signal]:
        """执行股息率分析
        
        Args:
            stocks: 待分析的股票列表
            
        Returns:
            信号列表
        """
        signals = []
        
        # 预处理
        stocks = await self.pre_analyze(stocks)
        
        for stock in stocks:
            if not stock.dividend_yield or stock.dividend_yield <= 0:
                continue
            
            # 高股息信号
            if stock.dividend_yield > self.min_yield:
                # 置信度基于超过阈值的程度
                excess = stock.dividend_yield - self.min_yield
                confidence = min(1.0, 0.5 + excess * 10)
                
                signal = self.create_signal(
                    stock=stock,
                    direction=SignalDirection.BULLISH,
                    confidence=confidence,
                    title=f"{stock.symbol} - 高股息",
                    description=f"股息率 ({stock.dividend_yield*100:.2f}%) 高于设定阈值 ({self.min_yield*100:.1f}%)",
                    reason=f"高股息率提供安全边际",
                    current_value=stock.dividend_yield,
                    target_value=self.min_yield,
                )
                signals.append(signal)
        
        # 后处理
        signals = await self.post_analyze(signals)
        
        return signals
