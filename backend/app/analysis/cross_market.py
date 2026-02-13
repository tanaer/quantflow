"""
QuantFlow 价格错配检测引擎 - 跨市场套利分析器

通过比较同一公司在不同市场的上市价格来发现套利机会
支持港股与美股同公司的价格差异检测
"""

import logging
from typing import List, Dict, Optional, Tuple
from datetime import datetime

from app.analysis.base import BaseAnalyzer, AnalyzerConfig
from app.analysis.models import (
    Signal,
    SignalType,
    SignalDirection,
    Stock,
)


logger = logging.getLogger(__name__)


# 港股与美股同公司映射表（示例）
CROSS_LISTED_STOCKS = {
    # 互联网公司
    "9988.HK": "BABA",    # 阿里巴巴
    "9988": "BABA",
    "0700.HK": "TCEHY",   # 腾讯控股
    "0700": "TCEHY",
    "3690.HK": "MTCH",    # 美团
    "3690": "MTCH",
    "1024.HK": "KDLK",    # 快手
    "1024": "KDLK",
    
    # 金融科技
    "6060.HK": "SHG",     # 众安在线
    "6060": "SHG",
    
    # 电商/零售
    "9618.HK": "JD",      # 京东
    "9618": "JD",
    "1810.HK": "XPEV",    # 小米
    "1810": "XPEV",
    
    # 半导体
    "0981.HK": "SMIC",    # 中芯国际
    "0981": "SMIC",
    
    # 汽车
    "1211.HK": "BYDDY",   # 比亚迪
    "1211": "BYDDY",
    
    # 医药
    "0185.HK": "ZTO",     # 复星医药
    "0185": "ZTO",
    
    # 通信
    "0762.HK": "CHT",     # 中国移动
    "0762": "CHT",
    
    # 地产/综合
    # 可扩展更多映射
}


