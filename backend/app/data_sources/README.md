# QuantFlow 数据采集模块

本目录包含 QuantFlow 系统的数据采集模块，负责从多种数据源获取股票市场数据。

## 模块架构

```
data_sources/
├── __init__.py           # 模块初始化
├── base.py               # 基础数据源抽象类
├── yahoo_finance.py      # Yahoo Finance 数据源（免费）
├── alpha_vantage.py      # Alpha Vantage 数据源（免费+付费）
├── iex_cloud.py          # IEX Cloud 数据源（付费）
├── finnhub.py           # Finnhub 数据源（免费+付费）
├── polygon.py           # Polygon.io 数据源（付费）
├── factory.py           # 数据源工厂类
└── manager.py           # 数据源管理器
```

## 数据源配置

数据源通过 `config/data_sources.yaml` 配置文件进行管理：

```yaml
data_sources:
  yahoo_finance:
    enabled: true
    priority: 1
    rate_limit: 2000  # 每天请求次数限制
    
  alpha_vantage:
    enabled: true
    priority: 2
    api_key: "${ALPHA_VANTAGE_API_KEY}"
    tier: "free"  # free 或 premium
    
  iex_cloud:
    enabled: false
    priority: 3
    api_key: "${IEX_CLOUD_API_KEY}"
    
  finnhub:
    enabled: false
    priority: 4
    api_key: "${FINNHUB_API_KEY}"
    
  polygon:
    enabled: false
    priority: 5
    api_key: "${POLYGON_API_KEY}"
```

## 使用示例

### 基本用法

```python
from app.data_sources import DataSourceManager

# 初始化数据源管理器
manager = DataSourceManager()

# 获取股票报价
quote = manager.get_quote("AAPL")

# 获取历史数据
history = manager.get_historical_data("AAPL", period="1y")

# 获取公司信息
company_info = manager.get_company_info("AAPL")

# 获取财务报表
financials = manager.get_financials("AAPL")
```

### 切换数据源

```python
# 使用特定数据源
manager = DataSourceManager(preferred_source="alpha_vantage")

# 强制使用免费数据源
manager = DataSourceManager(preferred_source="yahoo_finance")
```

## 数据源优先级

系统支持多数据源同时启用，按照优先级自动选择可用数据源：

1. **Yahoo Finance** (优先级 1) - 免费，延迟15分钟
2. **Alpha Vantage** (优先级 2) - 免费版每天500次，付费版无限制
3. **IEX Cloud** (优先级 3) - 付费，实时数据
4. **Finnhub** (优先级 4) - 免费版有严格限制，付费版无限制
5. **Polygon.io** (优先级 5) - 付费，机构级数据

## 扩展新数据源

要添加新的数据源，只需创建新的适配器类：

```python
from app.data_sources.base import BaseDataSource, QuoteData, CompanyInfo

class NewDataSource(BaseDataSource):
    """新数据源适配器"""
    
    name = "new_source"
    priority = 10
    
    async def get_quote(self, symbol: str) -> QuoteData:
        # 实现获取报价逻辑
        pass
    
    async def get_historical_data(
        self, 
        symbol: str, 
        period: str = "1y"
    ) -> pd.DataFrame:
        # 实现获取历史数据逻辑
        pass
    
    async def get_company_info(self, symbol: str) -> CompanyInfo:
        # 实现获取公司信息逻辑
        pass
```

然后在工厂类中注册即可。

## 速率限制

每个数据源都有相应的速率限制，系统会自动处理限流情况：

- 当接近限制时自动切换到备用数据源
- 记录每次请求的配额使用情况
- 支持配置告警阈值

## 错误处理

所有数据源都实现了统一的错误处理机制：

- 网络超时：自动重试3次，间隔递增
- API 错误：记录错误码，返回结构化错误信息
- 配额耗尽：自动切换数据源，发送告警通知
