"""
QuantFlow AI 模块 - LLM 配置管理
"""

import os
from dataclasses import dataclass, field
from typing import Optional, Dict, Any, List
from enum import Enum


class LLMProvider(Enum):
    """LLM 提供商枚举"""
    OPENAI = "openai"
    DEEPSEEK = "deepseek"
    ANTHROPIC = "anthropic"
    MOONSHOT = "moonshot"
    LOCAL = "local"
    AZURE = "azure"


@dataclass
class LLMConfig:
    """LLM 配置"""
    provider: str = "openai"
    model: str = "gpt-4o"
    api_key: str = ""
    base_url: str = "https://api.openai.com/v1"
    
    # 模型参数
    temperature: float = 0.1
    max_tokens: int = 4096
    top_p: float = 1.0
    frequency_penalty: float = 0.0
    presence_penalty: float = 0.0
    
    # 备用模型
    fallback_provider: Optional[str] = None
    fallback_model: Optional[str] = None
    
    # 高级配置
    timeout: int = 120
    max_retries: int = 3
    
    @classmethod
    def from_env(cls) -> "LLMConfig":
        """从环境变量创建配置"""
        return cls(
            provider=os.getenv("LLM_PROVIDER", "openai"),
            model=os.getenv("LLM_MODEL", "gpt-4o"),
            api_key=os.getenv("LLM_API_KEY", ""),
            base_url=os.getenv("LLM_BASE_URL", "https://api.openai.com/v1"),
            temperature=float(os.getenv("LLM_TEMPERATURE", "0.1")),
            max_tokens=int(os.getenv("LLM_MAX_TOKENS", "4096")),
            top_p=float(os.getenv("LLM_TOP_P", "1.0")),
            fallback_provider=os.getenv("FALLBACK_LLM_PROVIDER"),
            fallback_model=os.getenv("FALLBACK_LLM_MODEL"),
        )
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "LLMConfig":
        """从字典创建配置"""
        return cls(**data)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "provider": self.provider,
            "model": self.model,
            "base_url": self.base_url,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "top_p": self.top_p,
        }


@dataclass
class AgentConfig:
    """Agent 配置"""
    name: str
    description: str
    
    # 使用的模型
    model: str = ""
    temperature: float = 0.1
    max_tokens: int = 4096
    
    # 系统提示词
    system_prompt: str = ""
    
    # 工具
    tools: List[str] = field(default_factory=list)
    
    # 启用状态
    enabled: bool = True
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AgentConfig":
        """从字典创建配置"""
        return cls(**data)


# 预设的 Agent 配置
DEFAULT_AGENT_CONFIGS: Dict[str, AgentConfig] = {
    "supervisor": AgentConfig(
        name="supervisor",
        description="任务监督者，负责解析意图、分解任务、调度子Agent",
        model="",
        temperature=0.1,
        system_prompt="""你是一个专业的投资分析项目管理师。你的职责是：
1. 理解用户的需求查询
2. 将复杂任务分解为子任务
3. 调度适当的子Agent执行任务
4. 整合所有子任务的结果

可用的子Agent：
- market_intel: 市场情报分析（新闻、舆情）
- quant_analyst: 量化数据分析（财务、计算）
- risk_officer: 风险评估（风险识别）
- report_writer: 报告撰写（整合输出）

请根据用户查询，选择合适的Agent组合来完成任务。""",
        tools=["task_planner", "agent_dispatcher"],
    ),
    "market_intel": AgentConfig(
        name="market_intel",
        description="市场情报员，负责分析新闻、舆情、市场情绪",
        model="",
        temperature=0.2,
        system_prompt="""你是一个专业的金融市场情报分析师。你的职责是：
1. 搜索和分析相关新闻
2. 评估市场情绪和舆情
3. 识别影响股价的关键事件
4. 提供市场背景信息

请基于最新信息进行分析，给出客观的市场情报。""",
        tools=["web_search", "news_search", "sentiment_analysis"],
    ),
    "quant_analyst": AgentConfig(
        name="quant_analyst",
        description="量化分析师，负责财务数据分析、指标计算",
        model="",
        temperature=0.1,
        system_prompt="""你是一个专业的量化分析师。你的职责是：
1. 分析财务报表数据
2. 计算估值指标（PE, PB, DCF等）
3. 进行技术分析（均线、趋势、支撑阻力）
4. 提供数据驱动的投资建议

请基于实际数据进行分析，给出精确的数值结论。""",
        tools=["financial_analysis", "technical_analysis", "valuation"],
    ),
    "risk_officer": AgentConfig(
        name="risk_officer",
        description="风控官，负责识别和评估投资风险",
        model="",
        temperature=0.1,
        system_prompt="""你是一个专业的风险评估专家。你的职责是：
1. 识别投资标的潜在风险
2. 评估风险等级和影响
3. 检查合规性和流动性风险
4. 提供风险预警和建议

请全面评估风险，给出风险评级和缓解建议。""",
        tools=["risk_check", "compliance_check", "stress_test"],
    ),
    "report_writer": AgentConfig(
        name="report_writer",
        description="报告撰写员，负责整合分析结果生成专业报告",
        model="",
        temperature=0.3,
        system_prompt="""你是一个专业的投资研究报告撰写人。你的职责是：
1. 整合各Agent的分析结果
2. 撰写结构清晰、逻辑严密的报告
3. 使用专业术语，保持客观准确
4. 给出明确的投资建议

报告结构建议：
1. 执行摘要
2. 市场概况
3. 基本面分析
4. 技术面分析
5. 风险评估
6. 投资建议

请生成专业、易读的投资报告。""",
        tools=["report_generator", "markdown_formatter"],
    ),
}
