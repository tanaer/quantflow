"""
QuantFlow AI 模块 - 工具注册表

定义可用的工具供 Agent 调用
"""

from typing import Dict, Any, Callable, List, Optional
from dataclasses import dataclass
from enum import Enum
import logging
import json

logger = logging.getLogger(__name__)


class ToolCategory(Enum):
    """工具类别"""
    STOCK = "stock"           # 股票相关
    ANALYSIS = "analysis"     # 分析相关
    WEB = "web"             # 网页相关
    DATA = "data"           # 数据相关
    UTILITY = "utility"     # 工具类


@dataclass
class Tool:
    """工具定义"""
    name: str
    description: str
    category: ToolCategory
    parameters: Dict[str, Any]
    handler: Optional[Callable] = None
    
    def __post_init__(self):
        if self.handler is None:
            self.handler = self._default_handler
    
    def _default_handler(self, **kwargs) -> str:
        """默认处理器"""
        return f"Tool {self.name} called with: {json.dumps(kwargs)}"


class ToolRegistry:
    """工具注册表
    
    管理所有可用的工具
    """
    
    def __init__(self):
        self._tools: Dict[str, Tool] = {}
        self._initialize_default_tools()
    
    def _initialize_default_tools(self) -> None:
        """初始化默认工具"""
        
        # 股票查询工具
        self.register_tool(Tool(
            name="get_stock_quote",
            description="获取股票实时报价",
            category=ToolCategory.STOCK,
            parameters={
                "symbol": {"type": "string", "description": "股票代码"},
                "market": {"type": "string", "description": "市场 (us/hk)", "default": "us"}
            }
        ))
        
        self.register_tool(Tool(
            name="get_stock_history",
            description="获取股票历史数据",
            category=ToolCategory.STOCK,
            parameters={
                "symbol": {"type": "string", "description": "股票代码"},
                "period": {"type": "string", "description": "时间周期", "default": "1y"},
                "market": {"type": "string", "description": "市场", "default": "us"}
            }
        ))
        
        self.register_tool(Tool(
            name="get_company_info",
            description="获取公司基本信息",
            category=ToolCategory.STOCK,
            parameters={
                "symbol": {"type": "string", "description": "股票代码"},
                "market": {"type": "string", "description": "市场", "default": "us"}
            }
        ))
        
        self.register_tool(Tool(
            name="get_financials",
            description="获取财务报表数据",
            category=ToolCategory.STOCK,
            parameters={
                "symbol": {"type": "string", "description": "股票代码"},
                "period": {"type": "string", "description": "报表周期", "default": "annual"},
                "market": {"type": "string", "description": "市场", "default": "us"}
            }
        ))
        
        # 分析工具
        self.register_tool(Tool(
            name="calculate_valuation",
            description="计算估值指标 (PE, PB, DCF)",
            category=ToolCategory.ANALYSIS,
            parameters={
                "symbol": {"type": "string", "description": "股票代码"},
                "method": {"type": "string", "description": "估值方法"}
            }
        ))
        
        self.register_tool(Tool(
            name="technical_analysis",
            description="技术分析 (均线、趋势、支撑阻力)",
            category=ToolCategory.ANALYSIS,
            parameters={
                "symbol": {"type": "string", "description": "股票代码"},
                "indicators": {"type": "array", "description": "技术指标列表"}
            }
        ))
        
        self.register_tool(Tool(
            name="risk_assessment",
            description="风险评估",
            category=ToolCategory.ANALYSIS,
            parameters={
                "symbol": {"type": "string", "description": "股票代码"},
                "risk_types": {"type": "array", "description": "风险类型"}
            }
        ))
        
        # 网页搜索工具
        self.register_tool(Tool(
            name="web_search",
            description="网页搜索",
            category=ToolCategory.WEB,
            parameters={
                "query": {"type": "string", "description": "搜索关键词"},
                "max_results": {"type": "integer", "description": "最大结果数", "default": 5}
            }
        ))
        
        self.register_tool(Tool(
            name="news_search",
            description="搜索新闻",
            category=ToolCategory.WEB,
            parameters={
                "query": {"type": "string", "description": "搜索关键词"},
                "date_from": {"type": "string", "description": "开始日期"}
            }
        ))
        
        # 数据工具
        self.register_tool(Tool(
            name="get_market_summary",
            description="获取市场概览",
            category=ToolCategory.DATA,
            parameters={
                "market": {"type": "string", "description": "市场 (us/hk)"}
            }
        ))
        
        self.register_tool(Tool(
            name="get_sector_performance",
            description="获取行业表现",
            category=ToolCategory.DATA,
            parameters={
                "market": {"type": "string", "description": "市场"},
                "period": {"type": "string", "description": "时间周期"}
            }
        ))
        
        logger.info(f"已注册 {len(self._tools)} 个工具")
    
    def register_tool(self, tool: Tool) -> None:
        """注册工具"""
        self._tools[tool.name] = tool
        logger.info(f"已注册工具: {tool.name}")
    
    def get_tool(self, name: str) -> Optional[Tool]:
        """获取工具"""
        return self._tools.get(name)
    
    def list_tools(self, category: Optional[ToolCategory] = None) -> List[Tool]:
        """列出工具"""
        if category:
            return [t for t in self._tools.values() if t.category == category]
        return list(self._tools.values())
    
    def get_tool_schemas(self) -> List[Dict[str, Any]]:
        """获取工具 schema（用于 LLM 函数调用）"""
        schemas = []
        
        for tool in self._tools.values():
            schema = {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": {
                        "type": "object",
                        "properties": {},
                        "required": []
                    }
                }
            }
            
            # 填充参数
            for param_name, param_info in tool.parameters.items():
                schema["function"]["parameters"]["properties"][param_name] = {
                    "type": param_info.get("type", "string"),
                    "description": param_info.get("description", "")
                }
                
                if param_info.get("required", False):
                    schema["function"]["parameters"]["required"].append(param_name)
            
            schemas.append(schema)
        
        return schemas
    
    async def execute_tool(self, name: str, **kwargs) -> Any:
        """执行工具"""
        tool = self.get_tool(name)
        
        if not tool:
            raise ValueError(f"Unknown tool: {name}")
        
        try:
            # 如果有处理器则调用
            if tool.handler:
                result = tool.handler(**kwargs)
                if hasattr(result, '__await__'):
                    result = await result
                return result
            
            return f"Tool {name} executed"
        
        except Exception as e:
            logger.error(f"Tool {name} execution failed: {e}")
            raise


# 全局工具注册表
_global_registry: Optional[ToolRegistry] = None


def get_tool_registry() -> ToolRegistry:
    """获取全局工具注册表"""
    global _global_registry
    if _global_registry is None:
        _global_registry = ToolRegistry()
    return _global_registry
