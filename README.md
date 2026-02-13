# QuantFlow AI 投资分析系统

[![GitHub Stars](https://img.shields.io/github/stars/tanaer/quantflow?style=flat)](https://github.com/tanaer/quantflow/stargazers)
[![GitHub Forks](https://img.shields.io/github/forks/tanaer/quantflow?style=flat)](https://github.com/tanaer/quantflow/network)
[![License](https://img.shields.io/github/license/tanaer/quantflow?style=flat)](https://github.com/tanaer/quantflow/blob/main/LICENSE)

> 🚀 智能投资分析系统 - 集成了 AI 多 Agent 协作分析的美股/港股分析平台

## 功能特性

### 📊 数据源
- **Yahoo Finance** - 免费美股/港股数据
- **Alpha Vantage** - 专业级市场数据 (可选)
- 支持美股、港股市场

### 🤖 AI 分析
- **LLM 网关** - 支持 OpenAI 协议，兼容多种模型 (OpenAI, DeepSeek, Anthropic, Moonshot 等)
- **多 Agent 协作** - 基于 LangGraph 的专业分析团队
  - 市场分析师
  - 财务分析师
  - 技术分析师
  - 风险评估师
- **Agent Swarm** - 动态协作网络，智能任务分配

### ⚡ 价格错配检测
- 相对价值分析 (PE, PEG, PB 等)
- 跨市场分析 (A/H 股溢价)
- 技术形态识别

### 📱 通知
- Telegram 实时推送
- 价格告警

## 快速部署

### 前置要求
- Docker >= 20.10
- Docker Compose >= 2.0
- 1GB+ RAM
- 开放端口 8000

### 部署步骤

```bash
# 1. 克隆项目
git clone https://github.com/tanaer/quantflow.git
cd quantflow

# 2. 配置环境变量
cp .env.example .env
# 编辑 .env 填入你的 API Keys

# 3. 启动服务
docker-compose -f docker-compose.simple.yml up -d

# 4. 检查状态
docker-compose ps
```

### 配置 API Keys

编辑 `.env` 文件：

```env
# AI/LLM (必需) - 使用 OpenAI 或其他兼容模型
OPENAI_API_KEY=sk-xxxxx
OPENAI_BASE_URL=https://api.openai.com/v1

# 或使用 DeepSeek
# DEEPSEEK_API_KEY=sk-xxxxx
# DEEPSEEK_BASE_URL=https://api.deepseek.com/v1

# Telegram 通知 (可选)
TELEGRAM_BOT_TOKEN=xxxxx
TELEGRAM_CHAT_ID=xxxxx
```

## API 文档

服务启动后访问：
- **Swagger UI**: http://your-server:8000/docs
- **ReDoc**: http://your-server:8000/redoc
- **健康检查**: http://your-server:8000/health

### 主要 API 端点

| 端点 | 方法 | 描述 |
|------|------|------|
| `/health` | GET | 健康检查 |
| `/api/v1/stocks/quote` | POST | 获取股票报价 |
| `/api/v1/scan` | POST | 执行价格错配扫描 |
| `/api/v1/signals` | GET | 获取信号列表 |
| `/api/v1/ai/report` | POST | 生成 AI 分析报告 |
| `/api/v1/ai/swarm/analyze` | POST | Agent Swarm 分析 |

## 项目结构

```
quantflow/
├── backend/
│   ├── app/
│   │   ├── ai/              # AI 模块
│   │   │   ├── agents/      # Agent 实现
│   │   │   ├── graph/       # LangGraph 工作流
│   │   │   ├── llm/         # LLM 网关
│   │   │   └── services/    # AI 服务
│   │   ├── analysis/        # 价格错配检测
│   │   ├── data_sources/    # 数据源
│   │   └── notifications/   # 通知模块
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/                 # React 前端
├── docker-compose.simple.yml # 简化部署配置
├── docker-compose.yml       # 完整部署配置
└── .env.example            # 环境变量示例
```

## 使用示例

### 获取股票报价
```bash
curl -X POST http://localhost:8000/api/v1/stocks/quote \
  -H "Content-Type: application/json" \
  -d '{"symbol": "AAPL", "market": "us"}'
```

### AI 分析报告
```bash
curl -X POST "http://localhost:8000/api/v1/ai/report?symbol=AAPL&report_type=comprehensive&focus=investment"
```

### Agent Swarm 分析
```bash
curl -X POST "http://localhost:8000/api/v1/ai/swarm/analyze?task=分析苹果公司的投资价值"
```

## 开发

```bash
# 本地开发
cd backend
pip install -r requirements.txt
python -m uvicorn app.main:app --reload

# 前端开发
cd frontend
npm install
npm run dev
```

## 技术栈

- **后端**: FastAPI, Python 3.11, LangGraph
- **前端**: React 18, TypeScript, Zustand, Ant Design
- **AI**: LangChain, OpenAI SDK, 支持 OpenAI 协议
- **数据**: Yahoo Finance, Alpha Vantage
- **部署**: Docker, Docker Compose

## 许可证

MIT License - 详见 [LICENSE](LICENSE)
