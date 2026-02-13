"""
QuantFlow AI 模块 - Agent 基础抽象类
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional, Callable
from datetime import datetime
import logging

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode

from app.ai.llm.gateway import LLMGateway
from app.ai.llm.config import AgentConfig


logger = logging.getLogger(__name__)


# Agent 状态定义
@dataclass
class AgentState:
    """Agent 共享状态"""
    # 消息历史
    messages: List[BaseMessage] = field(default_factory=list)
    
    # 当前任务
    task: str = ""
    task_id: str = ""
    
    # 上下文数据
    context: Dict[str, Any] = field(default_factory=dict)
    
    # 分析结果
    analysis_results: Dict[str, Any] = field(default_factory=dict)
    
    # 风险标记
    risk_flags: List[str] = field(default_factory=list)
    
    # 最终输出
    final_output: str = ""
    
    # 元数据
    current_agent: str = ""
    step: int = 0
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "task": self.task,
            "task_id": self.task_id,
            "context": self.context,
            "analysis_results": self.analysis_results,
            "risk_flags": self.risk_flags,
            "final_output": self.final_output,
            "current_agent": self.current_agent,
            "step": self.step,
            "timestamp": self.timestamp,
        }


class BaseAgent(ABC):
    """Agent 基础抽象类
    
    所有 Agent 都需要继承此类
    """
    
    def __init__(
        self,
        config: AgentConfig,
        llm_gateway: Optional[LLMGateway] = None,
        tools: Optional[List] = None
    ):
        """初始化 Agent
        
        Args:
            config: Agent 配置
            llm_gateway: LLM 网关实例
            tools: 工具列表
        """
        self.config = config
        self.llm_gateway = llm_gateway or get_llm_gateway()
        self.tools = tools or []
        
        # 构建系统提示词
        self.system_prompt = self._build_system_prompt()
    
    def _build_system_prompt(self) -> str:
        """构建系统提示词"""
        prompt = self.config.system_prompt
        
        if self.tools:
            tool_descriptions = "\n可用的工具:\n"
            for tool in self.tools:
                tool_descriptions += f"- {tool.name}: {tool.description}\n"
            prompt += tool_descriptions
        
        return prompt
    
    @property
    def name(self) -> str:
        """Agent 名称"""
        return self.config.name
    
    @property
    def description(self) -> str:
        """Agent 描述"""
        return self.config.description
    
    @property
    def is_enabled(self) -> bool:
        """是否启用"""
        return self.config.enabled
    
    @abstractmethod
    async def execute(self, state: AgentState) -> AgentState:
        """执行 Agent 逻辑
        
        Args:
            state: 当前状态
            
        Returns:
            更新后的状态
        """
        pass
    
    async def think(self, prompt: str, **kwargs) -> str:
        """调用 LLM 进行推理
        
        Args:
            prompt: 提示词
            **kwargs: 其他参数
            
        Returns:
            LLM 回复
        """
        messages = [SystemMessage(content=self.system_prompt)]
        messages.append(HumanMessage(content=prompt))
        
        return await self.llm_gateway.chat(
            messages,
            temperature=self.config.temperature,
            max_tokens=self.config.max_tokens or 4096,
            **kwargs
        )
    
    async def think_with_context(
        self,
        prompt: str,
        context: Dict[str, Any],
        **kwargs
    ) -> str:
        """带上下文的推理
        
        Args:
            prompt: 提示词
            context: 上下文数据
            **kwargs: 其他参数
            
        Returns:
            LLM 回复
        """
        # 构建上下文信息
        context_str = self._format_context(context)
        
        full_prompt = f"""上下文信息:
{context_str}

用户请求:
{prompt}"""
        
        return await self.think(full_prompt, **kwargs)
    
    def _format_context(self, context: Dict[str, Any]) -> str:
        """格式化上下文"""
        lines = []
        for key, value in context.items():
            if isinstance(value, dict):
                lines.append(f"{key}:")
                for k, v in value.items():
                    lines.append(f"  - {k}: {v}")
            elif isinstance(value, list):
                lines.append(f"{key}:")
                for item in value:
                    lines.append(f"  - {item}")
            else:
                lines.append(f"{key}: {value}")
        
        return "\n".join(lines)
    
    def add_to_state(self, state: AgentState, key: str, value: Any) -> AgentState:
        """更新状态"""
        state.context[key] = value
        state.step += 1
        return state
    
    def __repr__(self) -> str:
        return f"<{self.__class__.__name__} name={self.name} enabled={self.is_enabled}>"


class SupervisorAgent(BaseAgent):
    """监督者 Agent
    
    负责任务分解和 Agent 调度
    """
    
    def __init__(self, config: AgentConfig, llm_gateway: Optional[LLMGateway] = None):
        super().__init__(config, llm_gateway)
        
        # 可用的子 Agent
        self.sub_agents: Dict[str, BaseAgent] = {}
    
    def register_sub_agent(self, agent: BaseAgent) -> None:
        """注册子 Agent"""
        self.sub_agents[agent.name] = agent
        logger.info(f"注册子 Agent: {agent.name}")
    
    async def execute(self, state: AgentState) -> AgentState:
        """执行监督者逻辑"""
        # 解析任务
        task = state.task
        
        # 思考并分解任务
        prompt = f"""请分析以下任务，并确定需要调用哪些 Agent：

任务: {task}

可用的 Agent:
{self._list_sub_agents()}

