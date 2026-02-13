"""
QuantFlow 后端应用入口

主应用文件，初始化所有组件并启动服务
"""

import os
import logging
from contextlib import asynccontextmanager
from typing import Optional, Dict, Any
from datetime import datetime

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.data_sources import DataSourceManager, DataSourceName
from app.analysis import MismatchDetectionEngine, EngineConfig
from app.notifications import NotificationManager, NotificationConfig

# AI 模块导入
try:
    from app.ai import (
        LLMGateway,
        get_llm_gateway,
        get_analysis_workflow,
        get_report_service,
        ReportType,
        ReportFocus,
    )
    # Swarm 导入
    from app.ai.agents.swarm import (
        AgentSwarm,
        InvestmentAnalysisSwarm,
        get_investment_swarm,
        create_custom_swarm,
    )
    AI_AVAILABLE = True
except ImportError:
    AI_AVAILABLE = False
    logger.warning("AI 模块未安装，部分功能不可用")


# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


# 全局组件
data_source_manager: Optional[DataSourceManager] = None
detection_engine: Optional[MismatchDetectionEngine] = None
notification_manager: Optional[NotificationManager] = None
llm_gateway: Optional[LLMGateway] = None
analysis_workflow = None
report_service = None


# 应用状态
class AppState:
    """应用状态"""
    started_at: Optional[datetime] = None
    is_ready: bool = False
    version: str = "1.0.0"


app_state = AppState()


# 数据模型
class HealthResponse(BaseModel):
    """健康检查响应"""
    status: str
    version: str
    started_at: str
    is_ready: bool
    components: Dict[str, Any]


class StockQuoteRequest(BaseModel):
    """股票报价请求"""
    symbol: str
    market: str = "us"


class ScanRequest(BaseModel):
    """扫描请求"""
    strategies: Optional[list] = None
    min_confidence: float = 0.5


class AlertRequest(BaseModel):
    """告警请求"""
    symbol: str
    target_price: float
    alert_type: str  # "above" or "below"


