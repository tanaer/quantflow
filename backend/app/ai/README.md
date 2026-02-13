# QuantFlow AI 集成模块

本目录包含 QuantFlow 系统的 AI 大模型集成模块，支持多 Agent 协作框架。

## 模块架构

```
ai/
├── __init__.py              # 模块初始化
├── llm/
│   ├── __init__.py
│   ├── base.py             # LLM 抽象基类
│   ├── gateway.py           # LLM 网关（统一入口）
│   ├── providers/           # 模型提供商
│   │   ├── __init__.py
│   │   ├── openai.py       # OpenAI 提供商
│   │   ├── deepseek.py     # DeepSeek 提供商
│   │   ├── anthropic.py    # Anthropic 提供商
│   │   └── local.py        # 本地模型 (vLLM/Ollama)
│   └── config.py           # LLM 配置管理
├── agents/
│   ├── __init__.py
│   ├── base.py             # Agent 抽象基类
│   ├── supervisor.py        # 监督者 Agent (任务调度)
│   ├── market_intel.py     # 市场情报员 Agent
│   ├── quant_analyst.py    # 量化分析师 Agent
│   ├── risk_officer.py     # 风控官 Agent
│   └── report_writer.py    # 报告撰写 Agent
├── tools/
│   ├── __init__.py
│   ├── registry.py         # 工具注册表
│   ├── stock_tools.py      # 股票相关工具
│   ├── analysis_tools.py  # 分析工具
│   └── web_tools.py       # 网页搜索工具
├── graph/
│   ├── __init__.py
│   ├── state.py            # 共享状态定义
│   ├── workflow.py         # 工作流定义
│   └── nodes.py           # 节点定义
└── services/
    ├── __init__.py
    └── report_service.py   # 报告生成服务
```

## 技术栈

- **框架**: LangGraph (基于图的状态机管理)
- **协议**: OpenAI API Standard (RESTful)
- **兼容性**: OpenAI, DeepSeek, Moonshot, Anthropic, 本地模型 (vLLM/Ollama)

## 支持的模型提供商

| 提供商 | 模型示例 | 说明 |
|--------|----------|------|
| OpenAI | gpt-4o, gpt-4-turbo | 官方 API |
| DeepSeek | deepseek-chat | 性价比高 |
| Anthropic | claude-3-opus | 长上下文 |
| Moonshot | moonshot-v1-8k | Kimi |
| Local | llama3, qwen2 | 本地部署 |

## 使用示例

### 1. 配置 LLM

```python
from app.ai.llm import LLMGateway

# 初始化网关（自动从环境变量读取配置）
gateway = LLMGateway()

# 或者手动指定
gateway = LLMGateway(
    provider="openai",
    model="gpt-4o",
    api_key="sk-...",
    base_url="https://api.openai.com/v1"
)
```

### 2. 使用多 Agent 协作

```python
from app.ai.agents import create_analysis_workflow

# 创建分析工作流
workflow = create_analysis_workflow()

# 执行分析
result = await workflow.ainvoke({
    "query": "分析特斯拉2024年Q3的投资机会",
    "stock_symbol": "TSLA"
})
```

### 3. 生成投资报告

```python
from app.ai.services import ReportGenerationService

service = ReportGenerationService()

# 生成综合报告
report = await service.generate_comprehensive_report(
    symbol="AAPL",
    focus_areas=["financial", "technical", "sentiment"]
)
```

## 环境变量配置

```bash
# LLM 配置
LLM_PROVIDER=openai              # openai, deepseek, anthropic, local
LLM_MODEL=gpt-4o                  # 模型名称
LLM_API_KEY=sk-...               # API 密钥
LLM_BASE_URL=https://api.openai.com/v1  # API 端点
LLM_TEMPERATURE=0.1               # 温度参数

# 可选：备用模型
FALLBACK_LLM_PROVIDER=deepseek
FALLBACK_LLM_MODEL=deepseek-chat
```

## Agent 角色说明

1. **Supervisor (监督者)**: 任务分发与流程控制
2. **Market Intelligence (市场情报员)**: 新闻、舆情、市场情绪分析
3. **Quantitative Analyst (量化分析师)**: 财务数据计算与分析
4. **Risk Assessment (风控官)**: 风险识别与预警
5. **Report Writer (报告撰写)**: 整合输出专业报告

## 扩展新 Agent

要添加新的 Agent 角色，只需继承 `BaseAgent` 并实现：

```python
from app.ai.agents.base import BaseAgent, AgentState

class MyCustomAgent(BaseAgent):
    name = "my_custom_agent"
    description = "我的自定义 Agent"
    
    async def execute(self, state: AgentState) -> AgentState:
        # 实现分析逻辑
        state["my_result"] = "分析结果"
        return state
```
