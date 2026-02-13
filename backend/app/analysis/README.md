# QuantFlow 价格错配检测引擎

本目录包含 QuantFlow 系统的价格错配检测引擎，负责从海量市场数据中识别潜在的投资机会。

## 模块架构

```
analysis/
├── __init__.py           # 模块初始化
├── base.py               # 基础分析器抽象类
├── relative_value.py     # 相对价值分析器
├── cross_market.py       # 跨市场套利分析器
├── technical.py          # 技术形态分析器
├── engine.py             # 检测引擎核心
└── models.py             # 数据模型
```

## 分析策略

系统支持多种价格错配检测策略：

### 1. 相对价值分析 (Relative Value)
- 行业均值比较：比较同类公司的估值指标
- 历史区间比较：将当前估值与历史估值区间比较
- 成长性调整比较：考虑成长因素后的估值比较

### 2. 跨市场套利 (Cross-Market Arbitrage)
- 港股与美股同公司价格差异检测
- ADR 溢价/折价分析

### 3. 技术形态分析 (Technical Patterns)
- 头肩顶/底形态识别
- 双顶/底形态识别
- 三角形整理形态识别
- 趋势突破检测

### 4. 资金流向分析 (Money Flow)
- 大单资金进出跟踪
- 机构持仓变化分析
- 主力资金净流入/出

### 5. 情绪指标分析 (Sentiment)
- 期权市场情绪分析
- 社交媒体情绪分析
- 市场波动率分析

## 使用示例

```python
from app.analysis import MismatchDetectionEngine

# 初始化检测引擎
engine = MismatchDetectionEngine(data_source_manager)

# 运行所有分析策略
results = await engine.run_full_scan()

# 运行特定策略
results = await engine.run_strategy("relative_value")

# 获取高置信度信号
high_confidence = engine.get_high_confidence_signals(threshold=0.8)
```

## 配置

分析策略通过 `config/analysis.yaml` 配置文件进行管理：

```yaml
analysis:
  relative_value:
    enabled: true
    min_market_cap: 1_000_000_000  # 最小市值（美元）
    pe_threshold: 0.7  # PE 低于行业均值 30% 时触发
    pb_threshold: 0.8  # PB 低于行业均值 20% 时触发
    
  cross_market:
    enabled: true
    premium_threshold: 0.15  # 溢价超过 15% 时触发
    
  technical:
    enabled: true
    min_volume: 1_000_000  # 最小成交量
    pattern_confidence: 0.7  # 形态识别置信度阈值
```

## 扩展新策略

要添加新的分析策略，只需创建新的分析器类：

```python
from app.analysis.base import BaseAnalyzer, Signal, SignalType

class MyCustomAnalyzer(BaseAnalyzer):
    """自定义分析器"""
    
    name = "my_custom_strategy"
    description = "我的自定义分析策略"
    
    async def analyze(self, stocks: List[Stock]) -> List[Signal]:
        # 实现分析逻辑
        signals = []
        # ...
        return signals
```

然后在 `engine.py` 中注册即可。
