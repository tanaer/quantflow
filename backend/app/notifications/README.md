# QuantFlow Telegram 通知模块

本目录包含 QuantFlow 系统的 Telegram 通知模块，负责将分析结果和告警信息通过 Telegram 推送给用户。

## 模块架构

```
notifications/
├── __init__.py           # 模块初始化
├── base.py               # 基础通知器抽象类
├── telegram.py           # Telegram 通知器
├── email.py             # Email 通知器
├── webhook.py           # Webhook 通知器
├── manager.py           # 通知管理器
└── templates.py         # 消息模板
```

## 使用示例

### 基础用法

```python
from app.notifications import NotificationManager, TelegramNotifier

# 初始化通知管理器
manager = NotificationManager()

# 添加 Telegram 通知器
notifier = TelegramNotifier(
    bot_token="YOUR_BOT_TOKEN",
    chat_id="YOUR_CHAT_ID"
)
manager.add_notifier(notifier)

# 发送消息
await manager.send_message("Hello!")

# 发送告警
await manager.send_alert(signal)
```

### 发送投资信号

```python
from app.notifications import NotificationManager
from app.analysis import Signal, SignalType, SignalDirection

# 初始化管理器
manager = NotificationManager(config={
    "telegram": {
        "enabled": True,
        "bot_token": os.getenv("TELEGRAM_BOT_TOKEN"),
        "chat_id": os.getenv("TELEGRAM_CHAT_ID"),
    }
})

# 发送信号通知
signal = Signal(
    symbol="AAPL",
    signal_type=SignalType.RELATIVE_VALUE,
    direction=SignalDirection.BULLISH,
    confidence=0.85,
    title="AAPL - PE估值偏低",
    description="...",
)
await manager.send_signal_alert(signal)
```

## 配置

通知模块通过 `config/notifications.yaml` 配置文件进行管理：

```yaml
notifications:
  telegram:
    enabled: true
    bot_token: "${TELEGRAM_BOT_TOKEN}"
    chat_id: "${TELEGRAM_CHAT_ID}"
    parse_mode: "Markdown"  # Markdown 或 HTML
    disable_web_preview: false
    
  email:
    enabled: false
    smtp_host: "smtp.gmail.com"
    smtp_port: 587
    username: "${EMAIL_USERNAME}"
    password: "${EMAIL_PASSWORD}"
    from_address: "noreply@quantflow.com"
    
  webhook:
    enabled: false
    url: "${WEBHOOK_URL}"
```

## 消息模板

系统支持自定义消息模板，预置模板包括：

- `signal_alert` - 信号告警
- `daily_report` - 每日报告
- `weekly_report` - 每周报告
- `system_alert` - 系统告警
- `price_alert` - 价格告警
