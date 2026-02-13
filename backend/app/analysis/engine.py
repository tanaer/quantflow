"""
QuantFlow 价格错配检测引擎 - 检测引擎核心

协调各个分析器，执行全量扫描，生成投资信号
"""

import asyncio
import logging
import time
from typing import Dict, List, Optional, Any, Set
from datetime import datetime, timedelta
from dataclasses import dataclass, field
import pandas as pd

from app.analysis.base import BaseAnalyzer, AnalyzerConfig
from app.analysis.models import (
    Signal,
    SignalType,
    SignalDirection,
    SignalConfidence,
    Stock,
    IndustryBenchmark,
    AnalysisResult,
)
from app.data_sources import DataSourceManager, Market


logger = logging.getLogger(__name__)


@dataclass
class EngineConfig:
    """检测引擎配置"""
    # 分析器配置
    analyzers: Dict[str, Dict] = field(default_factory=dict)
    
    # 扫描配置
    scan_interval: int = 300  # 扫描间隔（秒）
    max_stocks_per_scan: int = 500  # 每次扫描的最大股票数
    
    # 信号配置
    min_confidence: float = 0.5  # 最小置信度
    max_signals: int = 100  # 最大信号数
    
    # 股票池配置
    watchlist: List[str] = field(default_factory=list)  # 自选股列表
    industries: List[str] = field(default_factory=list)  # 关注的行业
    markets: List[str] = field(default_factory=list)   # 关注的市场
    
    # 缓存配置
    cache_ttl: int = 3600  # 缓存有效期（秒）


