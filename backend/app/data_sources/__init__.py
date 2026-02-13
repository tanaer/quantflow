"""
QuantFlow 数据采集模块

支持多种数据源的股票市场数据采集
"""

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
from app.data_sources.manager import DataSourceManager, DataSourceStatus

# 导出主要类
__all__ = [
    "BaseDataSource",
    "QuoteData",
    "CompanyInfo",
    "HistoricalData",
    "FinancialStatement",
    "Market",
    "DataSourceName",
    "DataSourceFactory",
    "DataSourceManager",
    "DataSourceStatus",
]
