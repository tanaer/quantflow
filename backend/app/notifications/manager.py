"""
QuantFlow 通知模块 - 通知管理器

负责管理多个通知器，提供统一的发送接口
"""

import logging
from typing import Dict, List, Optional, Any, Set
from datetime import datetime, timedelta
from dataclasses import dataclass, field
import asyncio

from app.notifications.base import (
    BaseNotifier,
    NotifierConfig,
    NotificationMessage,
    NotificationType,
    NotificationPriority,
)


logger = logging.getLogger(__name__)


@dataclass
class NotificationConfig:
    """通知配置"""
    # Telegram 配置
    telegram_enabled: bool = False
    telegram_bot_token: Optional[str] = None
    telegram_chat_id: Optional[str] = None
    
    # Email 配置
    email_enabled: bool = False
    email_smtp_host: str = "smtp.gmail.com"
    email_smtp_port: int = 587
    email_username: Optional[str] = None
    email_password: Optional[str] = None
    email_from: str = "noreply@quantflow.com"
    
    # Webhook 配置
    webhook_enabled: bool = False
    webhook_url: Optional[str] = None
    
    # 全局配置
    min_priority: NotificationPriority = NotificationPriority.LOW
    
    # 频率控制
    max_alerts_per_hour: int = 50
    cooldown_seconds: int = 300  # 同一标的冷却时间


