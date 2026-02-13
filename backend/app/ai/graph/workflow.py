"""
QuantFlow AI 模块 - LangGraph 工作流

基于 LangGraph 的多 Agent 协作工作流
"""

import asyncio
import logging
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime

from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode

from app.ai.llm.gateway import LLMGateway, get_llm_gateway
from app.ai.llm.config import LLMConfig, AgentConfig, DEFAULT_AGENT_CONFIGS
from app.ai.agents.base import (
    AgentState,
    BaseAgent,
    SupervisorAgent,
    MarketIntelAgent,
    QuantAnalystAgent,
    RiskOfficerAgent,
    ReportWriterAgent,
)


logger = logging.getLogger(__name__)


@dataclass
class WorkflowConfig:
    """工作流配置"""
    name: str = "analysis_workflow"
    description: str = "投资分析工作流"
    
    # 是否启用各阶段
    enable_market_intel: bool = True
    enable_quant_analysis: bool = True
    enable_risk_assessment: bool = True
    enable_report_writing: bool = True
    
    # 并行执行
    parallel_analysis: bool = False
    
    # 回调
    on_step_complete: Optional[Callable] = None
    on_error: Optional[Callable] = None


class AnalysisWorkflow:
    """投资分析工作流
    
    基于 LangGraph 的多 Agent 协作框架
    """
    
    def __init__(
        self,
        llm_gateway: Optional[LLMGateway] = None,
        config: Optional[WorkflowConfig] = None
    ):
        """初始化工作流
        
        Args:
            llm_gateway: LLM 网关实例
            config: 工作流配置
        """
        self.llm_gateway = llm_gateway or get_llm_gateway()
        self.config = config or WorkflowConfig()
        
        # 初始化 Agent
        self._initialize_agents()
        
        # 构建图
        self.graph = self._build_graph()
    
    def _initialize_agents(self) -> None:
        """初始化所有 Agent"""
        # Supervisor
        supervisor_config = DEFAULT_AGENT_CONFIGS["supervisor"].__dict__.copy()
        supervisor_config["model"] = self.llm_gateway.config.model
        self.supervisor = SupervisorAgent(
            AgentConfig(**supervisor_config),
            self.llm_gateway
        )
        
        # Market Intelligence Agent
        if self.config.enable_market_intel:
            market_config = DEFAULT_AGENT_CONFIGS["market_intel"].__dict__.copy()
            market_config["model"] = self.llm_gateway.config.model
            self.market_intel = MarketIntelAgent(
                AgentConfig(**market_config),
                self.llm_gateway
            )
        
        # Quantitative Analyst Agent
        if self.config.enable_quant_analysis:
            quant_config = DEFAULT_AGENT_CONFIGS["quant_analyst"].__dict__.copy()
            quant_config["model"] = self.llm_gateway.config.model
            self.quant_analyst = QuantAnalystAgent(
                AgentConfig(**quant_config),
                self.llm_gateway
            )
        
        # Risk Officer Agent
        if self.config.enable_risk_assessment:
            risk_config = DEFAULT_AGENT_CONFIGS["risk_officer"].__dict__.copy()
            risk_config["model"] = self.llm_gateway.config.model
            self.risk_officer = RiskOfficerAgent(
                AgentConfig(**risk_config),
                self.llm_gateway
            )
        
        # Report Writer Agent
        if self.config.enable_report_writing:
            writer_config = DEFAULT_AGENT_CONFIGS["report_writer"].__dict__.copy()
            writer_config["model"] = self.llm_gateway.config.model
            self.report_writer = ReportWriterAgent(
                AgentConfig(**writer_config),
                self.llm_gateway
            )
        
        logger.info("工作流 Agent 初始化完成")
    
    def _build_graph(self) -> StateGraph:
        """构建 LangGraph"""
        
        # 创建图
        workflow = StateGraph(AgentState)
        
        # 添加节点
        workflow.add_node("supervisor", self._supervisor_node)
        
        if self.config.enable_market_intel:
            workflow.add_node("market_intel", self._market_intel_node)
        
        if self.config.enable_quant_analysis:
            workflow.add_node("quant_analyst", self._quant_analyst_node)
        
        if self.config.enable_risk_assessment:
            workflow.add_node("risk_assessment", self._risk_assessment_node)
        
        if self.config.enable_report_writing:
            workflow.add_node("report_writer", self._report_writer_node)
        
        # 设置入口
        workflow.set_entry_point("supervisor")
        
        # 设置边（根据配置）
        self._add_edges(workflow)
        
        # 编译图
        return workflow.compile()
    
    def _add_edges(self, workflow: StateGraph) -> None:
        """添加边"""
        
        # Supervisor -> Market Intel
        if self.config.enable_market_intel:
            workflow.add_edge("supervisor", "market_intel")
        
        # Supervisor -> Quant Analyst
        if self.config.enable_quant_analysis:
            if self.config.parallel_analysis and self.config.enable_market_intel:
                # 并行执行
                pass  # 需要条件边
            else:
                workflow.add_edge("supervisor", "quant_analyst")
        
        # Market Intel -> Risk Assessment
        if self.config.enable_risk_assessment:
            if self.config.enable_market_intel:
                workflow.add_edge("market_intel", "risk_assessment")
        
        # Quant Analyst -> Risk Assessment
        if self.config.enable_risk_assessment:
            if not self.config.enable_market_intel:
                workflow.add_edge("quant_analyst", "risk_assessment")
        
        # Risk Assessment -> Report Writer
        if self.config.enable_report_writing:
            workflow.add_edge("risk_assessment", "report_writer")
        
        # Report Writer -> END
        if self.config.enable_report_writing:
            workflow.add_edge("report_writer", END)
    
    async def _supervisor_node(self, state: AgentState) -> AgentState:
        """Supervisor 节点"""
        logger.info("执行 Supervisor 节点")
        
        # 分析任务
        result = await self.supervisor.execute(state)
        
        # 回调
        if self.config.on_step_complete:
            await self.config.on_step_complete("supervisor", state)
        
        return result
    
    async def _market_intel_node(self, state: AgentState) -> AgentState:
        """Market Intelligence 节点"""
        logger.info("执行 Market Intelligence 节点")
        
        result = await self.market_intel.execute(state)
        
        if self.config.on_step_complete:
            await self.config.on_step_complete("market_intel", state)
        
        return result
    
    async def _quant_analyst_node(self, state: AgentState) -> AgentState:
        """Quantitative Analyst 节点"""
        logger.info("执行 Quantitative Analyst 节点")
        
        result = await self.quant_analyst.execute(state)
        
        if self.config.on_step_complete:
            await self.config.on_step_complete("quant_analyst", state)
        
        return result
    
    async def _risk_assessment_node(self, state: AgentState) -> AgentState:
        """Risk Assessment 节点"""
        logger.info("执行 Risk Assessment 节点")
        
        result = await self.risk_officer.execute(state)
        
        if self.config.on_step_complete:
            await self.config.on_step_complete("risk_assessment", state)
        
        return result
    
    async def _report_writer_node(self, state: AgentState) -> AgentState:
        """Report Writer 节点"""
        logger.info("执行 Report Writer 节点")
        
        result = await self.report_writer.execute(state)
        
        if self.config.on_step_complete:
            await self.config.on_step_complete("report_writer", state)
        
        return result
    
    async def run(
        self,
        query: str,
        symbol: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """运行工作流
        
        Args:
            query: 用户查询
            symbol: 股票代码
            context: 额外上下文
            
        Returns:
            工作流结果
        """
        # 初始化状态
        initial_state = AgentState(
            task=query,
            task_id=datetime.now().strftime("%Y%m%d%H%M%S"),
            context=context or {}
        )
        
        if symbol:
            initial_state.context["symbol"] = symbol
        
        logger.info(f"开始执行工作流: {query}")
        
        try:
            # 执行图
            result = await self.graph.ainvoke(initial_state)
            
            logger.info("工作流执行完成")
            
            return {
                "success": True,
                "task_id": result.task_id,
                "final_report": result.final_output,
                "analysis_results": result.analysis_results,
                "risk_flags": result.risk_flags,
                "steps": result.step,
            }
        
        except Exception as e:
            logger.error(f"工作流执行失败: {e}")
            
            if self.config.on_error:
                await self.config.on_error(e)
            
            return {
                "success": False,
                "error": str(e),
            }
    
    async def run_simple(
        self,
        query: str,
        symbol: Optional[str] = None
    ) -> str:
        """简化运行接口
        
        Args:
            query: 用户查询
            symbol: 股票代码
            
        Returns:
            生成的报告文本
        """
        result = await self.run(query, symbol)
        
        if result.get("success"):
            return result.get("final_report", "No report generated")
        else:
            return f"Error: {result.get('error', 'Unknown error')}"


# 全局工作流实例
_global_workflow: Optional[AnalysisWorkflow] = None


def get_analysis_workflow() -> AnalysisWorkflow:
    """获取全局分析工作流"""
    global _global_workflow
    if _global_workflow is None:
        _global_workflow = AnalysisWorkflow()
    return _global_workflow


def create_analysis_workflow(
    llm_gateway: Optional[LLMGateway] = None,
    config: Optional[WorkflowConfig] = None
) -> AnalysisWorkflow:
    """创建分析工作流"""
    return AnalysisWorkflow(llm_gateway, config)
