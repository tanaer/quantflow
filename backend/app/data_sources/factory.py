"""
QuantFlow 数据采集模块 - 数据源工厂类

负责创建和管理数据源实例
"""

from typing import Dict, Optional, Type, List
import logging

from app.data_sources.base import BaseDataSource, DataSourceName, Market


logger = logging.getLogger(__name__)


class DataSourceFactory:
    """数据源工厂类
    
    负责创建各种数据源实例，并维护注册表
    """
    
    # 数据源注册表
    _registry: Dict[DataSourceName, Type[BaseDataSource]] = {}
    
    @classmethod
    def register(cls, name: DataSourceName, source_class: Type[BaseDataSource]) -> None:
        """注册数据源
        
        Args:
            name: 数据源名称
            source_class: 数据源类
        """
        if name in cls._registry:
            logger.warning(f"数据源 {name.value} 已存在，将被覆盖")
        
        cls._registry[name] = source_class
        logger.info(f"已注册数据源: {name.value}")
    
    @classmethod
    def create(cls, name: DataSourceName, config: Optional[Dict] = None) -> BaseDataSource:
        """创建数据源实例
        
        Args:
            name: 数据源名称
            config: 数据源配置
            
        Returns:
            数据源实例
            
        Raises:
            ValueError: 如果数据源未注册
        """
        if name not in cls._registry:
            raise ValueError(f"未注册的数据源: {name.value}")
        
        source_class = cls._registry[name]
        return source_class(config or {})
    
    @classmethod
    def create_all(cls, configs: Dict[str, Dict]) -> Dict[DataSourceName, BaseDataSource]:
        """批量创建数据源实例
        
        Args:
            configs: 数据源配置字典，key 为数据源名称
            
        Returns:
            数据源实例字典
        """
        instances = {}
        
        for name_str, config in configs.items():
            try:
                name = DataSourceName(name_str)
                source = cls.create(name, config)
                
                # 检查是否启用
                if config.get("enabled", True):
                    instances[name] = source
                    logger.info(f"已创建数据源实例: {name.value}")
                else:
                    logger.info(f"数据源 {name.value} 已禁用")
                    
            except ValueError as e:
                logger.error(f"创建数据源失败: {e}")
            except Exception as e:
                logger.error(f"创建数据源 {name_str} 时发生错误: {e}")
        
        return instances
    
    @classmethod
    def get_registered_sources(cls) -> List[DataSourceName]:
        """获取已注册的数据源列表
        
        Returns:
            已注册的数据源名称列表
        """
        return list(cls._registry.keys())
    
    @classmethod
    def is_registered(cls, name: DataSourceName) -> bool:
        """检查数据源是否已注册
        
        Args:
            name: 数据源名称
            
        Returns:
            是否已注册
        """
        return name in cls._registry


# 自动注册内置数据源
def _register_builtin_sources() -> None:
    """自动注册内置数据源"""
    from app.data_sources.yahoo_finance import YahooFinanceDataSource
    from app.data_sources.alpha_vantage import AlphaVantageDataSource
    
    # 注册 Yahoo Finance
    DataSourceFactory.register(
        DataSourceName.YAHOO_FINANCE,
        YahooFinanceDataSource
    )
    
    # 注册 Alpha Vantage
    DataSourceFactory.register(
        DataSourceName.ALPHA_VANTAGE,
        AlphaVantageDataSource
    )
    
    logger.info("内置数据源注册完成")


# 模块加载时自动注册
_register_builtin_sources()
