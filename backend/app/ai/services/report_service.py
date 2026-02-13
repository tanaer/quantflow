"""
QuantFlow AI 模块 - 报告生成服务

提供一键生成投资分析报告的功能
"""

import logging
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from enum import Enum
from datetime import datetime

from app.ai.llm.gateway import LLMGateway, get_llm_gateway
from app.ai.graph.workflow import AnalysisWorkflow, WorkflowConfig, get_analysis_workflow


logger = logging.getLogger(__name__)


class ReportType(Enum):
    """报告类型"""
    COMPREHENSIVE = "comprehensive"  # 综合分析
    QUICK = "quick"                   # 快速概要
    TECHNICAL = "technical"           # 技术分析
    FUNDAMENTAL = "fundamental"       # 基本面分析
    RISK = "risk"                    # 风险评估
    DAILY = "daily"                  # 每日简报
    WEEKLY = "weekly"                 # 每周总结


class ReportFocus(Enum):
    """报告重点"""
    INVESTMENT = "investment"         # 投资建议
    TRADING = "trading"                # 交易机会
    RESEARCH = "research"              # 研究报告
    RISK = "risk"                      # 风险警示


@dataclass
class ReportRequest:
    """报告请求"""
    symbol: str
    report_type: ReportType = ReportType.COMPREHENSIVE
    focus: ReportFocus = ReportFocus.INVESTMENT
    
    # 数据配置
    include_market_intel: bool = True
    include_quant_analysis: bool = True
    include_risk_assessment: bool = True
    
    # 时间范围
    period: str = "1y"  # 1d, 1w, 1mo, 3mo, 6mo, 1y, 2y, 5y
    
    # 其他
    language: str = "zh"  # zh, en
    output_format: str = "markdown"  # markdown, html, pdf


@dataclass
class ReportResponse:
    """报告响应"""
    success: bool
    report: str = ""
    summary: str = ""
    risk_level: str = ""
    risk_flags: List[str] = None
    
    # 元数据
    symbol: str = ""
    report_type: str = ""
    generated_at: str = ""
    execution_time: float = 0.0
    
    # 错误
    error: str = ""
    
    def __post_init__(self):
        if self.risk_flags is None:
            self.risk_flags = []