class NotificationManager:
    """通知管理器
    
    核心功能：
    - 管理多个通知器
    - 消息队列和批量发送
    - 频率控制
    - 消息模板
    """
    
    def __init__(self, config: Optional[NotificationConfig] = None):
        """初始化通知管理器
        
        Args:
            config: 通知配置
        """
        self.config = config or NotificationConfig()
        
        # 通知器
        self._notifiers: Dict[str, BaseNotifier] = {}
        
        # 消息队列
        self._message_queue: asyncio.Queue = asyncio.Queue()
        
        # 发送历史（用于频率控制）
        self._sent_history: List[datetime] = []
        
        # 冷却期追踪
        self._cooldowns: Dict[str, datetime] = {}
        
        # 初始化通知器
        self._initialize_notifiers()
        
        # 启动消息处理任务
        self._worker_task: Optional[asyncio.Task] = None
    
    def _initialize_notifiers(self) -> None:
        """初始化通知器"""
        # Telegram 通知器
        if self.config.telegram_enabled:
            try:
                from app.notifications.telegram import TelegramNotifier
                
                notifier_config = NotifierConfig(
                    name="telegram",
                    enabled=True,
                    parameters={
                        "bot_token": self.config.telegram_bot_token,
                        "chat_id": self.config.telegram_chat_id,
                    }
                )
                
                telegram_notifier = TelegramNotifier(notifier_config)
                
                if telegram_notifier.is_configured:
                    self._notifiers["telegram"] = telegram_notifier
                    logger.info("Telegram 通知器已添加")
                else:
                    logger.warning("Telegram 通知器未配置，跳过")
                    
            except Exception as e:
                logger.error(f"初始化 Telegram 通知器失败: {e}")
        
        # Email 通知器
        if self.config.email_enabled:
            try:
                from app.notifications.email import EmailNotifier
                
                notifier_config = NotifierConfig(
                    name="email",
                    enabled=True,
                    parameters={
                        "smtp_host": self.config.email_smtp_host,
                        "smtp_port": self.config.email_smtp_port,
                        "username": self.config.email_username,
                        "password": self.config.email_password,
                        "from_address": self.config.email_from,
                    }
                )
                
                email_notifier = EmailNotifier(notifier_config)
                self._notifiers["email"] = email_notifier
                logger.info("Email 通知器已添加")
                
            except Exception as e:
                logger.error(f"初始化 Email 通知器失败: {e}")
        
        # Webhook 通知器
        if self.config.webhook_enabled and self.config.webhook_url:
            try:
                from app.notifications.webhook import WebhookNotifier
                
                notifier_config = NotifierConfig(
                    name="webhook",
                    enabled=True,
                    parameters={
                        "url": self.config.webhook_url,
                    }
                )
                
                webhook_notifier = WebhookNotifier(notifier_config)
                self._notifiers["webhook"] = webhook_notifier
                logger.info("Webhook 通知器已添加")
                
            except Exception as e:
                logger.error(f"初始化 Webhook 通知器失败: {e}")
        
        logger.info(f"已初始化 {len(self._notifiers)} 个通知器")
    
    def add_notifier(self, notifier: BaseNotifier) -> None:
        """添加通知器
        
        Args:
            notifier: 通知器实例
        """
        self._notifiers[notifier.name] = notifier
        logger.info(f"已添加通知器: {notifier.name}")
    
    def remove_notifier(self, name: str) -> None:
        """移除通知器
        
        Args:
            name: 通知器名称
        """
        if name in self._notifiers:
            del self._notifiers[name]
            logger.info(f"已移除通知器: {name}")
    
    def get_notifier(self, name: str) -> Optional[BaseNotifier]:
        """获取通知器
        
        Args:
            name: 通知器名称
            
        Returns:
            通知器实例或 None
        """
        return self._notifiers.get(name)
    
    def _check_frequency_control(self, message: NotificationMessage) -> bool:
        """检查频率控制
        
        Args:
            message: 通知消息
            
        Returns:
            是否可以发送
        """
        now = datetime.now()
        
        # 清理过期历史
        self._sent_history = [
            t for t in self._sent_history
            if (now - t).total_seconds() < 3600
        ]
        
        # 检查每小时限制
        if len(self._sent_history) >= self.config.max_alerts_per_hour:
            logger.warning("达到每小时发送限制")
            return False
        
        # 检查冷却期
        symbol = message.metadata.get("symbol")
        if symbol:
            last_sent = self._cooldowns.get(symbol)
            if last_sent:
                cooldown_age = (now - last_sent).total_seconds()
                if cooldown_age < self.config.cooldown_seconds:
                    logger.info(f"标的 {symbol} 在冷却期内")
                    return False
        
        return True
    
    def _update_frequency_control(self, message: NotificationMessage) -> None:
        """更新频率控制状态
        
        Args:
            message: 通知消息
        """
        now = datetime.now()
        
        # 更新发送历史
        self._sent_history.append(now)
        
        # 更新冷却期
        symbol = message.metadata.get("symbol")
        if symbol:
            self._cooldowns[symbol] = now
    
    async def send(
        self,
        message: NotificationMessage,
        notifier_names: Optional[List[str]] = None
    ) -> bool:
        """发送消息
        
        Args:
            message: 通知消息
            notifier_names: 指定的通知器名称列表，None 表示发送到所有
            
        Returns:
            是否发送成功
        """
        # 频率控制
        if not self._check_frequency_control(message):
            logger.info("消息被频率控制拦截")
            return False
        
        # 选择通知器
        if notifier_names:
            target_notifiers = [
                self._notifiers[name]
                for name in notifier_names
                if name in self._notifiers
            ]
        else:
            target_notifiers = [
                n for n in self._notifiers.values()
                if n.is_enabled
            ]
        
        if not target_notifiers:
            logger.warning("没有可用的通知器")
            return False
        
        # 发送到所有通知器
        success = False
        
        for notifier in target_notifiers:
            try:
                result = await notifier.send_with_retry(message)
                if result:
                    success = True
            except Exception as e:
                logger.error(f"通知器 {notifier.name} 发送失败: {e}")
        
        # 更新频率控制
        if success:
            self._update_frequency_control(message)
        
        return success
    
    async def send_message(
        self,
        content: str,
        title: str = "",
        priority: NotificationPriority = NotificationPriority.NORMAL,
        **kwargs
    ) -> bool:
        """发送文本消息
        
        Args:
            content: 消息内容
            title: 消息标题
            priority: 优先级
            **kwargs: 其他参数
            
        Returns:
            是否发送成功
        """
        message = NotificationMessage(
            title=title,
            content=content,
            message_type=NotificationType.MESSAGE,
            priority=priority,
            metadata=kwargs,
        )
        
        return await self.send(message)
    
    async def send_signal_alert(
        self,
        signal,
        priority: Optional[NotificationPriority] = None
    ) -> bool:
        """发送信号告警
        
        Args:
            signal: 信号对象
            priority: 优先级，默认根据置信度自动判断
            
        Returns:
            是否发送成功
        """
        # 自动判断优先级
        if priority is None:
            if signal.confidence >= 0.8:
                priority = NotificationPriority.HIGH
            else:
                priority = NotificationPriority.NORMAL
        
        message = NotificationMessage(
            title=signal.title,
            content=signal.description,
            message_type=NotificationType.SIGNAL_ALERT,
            priority=priority,
            metadata={
                "signal": signal.to_dict() if hasattr(signal, "to_dict") else {},
                "symbol": signal.symbol if hasattr(signal, "symbol") else "",
            }
        )
        
        return await self.send(message)
    
    async def send_price_alert(
        self,
        symbol: str,
        current_price: float,
        target_price: float,
        alert_type: str,  # "above" or "below"
        message: str = ""
    ) -> bool:
        """发送价格告警
        
        Args:
            symbol: 股票代码
            current_price: 当前价格
            target_price: 目标价格
            alert_type: 告警类型
            message: 附加消息
            
        Returns:
            是否发送成功
        """
        title = f"价格告警 - {symbol}"
        
        content = message or (
            f"当前价格 ${current_price:.2f} "
            f"{'超过' if alert_type == 'above' else '跌破'} "
            f"目标价格 ${target_price:.2f}"
        )
        
        notification = NotificationMessage(
            title=title,
            content=content,
            message_type=NotificationType.PRICE_ALERT,
            priority=NotificationPriority.HIGH,
            metadata={
                "symbol": symbol,
                "current_price": current_price,
                "target_price": target_price,
                "alert_type": alert_type,
            }
        )
        
        return await self.send(notification)
    
    async def send_report(
        self,
        title: str,
        content: str,
        stats: Optional[Dict[str, Any]] = None,
file_path: Optional[str] = None
    ) -> bool:
        """发送报告
        
        Args:
            title: 报告标题
            content: 报告内容
            stats: 统计数据
            file_path: 附件路径
            
        Returns:
            是否发送成功
        """
        message = NotificationMessage(
            title=title,
            content=content,
            message_type=NotificationType.REPORT,
            priority=NotificationPriority.NORMAL,
            metadata={
                "stats": stats or {},
                "file_path": file_path,
            }
        )
        
        return await self.send(message)
    
    async def send_system_alert(
        self,
        title: str,
        content: str,
        urgent: bool = False
    ) -> bool:
        """发送系统告警
        
        Args:
            title: 告警标题
            content: 告警内容
            urgent: 是否紧急
            
        Returns:
            是否发送成功
        """
        priority = NotificationPriority.URGENT if urgent else NotificationPriority.HIGH
        
        message = NotificationMessage(
            title=f"⚠️ 系统告警: {title}",
            content=content,
            message_type=NotificationType.SYSTEM_ALERT,
            priority=priority,
        )
        
        return await self.send(message)
    
    async def send_daily_digest(
        self,
        signals: List,
        stats: Dict[str, Any]
    ) -> bool:
        """发送每日摘要
        
        Args:
            signals: 信号列表
            stats: 统计数据
            
        Returns:
            是否发送成功
        """
        # 统计各类信号
        bullish = sum(1 for s in signals if s.direction.value == "bullish")
        bearish = sum(1 for s in signals if s.direction.value == "bearish")
        
        content_lines = [
            f"今日共发现 {len(signals)} 个价格错配机会",
            f"  🟢 看多信号: {bullish}",
            f"  🔴 看空信号: {bearish}",
            "",
        ]
        
        # 添加高置信度信号
        high_conf = [s for s in signals if s.confidence >= 0.8]
        
        if high_conf:
            content_lines.append("⭐ 高置信度信号:")
            for signal in high_conf[:5]:
                emoji = "🟢" if signal.direction.value == "bullish" else "🔴"
                content_lines.append(
                    f"  {emoji} {signal.symbol} ({signal.confidence * 100:.0f}%)"
                )
        
        message = NotificationMessage(
            title="📊 每日投资信号摘要",
            content="\n".join(content_lines),
            message_type=NotificationType.DAILY_DIGEST,
            priority=NotificationPriority.NORMAL,
            metadata={"stats": stats}
        )
        
        return await self.send(message)
    
    async def broadcast(self, messages: List[NotificationMessage]) -> Dict[str, bool]:
        """广播消息到所有通知器
        
        Args:
            messages: 消息列表
            
        Returns:
            结果字典
        """
        results = {}
        
        for notifier_name, notifier in self._notifiers.items():
            if not notifier.is_enabled:
                continue
            
            notifier_results = await notifier.send_batch(messages)
            results[notifier_name] = any(notifier_results.values())
        
        return results
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取统计信息
        
        Returns:
            统计信息字典
        """
        return {
            "notifiers": {
                name: {
                    "enabled": n.is_enabled,
                    "type": type(n).__name__,
                }
                for name, n in self._notifiers.items()
            },
            "sent_history_count": len(self._sent_history),
            "cooldowns": len(self._cooldowns),
        }
    
    async def health_check_all(self) -> Dict[str, bool]:
        """健康检查所有通知器
        
        Returns:
            通知器健康状态字典
        """
        results = {}
        
        for name, notifier in self._notifiers.items():
            try:
                results[name] = await notifier.health_check()
            except Exception as e:
                logger.error(f"通知器 {name} 健康检查失败: {e}")
                results[name] = False
        
        return results
    
    def __repr__(self) -> str:
        return f"<NotificationManager notifiers={len(self._notifiers)}>"
