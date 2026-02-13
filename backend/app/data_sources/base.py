"""
QuantFlow 数据采集模块 - 基础数据源抽象类

定义所有数据源适配器需要实现的接口和数据模型
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional, Dict, Any, List
import pandas as pd


class Market(Enum):
    """股票市场枚举"""
    HK = "hk"      # 港股
    US = "us"      # 美股
    CN = "cn"      # A股


class DataSourceName(Enum):
    """数据源名称枚举"""
    YAHOO_FINANCE = "yahoo_finance"
    ALPHA_VANTAGE = "alpha_vantage"
    IEX_CLOUD = "iex_cloud"
    FINNHUB = "finnhub"
    POLYGON = "polygon"


@dataclass
class QuoteData:
    """股票报价数据模型"""
    symbol: str
    market: Market
    
    # 价格数据
    open: Optional[float] = None
    high: Optional[float] = None
    low: Optional[float] = None
    close: Optional[float] = None
    previous_close: Optional[float] = None
    
    # 成交量数据
    volume: Optional[int] = None
    avg_volume: Optional[int] = None
    
    # 其他数据
    market_cap: Optional[float] = None
    pe_ratio: Optional[float] = None
    dividend_yield: Optional[float] = None
    eps: Optional[float] = None
    beta: Optional[float] = None
    
    # 时间数据
    timestamp: datetime = field(default_factory=datetime.now)
    trading_day: Optional[datetime] = None
    
    # 原始数据
    raw_data: Dict[str, Any] = field(default_factory=dict)
    
    # 数据源标识
    source: Optional[DataSourceName] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        result = {
            "symbol": self.symbol,
            "market": self.market.value,
            "timestamp": self.timestamp.isoformat(),
        }
        
        # 添加价格数据
        for attr in ["open", "high", "low", "close", "previous_close"]:
            value = getattr(self, attr)
            if value is not None:
                result[attr] = value
        
        # 添加成交量数据
        for attr in ["volume", "avg_volume"]:
            value = getattr(self, attr)
            if value is not None:
                result[attr] = value
        
        # 添加财务指标
        for attr in ["market_cap", "pe_ratio", "dividend_yield", "eps", "beta"]:
            value = getattr(self, attr)
            if value is not None:
                result[attr] = value
        
        return result


@dataclass
class CompanyInfo:
    """公司基本信息模型"""
    symbol: str
    market: Market
    name: str
    
    # 基本信息
    exchange: Optional[str] = None
    industry: Optional[str] = None
    sector: Optional[str] = None
    website: Optional[str] = None
    description: Optional[str] = None
    
    # ipo 数据
    ipo_date: Optional[datetime] = None
    
    # 高管信息
    CEO: Optional[str] = None
    CFO: Optional[str] = None
    
    # 地址信息
    address: Optional[str] = None
    city: Optional[str] = None
    country: Optional[str] = None
    
    # 电话
    phone: Optional[str] = None
    
    # 原始数据
    raw_data: Dict[str, Any] = field(default_factory=dict)
    
    # 数据源标识
    source: Optional[DataSourceName] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        result = {
            "symbol": self.symbol,
            "market": self.market.value,
            "name": self.name,
        }
        
        for attr, value in self.__dict__.items():
            if value is not None and not attr.startswith("_"):
                if isinstance(value, datetime):
                    result[attr] = value.isoformat()
                elif attr != "raw_data" and attr != "source":
                    result[attr] = value
        
        return result


@dataclass
class FinancialStatement:
    """财务报表数据模型"""
    symbol: str
    period: str  # 年度：annual, 季度：quarter
    
    # 报告期
    report_date: datetime
    fiscal_date: Optional[datetime] = None
    
    # 损益表数据
    revenue: Optional[float] = None
    gross_profit: Optional[float] = None
    operating_income: Optional[float] = None
    net_income: Optional[float] = None
    eps: Optional[float] = None
    
    # 资产负债表数据
    total_assets: Optional[float] = None
    total_liabilities: Optional[float] = None
    total_equity: Optional[float] = None
    cash: Optional[float] = None
    inventory: Optional[float] = None
    
    # 现金流量表数据
    operating_cash_flow: Optional[float] = None
    investing_cash_flow: Optional[float] = None
    financing_cash_flow: Optional[float] = None
    free_cash_flow: Optional[float] = None
    
    # 原始数据
    raw_data: Dict[str, Any] = field(default_factory=dict)
    
    # 数据源标识
    source: Optional[DataSourceName] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        result = {
            "symbol": self.symbol,
            "period": self.period,
            "report_date": self.report_date.isoformat(),
        }
        
        for attr, value in self.__dict__.items():
            if value is not None and not attr.startswith("_"):
                if isinstance(value, datetime):
                    result[attr] = value.isoformat()
                elif attr != "raw_data" and attr != "source":
                    result[attr] = value
        
        return result


@dataclass
class HistoricalData:
    """历史行情数据模型"""
    symbol: str
    market: Market
    period: str
    
    # DataFrame 格式的历史数据
    data: pd.DataFrame
    
    # 数据源标识
    source: Optional[DataSourceName] = None
    
    # 元数据
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "symbol": self.symbol,
            "market": self.market.value,
            "period": self.period,
            "data": self.data.to_dict(),
            "source": self.source.value if self.source else None,
            "start_date": self.start_date.isoformat() if self.start_date else None,
            "end_date": self.end_date.isoformat() if self.end_date else None,
        }


class BaseDataSource(ABC):
    """数据源适配器基类
    
    所有数据源适配器都需要继承此类并实现相应的抽象方法
    """
    
    # 数据源名称
    name: str = "base"
    
    # 优先级（数字越小优先级越高）
    priority: int = 100
    
    # 是否启用
    enabled: bool = True
    
    # 速率限制（每天请求次数，0 表示无限制）
    rate_limit: int = 0
    
    # 当前已使用配额
    _used_quota: int = 0
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """初始化数据源适配器
        
        Args:
            config: 数据源配置字典
        """
        self.config = config or {}
        self._initialize()
    
    def _initialize(self) -> None:
        """初始化数据源（可被子类重写）"""
        pass
    
    @property
    def is_available(self) -> bool:
        """检查数据源是否可用
        
        Returns:
            是否可用
        """
        if not self.enabled:
            return False
        
        # 检查速率限制
        if self.rate_limit > 0 and self._used_quota >= self.rate_limit:
            return False
        
        return True
    
    @property
    def remaining_quota(self) -> int:
        """获取剩余配额
        
        Returns:
            剩余请求次数
        """
        if self.rate_limit == 0:
            return -1  # 无限制
        return max(0, self.rate_limit - self._used_quota)
    
    def increment_quota(self, count: int = 1) -> None:
        """增加已使用配额
        
        Args:
            count: 增加的数量
        """
        self._used_quota += count
    
    @abstractmethod
    async def get_quote(self, symbol: str, market: Market = Market.US) -> QuoteData:
        """获取股票实时报价
        
        Args:
            symbol: 股票代码
            market: 股票市场
            
        Returns:
            报价数据对象
        """
        pass
    
    @abstractmethod
    async def get_historical_data(
        self, 
        symbol: str, 
        period: str = "1y",
        interval: str = "1d",
        market: Market = Market.US
    ) -> HistoricalData:
        """获取股票历史数据
        
        Args:
            symbol: 股票代码
            period: 数据周期（1d, 5d, 1mo, 3mo, 6mo, 1y, 2y, 5y, 10y, ytd, max）
            interval: 数据间隔（1m, 2m, 5m, 15m, 30m, 60m, 1d, 1wk, 1mo）
            market: 股票市场
            
        Returns:
            历史数据对象
        """
        pass
    
    @abstractmethod
    async def get_company_info(self, symbol: str, market: Market = Market.US) -> CompanyInfo:
        """获取公司基本信息
        
        Args:
            symbol: 股票代码
            market: 股票市场
            
        Returns:
            公司信息对象
        """
        pass
    
    async def get_financials(
        self, 
        symbol: str, 
        period: str = "annual",
        market: Market = Market.US
    ) -> List[FinancialStatement]:
        """获取财务报表数据
        
        Args:
            symbol: 股票代码
            period: 报表周期（annual, quarterly）
            market: 股票市场
            
        Returns:
            财务报表列表
        """
        # 默认实现返回空列表，子类可以重写
        return []
    
    async def search_symbol(self, query: str, market: Market = Market.US) -> List[Dict[str, Any]]:
        """搜索股票代码
        
        Args:
            query: 搜索关键词
            market: 股票市场
            
        Returns:
            搜索结果列表
        """
        # 默认实现返回空列表，子类可以重写
        return []
    
    async def health_check(self) -> bool:
        """健康检查
        
        Returns:
            健康状态
        """
        try:
            # 尝试获取一个简单的数据来验证连接
            await self.get_quote("AAPL", Market.US)
            return True
        except Exception:
            return False
    
    def __repr__(self) -> str:
        return f"<{self.__class__.__name__} name={self.name} priority={self.priority}>"