class CrossMarketArbitrageAnalyzer(BaseAnalyzer):
    """跨市场套利分析器
    
    通过比较同一公司在港股和美股上市的价格差异来发现套利机会
    
    常见场景：
    1. 港股上市的公司在美股有ADR
    2. 同一公司同时在港股和美股上市
    
    套利逻辑：
    - 理论上两种形式的价格应该相近（考虑汇率因素）
    - 存在显著差异时可能存在套利机会
    - 需要考虑市场流动性、汇率波动、交易成本等因素
    """
    
    name = "cross_market"
    description = "跨市场套利分析 - 港股与美股价格差异"
    signal_type = SignalType.CROSS_MARKET
    
    def _initialize(self) -> None:
        """初始化分析器"""
        # 溢价/折价阈值配置
        self.premium_threshold = self.config.parameters.get("premium_threshold", 0.15)  # 15% 触发
        self.discount_threshold = self.config.parameters.get("discount_threshold", 0.15)  # 15% 触发
        
        # 最小市值要求（筛选流动性好的标的）
        self.min_market_cap = self.config.parameters.get("min_market_cap", 5_000_000_000)
        
        # 汇率
        self.usd_hkd_rate = self.config.parameters.get("usd_hkd_rate", 7.75)
        
        # 跨上市股票映射
        self.cross_listed_map = CROSS_LISTED_STOCKS.copy()
        
        # 数据源管理器（用于获取跨市场数据）
        self._data_manager = None
    
    def set_data_manager(self, data_manager) -> None:
        """设置数据源管理器
        
        Args:
            data_manager: 数据源管理器实例
        """
        self._data_manager = data_manager
    
    async def analyze(self, stocks: List[Stock]) -> List[Signal]:
        """执行跨市场套利分析
        
        Args:
            stocks: 待分析的股票列表
            
        Returns:
            信号列表
        """
        signals = []
        
        # 预处理
        stocks = await self.pre_analyze(stocks)
        
        # 筛选在港股上市的股票
        hk_stocks = [s for s in stocks if s.market == "hk"]
        
        logger.info(f"跨市场分析: 共 {len(hk_stocks)} 只港股")
        
        for hk_stock in hk_stocks:
            # 检查是否有对应的美股
            us_symbol = self._get_us_symbol(hk_stock.symbol)
            
            if not us_symbol:
                continue
            
            # 检查市值
            if hk_stock.market_cap < self.min_market_cap:
                continue
            
            # 获取美股数据
            us_stock = await self._get_us_stock(us_symbol)
            
            if not us_stock:
                continue
            
            # 计算价格差异
            price_diff = await self._calculate_price_diff(hk_stock, us_stock)
            
            if price_diff:
                signal = await self._create_arbitrage_signal(hk_stock, us_stock, price_diff)
                if signal:
                    signals.append(signal)
        
        # 后处理
        signals = await self.post_analyze(signals)
        
        return signals
    
    def _get_us_symbol(self, hk_symbol: str) -> Optional[str]:
        """获取对应的美股代码
        
        Args:
            hk_symbol: 港股代码
            
        Returns:
            美股代码或 None
        """
        # 尝试直接映射
        us_symbol = self.cross_listed_map.get(hk_symbol)
        if us_symbol:
            return us_symbol
        
        # 尝试添加 .HK 后缀后映射
        hk_with_suffix = f"{hk_symbol}.HK"
        return self.cross_listed_map.get(hk_with_suffix)
    
    async def _get_us_stock(self, us_symbol: str) -> Optional[Stock]:
        """获取美股数据
        
        Args:
            us_symbol: 美股代码
            
        Returns:
            股票对象或 None
        """
        if not self._data_manager:
            return None
        
        try:
            # 获取美股报价
            quote = await self._data_manager.get_quote(us_symbol, "us")
            
            if not quote:
                return None
            
            # 转换为 Stock 对象
            stock = Stock(
                symbol=us_symbol,
                market="us",
                current_price=quote.close or 0,
                high_price=quote.high or 0,
                low_price=quote.low or 0,
                volume=quote.volume or 0,
                market_cap=quote.market_cap or 0,
                pe_ratio=quote.pe_ratio,
            )
            
            return stock
            
        except Exception as e:
            logger.warning(f"获取美股数据失败 {us_symbol}: {e}")
            return None
    
    async def _calculate_price_diff(
        self,
        hk_stock: Stock,
        us_stock: Stock
    ) -> Optional[Dict]:
        """计算跨市场价格差异
        
        Args:
            hk_stock: 港股对象
            us_stock: 美股对象
            
        Returns:
            价格差异数据或 None
        """
        if not hk_stock.current_price or not us_stock.current_price:
            return None
        
        # 将港股价格转换为美元（假设汇率）
        hk_price_usd = hk_stock.current_price / self.usd_hkd_rate
        
        # 计算溢价/折价
        price_diff = (us_stock.current_price - hk_price_usd) / hk_price_usd
        
        # 计算绝对差异
        abs_diff = abs(us_stock.current_price - hk_price_usd)
        
        return {
            "hk_price": hk_stock.current_price,
            "hk_price_usd": hk_price_usd,
            "us_price": us_stock.current_price,
            "diff_percent": price_diff,
            "abs_diff": abs_diff,
        }
    
    async def _create_arbitrage_signal(
        self,
        hk_stock: Stock,
        us_stock: Stock,
        price_diff: Dict
    ) -> Optional[Signal]:
        """创建套利信号
        
        Args:
            hk_stock: 港股对象
            us_stock: 美股对象
            price_diff: 价格差异数据
            
        Returns:
            信号对象或 None
        """
        diff_percent = price_diff["diff_percent"]
        
        # 判断是溢价还是折价
        if diff_percent > self.premium_threshold:
            # 美股溢价 - 港股相对便宜
            direction = SignalDirection.BULLISH
            confidence = min(1.0, (diff_percent - self.premium_threshold) * 5 + 0.5)
            
            title = f"{hk_stock.symbol} - 港股相对美股折价"
            description = (
                f"港股 ({price_diff['hk_price']:.2f} HKD) "
                f"相对美股 ({price_diff['us_price']:.2f} USD) "
                f"折价 {abs(diff_percent)*100:.1f}%"
            )
            reason = (
                f"跨市场套利: 港股便宜 {abs(diff_percent)*100:.1f}%，"
                f"预期价格收敛"
            )
            
        elif diff_percent < -self.discount_threshold:
            # 美股折价 - 港股相对贵
            direction = SignalDirection.BEARISH
            confidence = min(1.0, (abs(diff_percent) - self.discount_threshold) * 5 + 0.5)
            
            title = f"{hk_stock.symbol} - 港股相对美股溢价"
            description = (
                f"港股 ({price_diff['hk_price']:.2f} HKD) "
                f"相对美股 ({price_diff['us_price']:.2f} USD) "
                f"溢价 {abs(diff_percent)*100:.1f}%"
            )
            reason = (
                f"跨市场套利: 港股贵 {abs(diff_percent)*100:.1f}%，"
                f"预期价格收敛"
            )
        
        else:
            # 差异在正常范围内
            return None
        
        signal = self.create_signal(
            stock=hk_stock,
            direction=direction,
            confidence=confidence,
            title=title,
            description=description,
            reason=reason,
            current_value=price_diff["hk_price"],
            target_value=price_diff["us_price"] * self.usd_hkd_rate,
            premium=diff_percent if diff_percent > 0 else None,
            discount=-diff_percent if diff_percent < 0 else None,
            related_stocks=[us_stock.symbol],
        )
        
        # 添加更多元数据
        signal.metadata["us_symbol"] = us_stock.symbol
        signal.metadata["us_price"] = us_stock.current_price
        signal.metadata["hk_price"] = hk_stock.current_price
        signal.metadata["exchange_rate"] = self.usd_hkd_rate
        
        return signal


