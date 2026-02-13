"""
QuantFlow 价格错配检测引擎 - 基础数据模型

定义分析器需要的核心数据模型
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional, Dict, Any, List
import pandas as pd


class SignalType(Enum):
    """信号类型枚举"""
    RELATIVE_VALUE = "relative_value"  # 相对价值错配
    CROSS_MARKET = "cross_market"        # 跨市场错配
    TECHNICAL_PATTERN = "technical"       # 技术形态
    MONEY_FLOW = "money_flow"           # 资金流向
    SENTIMENT = "sentiment"             # 情绪指标
    EARNINGS = "earnings"                # 业绩预期


class SignalDirection(Enum):
    """信号方向枚举"""
    BULLISH = "bullish"    # 看多
    BEARISH = "bearish"    # 看空
    NEUTRAL = "neutral"    # 中性


class SignalConfidence(Enum):
    """信号置信度枚举"""
    LOW = "low"           # 低置信度 (0-0.4)
    MEDIUM = "medium"     # 中等置信度 (0.4-0.7)
    HIGH = "high"         # 高置信度 (0.7-1.0)


class RiskLevel(Enum):
    """风险等级枚举"""
    LOW = "low"           # 低风险
    MEDIUM = "medium"     # 中等风险
    HIGH = "high"         # 高风险
    VERY_HIGH = "very_high"  # 极高风险


@dataclass
class Stock:
    """股票数据模型"""
    symbol: str
    market: str           # hk, us, cn
    
    # 价格数据
    current_price: float = 0.0
    open_price: float = 0.0
    high_price: float = 0.0
    low_price: float = 0.0
    previous_close: float = 0.0
    
    # 变化数据
    change: float = 0.0
    change_percent: float = 0.0
    
    # 成交量
    volume: int = 0
    avg_volume: int = 0
    
    # 市值和估值
    market_cap: float = 0.0
    pe_ratio: Optional[float] = None
    pb_ratio: Optional[float] = None
    ps_ratio: Optional[float] = None
    ev_ebitda: Optional[float] = None
    
    # 股息
    dividend_yield: Optional[float] = None
    
    # 基本信息
    name: str = ""
    industry: str = ""
    sector: str = ""
    
    # 时间数据
    timestamp: datetime = field(default_factory=datetime.now)
    
    # 其他数据
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def price_change(self) -> float:
        """价格变动"""
        return self.change_percent
    
    @property
    def is_large_cap(self) -> bool:
        """是否大盘股"""
        return self.market_cap >= 10_000_000_000
    
    @property
    def is_mid_cap(self) -> bool:
        """是否中盘股"""
        return 2_000_000_000 <= self.market_cap < 10_000_000_000
    
    @property
    def is_small_cap(self) -> bool:
        """是否小盘股"""
        return self.market_cap < 2_000_000_000
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "symbol": self.symbol,
            "market": self.market,
            "current_price": self.current_price,
            "change": self.change,
            "change_percent": self.change_percent,
            "volume": self.volume,
            "market_cap": self.market_cap,
            "pe_ratio": self.pe_ratio,
            "pb_ratio": self.pb_ratio,
            "industry": self.industry,
            "sector": self.sector,
        }


@dataclass
class Signal:
    """交易信号模型"""
    id: str = field(default_factory=lambda: datetime.now().strftime("%Y%m%d%H%M%S%f"))
    
    # 基础信息
    symbol: str = ""
    stock_name: str = ""
    market: str = ""
    
    # 信号类型和方向
    signal_type: SignalType = SignalType.RELATIVE_VALUE
    direction: SignalDirection = SignalDirection.NEUTRAL
    
    # 置信度和风险
    confidence: float = 0.0      # 0.0 - 1.0
    confidence_level: SignalConfidence = SignalConfidence.MEDIUM
    risk_level: RiskLevel = RiskLevel.MEDIUM
    
    # 信号详情
    title: str = ""
    description: str = ""
    reason: str = ""
    
    # 估值数据
    current_value: Optional[float] = None
    target_value: Optional[float] = None
    discount: Optional[float] = None     # 折价率
    premium: Optional[float] = None       # 溢价率
    
    # 技术指标
    pattern: Optional[str] = None
    trend: Optional[str] = None
    support_level: Optional[float] = None
    resistance_level: Optional[float] = None
    
    # 时间数据
    timestamp: datetime = field(default_factory=datetime.now)
    valid_until: Optional[datetime] = None
    
    # 关联数据
    related_stocks: List[str] = field(default_factory=list)
    industry: str = ""
    sector: str = ""
    
    # 元数据
    source: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        """初始化后处理"""
        # 根据置信度设置置信等级
        if self.confidence < 0.4:
            self.confidence_level = SignalConfidence.LOW
        elif self.confidence < 0.7:
            self.confidence_level = SignalConfidence.MEDIUM
        else:
            self.confidence_level = SignalConfidence.HIGH
    
    @property
    def is_bullish(self) -> bool:
        """是否看多"""
        return self.direction == SignalDirection.BULLISH
    
    @property
    def is_bearish(self) -> bool:
        """是否看空"""
        return self.direction == SignalDirection.BEARISH
    
    @property
    def is_high_confidence(self) -> bool:
        """是否高置信度"""
        return self.confidence >= 0.7
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "symbol": self.symbol,
            "stock_name": self.stock_name,
            "market": self.market,
            "signal_type": self.signal_type.value,
            "direction": self.direction.value,
            "confidence": self.confidence,
            "confidence_level": self.confidence_level.value,
            "risk_level": self.risk_level.value,
            "title": self.title,
            "description": self.description,
            "reason": self.reason,
            "current_value": self.current_value,
            "target_value": self.target_value,
            "discount": self.discount,
            "premium": self.premium,
            "pattern": self.pattern,
            "trend": self.trend,
            "timestamp": self.timestamp.isoformat(),
            "related_stocks": self.related_stocks,
            "industry": self.industry,
            "sector": self.sector,
        }


@dataclass
class AnalysisResult:
    """分析结果模型"""
    analyzer: str
    timestamp: datetime = field(default_factory=datetime.now)
    
    # 分析数据
    stocks_analyzed: int = 0
    signals_found: int = 0
    
    # 信号列表
    signals: List[Signal] = field(default_factory=list)
    
    # 错误信息
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    
    # 执行时间
    execution_time: float = 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "analyzer": self.analyzer,
            "timestamp": self.timestamp.isoformat(),
            "stocks_analyzed": self.stocks_analyzed,
            "signals_found": self.signals_found,
            "signals": [s.to_dict() for s in self.signals],
            "errors": self.errors,
            "warnings": self.warnings,
            "execution_time": self.execution_time,
        }


@dataclass
class IndustryBenchmark:
    """行业基准数据"""
    industry: str
    sector: str
    
    # 估值指标
    avg_pe: Optional[float] = None
    median_pe: Optional[float] = None
    avg_pb: Optional[float] = None
    median_pb: Optional[float] = None
    avg_ps: Optional[float] = None
    avg_ev_ebitda: Optional[float] = None
    
    # 成长性
    avg_growth: Optional[float] = None
    
    # 股息
    avg_dividend_yield: Optional[float] = None
    
    # 数据点数量
    sample_count: int = 0
    
    # 更新时间
    updated_at: datetime = field(default_factory=datetime.now)
    
    def get_percentile(self, metric: str, value: float) -> float:
        """计算指标在行业中的百分位
        
        Args:
            metric: 指标名称 (pe, pb, ps, ev_ebitda)
            value: 指标值
            
        Returns:
            百分位 (0-100)
        """
        if metric == "pe" and self.median_pe:
            if value < self.median_pe:
                return 50 * (value / self.median_pe)
            else:
                return 50 + 50 * min(1.0, (value - self.median_pe) / self.median_pe)
        return 50.0
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "industry": self.industry,
            "sector": self.sector,
            "avg_pe": self.avg_pe,
            "median_pe": self.median_pe,
            "avg_pb": self.avg_pb,
            "median_pb": self.median_pb,
            "avg_ps": self.avg_ps,
            "avg_ev_ebitda": self.avg_ev_ebitda,
            "avg_growth": self.avg_growth,
            "avg_dividend_yield": self.avg_dividend_yield,
            "sample_count": self.sample_count,
            "updated_at": self.updated_at.isoformat(),
        }
