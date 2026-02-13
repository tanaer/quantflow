"""
QuantFlow 数据采集模块 - Yahoo Finance 数据源

Yahoo Finance 是免费的股票数据源，提供延迟15分钟的市场数据
支持港股和美股
"""

import os
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
import pandas as pd
import yfinance as yf
from tqdm import tqdm

from app.data_sources.base import (
    BaseDataSource,
    QuoteData,
    CompanyInfo,
    HistoricalData,
    FinancialStatement,
    Market,
    DataSourceName,
)


class YahooFinanceDataSource(BaseDataSource):
    """Yahoo Finance 数据源适配器
    
    优点：
    - 完全免费
    - 支持港股和美股
    - 数据类型丰富
    
    缺点：
    - 数据延迟15分钟
    - 有一定请求限制
    """
    
    name = "yahoo_finance"
    priority = 1
    rate_limit = 2000  # 每天请求次数限制
    
    # 港股市场代码映射
    HK_EXCHANGE_MAP = {
        "HK": "HK",
    }
    
    def _initialize(self) -> None:
        """初始化 Yahoo Finance 数据源"""
        # Yahoo Finance 不需要 API Key
        pass
    
    def _get_ticker(self, symbol: str, market: Market) -> str:
        """获取 Yahoo Finance 格式的股票代码
        
        Args:
            symbol: 原始股票代码
            market: 股票市场
            
        Returns:
            Yahoo Finance 格式的股票代码
        """
        symbol = symbol.upper().strip()
        
        if market == Market.HK:
            # 港股需要添加 .HK 后缀
            if not symbol.endswith(".HK"):
                symbol = f"{symbol}.HK"
        elif market == Market.US:
            # 美股不需要额外处理
            pass
        elif market == Market.CN:
            # A股需要添加 .SS（上交所）或 .SZ（深交所）后缀
            if not symbol.endswith((".SS", ".SZ")):
                # 简单判断：6开头为上交所，其他为深交所
                if symbol.startswith("6"):
                    symbol = f"{symbol}.SS"
                else:
                    symbol = f"{symbol}.SZ"
        
        return symbol
    
    def _get_market_from_ticker(self, ticker: str) -> Market:
        """从股票代码判断市场
        
        Args:
            ticker: Yahoo Finance 格式的股票代码
            
        Returns:
            市场枚举
        """
        if ticker.endswith(".HK"):
            return Market.HK
        elif ticker.endswith((".SS", ".SZ")):
            return Market.CN
        else:
            return Market.US
    
    async def get_quote(self, symbol: str, market: Market = Market.US) -> QuoteData:
        """获取股票实时报价
        
        Args:
            symbol: 股票代码
            market: 股票市场
            
        Returns:
            报价数据对象
        """
        ticker = self._get_ticker(symbol, market)
        
        try:
            stock = yf.Ticker(ticker)
            info = stock.info
            
            # 获取历史数据以获取交易日期
            hist = stock.history(period="2d")
            trading_day = None
            if not hist.empty:
                trading_day = hist.index[-1].to_pydatetime()
            
            # 构建报价数据
            quote = QuoteData(
                symbol=symbol.upper().strip(),
                market=market,
                timestamp=datetime.now(),
                trading_day=trading_day,
                source=DataSourceName.YAHOO_FINANCE,
                raw_data=info,
            )
            
            # 价格数据
            quote.open = info.get("open")
            quote.high = info.get("dayHigh")
            quote.low = info.get("dayLow")
            quote.close = info.get("currentPrice")
            quote.previous_close = info.get("previousClose")
            
            # 成交量数据
            quote.volume = info.get("volume")
            quote.avg_volume = info.get("averageVolume")
            
            # 财务指标
            quote.market_cap = info.get("marketCap")
            quote.pe_ratio = info.get("trailingPE")
            quote.dividend_yield = info.get("dividendYield")
            if quote.dividend_yield:
                quote.dividend_yield = quote.dividend_yield * 100  # 转换为百分比
            quote.eps = info.get("trailingEps")
            quote.beta = info.get("beta")
            
            self.increment_quota()
            return quote
            
        except Exception as e:
            raise RuntimeError(f"获取 Yahoo Finance 报价失败: {e}")
    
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
        ticker = self._get_ticker(symbol, market)
        
        try:
            stock = yf.Ticker(ticker)
            
            # Yahoo Finance 的 period 参数映射
            period_map = {
                "1d": "1d",
                "5d": "5d",
                "1mo": "1mo",
                "3mo": "3mo",
                "6mo": "6mo",
                "1y": "1y",
                "2y": "2y",
                "5y": "5y",
                "10y": "10y",
                "max": "max",
            }
            yf_period = period_map.get(period, "1y")
            
            # 获取历史数据
            hist = stock.history(period=yf_period, interval=interval)
            
            if hist.empty:
                raise ValueError(f"未找到 {symbol} 的历史数据")
            
            # 重置索引，将日期作为列
            hist = hist.reset_index()
            
            # 标准化列名
            hist.columns = [col.lower().replace(" ", "_") for col in hist.columns]
            
            # 转换日期格式
