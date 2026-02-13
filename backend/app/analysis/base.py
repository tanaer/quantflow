"""
QuantFlow 价格错配检测引擎 - 基础分析器抽象类

定义所有分析器需要实现的接口
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Any
import logging

from app.analysis.models import (
    Signal,
    SignalType,
    SignalDirection,
    AnalysisResult,
    Stock,
    IndustryBenchmark,
)


logger = logging.getLogger(__name__)


@dataclass
class AnalyzerConfig:
    """分析器配置"""
    enabled: bool = True
    min_market_cap: float = 0.0          # 最小市值（美元）
    max_market_cap: float = float('inf')  # 最大市值
    min_volume: int = 0                   # 最小成交量
    min_price: float = 0.0                # 最低股价
    confidence_threshold: float = 0.5     # 置信度阈值
    max_signals: int = 100                # 最大信号数量
    
    # 自定义参数
    parameters: Dict[str, Any] = field(default_factory=dict)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AnalyzerConfig":
        """从字典创建配置"""
        return cls(
            enabled=data.get("enabled", True),
            min_market_cap=data.get("min_market_cap", 0.0),
            max_market_cap=data.get("max_market_cap", float('inf')),
            min_volume=data.get("min_volume", 0),
            min_price=data.get("min_price", 0.0),
            confidence_threshold=data.get("confidence_threshold", 0.5),
            max_signals=data.get("max_signals", 100),
            parameters=data.get("parameters", {}),
        )


class BaseAnalyzer(ABC):
    """分析器基类
    
    所有价格错配检测分析器都需要继承此类并实现相应的抽象方法
    """
    
    # 分析器名称
    name: str = "base_analyzer"
    
    # 分析器描述
    description: str = "基础分析器"
    
    # 信号类型
    signal_type: SignalType = SignalType.RELATIVE_VALUE
    
    def __init__(self, config: Optional[AnalyzerConfig] = None):
        """初始化分析器
        
        Args:
            config: 分析器配置
        """
        self.config = config or AnalyzerConfig()
        self._benchmarks: Dict[str, IndustryBenchmark] = {}
        self._initialize()
    
    def _initialize(self) -> None:
        """初始化分析器（可被子类重写）"""
        pass
    
    @property
    def is_enabled(self) -> bool:
        """检查分析器是否启用"""
        return self.config.enabled
    
    @abstractmethod
    async def analyze(self, stocks: List[Stock]) -> List[Signal]:
        """执行分析
        
        Args:
            stocks: 待分析的股票列表
            
        Returns:
            信号列表
        """
        pass
    
    async def pre_analyze(self, stocks: List[Stock]) -> List[Stock]:
        """分析前处理
        
        可以在这里进行数据预处理、过滤等
        
        Args:
            stocks: 原始股票列表
            
        Returns:
            处理后的股票列表
        """
        filtered = []
        
        for stock in stocks:
            # 过滤市值
            if stock.market_cap < self.config.min_market_cap:
                continue
            if stock.market_cap > self.config.max_market_cap:
                continue
            
            # 过滤成交量
            if stock.volume < self.config.min_volume:
                continue
            
            # 过滤股价
            if stock.current_price < self.config.min_price:
                continue
            
            filtered.append(stock)
        
        logger.info(f"分析器 {self.name}: 过滤后 {len(filtered)}/{len(stocks)} 只股票")
        return filtered
    
    async def post_analyze(self, signals: List[Signal]) -> List[Signal]:
        """分析后处理
        
        可以在这里进行信号过滤、排序、去重等
        
        Args:
            signals: 原始信号列表
            
        Returns:
            处理后的信号列表
        """
        filtered = []
        
        for signal in signals:
            # 过滤低置信度信号
            if signal.confidence < self.config.confidence_threshold:
                continue
            
            filtered.append(signal)
        
        # 按置信度排序
        filtered.sort(key=lambda s: s.confidence, reverse=True)
        
        # 限制最大数量
        if len(filtered) > self.config.max_signals:
            filtered = filtered[:self.config.max_signals]
        
        logger.info(f"分析器 {self.name}: 生成 {len(filtered)} 个信号")
        return filtered
    
    def set_benchmarks(self, benchmarks: Dict[str, IndustryBenchmark]) -> None:
        """设置行业基准数据
        
        Args:
            benchmarks: 行业基准数据字典
        """
        self._benchmarks = benchmarks
    
    def get_benchmark(self, industry: str) -> Optional[IndustryBenchmark]:
        """获取行业基准数据
        
        Args:
            industry: 行业名称
            
        Returns:
            行业基准数据
        """
        return self._benchmarks.get(industry)
    
    def calculate_confidence(
        self,
        base_confidence: float,
        factors: Dict[str, float]
    ) -> float:
        """计算综合置信度
        
        Args:
            base_confidence: 基础置信度
            factors: 置信度因素及其权重
            
        Returns:
            综合置信度
        """
        if not factors:
            return base_confidence
        
        # 权重总和
        total_weight = sum(factors.values())
        
        # 加权平均
        weighted_sum = base_confidence * 0.5
        remaining_weight = 0.5
        
        for factor, weight in factors.items():
            weighted_sum += factor * (weight / total_weight) * remaining_weight
        
        # 限制在 0-1 范围内
        return min(1.0, max(0.0, weighted_sum))
    
    def calculate_risk(
        self,
        volatility: float,
        market_cap: float,
        liquidity: float,
        balance_sheet: Optional[Dict]= None
    ) -> str:
        """计算风险等级
        
        Args:
            volatility: 波动率
            market_cap: 市值
            liquidity: 流动性（成交量/市值）
            balance_sheet: 资产负债表数据
            
        Returns:
            风险等级
        """
        risk_score = 0.0
        
        # 波动率风险
        if volatility > 0.5:
            risk_score += 0.4
        elif volatility > 0.3:
            risk_score += 0.2
        elif volatility > 0.15:
            risk_score += 0.1
        
        # 市值风险（小市值风险更高）
        if market_cap < 500_000_000:
            risk_score += 0.3
        elif market_cap < 2_000_000_000:
            risk_score += 0.15
        
        # 流动性风险
        if liquidity < 0.001:
            risk_score += 0.3
        elif liquidity < 0.01:
            risk_score += 0.15
        
        # 财务风险
        if balance_sheet:
            debt_ratio = balance_sheet.get("debt_ratio", 0)
            if debt_ratio > 0.8:
                risk_score += 0.3
            elif debt_ratio > 0.6:
                risk_score += 0.15
        
        # 映射到风险等级
        if risk_score >= 0.8:
            return "very_high"
        elif risk_score >= 0.5:
            return "high"
        elif risk_score >= 0.25:
            return "medium"
        else:
            return "low"
    
    def create_signal(
        self,
        stock: Stock,
        direction: SignalDirection,
        confidence: float,
        title: str,
        description: str,
        reason: str,
        **kwargs
    ) -> Signal:
        """创建信号对象
        
        Args:
            stock: 股票对象
            direction: 信号方向
            confidence: 置信度
            title: 信号标题
            description: 信号描述
            reason: 信号原因
            **kwargs: 其他参数
            
        Returns:
            信号对象
        """
        signal = Signal(
            symbol=stock.symbol,
            stock_name=stock.name or stock.symbol,
            market=stock.market,
            signal_type=self.signal_type,
            direction=direction,
            confidence=confidence,
            title=title,
            description=description,
            reason=reason,
            industry=stock.industry,
            sector=stock.sector,
            source=self.name,
            **kwargs
        )
        
        return signal
    
    async def health_check(self) -> bool:
        """健康检查
        
        Returns:
            健康状态
        """
        return True
    
    def __repr__(self) -> str:
        return f"<{self.__class__.__name__} name={self.name} enabled={self.is_enabled}>"


class CompositeAnalyzer(BaseAnalyzer):
    """组合分析器
    
    可以将多个分析器组合在一起
    """
    
    def __init__(self, config: Optional[AnalyzerConfig] = None):
        super().__init__(config)
        self._analyzers: List[BaseAnalyzer] = []
    
    def add_analyzer(self, analyzer: BaseAnalyzer) -> None:
        """添加子分析器
        
        Args:
            analyzer: 分析器实例
        """
        self._analyzers.append(analyzer)
    
    def remove_analyzer(self, name: str) -> None:
        """移除子分析器
        
        Args:
            analyzer_name: 分析器名称
        """
        self._analyzers = [a for a in self._analyzers if a.name != name]
    
    async def analyze(self, stocks: List[Stock]) -> List[Signal]:
        """执行组合分析
        
        Args:
            stocks: 待分析的股票列表
            
        Returns:
            所有子分析器生成的信号列表
        """
        all_signals = []
        
        # 预处理
        stocks = await self.pre_analyze(stocks)
        
        # 并行运行所有子分析器
        import asyncio
        
        tasks = [analyzer.analyze(stocks) for analyzer in self._analyzers if analyzer.is_enabled]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        for result in results:
            if isinstance(result, Exception):
                logger.error(f"分析器执行出错: {result}")
                continue
            
            if isinstance(result, list):
                all_signals.extend(result)
        
        # 后处理
        all_signals = await self.post_analyze(all_signals)
        
        return all_signals
    
    @property
    def analyzers(self) -> List[BaseAnalyzer]:
        """获取所有子分析器"""
        return self._analyzers.copy()