class MismatchDetectionEngine:
    """价格错配检测引擎
    
    核心功能：
    - 协调多个分析器并行执行
    - 信号聚合、去重、排序
    - 定时扫描和实时检测
    - 缓存管理
    """
    
    def __init__(
        self,
        data_manager: DataSourceManager,
        config: Optional[EngineConfig] = None
    ):
        """初始化检测引擎
        
        Args:
            data_manager: 数据源管理器
            config: 引擎配置
        """
        self.data_manager = data_manager
        self.config = config or EngineConfig()
        
        # 分析器
        self._analyzers: Dict[str, BaseAnalyzer] = {}
        
        # 信号缓存
        self._signals: List[Signal] = []
        self._signal_cache_time: Optional[datetime] = None
        
        # 行业基准数据
        self._benchmarks: Dict[str, IndustryBenchmark] = {}
        
        # 股票池
        self._stock_pool: List[Stock] = []
        
        # 扫描任务
        self._scan_task: Optional[asyncio.Task] = None
        self._is_running: bool = False
        
        # 初始化分析器
        self._initialize_analyzers()
    
    def _initialize_analyzers(self) -> None:
        """初始化所有分析器"""
        from app.analysis.relative_value import RelativeValueAnalyzer, PEGAnalyzer, DividendYieldAnalyzer
        from app.analysis.cross_market import CrossMarketArbitrageAnalyzer, ADRPremiumAnalyzer
        from app.analysis.technical import TechnicalPatternAnalyzer, MovingAverageAnalyzer, VolumeAnalyzer
        
        # 相对价值分析器
        if self.config.analyzers.get("relative_value", {}).get("enabled", True):
            config = AnalyzerConfig.from_dict(
                self.config.analyzers.get("relative_value", {})
            )
            self.register_analyzer(RelativeValueAnalyzer(config))
        
        # PEG 分析器
        if self.config.analyzers.get("peg", {}).get("enabled", True):
            config = AnalyzerConfig.from_dict(
                self.config.analyzers.get("peg", {})
            )
            self.register_analyzer(PEGAnalyzer(config))
        
        # 股息率分析器
        if self.config.analyzers.get("dividend_yield", {}).get("enabled", True):
            config = AnalyzerConfig.from_dict(
                self.config.analyzers.get("dividend_yield", {})
            )
            self.register_analyzer(DividendYieldAnalyzer(config))
        
        # 跨市场套利分析器
        if self.config.analyzers.get("cross_market", {}).get("enabled", True):
            config = AnalyzerConfig.from_dict(
                self.config.analyzers.get("cross_market", {})
            )
            cross_analyzer = CrossMarketArbitrageAnalyzer(config)
            cross_analyzer.set_data_manager(self.data_manager)
            self.register_analyzer(cross_analyzer)
        
        # ADR 溢价分析器
        if self.config.analyzers.get("adr_premium", {}).get("enabled", True):
            config = AnalyzerConfig.from_dict(
                self.config.analyzers.get("adr_premium", {})
            )
            self.register_analyzer(ADRPremiumAnalyzer(config))
        
        # 技术形态分析器
        if self.config.analyzers.get("technical_pattern", {}).get("enabled", True):
            config = AnalyzerConfig.from_dict(
                self.config.analyzers.get("technical_pattern", {})
            )
            tech_analyzer = TechnicalPatternAnalyzer(config)
            tech_analyzer.set_data_manager(self.data_manager)
            self.register_analyzer(tech_analyzer)
        
        # 移动平均分析器
        if self.config.analyzers.get("moving_average", {}).get("enabled", True):
            config = AnalyzerConfig.from_dict(
                self.config.analyzers.get("moving_average", {})
            )
            self.register_analyzer(MovingAverageAnalyzer(config))
        
        # 成交量分析器
        if self.config.analyzers.get("volume", {}).get("enabled", True):
            config = AnalyzerConfig.from_dict(
                self.config.analyzers.get("volume", {})
            )
            self.register_analyzer(VolumeAnalyzer(config))
        
        logger.info(f"已初始化 {len(self._analyzers)} 个分析器")
    
    def register_analyzer(self, analyzer: BaseAnalyzer) -> None:
        """注册分析器
        
        Args:
            analyzer: 分析器实例
        """
        self._analyzers[analyzer.name] = analyzer
        logger.info(f"已注册分析器: {analyzer.name}")
    
    def unregister_analyzer(self, name: str) -> None:
        """注销分析器
        
        Args:
            analyzer_name: 分析器名称
        """
        if name in self._analyzers:
            del self._analyzers[name]
            logger.info(f"已注销分析器: {name}")
    
    def get_analyzer(self, name: str) -> Optional[BaseAnalyzer]:
        """获取分析器
        
        Args:
            analyzer_name: 分析器名称
            
        Returns:
            分析器实例或 None
        """
        return self._analyzers.get(name)
    
    def set_benchmarks(self, benchmarks: Dict[str, IndustryBenchmark]) -> None:
        """设置行业基准数据
        
        Args:
            benchmarks: 行业基准数据字典
        """
        self._benchmarks = benchmarks
        
        # 传递给所有分析器
        for analyzer in self._analyzers.values():
            analyzer.set_benchmarks(benchmarks)
        
        logger.info(f"已设置 {len(benchmarks)} 个行业基准")
    
    async def update_stock_pool(self) -> None:
        """更新股票池
        
        从数据源获取股票列表
        """
        stocks = []
        
        # 如果有自选股列表，优先使用
        if self.config.watchlist:
            symbols = self.config.watchlist[:self.config.max_stocks_per_scan]
            
            # 批量获取报价
            for market in ["us", "hk"]:
                market_symbols = [s for s in symbols if self._get_market(s) == market]
                
                try:
                    quotes = await self.data_manager.get_multiple_quotes(
                        market_symbols,
                        Market.US if market == "us" else Market.HK
                    )
                    
                    for symbol, quote in quotes.items():
                        stock = self._quote_to_stock(quote)
                        if stock:
                            stocks.append(stock)
                            
                except Exception as e:
                    logger.error(f"批量获取股票数据失败 ({market}): {e}")
        
        self._stock_pool = stocks
        logger.info(f"股票池已更新: {len(stocks)} 只股票")
    
    def _get_market(self, symbol: str) -> str:
        """判断股票市场"""
        # 简单判断：6位数字是港股，其他是美股
        if symbol.isdigit() and len(symbol) == 5:
            return "hk"
        return "us"
    
    def _quote_to_stock(self, quote) -> Optional[Stock]:
        """将报价转换为股票对象"""
        try:
            from app.data_sources import QuoteData
            
            if not isinstance(quote, QuoteData):
                return None
            
            stock = Stock(
                symbol=quote.symbol,
                market=quote.market.value if hasattr(quote.market, 'value') else str(quote.market),
                current_price=quote.close or 0,
                open_price=quote.open or 0,
                high_price=quote.high or 0,
                low_price=quote.low or 0,
                previous_close=quote.previous_close or 0,
                volume=quote.volume or 0,
                avg_volume=quote.avg_volume or 0,
                market_cap=quote.market_cap or 0,
                pe_ratio=quote.pe_ratio,
                pb_ratio=None,
                ps_ratio=None,
                dividend_yield=quote.dividend_yield,
                timestamp=quote.timestamp,
            )
            
            return stock
            
        except Exception as e:
            logger.error(f"转换报价失败: {e}")
            return None
    
    async def run_full_scan(self) -> List[Signal]:
        """执行全量扫描
        
        Returns:
            信号列表
        """
        logger.info("开始执行全量扫描...")
        start_time = time.time()
        
        # 更新股票池
        await self.update_stock_pool()
        
        if not self._stock_pool:
            logger.warning("股票池为空，跳过扫描")
            return []
        
        # 并行运行所有分析器
        tasks = []
        for name, analyzer in self._analyzers.items():
            if analyzer.is_enabled:
                tasks.append(self._run_analyzer(analyzer, self._stock_pool))
        
        # 等待所有分析器完成
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # 收集所有信号
        all_signals = []
        for result in results:
            if isinstance(result, Exception):
                logger.error(f"分析器执行出错: {result}")
                continue
            
            if isinstance(result, list):
                all_signals.extend(result)
        
        # 信号聚合
        aggregated_signals = self._aggregate_signals(all_signals)
        
        # 过滤和排序
        final_signals = self._filter_and_sort_signals(aggregated_signals)
        
        # 更新缓存
        self._signals = final_signals
        self._signal_cache_time = datetime.now()
        
        execution_time = time.time() - start_time
        logger.info(f"全量扫描完成: {len(final_signals)} 个信号, 耗时 {execution_time:.2f} 秒")
        
        return final_signals
    
    async def _run_analyzer(
        self,
        analyzer: BaseAnalyzer,
        stocks: List[Stock]
    ) -> List[Signal]:
        """运行单个分析器
        
        Args:
            analyzer: 分析器实例
            stocks: 股票列表
            
        Returns:
            信号列表
        """
        try:
            logger.info(f"运行分析器: {analyzer.name}")
            signals = await analyzer.analyze(stocks)
            logger.info(f"分析器 {analyzer.name}: 生成 {len(signals)} 个信号")
            return signals
            
        except Exception as e:
            logger.error(f"分析器 {analyzer.name} 执行失败: {e}")
            return []
    
    def _aggregate_signals(self, signals: List[Signal]) -> List[Signal]:
        """聚合信号
        
        - 合并同一股票的多条信号
        - 计算综合置信度
        
        Args:
            signals: 原始信号列表
            
        Returns:
            聚合后的信号列表
        """
        # 按股票分组
        stock_signals: Dict[str, List[Signal]] = {}
        
        for signal in signals:
            key = f"{signal.symbol}_{signal.market}"
            if key not in stock_signals:
                stock_signals[key] = []
            stock_signals[key].append(signal)
        
        # 聚合每只股票的信号
        aggregated = []
        
        for key, stock_signals_list in stock_signals.items():
            if len(stock_signals_list) == 1:
                aggregated.append(stock_signals_list[0])
                continue
            
            # 多个信号，计算综合置信度
            signals_by_type: Dict[SignalType, List[Signal]] = {}
            for s in stock_signals_list:
                if s.signal_type not in signals_by_type:
                    signals_by_type[s.signal_type] = []
                signals_by_type[s.signal_type].append(s)
            
            # 每种类型取置信度最高的信号
            for signal_type, type_signals in signals_by_type.items():
                best_signal = max(type_signals, key=lambda s: s.confidence)
                aggregated.append(best_signal)
        
        return aggregated
    
    def _filter_and_sort_signals(self, signals: List[Signal]) -> List[Signal]:
        """过滤和排序信号
        
        Args:
            signals: 信号列表
            
        Returns:
            过滤和排序后的信号列表
        """
        # 过滤低置信度信号
        filtered = [
            s for s in signals
            if s.confidence >= self.config.min_confidence
        ]
        
        # 排序
        filtered.sort(key=lambda s: (
            s.confidence,
            s.risk_level.value if s.risk_level else "medium",
            s.timestamp
        ), reverse=True)
        
        # 限制数量
        if len(filtered) > self.config.max_signals:
            filtered = filtered[:self.config.max_signals]
        
        return filtered
    
    def get_signals(
        self,
        signal_type: Optional[SignalType] = None,
        direction: Optional[SignalDirection] = None,
        min_confidence: float = 0.0,
        market: Optional[str] = None,
        limit: int = 50
    ) -> List[Signal]:
        """获取信号列表
        
        Args:
            signal_type: 信号类型过滤
            direction: 信号方向过滤
            min_confidence: 最小置信度
            market: 市场过滤
            limit: 返回数量限制
            
        Returns:
            信号列表
        """
        # 检查缓存
        if self._signal_cache_time:
            cache_age = (datetime.now() - self._signal_cache_time).total_seconds()
            if cache_age > self.config.cache_ttl:
                # 缓存过期，需要重新扫描
                logger.info("信号缓存已过期")
        
        # 过滤
        filtered = self._signals
        
        if signal_type:
            filtered = [s for s in filtered if s.signal_type == signal_type]
        
        if direction:
            filtered = [s for s in filtered if s.direction == direction]
        
        if min_confidence > 0:
            filtered = [s for s in filtered if s.confidence >= min_confidence]
        
        if market:
            filtered = [s for s in filtered if s.market == market]
        
        # 排序
        filtered.sort(key=lambda s: s.confidence, reverse=True)
        
        # 限制数量
        return filtered[:limit]
    
    def get_high_confidence_signals(
        self,
        threshold: float = 0.8
    ) -> List[Signal]:
        """获取高置信度信号
        
        Args:
            threshold: 置信度阈值
            
        Returns:
            高置信度信号列表
        """
        return [
            s for s in self._signals
            if s.confidence >= threshold
        ]
    
    def get_signals_by_stock(self, symbol: str) -> List[Signal]:
        """获取特定股票的信号
        
        Args:
            symbol: 股票代码
            
        Returns:
            信号列表
        """
        return [
            s for s in self._signals
            if s.symbol == symbol
        ]
    
    async def run_strategy(self, strategy_name: str) -> List[Signal]:
        """运行特定策略
        
        Args:
            strategy_name: 策略名称
            
        Returns:
            信号列表
        """
        analyzer = self._analyzers.get(strategy_name)
        
        if not analyzer:
            logger.warning(f"未找到分析器: {strategy_name}")
            return []
        
        # 确保有股票数据
        if not self._stock_pool:
            await self.update_stock_pool()
        
        # 运行分析器
        signals = await analyzer.analyze(self._stock_pool)
        
        # 后处理
        signals = await analyzer.post_analyze(signals)
        
        return signals
    
    async def start_periodic_scan(self, interval: Optional[int] = None) -> None:
        """启动定期扫描
        
        Args:
            interval: 扫描间隔（秒）
        """
        if self._is_running:
            logger.warning("定期扫描已在运行")
            return
        
        interval = interval or self.config.scan_interval
        self._is_running = True
        
        async def scan_loop():
            while self._is_running:
                try:
                    await self.run_full_scan()
                except Exception as e:
                    logger.error(f"定期扫描出错: {e}")
                
                await asyncio.sleep(interval)
        
        self._scan_task = asyncio.create_task(scan_loop())
        logger.info(f"已启动定期扫描，间隔 {interval} 秒")
    
    async def stop_periodic_scan(self) -> None:
        """停止定期扫描"""
        if self._scan_task:
            self._scan_task.cancel()
            self._scan_task = None
        
        self._is_running = False
        logger.info("已停止定期扫描")
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取引擎统计信息
        
        Returns:
            统计信息字典
        """
        # 统计各类型的信号数量
        type_counts: Dict[str, int] = {}
        direction_counts: Dict[str, int] = {}
        
        for signal in self._signals:
            # 类型统计
            type_key = signal.signal_type.value if signal.signal_type else "unknown"
            type_counts[type_key] = type_counts.get(type_key, 0) + 1
            
            # 方向统计
            dir_key = signal.direction.value if signal.direction else "neutral"
            direction_counts[dir_key] = direction_counts.get(dir_key, 0) + 1
        
        return {
            "total_signals": len(self._signals),
            "analyzers": len(self._analyzers),
            "enabled_analyzers": sum(1 for a in self._analyzers.values() if a.is_enabled),
            "stock_pool_size": len(self._stock_pool),
            "signal_types": type_counts,
            "signal_directions": direction_counts,
            "cache_time": self._signal_cache_time.isoformat() if self._signal_cache_time else None,
        }
    
    def __repr__(self) -> str:
        return f"<MismatchDetectionEngine analyzers={len(self._analyzers)} signals={len(self._signals)}>"
