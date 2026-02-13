"""
QuantFlow 数据采集模块 - 数据源管理器

负责管理多个数据源，提供统一的数据访问接口
支持多数据源自动切换和负载均衡
"""

import asyncio
import logging
from datetime import datetime
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
import pandas as pd

from app.data_sources.base import (
    BaseDataSource,
    QuoteData,
    CompanyInfo,
    HistoricalData,
    FinancialStatement,
    Market,
    DataSourceName,
)
from app.data_sources.factory import DataSourceFactory


logger = logging.getLogger(__name__)


@dataclass
class DataSourceStatus:
    """数据源状态"""
    name: DataSourceName
    enabled: bool
    priority: int
    available: bool
    last_check: datetime
    error_message: Optional[str] = None


class DataSourceManager:
    """数据源管理器
    
    核心功能：
    - 多数据源管理
    - 自动故障转移
    - 负载均衡
    - 配额管理
    """
    
    def __init__(self, configs: Optional[Dict[str, Dict]] = None):
        """初始化数据源管理器
        
        Args:
            configs: 数据源配置字典
        """
        self._sources: Dict[DataSourceName, BaseDataSource] = {}
        self._status: Dict[DataSourceName, DataSourceStatus] = {}
        self._preferred_source: Optional[DataSourceName] = None
        
        # 加载配置并创建数据源
        if configs:
            self._load_sources(configs)
        
        # 启动健康检查任务
        self._health_check_task: Optional[asyncio.Task] = None
    
    def _load_sources(self, configs: Dict[str, Dict]) -> None:
        """加载数据源配置
        
        Args:
            configs: 数据源配置字典
        """
        for name_str, config in configs.items():
            try:
                name = DataSourceName(name_str)
                
                if not config.get("enabled", True):
                    logger.info(f"数据源 {name.value} 已禁用")
                    continue
                
                # 创建数据源实例
                source = DataSourceFactory.create(name, config)
                self._sources[name] = source
                
                # 初始化状态
                self._status[name] = DataSourceStatus(
                    name=name,
                    enabled=True,
                    priority=config.get("priority", 100),
                    available=True,
                    last_check=datetime.now(),
                )
                
                logger.info(f"已加载数据源: {name.value}")
                
            except ValueError as e:
                logger.error(f"加载数据源 {name_str} 失败: {e}")
            except Exception as e:
                logger.error(f"加载数据源 {name_str} 时发生错误: {e}")
    
    def add_source(self, name: DataSourceName, config: Dict) -> None:
        """添加数据源
        
        Args:
            name: 数据源名称
            config: 数据源配置
        """
        if name in self._sources:
            logger.warning(f"数据源 {name.value} 已存在，将被替换")
        
        source = DataSourceFactory.create(name, config)
        self._sources[name] = source
        
        self._status[name] = DataSourceStatus(
            name=name,
            enabled=True,
            priority=config.get("priority", 100),
            available=True,
            last_check=datetime.now(),
        )
        
        logger.info(f"已添加数据源: {name.value}")
    
    def remove_source(self, name: DataSourceName) -> None:
        """移除数据源
        
        Args:
            name: 数据源名称
        """
        if name in self._sources:
            del self._sources[name]
        
        if name in self._status:
            del self._status[name]
        
        logger.info(f"已移除数据源: {name.value}")
    
    def set_preferred_source(self, name: DataSourceName) -> None:
        """设置首选数据源
        
        Args:
            name: 数据源名称
        """
        if name not in self._sources:
            raise ValueError(f"数据源 {name.value} 不存在")
        
        self._preferred_source = name
        logger.info(f"已设置首选数据源: {name.value}")
    
    def get_available_sources(self) -> List[DataSourceName]:
        """获取可用的数据源列表（按优先级排序）
        
        Returns:
            可用的数据源名称列表
        """
        available = []
        
        for name, source in self._sources.items():
            status = self._status.get(name)
            
            if status and status.enabled and status.available:
                available.append((name, status.priority))
        
        # 按优先级排序
        available.sort(key=lambda x: x[1])
        
        return [name for name, _ in available]
    
    def _get_source(self, preferred: Optional[DataSourceName] = None) -> BaseDataSource:
        """获取数据源实例
        
        优先级：
        1. 指定的首选数据源
        2. 可用的数据源中优先级最高的
        
        Args:
            preferred: 首选数据源名称
            
        Returns:
            数据源实例
            
        Raises:
            RuntimeError: 如果没有可用的数据源
        """
        # 1. 如果指定了首选数据源
        if preferred:
            if preferred in self._sources:
                status = self._status.get(preferred)
                if status and status.enabled and status.available:
                    return self._sources[preferred]
        
        # 2. 使用首选数据源设置
        if self._preferred_source:
            preferred = self._preferred_source
            if preferred in self._sources:
                status = self._status.get(preferred)
                if status and status.enabled and status.available:
                    return self._sources[preferred]
        
        # 3. 选择优先级最高的数据源
        available = self.get_available_sources()
        if available:
            return self._sources[available[0]]
        
        raise RuntimeError("没有可用的数据源")
    
    async def get_quote(
        self, 
        symbol: str, 
        market: Market = Market.US,
        preferred_source: Optional[DataSourceName] = None
    ) -> QuoteData:
        """获取股票报价
        
        自动尝试多个数据源，直到成功
        
        Args:
            symbol: 股票代码
            market: 股票市场
            preferred_source: 首选数据源
            
        Returns:
            报价数据对象
        """
        errors = []
        
        # 首先尝试首选数据源
        if preferred_source and preferred_source in self._sources:
            try:
                source = self._sources[preferred_source]
                if self._status.get(preferred_source, DataSourceStatus(
                    preferred_source, True, 100, True, datetime.now()
                )).available:
                    return await source.get_quote(symbol, market)
            except Exception as e:
                errors.append((preferred_source, str(e)))
                logger.warning(f"数据源 {preferred_source.value} 获取报价失败: {e}")
        
        # 尝试其他数据源
        for name in self.get_available_sources():
            if name == preferred_source:
                continue
            
            try:
                source = self._sources[name]
                return await source.get_quote(symbol, market)
            except Exception as e:
                errors.append((name, str(e)))
                logger.warning(f"数据源 {name.value} 获取报价失败: {e}")
        
        raise RuntimeError(f"所有数据源获取报价失败: {errors}")
    
    async def get_historical_data(
        self, 
        symbol: str, 
        period: str = "1y",
        interval: str = "1d",
        market: Market = Market.US,
        preferred_source: Optional[DataSourceName] = None
    ) -> HistoricalData:
        """获取股票历史数据
        
        Args:
            symbol: 股票代码
            period: 数据周期
            interval: 数据间隔
            market:股票市场
            preferred_source: 首选数据源
            
        Returns:
            历史数据对象
        """
        source = self._get_source(preferred_source)
        return await source.get_historical_data(symbol, period, interval, market)
    
    async def get_company_info(
        self, 
        symbol: str, 
        market: Market = Market.US,
        preferred_source: Optional[DataSourceName] = None
    ) -> CompanyInfo:
        """获取公司基本信息
        
        Args:
            symbol: 股票代码
            market: 股票市场
            preferred_source: 首选数据源
            
        Returns:
            公司信息对象
        """
        source = self._get_source(preferred_source)
        return await source.get_company_info(symbol, market)
    
    async def get_financials(
        self, 
        symbol: str, 
        period: str = "annual",
        market: Market = Market.US,
        preferred_source: Optional[DataSourceName] = None
    ) -> List[FinancialStatement]:
        """获取财务报表数据
        
        Args:
            symbol: 股票代码
            period: 报表周期
            market: 股票市场
            preferred_source: 首选数据源
            
        Returns:
            财务报表列表
        """
        source = self._get_source(preferred_source)
        return await source.get_financials(symbol, period, market)
    
    async def get_multiple_quotes(
        self, 
        symbols: List[str], 
        market: Market = Market.US
    ) -> Dict[str, QuoteData]:
        """批量获取股票报价
        
        Args:
            symbols: 股票代码列表
            market: 股票市场
            
        Returns:
            股票代码到报价的映射字典
        """
        results = {}
        
        # 尝试使用支持批量获取的数据源
        for name in self.get_available_sources():
            source = self._sources[name]
            
            try:
                # 检查是否有批量获取方法
                if hasattr(source, "get_multiple_quotes"):
                    quotes = await source.get_multiple_quotes(symbols, market)
                    
                    for quote in quotes:
                        results[quote.symbol] = quote
                    
                    return results
            except Exception as e:
                logger.warning(f"数据源 {name.value} 批量获取报价失败: {e}")
        
        # 如果没有数据源支持批量获取，则逐个获取
        for symbol in symbols:
            try:
                quote = await self.get_quote(symbol, market)
                results[symbol] = quote
            except Exception as e:
                logger.error(f"获取 {symbol} 报价失败: {e}")
        
        return results
    
    async def health_check_all(self) -> Dict[DataSourceName, DataSourceStatus]:
        """对所有数据源进行健康检查
        
        Returns:
            数据源状态字典
        """
        for name, source in self._sources.items():
            try:
                is_healthy = await source.health_check()
                self._status[name].available = is_healthy
                self._status[name].last_check = datetime.now()
                self._status[name].error_message = None
                
                logger.info(f"数据源 {name.value} 健康检查: {'正常' if is_healthy else '异常'}")
                
            except Exception as e:
                self._status[name].available = False
                self._status[name].last_check = datetime.now()
                self._status[name].error_message = str(e)
                
                logger.error(f"数据源 {name.value} 健康检查失败: {e}")
        
        return self._status
    
    def get_status(self) -> Dict[DataSourceName, DataSourceStatus]:
        """获取所有数据源状态
        
        Returns:
            数据源状态字典
        """
        return self._status.copy()
    
    def get_quota_info(self) -> Dict[str, Dict]:
        """获取配额信息
        
        Returns:
            配额信息字典
        """
        info = {}
        
        for name, source in self._sources.items():
            info[name.value] = {
                "used": source._used_quota,
                "limit": source.rate_limit,
                "remaining": source.remaining_quota,
            }
        
        return info
    
    async def start_health_check(self, interval: int = 300) -> None:
        """启动定期健康检查
        
        Args:
            interval: 检查间隔（秒）
        """
        if self._health_check_task:
            logger.warning("健康检查任务已在运行")
            return
        
        async def check_loop():
            while True:
                try:
                    await self.health_check_all()
                except Exception as e:
                    logger.error(f"健康检查循环出错: {e}")
                
                await asyncio.sleep(interval)
        
        self._health_check_task = asyncio.create_task(check_loop())
        logger.info(f"已启动健康检查任务，间隔 {interval} 秒")
    
    async def stop_health_check(self) -> None:
        """停止健康检查"""
        if self._health_check_task:
            self._health_check_task.cancel()
            self._health_check_task = None
            logger.info("已停止健康检查任务")
    
    def __repr__(self) -> str:
        source_count = len(self._sources)
        available_count = len(self.get_available_sources())
        return f"<DataSourceManager sources={source_count} available={available_count}>"