class ReportGenerationService:
    """报告生成服务
    
    提供一键生成投资分析报告的功能
    """
    
    def __init__(
        self,
        llm_gateway: Optional[LLMGateway] = None,
        workflow: Optional[AnalysisWorkflow] = None
    ):
        """初始化服务
        
        Args:
            llm_gateway: LLM 网关
            workflow: 分析工作流
        """
        self.llm_gateway = llm_gateway or get_llm_gateway()
        self.workflow = workflow or get_analysis_workflow()
    
    async def generate_report(self, request: ReportRequest) -> ReportResponse:
        """生成投资报告
        
        Args:
            request: 报告请求
            
        Returns:
            报告响应
        """
        start_time = datetime.now()
        
        try:
            # 根据报告类型构建查询
            query = self._build_query(request)
            
            # 获取上下文数据（这里可以接入实际的数据服务）
            context = await self._prepare_context(request)
            
            # 运行分析工作流
            result = await self.workflow.run(
                query=query,
                symbol=request.symbol,
                context=context
            )
            
            # 处理结果
            if result.get("success"):
                return self._build_success_response(
                    request,
                    result,
                    start_time
                )
            else:
                return self._build_error_response(
                    request,
                    result.get("error", "Unknown error"),
                    start_time
                )
        
        except Exception as e:
            logger.error(f"生成报告失败: {e}")
            return self._build_error_response(request, str(e), start_time)
    
    async def generate_comprehensive_report(
        self,
        symbol: str,
        focus_areas: Optional[List[str]] = None
    ) -> ReportResponse:
        """生成综合报告（简化接口）
        
        Args:
            symbol: 股票代码
            focus_areas: 重点领域
            
        Returns:
            报告响应
        """
        focus_areas = focus_areas or ["financial", "technical", "sentiment"]
        
        request = ReportRequest(
            symbol=symbol,
            report_type=ReportType.COMPREHENSIVE,
            focus=ReportFocus.INVESTMENT,
            include_market_intel=True,
            include_quant_analysis=True,
            include_risk_assessment=True,
        )
        
        return await self.generate_report(request)
    
    async def generate_quick_report(
        self,
        symbol: str
    ) -> ReportResponse:
        """生成快速报告（简化接口）
        
        Args:
            symbol: 股票代码
            
        Returns:
            报告响应
        """
        request = ReportRequest(
            symbol=symbol,
            report_type=ReportType.QUICK,
            focus=ReportFocus.TRADING,
            include_market_intel=True,
            include_quant_analysis=False,
            include_risk_assessment=True,
        )
        
        return await self.generate_report(request)
    
    async def generate_daily_brief(
        self,
        symbols: List[str],
        market: str = "US"
    ) -> Dict[str, ReportResponse]:
        """生成每日简报
        
        Args:
            symbols: 股票代码列表
            market: 市场
            
        Returns:
            报告响应字典
        """
        results = {}
        
        for symbol in symbols:
            try:
                request = ReportRequest(
                    symbol=symbol,
                    report_type=ReportType.DAILY,
                    focus=ReportFocus.TRADING,
                    include_market_intel=True,
                    include_quant_analysis=False,
                    include_risk_assessment=True,
                )
                
                result = await self.generate_report(request)
                results[symbol] = result
            
            except Exception as e:
                logger.error(f"生成 {symbol} 简报失败: {e}")
                results[symbol] = self._build_error_response(
                    request if 'request' in locals() else None,
                    str(e),
                    datetime.now()
                )
        
        return results
    
    def _build_query(self, request: ReportRequest) -> str:
        """构建查询"""
        type_queries = {
            ReportType.COMPREHENSIVE: f"生成一份关于 {request.symbol} 的综合投资分析报告",
            ReportType.QUICK: f"快速分析 {request.symbol} 的当前投资机会",
            ReportType.TECHNICAL: f"分析 {request.symbol} 的技术面走势和交易机会",
            ReportType.FUNDAMENTAL: f"分析 {request.symbol} 的基本面和估值",
            ReportType.RISK: f"评估 {request.symbol} 的投资风险",
            ReportType.DAILY: f"生成 {request.symbol} 的每日交易简报",
            ReportType.WEEKLY: f"生成 {request.symbol} 的每周总结",
        }
        
        query = type_queries.get(request.report_type, "")
        
        # 添加语言要求
        if request.language == "zh":
            query += "，请用中文回复"
        
        return query
    
    async def _prepare_context(self, request: ReportRequest) -> Dict[str, Any]:
        """准备上下文数据
        
        这里可以接入实际的数据服务获取财务数据、行情数据等
        """
        context = {
            "symbol": request.symbol,
            "report_type": request.report_type.value,
            "focus": request.focus.value,
            "period": request.period,
            "language": request.language,
            
            # 占位数据，实际应该从数据服务获取
            "financial_data": {
                "note": "数据待接入"
            },
        }
        
        return context
    
    def _build_success_response(
        self,
        request: ReportRequest,
        result: Dict[str, Any],
        start_time: datetime
    ) -> ReportResponse:
        """构建成功响应"""
        execution_time = (datetime.now() - start_time).total_seconds()
        
        # 提取摘要
        report = result.get("final_report", "")
        summary = self._extract_summary(report)
        
        # 风险评估
        risk_flags = result.get("risk_flags", [])
        risk_level = self._assess_risk_level(risk_flags)
        
        return ReportResponse(
            success=True,
            report=report,
            summary=summary,
            risk_level=risk_level,
            risk_flags=risk_flags,
            symbol=request.symbol,
            report_type=request.report_type.value,
            generated_at=datetime.now().isoformat(),
            execution_time=execution_time,
        )
    
    def _build_error_response(
        self,
        request: Optional[ReportRequest],
        error: str,
        start_time: datetime
    ) -> ReportResponse:
        """构建错误响应"""
        execution_time = (datetime.now() - start_time).total_seconds()
        
        return ReportResponse(
            success=False,
            error=error,
            symbol=request.symbol if request else "",
            report_type=request.report_type.value if request else "",
            generated_at=datetime.now().isoformat(),
            execution_time=execution_time,
        )
    
    def _extract_summary(self, report: str) -> str:
        """提取摘要"""
        lines = report.split("\n")
        
        # 查找执行摘要部分
        in_summary = False
        summary_lines = []
        
        for line in lines:
            if "执行摘要" in line or "摘要" in line:
                in_summary = True
                continue
            
            if in_summary:
                if line.startswith("#") or line.strip() == "":
                    break
                summary_lines.append(line)
        
        if summary_lines:
            summary = " ".join(summary_lines[:3])
            return summary[:200] + "..." if len(summary) > 200 else summary
        
        # 如果没有摘要，返回前几行
        return " ".join(lines[:3])[:200]
    
    def _assess_risk_level(self, risk_flags: List[str]) -> str:
        """评估风险等级"""
        if not risk_flags:
            return "低"
        
        high_risk_count = sum(1 for flag in risk_flags if "高风险" in flag)
        
        if high_risk_count >= 2:
            return "高"
        elif high_risk_count >= 1:
            return "中"
        else:
            return "低"
    
    async def health_check(self) -> bool:
        """健康检查"""
        try:
            return await self.llm_gateway.health_check()
        except Exception:
            return False


# 全局服务实例
_global_service: Optional[ReportGenerationService] = None


def get_report_service() -> ReportGenerationService:
    """获取全局报告生成服务"""
    global _global_service
    if _global_service is None:
        _global_service = ReportGenerationService()
    return _global_service