def create_app() -> FastAPI:
    """创建 FastAPI 应用"""
    
    app = FastAPI(
        title="QuantFlow API",
        description="智能投资分析系统 API",
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
    )
    
    # CORS 中间件
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # 初始化事件
    @app.on_event("startup")
    async def startup_event():
        """应用启动"""
        logger.info("QuantFlow 应用启动中...")
        
        global data_source_manager, detection_engine, notification_manager
        
        # 1. 初始化数据源管理器
        data_source_configs = {
            "yahoo_finance": {
                "enabled": True,
                "priority": 1,
                "rate_limit": 2000,
            },
            "alpha_vantage": {
                "enabled": bool(os.getenv("ALPHA_VANTAGE_API_KEY")),
                "priority": 2,
            },
        }
        
        data_source_manager = DataSourceManager(data_source_configs)
        logger.info("数据源管理器初始化完成")
        
        # 2. 初始化检测引擎
        engine_config = EngineConfig(
            analyzers={
                "relative_value": {"enabled": True},
                "peg": {"enabled": True},
                "dividend_yield": {"enabled": True},
                "cross_market": {"enabled": True},
                "technical_pattern": {"enabled": True},
            },
            min_confidence=0.5,
            max_signals=100,
        )
        
        detection_engine = MismatchDetectionEngine(
            data_source_manager,
            engine_config
        )
        logger.info("检测引擎初始化完成")
        
        # 3. 初始化通知管理器
        notification_config = NotificationConfig(
            telegram_enabled=bool(os.getenv("TELEGRAM_BOT_TOKEN")),
            telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN"),
            telegram_chat_id=os.getenv("TELEGRAM_CHAT_ID"),
        )
        
        notification_manager = NotificationManager(notification_config)
        logger.info("通知管理器初始化完成")

        # 4. 初始化 AI 模块
        global llm_gateway, analysis_workflow, report_service
        if AI_AVAILABLE:
            try:
                llm_gateway = get_llm_gateway()
                analysis_workflow = get_analysis_workflow()
                report_service = get_report_service()
                logger.info("AI 模块初始化完成")
            except Exception as e:
                logger.warning(f"AI 模块初始化失败: {e}")
        
        # 更新状态
        app_state.started_at = datetime.now()
        app_state.is_ready = True
        
        logger.info("QuantFlow 应用启动完成")
    
    # 关闭事件
    @app.on_event("shutdown")
    async def shutdown_event():
        """应用关闭"""
        logger.info("QuantFlow 应用关闭中...")
        
        global detection_engine
        
        if detection_engine:
            await detection_engine.stop_periodic_scan()
        
        app_state.is_ready = False
        logger.info("QuantFlow 应用已关闭")
    
    # 健康检查
    @app.get("/health", response_model=HealthResponse)
    async def health_check():
        """健康检查"""
        components = {}
        
        # 检查数据源
        if data_source_manager:
            source_status = data_source_manager.get_status()
            components["data_sources"] = {
                name: status.available
                for name, status in source_status.items()
            }
        
        # 检查检测引擎
        if detection_engine:
            components["detection_engine"] = {
                "signals": len(detection_engine._signals),
                "analyzers": len(detection_engine._analyzers),
            }
        
        # 检查通知器
        if notification_manager:
            notifier_status = await notification_manager.health_check_all()
            components["notifiers"] = notifier_status
        
        return HealthResponse(
            status="healthy" if app_state.is_ready else "starting",
            version=app_state.version,
            started_at=app_state.started_at.isoformat() if app_state.started_at else "",
            is_ready=app_state.is_ready,
            components=components,
        )
    
    # 股票报价接口
    @app.post("/api/v1/stocks/quote")
    async def get_stock_quote(request: StockQuoteRequest):
        """获取股票报价"""
        from app.data_sources import Market
        
        try:
            market = Market.US if request.market == "us" else Market.HK
            quote = await data_source_manager.get_quote(
                request.symbol,
                market
            )
            
            return {
                "success": True,
                "data": quote.to_dict() if quote else None,
            }
            
        except Exception as e:
            logger.error(f"获取报价失败: {e}")
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={"success": False, "error": str(e)}
            )
    
    # 批量获取报价
    @app.post("/api/v1/stocks/quotes")
    async def get_multiple_quotes(symbols: list, market: str = "us"):
        """批量获取股票报价"""
        from app.data_sources import Market
        
        try:
            m = Market.US if market == "us" else Market.HK
            quotes = await data_source_manager.get_multiple_quotes(symbols, m)
            
            return {
                "success": True,
                "data": {
                    symbol: quote.to_dict()
                    for symbol, quote in quotes.items()
                },
            }
            
        except Exception as e:
            logger.error(f"批量获取报价失败: {e}")
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={"success": False, "error": str(e)}
            )
    
    # 股票历史数据
    @app.get("/api/v1/stocks/{symbol}/history")
    async def get_stock_history(
        symbol: str,
        period: str = "1y",
        interval: str = "1d",
        market: str = "us"
    ):
        """获取股票历史数据"""
        from app.data_sources import Market
        
        try:
            m = Market.US if market == "us" else Market.HK
            history = await data_source_manager.get_historical_data(
                symbol,
                period,
                interval,
                m
            )
            
            return {
                "success": True,
                "data": history.to_dict() if history else None,
            }
            
        except Exception as e:
            logger.error(f"获取历史数据失败: {e}")
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={"success": False, "error": str(e)}
            )
    
    # 执行扫描
    @app.post("/api/v1/scan")
    async def run_scan(request: ScanRequest):
        """执行价格错配扫描"""
        try:
            # 更新最小置信度
            if request.min_confidence:
                detection_engine.config.min_confidence = request.min_confidence
            
            # 执行扫描
            signals = await detection_engine.run_full_scan()
            
            # 转换为字典
            signal_dicts = [s.to_dict() for s in signals]
            
            return {
                "success": True,
                "data": {
                    "signals": signal_dicts,
                    "count": len(signals),
                },
            }
            
        except Exception as e:
            logger.error(f"扫描失败: {e}")
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={"success": False, "error": str(e)}
            )
    
    # 获取信号列表
    @app.get("/api/v1/signals")
    async def get_signals(
        signal_type: Optional[str] = None,
        direction: Optional[str] = None,
        min_confidence: float = 0.0,
        market: Optional[str] = None,
        limit: int = 50
    ):
        """获取信号列表"""
        try:
            from app.analysis import SignalType, SignalDirection
            
            # 转换类型
            s_type = SignalType(signal_type) if signal_type else None
            s_direction = SignalDirection(direction) if direction else None
            
            signals = detection_engine.get_signals(
                signal_type=s_type,
                direction=s_direction,
                min_confidence=min_confidence,
                market=market,
                limit=limit
            )
            
            return {
                "success": True,
                "data": {
                    "signals": [s.to_dict() for s in signals],
                    "count": len(signals),
                },
            }
            
        except Exception as e:
            logger.error(f"获取信号失败: {e}")
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={"success": False, "error": str(e)}
            )
    
    # 获取特定股票信号
    @app.get("/api/v1/signals/{symbol}")
    async def get_signals_by_stock(symbol: str):
        """获取特定股票的信号"""
        try:
            signals = detection_engine.get_signals_by_stock(symbol)
            
            return {
                "success": True,
                "data": {
                    "signals": [s.to_dict() for s in signals],
                    "count": len(signals),
                },
            }
            
        except Exception as e:
            logger.error(f"获取信号失败: {e}")
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={"success": False, "error": str(e)}
            )
    
    # 发送告警
    @app.post("/api/v1/alerts")
    async def create_alert(request: AlertRequest):
        """创建价格告警"""
        try:
            result = await notification_manager.send_price_alert(
                symbol=request.symbol,
                current_price=0,  # 实际应该获取实时价格
                target_price=request.target_price,
                alert_type=request.alert_type,
            )
            
            return {
                "success": result,
                "message": "告警已创建" if result else "告警创建失败",
            }
            
        except Exception as e:
            logger.error(f"创建告警失败: {e}")
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={"success": False, "error": str(e)}
            )
    
    # 获取统计数据
    @app.get("/api/v1/stats")
    async def get_statistics():
        """获取系统统计"""
        try:
            stats = {
                "detection_engine": detection_engine.get_statistics() if detection_engine else {},
                "notification": notification_manager.get_statistics() if notification_manager {},
                "data_sources": data_source_manager.get_quota_info() if data_source_manager else {},
            }
            
            return {
                "success": True,
                "data": stats,
            }
            
        except Exception as e:
            logger.error(f"获取统计失败: {e}")
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={"success": False, "error": str(e)}
            )
    
    # ==================== AI 相关接口 ====================

    # AI 健康检查
    @app.get("/api/v1/ai/health")
    async def ai_health_check():
        """AI 模块健康检查"""
        if not AI_AVAILABLE:
            return {"success": False, "error": "AI 模块未安装"}

        try:
            llm_status = await llm_gateway.health_check() if llm_gateway else False
            return {
                "success": True,
                "data": {
                    "llm_gateway": llm_status,
                    "config": llm_gateway.get_config_info() if llm_gateway else {},
                }
            }
        except Exception as e:
            logger.error(f"AI 健康检查失败: {e}")
            return {"success": False, "error": str(e)}

    # 生成投资报告
    @app.post("/api/v1/ai/report")
    async def generate_ai_report(
        symbol: str,
        report_type: str = "comprehensive",
        focus: str = "investment"
    ):
        """生成 AI 投资分析报告"""
        if not AI_AVAILABLE:
            return {"success": False, "error": "AI 模块未安装"}

        try:
            from app.ai.services import ReportType as RT, ReportFocus as RF

            # 转换类型
            rt = RT.COMPREHENSIVE
            if report_type == "quick":
                rt = RT.QUICK
            elif report_type == "technical":
                rt = RT.TECHNICAL
            elif report_type == "fundamental":
                rt = RT.FUNDAMENTAL

            rf = RF.INVESTMENT
            if focus == "trading":
                rf = RF.TRADING
            elif focus == "research":
                rf = RF.RESEARCH

            from app.ai.services import ReportRequest
            request = ReportRequest(symbol=symbol, report_type=rt, focus=rf)

            result = await report_service.generate_report(request)

            return {
                "success": result.success,
                "data": {
                    "report": result.report,
                    "summary": result.summary,
                    "risk_level": result.risk_level,
                    "risk_flags": result.risk_flags,
                    "execution_time": result.execution_time,
                }
            }

        except Exception as e:
            logger.error(f"生成报告失败: {e}")
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={"success": False, "error": str(e)}
            )

    # 快速分析
    @app.post("/api/v1/ai/analyze")
    async def quick_ai_analysis(query: str, symbol: str = ""):
        """快速 AI 分析"""
        if not AI_AVAILABLE:
            return {"success": False, "error": "AI 模块未安装"}

        try:
            result = await analysis_workflow.run_simple(query, symbol if symbol else None)
            return {"success": True, "data": {"result": result}}
        except Exception as e:
            logger.error(f"AI 分析失败: {e}")
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={"success": False, "error": str(e)}
            )

    # 对话式分析
    @app.post("/api/v1/ai/chat")
    async def ai_chat(message: str):
        """AI 对话"""
        if not AI_AVAILABLE:
            return {"success": False, "error": "AI 模块未安装"}

        try:
            system_prompt = """你是一个专业的投资分析助手。
请用中文回答用户关于股票、投资分析、市场趋势等方面的问题。"""

            response = await llm_gateway.generate(
                prompt=message,
                system_prompt=system_prompt
            )

            return {"success": True, "data": {"response": response}}
        except Exception as e:
            logger.error(f"AI 对话失败: {e}")
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={"success": False, "error": str(e)}
            )

    # ==================== Agent Swarm 相关接口 ====================

    @app.get("/api/v1/ai/swarm/status")
    async def get_swarm_status():
        """获取 Swarm 状态"""
        if not AI_AVAILABLE:
            return {"success": False, "error": "AI 模块未安装"}

        try:
            swarm = get_investment_swarm()
            status = swarm.get_status()
            return {"success": True, "data": status}
        except Exception as e:
            logger.error(f"获取 Swarm 状态失败: {e}")
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={"success": False, "error": str(e)}
            )

    @app.post("/api/v1/ai/swarm/analyze")
    async def swarm_analysis(task: str, initial_agent: str = ""):
        """使用 Agent Swarm 执行分析任务
        
        Agent 会根据任务自动招募合适的协作者，
        实现动态协作分析。
        """
        if not AI_AVAILABLE:
            return {"success": False, "error": "AI 模块未安装"}

        try:
            swarm = get_investment_swarm()
            
            # 如果指定了初始 Agent
            context = {}
            if initial_agent and initial_agent in swarm.agents:
                result = await swarm.run(task, context, initial_agent)
            else:
                result = await swarm.run(task, context)
            
            return {"success": True, "data": result}
        except Exception as e:
            logger.error(f"Swarm 分析失败: {e}")
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={"success": False, "error": str(e)}
            )

    @app.post("/api/v1/ai/swarm/custom")
    async def create_swarm(
        name: str,
        agents: list,
        task: str = ""
    ):
        """创建自定义 Swarm 并执行任务
        
        Request body:
        - name: Swarm 名称
        - agents: Agent 配置列表 [{"name": "...", "description": "...", "instructions": "..."}]
        - task: 可选，初始任务
        """
        if not AI_AVAILABLE:
            return {"success": False, "error": "AI 模块未安装"}

        try:
            # 创建自定义 Swarm
            swarm = create_custom_swarm(name, agents, llm_gateway)
            
            result = None
            if task:
                result = await swarm.run(task)
            
            return {
                "success": True,
                "data": {
                    "swarm_name": name,
                    "agent_count": len(swarm.agents),
                    "agents": list(swarm.agents.keys()),
                    "result": result
                }
            }
        except Exception as e:
            logger.error(f"创建 Swarm 失败: {e}")
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={"success": False, "error": str(e)}
            )

    @app.get("/api/v1/ai/swarm/agents")
    async def list_swarm_agents():
        """列出 Swarm 中的所有 Agent"""
        if not AI_AVAILABLE:
            return {"success": False, "error": "AI 模块未安装"}

        try:
            swarm = get_investment_swarm()
            agents = []
            
            for name, agent in swarm.agents.items():
                agents.append({
                    "name": name,
                    "description": agent.description,
                    "state": agent.state.value,
                    "collaborations": len(agent.collaborations)
                })
            
            return {"success": True, "data": {"agents": agents}}
        except Exception as e:
            logger.error(f"获取 Agent 列表失败: {e}")
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={"success": False, "error": str(e)}
            )

    @app.post("/api/v1/ai/swarm/broadcast")
    async def swarm_broadcast(message: str, sender: str):
        """广播消息给所有 Agent
        
        - message: 广播消息内容
        - sender: 发送者名称
        """
        if not AI_AVAILABLE:
            return {"success": False, "error": "AI 模块未安装"}

        try:
            swarm = get_investment_swarm()
            responses = await swarm.broadcast(message, sender)
            
            return {"success": True, "data": {"responses": responses}}
        except Exception as e:
            logger.error(f"广播失败: {e}")
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={"success": False, "error": str(e)}
            )
    
    # 错误处理
    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception):
        """全局异常处理"""
        logger.error(f"未处理的异常: {exc}")
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "success": False,
                "error": "Internal server error",
                "detail": str(exc) if os.getenv("DEBUG") else None,
            }
        )
    
    return app


# 创建应用实例
app = create_app()


if __name__ == "__main__":
    import uvicorn
    
    port = int(os.getenv("PORT", "8000"))
    host = os.getenv("HOST", "0.0.0.0")
    
    uvicorn.run(
        app,
        host=host,
        port=port,
        log_level="info",
    )