class ADRPremiumAnalyzer(BaseAnalyzer):
    """ADR 溢价分析器
    
    专门分析美国存托凭证 (ADR) 与其对应港股的溢价/折价情况
    """
    
    name = "adr_premium"
    description = "ADR溢价分析 - 美国存托凭证价格差异"
    signal_type = SignalType.CROSS_MARKET
    
    def _initialize(self) -> None:
        self.premium_alert_threshold = self.config.parameters.get("premium_alert_threshold", 0.10)
        self.discount_alert_threshold = self.config.parameters.get("discount_alert_threshold", 0.10)
        
        # 常见的 ADR 映射
        self.adr_map = {
            "BABA": "9988.HK",   # 阿里巴巴
            "TCEHY": "0700.HK",  # 腾讯
            "JD": "9618.HK",     # 京东
            "NIO": "0981.HK",    # 蔚来
            "XPEV": "1810.HK",   # 小鹏
            "LI": "2015.HK",     # 理想
            "BILI": "9626.HK",   # 哔哩哔哩
            "DOYU": "DYGI",      # 斗鱼
            "VIPS": "VIPS",      # 唯品会
            "TAL": "TAL",        # 好未来
            "EDU": "EDU",        # 新东方
            "BZUN": "BZUN",      # 宝尊电商
        }
    
    async def analyze(self, stocks: List[Stock]) -> List[Signal]:
        """执行 ADR 溢价分析
        
        Args:
            stocks: 待分析的股票列表（应该是美股）
            
        Returns:
            信号列表
        """
        signals = []
        
        # 只分析美股
        us_stocks = [s for s in stocks if s.market == "us"]
        
        for us_stock in us_stocks:
            # 检查是否是 ADR
            hk_symbol = self._get_hk_symbol(us_stock.symbol)
            
            if not hk_symbol:
                continue
            
            # 这里需要获取对应的港股数据
            # 简化处理，实际需要从数据源获取
            # ...
        
        return signals
    
    def _get_hk_symbol(self, us_symbol: str) -> Optional[str]:
        """获取对应的港股代码"""
        return self.adr_map.get(us_symbol)