if "date" in hist.columns:
                hist["date"] = pd.to_datetime(hist["date"])
            elif "datetime" in hist.columns:
                hist["datetime"] = pd.to_datetime(hist["datetime"])
            
            self.increment_quota()
            
            return HistoricalData(
                symbol=symbol.upper().strip(),
                market=market,
                period=period,
                data=hist,
                source=DataSourceName.YAHOO_FINANCE,
                start_date=hist.iloc[0]["date"].to_pydatetime() if "date" in hist.columns else None,
                end_date=hist.iloc[-1]["date"].to_pydatetime() if "date" in hist.columns else None,
            )
            
        except Exception as e:
            raise RuntimeError(f"获取 Yahoo Finance 历史数据失败: {e}")
    
    async def get_company_info(self, symbol: str, market: Market = Market.US) -> CompanyInfo:
        """获取公司基本信息
        
        Args:
            symbol: 股票代码
            market: 股票市场
            
        Returns:
            公司信息对象
        """
        ticker = self._get_ticker(symbol, market)
        
        try:
            stock = yf.Ticker(ticker)
            info = stock.info
            
            # 解析 IPO 日期
            ipo_date = None
            if info.get("ipoDate"):
                try:
                    ipo_date = pd.to_datetime(info["ipoDate"]).to_pydatetime()
                except Exception:
                    pass
            
            # 构建公司信息
            company_info = CompanyInfo(
                symbol=symbol.upper().strip(),
                market=market,
                name=info.get("shortName", info.get("longName", symbol)),
                exchange=info.get("exchange"),
                industry=info.get("industry"),
                sector=info.get("sector"),
                website=info.get("website"),
                description=info.get("longBusinessSummary"),
                ipo_date=ipo_date,
                CEO=info.get("CEO"),
                address=info.get("address1"),
                city=info.get("city"),
                country=info.get("country"),
                phone=info.get("phone"),
                raw_data=info,
                source=DataSourceName.YAHOO_FINANCE,
            )
            
            self.increment_quota()
            return company_info
            
        except Exception as e:
            raise RuntimeError(f"获取 Yahoo Finance 公司信息失败: {e}")
    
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
        ticker = self._get_ticker(symbol, market)
        
        try:
            stock = yf.Ticker(ticker)
            statements = []
            
            # 获取财务报表
            if period in ["annual", "both"]:
                # 年度报告
                financials = stock.financials
                if not financials.empty:
                    for idx in range(financials.shape[0]):
                        row = financials.iloc[idx]
                        stmt = self._parse_financial_statement(
                            symbol, row, "annual", row.name
                        )
                        statements.append(stmt)
            
            if period in ["quarterly", "both"]:
                # 季度报告
                financials = stock.quarterly_financials
                if not financials.empty:
                    for idx in range(financials.shape[0]):
                        row = financials.iloc[idx]
                        stmt = self._parse_financial_statement(
                            symbol, row, "quarterly", row.name
                        )
                        statements.append(stmt)
            
            self.increment_quota()
            return statements
            
        except Exception as e:
            raise RuntimeError(f"获取 Yahoo Finance 财务报表失败: {e}")
    
    def _parse_financial_statement(
        self, 
        symbol: str, 
        row: pd.Series, 
        period: str,
        report_date: datetime
    ) -> FinancialStatement:
        """解析财务报表数据
        
        Args:
            symbol: 股票代码
            row: 财务报表行数据
            period: 报表周期
            report_date: 报告日期
            
        Returns:
            财务报表对象
        """
        # Yahoo Finance 财务报表列名映射
        column_map = {
            "totalRevenue": "revenue",
            "grossProfit": "gross_profit",
            "operatingIncome": "operating_income",
            "netIncome": "net_income",
            "eps": "eps",
            "totalAssets": "total_assets",
            "totalLiabilities": "total_liabilities",
            "totalStockholderEquity": "total_equity",
            "cash": "cash",
            "inventory": "inventory",
            "operatingCashflow": "operating_cash_flow",
            "investingCashflow": "investing_cash_flow",
            "financingCashflow": "financing_cash_flow",
            "freeCashFlow": "free_cash_flow",
        }
        
        raw_data = row.to_dict()
        
        # 构建财务报表对象
        stmt = FinancialStatement(
            symbol=symbol,
            period=period,
            report_date=report_date,
            raw_data=raw_data,
            source=DataSourceName.YAHOO_FINANCE,
        )
        
        # 映射数据
        for yf_key, attr in column_map.items():
            if yf_key in raw_data:
                setattr(stmt, attr, raw_data[yf_key])
        
        return stmt
    
    async def search_symbol(self, query: str, market: Market = Market.US) -> List[Dict[str, Any]]:
        """搜索股票代码
        
        Args:
            query: 搜索关键词
            market: 股票市场
            
        Returns:
            搜索结果列表
        """
        try:
            # 使用 yfinance 的搜索功能
            search_url = f"https://query1.finance.yahoo.com/v1/finance/search?q={query}&quotesCount=10&newsCount=0"
            
            import aiohttp
            async with aiohttp.ClientSession() as session:
                async with session.get(search_url) as response:
                    if response.status == 200:
                        data = await response.json()
                        results = []
                        
                        for item in data.get("quotes", []):
                            # 过滤市场
                            if market == Market.HK and not item.get("quoteType") == "EQUITY":
                                continue
                            
                            result = {
                                "symbol": item.get("symbol"),
                                "name": item.get("shortname") or item.get("longname", ""),
                                "exchange": item.get("exchange"),
                                "quote_type": item.get("quoteType"),
                            }
                            results.append(result)
                        
                        self.increment_quota()
                        return results
            
            return []
            
        except Exception as e:
            raise RuntimeError(f"搜索 Yahoo Finance 失败: {e}")
    
    async def get_market_summary(self, market: Market = Market.US) -> Dict[str, Any]:
        """获取市场概览
        
        Args:
            market: 市场类型
            
        Returns:
            市场概览数据
        """
        try:
            # 主要指数代码
            if market == Market.US:
                tickers = ["^GSPC", "^DJI", "^IXIC", "^RUT"]  # 标普500, 道琼斯, 纳斯达克, 罗素2000
                names = ["S&P 500", "Dow Jones", "NASDAQ", "Russell 2000"]
            elif market == Market.HK:
                tickers = ["^HSI", "^HSCE", "^HSTECH"]  # 恒生指数, 国企指数, 恒生科技
                names = ["Hang Seng Index", "HSCE Index", "HS Tech Index"]
            else:
                tickers = ["000001.SS", "399001.SZ"]  # 上证指数, 深证成指
                names = ["Shanghai Composite", "Shenzhen Component"]
            
            summary = {}
            for ticker, name in zip(tickers, names):
                stock = yf.Ticker(ticker)
                info = stock.info
                
                summary[name] = {
                    "price": info.get("currentPrice"),
                    "change": info.get("regularMarketChange"),
                    "change_percent": info.get("regularMarketChangePercent"),
                    "volume": info.get("regularMarketVolume"),
                }
            
            self.increment_quota(len(tickers))
            return summary
            
        except Exception as e:
            raise RuntimeError(f"获取市场概览失败: {e}")
    
    async def get_multiple_quotes(self, symbols: List[str], market: Market = Market.US) -> List[QuoteData]:
        """批量获取股票报价
        
        Args:
            symbols: 股票代码列表
            market: 股票市场
            
        Returns:
            报价数据列表
        """
        tickers = [self._get_ticker(s, market) for s in symbols]
        
        try:
            # 使用 yfinance 批量获取
            data = yf.download(tickers, period="1d", progress=False)
            
            quotes = []
            for symbol in symbols:
                ticker = self._get_ticker(symbol, market)
                
                try:
                    if ticker in data.columns.get_level_values(0):
                        close = data["Close"][ticker].iloc[-1]
                        open_price = data["Open"][ticker].iloc[-1]
                        high = data["High"][ticker].iloc[-1]
                        low = data["Low"][ticker].iloc[-1]
                        volume = data["Volume"][ticker].iloc[-1]
                        
                        quote = QuoteData(
                            symbol=symbol.upper().strip(),
                            market=market,
                            timestamp=datetime.now(),
                            open=float(open_price) if pd.notna(open_price) else None,
                            high=float(high) if pd.notna(high) else None,
                            low=float(low) if pd.notna(low) else None,
                            close=float(close) if pd.notna(close) else None,
                            volume=int(volume) if pd.notna(volume) else None,
                            source=DataSourceName.YAHOO_FINANCE,
                        )
                        quotes.append(quote)
                except Exception:
                    continue
            
            self.increment_quota(len(tickers))
            return quotes
            
        except Exception as e:
            raise RuntimeError(f"批量获取 Yahoo Finance 报价失败: {e}")