请按以下格式回复：
1. 需要调用的 Agent 列表
2. 每个 Agent 的任务描述
3. 任务执行顺序"""
        
        plan = await self.think(prompt)
        
        # 解析计划
        state.context["execution_plan"] = plan
        state.current_agent = self.name
        state.step += 1
        
        return state
    
    def _list_sub_agents(self) -> str:
        """列出可用的子 Agent"""
        lines = []
        for name, agent in self.sub_agents.items():
            lines.append(f"- {name}: {agent.description}")
        return "\n".join(lines)


class MarketIntelAgent(BaseAgent):
    """市场情报 Agent"""
    
    def __init__(self, config: AgentConfig, llm_gateway: Optional[LLMGateway] = None):
        super().__init__(config, llm_gateway)
    
    async def execute(self, state: AgentState) -> AgentState:
        """执行市场情报分析"""
        symbol = state.context.get("symbol", "")
        query = state.context.get("query", state.task)
        
        prompt = f"""请分析以下股票/市场的情况：

查询: {query}
股票代码: {symbol}

请提供：
1. 最新相关新闻摘要
2. 市场情绪分析（看涨/看跌/中性）
3. 关键影响因素
4. 短期内可能影响股价的事件"""
        
        analysis = await self.think(prompt)
        
        state.analysis_results["market_intel"] = {
            "analysis": analysis,
            "timestamp": datetime.now().isoformat(),
        }
        state.current_agent = self.name
        state.step += 1
        
        return state


class QuantAnalystAgent(BaseAgent):
    """量化分析 Agent"""
    
    def __init__(self, config: AgentConfig, llm_gateway: Optional[LLMGateway] = None):
        super().__init__(config, llm_gateway)
    
    async def execute(self, state: AgentState) -> AgentState:
        """执行量化分析"""
        symbol = state.context.get("symbol", "")
        financial_data = state.context.get("financial_data", {})
        
        prompt = f"""请分析以下股票的财务数据：

股票代码: {symbol}

财务数据:
{self._format_financial_data(financial_data)}

请提供：
1. 关键财务指标分析（营收、利润、现金流）
2. 估值分析（PE、PB、DCF）
3. 与行业对比
4. 投资亮点和风险点"""
        
        analysis = await self.think(prompt)
        
        state.analysis_results["quant_analysis"] = {
            "analysis": analysis,
            "financial_data": financial_data,
            "timestamp": datetime.now().isoformat(),
        }
        state.current_agent = self.name
        state.step += 1
        
        return state
    
    def _format_financial_data(self, data: Dict[str, Any]) -> str:
        """格式化财务数据"""
        if not data:
            return "暂无财务数据"
        
        lines = []
        for key, value in data.items():
            lines.append(f"- {key}: {value}")
        return "\n".join(lines)


class RiskOfficerAgent(BaseAgent):
    """风控 Agent"""
    
    def __init__(self, config: AgentConfig, llm_gateway: Optional[LLMGateway] = None):
        super().__init__(config, llm_gateway)
    
    async def execute(self, state: AgentState) -> AgentState:
        """执行风险评估"""
        symbol = state.context.get("symbol", "")
        market_analysis = state.analysis_results.get("market_intel", {}).get("analysis", "")
        quant_analysis = state.analysis_results.get("quant_analysis", {}).get("analysis", "")
        
        prompt = f"""请评估以下股票的投资风险：

股票代码: {symbol}

市场情报分析:
{market_analysis}

量化分析:
{quant_analysis}

请提供：
1. 主要风险因素（按严重程度排序）
2. 风险等级（高/中/低）
3. 风险缓解建议
4. 警示信号（如有）"""
        
        analysis = await self.think(prompt)
        
        # 提取风险标记
        risk_flags = self._extract_risk_flags(analysis)
        
        state.analysis_results["risk_assessment"] = {
            "analysis": analysis,
            "risk_flags": risk_flags,
            "timestamp": datetime.now().isoformat(),
        }
        state.risk_flags = risk_flags
        state.current_agent = self.name
        state.step += 1
        
        return state
    
    def _extract_risk_flags(self, analysis: str) -> List[str]:
        """提取风险标记"""
        flags = []
        
        risk_keywords = {
            "高风险": ["高风险", "重大风险", "警惕", "警告"],
            "中风险": ["中风险", "注意", "关注"],
            "低风险": ["低风险", "风险可控"],
        }
        
        for level, keywords in risk_keywords.items():
            for keyword in keywords:
                if keyword in analysis:
                    flags.append(f"{level}: {keyword}")
        
        return flags[:5]  # 最多5个风险标记


class ReportWriterAgent(BaseAgent):
    """报告撰写 Agent"""
    
    def __init__(self, config: AgentConfig, llm_gateway: Optional[LLMGateway] = None):
        super().__init__(config, llm_gateway)
    
    async def execute(self, state: AgentState) -> AgentState:
        """生成投资报告"""
        symbol = state.context.get("symbol", "")
        
        # 收集所有分析结果
        market_intel = state.analysis_results.get("market_intel", {}).get("analysis", "")
        quant_analysis = state.analysis_results.get("quant_analysis", {}).get("analysis", "")
        risk_assessment = state.analysis_results.get("risk_assessment", {}).get("analysis", "")
        
        prompt = f"""请整合以下所有分析结果，生成一份专业的投资研究报告：

股票代码: {symbol}

一、市场情报
{market_intel}

二、量化分析
{quant_analysis}

三、风险评估
{risk_assessment}

请按以下结构生成报告：
1. 执行摘要
2. 市场概况
3. 基本面分析
4. 技术面分析
5. 风险评估
6. 投资建议

请使用 Markdown 格式，保持专业、客观的语调。"""
        
        report = await self.think(prompt)
        
        state.final_output = report
        state.analysis_results["final_report"] = {
            "report": report,
            "timestamp": datetime.now().isoformat(),
        }
        state.current_agent = self.name
        state.step += 1
        
        return state


# 导入 get_llm_gateway
from app.ai.llm.gateway import get_llm_gateway
