"""
QuantFlow 通知模块

支持多种通知渠道：Telegram、Email、Webhook
"""

from app.notifications.base import (
    BaseNotifier,
    NotifierConfig,
    NotificationMessage,
    NotificationType,
    NotificationPriority,
)
from app.notifications.telegram import TelegramNotifier
from app.notifications.manager import NotificationManager, NotificationConfig

# 导出主要类
__all__ = [
    "BaseNotifier",
    "NotifierConfig",
    "NotificationMessage",
    "NotificationType",
    "NotificationPriority",
    "TelegramNotifier",
    "NotificationManager",
    "NotificationConfig",
]
