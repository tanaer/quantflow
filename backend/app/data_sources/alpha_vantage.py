"""
QuantFlow 数据采集模块 - Alpha Vantage 数据源

Alpha Vantage 提供免费和付费的股票数据 API
免费版每天 500 次请求，付费版无限制
支持实时和延迟数据
"""

import os
from datetime import datetime
from typing import Optional, Dict, Any, List
import pandas as pd
import aiohttp

from app.data_sources.base import (
    BaseDataSource,
    QuoteData,
    CompanyInfo,
    HistoricalData,
    FinancialStatement,
    Market,
    DataSourceName,
)


class AlphaVantageDataSource(BaseDataSource):
    """Alpha Vantage 数据源适配器
    
    优点：
    - 有免费版可用
    - 数据质量较高
    - 支持 Fundamental Data API
    
    缺点：
    - 免费版限制严格（每分钟5次，每天500次）
    - 某些数据需要付费
    """
    
    name = "alpha_vantage"
    priority = 2
    
    # API 配置
    BASE_URL = "https://www.alphavantage.co/query"
    
    def _initialize(self) -> None:
        """初始化 Alpha Vantage 数据源"""
        self.api_key = os.getenv("ALPHA_VANTAGE_API_KEY", "")
        
        # 免费版限制
        self.rate_limit = 500  # 每天500次
        self._requests_this_minute = 0
        self._minute_reset_time = datetime.now()
    
    async def _make_request(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """发起 API 请求
        
        Args:
            params: 请求参数
            
        Returns:
            响应数据
        """
        if not self.api_key:
            raise ValueError("Alpha Vantage API Key 未配置")
        
        # 检查每分钟限制
        now = datetime.now()
        if (now - self._minute_reset_time).total_seconds() >= 60:
            self._requests_this_minute = 0
            self._minute_reset_time = now
        
        if self._requests_this_minute >= 5:
            # 等待下一分钟
            import asyncio
            wait_time = 60 - (now - self._minute_reset_time).total_seconds()
            if wait_time > 0:
                await asyncio.sleep(wait_time)
            self._requests_this_minute = 0
            self._minute_reset_time = datetime.now()
        
        params["apikey"] = self.api_key
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(self.BASE_URL, params=params) as response:
                    data = await response.json()
                    self._requests_this_minute += 1
                    self.increment_quota()
                    
                    # 检查错误
                    if "Error Message" in data:
                        raise ValueError(data["Error Message"])
                    if "Note" in data:
                        raise ValueError(f"API 限制: {data['Note']}")
                    
                    return data
                    
        except aiohttp.ClientError as e:
            raise RuntimeError(f"Alpha Vantage 请求失败: {e}")
    
    def _parse_symbol(self, symbol: str, market: Market) -> str:
        """解析股票代码
        
        Args:
            symbol: 原始股票代码
            market: 股票市场
            
        Returns:
            Alpha Vantage 格式的股票代码
        """
        symbol = symbol.upper().strip()
        
        if market == Market.HK:
            # Alpha Vantage 港股代码格式
            # 例如：00700.HK -> 00700:HK
            if ".HK" in symbol:
                return symbol.replace(".HK", ":HK")
            else:
                return f"{symbol}:HK"
        elif market == Market.CN:
            # A股格式
            if ".SS" in symbol:
                return symbol.replace(".SS", ":SS")
            elif ".SZ" in symbol:
                return symbol.replace(".SZ", ":SZ")
        
        return symbol
    
    async def get_quote(self, symbol: str, market: Market = Market.US) -> QuoteData:
        """获取股票实时报价
        
        Args:
            symbol: 股票代码
            market: 股票市场
            
        Returns:
            报价数据对象
        """
        av_symbol = self._parse_symbol(symbol, market)
        
        params = {
            "function": "GLOBAL_QUOTE",
            "symbol": av_symbol,
        }
        
        data = await self._make_request(params)
        
        quote_data = data.get("Global Quote", {})
        
        if not quote_data:
            raise ValueError(f"未找到 {symbol} 的报价数据")
        
        quote = QuoteData(
            symbol=symbol.upper().strip(),
            market=market,
            timestamp=datetime.now(),
            source=DataSourceName.ALPHA_VANTAGE,
            raw_data=quote_data,
        )
        
        quote.open = float(quote_data.get("02. open", 0))
        quote.high = float(quote_data.get("03. high", 0))
        quote.low = float(quote_data.get("04. low", 0))
        quote.close = float(quote_data.get("05. price", 0))
        quote.previous_close = float(quote_data.get("08. previous close", 0))
        quote.volume = int(quote_data.get("06. volume", 0))
        
        return quote
    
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
            period: 数据周期
            interval: 数据间隔
            market: 股票市场
            
        Returns:
            历史数据对象
        """
        av_symbol = self._parse_symbol(symbol, market)
        
        # Alpha Vantage 的周期映射
        output_size = "compact" if period in ["1d", "5d", "1mo", "3mo"] else "full"
        
        # 确定 API 函数
        if interval == "1d":
            function = "TIME_SERIES_DAILY"
            key = "Time Series (Daily)"
        elif interval == "1min":
            function = "TIME_SERIES_INTRADAY"
            key = f"Time Series ({interval})"
        elif interval == "1wk":
            function = "TIME_SERIES_WEEKLY"
            key = "Weekly Time Series"
        elif interval == "1mo":
            function = "TIME_SERIES_MONTHLY"
            key = "Monthly Time Series"
        else:
            function = "TIME_SERIES_DAILY"
            key = "Time Series (Daily)"
        
        params = {
            "function": function,
            "symbol": av_symbol,
            "outputsize": output_size,
        }
        
        if function == "TIME_SERIES_INTRADAY":
            params["interval"] = interval
        
        data = await self._make_request(params)
        
        time_series = data.get(key, {})
        
        if not time_series:
            raise ValueError(f"未找到 {symbol} 的历史数据")
        
        # 转换为 DataFrame
        records = []
        for date_str, values in time_series.items():
            record = {
                "date": pd.to_datetime(date_str),
                "open": float(values.get("1. open", 0)),
                "high": float(values.get("2. high", 0)),
                "low": float(values.get("3. low", 0)),
                "close": float(values.get("4. close", 0)),
                "volume": int(values.get("5. volume", 0)),
            }
            records.append(record)
        
        df = pd.DataFrame(records)
        df = df.sort_values("date")
        
        # 根据 period 过滤数据
        if period == "1mo":
            df = df.tail(30)
        elif period == "3mo":
            df = df.tail(90)
        elif period == "6mo":
            df = df.tail(180)
        elif period == "1y":
            df = df.tail(252)
        
        return HistoricalData(
            symbol=symbol.upper().strip(),
            market=market,
            period=period,
data=df,
            source=DataSourceName.ALPHA_VANTAGE,
            start_date=df.iloc[0]["date"].to_pydatetime() if not df.empty else None,
            end_date=df.iloc[-1]["date"].to_pydatetime() if not df.empty else None,
        )
    
    async def get_company_info(self, symbol: str, market: Market = Market.US) -> CompanyInfo:
        """获取公司基本信息
        
        Args:
            symbol: 股票代码
            market: 股票市场
            
        Returns:
            公司信息对象
        """
        av_symbol = self._parse_symbol(symbol, market)
        
        params = {
            "function": "OVERVIEW",
            "symbol": av_symbol,
        }
        
        data = await self._make_request(params)
        
        if not data:
            raise ValueError(f"未找到 {symbol} 的公司信息")
        
        # 解析 IPO 日期
        ipo_date = None
        if data.get("IPODate"):
            try:
                ipo_date = pd.to_datetime(data["IPODate"]).to_pydatetime()
            except Exception:
                pass
        
        company_info = CompanyInfo(
            symbol=symbol.upper().strip(),
            market=market,
            name=data.get("Name", symbol),
            exchange=data.get("Exchange"),
            industry=data.get("Industry"),
            sector=data.get("Sector"),
            website=data.get("Website"),
            description=data.get("Description"),
            ipo_date=ipo_date,
            CEO=data.get("CEO"),
            address=data.get("Address"),
            city=data.get("City"),
            country=data.get("Country"),
            phone=data.get("Phone"),
            raw_data=data,
            source=DataSourceName.ALPHA_VANTAGE,
        )
        
        return company_info
    
    async def get_financials(
        self, 
        symbol: str, 
        period: str = "annual",
        market: Market = Market.US
    ) -> List[FinancialStatement]:
        """获取财务报表数据
        
        Args:
            symbol: 股票代码
            period: 报表周期
            market: 股票市场
            
        Returns:
            财务报表列表
        """
        av_symbol = self._parse_symbol(symbol, market)
        
        statements = []
        
        # income statement
        income_params = {
            "function": "INCOME_STATEMENT",
            "symbol": av_symbol,
        }
        
        try:
            income_data = await self._make_request(income_params)
            annual_reports = income_data.get("annualReports", [])
            quarterly_reports = income_data.get("quarterlyReports", [])
            
            if period in ["annual", "both"]:
                for report in annual_reports:
                    stmt = self._parse_income_statement(symbol, report, "annual")
                    statements.append(stmt)
            
            if period in ["quarterly", "both"]:
                for report in quarterly_reports:
                    stmt = self._parse_income_statement(symbol, report, "quarterly")
                    statements.append(stmt)
                    
        except Exception:
            pass
        
        return statements
    
    def _parse_income_statement(
        self, 
        symbol: str, 
        data: Dict[str, Any],
        period: str
    ) -> FinancialStatement:
        """解析损益表数据
        
        Args:
            symbol: 股票代码
            data: API 返回的原始数据
            period: 报表周期
            
        Returns:
            财务报表对象
        """
        def safe_float(value: str) -> Optional[float]:
            try:
                return float(value) if value else None
            except Exception:
                return None
        
        def parse_date(value: str) -> Optional[datetime]:
            try:
                return pd.to_datetime(value).to_pydatetime()
            except Exception:
                return None
        
        stmt = FinancialStatement(
            symbol=symbol,
            period=period,
            report_date=parse_date(data.get("fiscalDateEnding")) or datetime.now(),
            fiscal_date=parse_date(data.get("fiscalDateEnding")),
            revenue=safe_float(data.get("totalRevenue")),
            gross_profit=safe_float(data.get("grossProfit")),
            operating_income=safe_float(data.get("operatingIncome")),
            net_income=safe_float(data.get("netIncome")),
            eps=safe_float(data.get("eps")),
            raw_data=data,
            source=DataSourceName.ALPHA_VANTAGE,
        )
        
        return stmt
    
    async def search_symbol(self, query: str, market: Market = Market.US) -> List[Dict[str, Any]]:
        """搜索股票代码
        
        Args:
            query: 搜索关键词
            market: 股票市场
            
        Returns:
            搜索结果列表
        """
        params = {
            "function": "SYMBOL_SEARCH",
            "keywords": query,
        }
        
        data = await self._make_request(params)
        
        matches = data.get("bestMatches", [])
        
        results = []
        for match in matches:
            result = {
                "symbol": match.get("1. symbol"),
                "name": match.get("2. name"),
                "type": match.get("3. type"),
                "region": match.get("4. region"),
                "currency": match.get("8. currency"),
            }
            results.append(result)
        
        return results
    
    async def get_forex_rate(self, from_currency: str, to_currency: str) -> float:
        """获取汇率
        
        Args:
            from_currency: 源货币代码
            to_currency: 目标货币代码
            
        Returns:
            汇率
        """
        params = {
            "function": "CURRENCY_EXCHANGE_RATE",
            "from_currency": from_currency.upper(),
            "to_currency": to_currency.upper(),
        }
        
        data = await self._make_request(params)
        
        rate_data = data.get("Realtime Currency Exchange Rate", {})
        
        return float(rate_data.get("5. Exchange Rate", 0))
    
    async def get_crypto_daily(self, symbol: str, market: str = "USD") -> pd.DataFrame:
        """获取加密货币每日数据
        
        Args:
            symbol: 加密货币代码（如 BTC）
            market: 市场货币（如 USD）
            
        Returns:
            每日数据 DataFrame
        """
        params = {
            "function": "DIGITAL_CURRENCY_DAILY",
            "symbol": symbol.upper(),
            "market": market.upper(),
        }
        
        data = await self._make_request(params)
        
        time_series = data.get("Time Series (Digital Currency Daily)", {})
        
        records = []
        for date_str, values in time_series.items():
            record = {
                "date": pd.to_datetime(date_str),
                "open": float(values.get("1a. open (USD)", 0)),
                "high": float(values.get("2a. high (USD)", 0)),
                "low": float(values.get("3a. low (USD)", 0)),
                "close": float(values.get("4a. close (USD)", 0)),
                "volume": float(values.get("5. volume", 0)),
            }
            records.append(record)
        
        return pd.DataFrame(records)
    
    async def get_technical_indicator(
        self, 
        symbol: str, 
        indicator: str = "SMA",
        period: int = 20,
        market: Market = Market.US
    ) -> pd.DataFrame:
        """获取技术指标
        
        Args:
            symbol: 股票代码
            indicator: 指标类型 (SMA, EMA, RSI, MACD 等)
            period: 周期
            market: 股票市场
            
        Returns:
            技术指标数据
        """
        av_symbol = self._parse_symbol(symbol, market)
        
        params = {
            "function": indicator,
            "symbol": av_symbol,
            "interval": "daily",
            "time_period": period,
            "series_type": "close",
        }
        
        data = await self._make_request(params)
        
        # 解析数据
        key = f"Technical Analysis: {indicator}"
        indicator_data = data.get(key, {})
        
        records = []
        for date_str, values in indicator_data.items():
            record = {"date": pd.to_datetime(date_str)}
            for k, v in values.items():
                record[k.lower()] = float(v)
            records.append(record)
        
        return pd.DataFrame(records)
