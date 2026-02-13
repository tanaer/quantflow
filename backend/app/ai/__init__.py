# QuantFlow AI 模块

"""
QuantFlow AI 集成模块

支持功能：
- 统一的 LLM 网关（支持 OpenAI、DeepSeek、Anthropic 等）
- 多 Agent 协作框架（LangGraph）
- 投资分析工作流
- AI 报告生成
"""

from app.ai.llm.gateway import LLMGateway, get_llm_gateway
from app.ai.llm.config import LLMConfig, AgentConfig, LLMProvider
from app.ai.graph.workflow import AnalysisWorkflow, WorkflowConfig, get_analysis_workflow
from app.ai.services.report_service import (
    ReportGenerationService,
    ReportService,
    get_report_service,
    ReportType,
    ReportFocus,
    ReportRequest,
    ReportResponse,
)

# 导出主要类
__all__ = [
    # LLM
    "LLMGateway",
    "get_llm_gateway",
    "LLMConfig",
    "LLMProvider",
    # Workflow
    "AnalysisWorkflow",
    "WorkflowConfig",
    "get_analysis_workflow",
    # Report Service
    "ReportGenerationService",
    "get_report_service",
    "ReportType",
    "ReportFocus",
    "ReportRequest",
    "ReportResponse",
]
