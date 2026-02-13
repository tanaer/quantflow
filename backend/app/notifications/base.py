"""
QuantFlow 通知模块 - 基础通知器抽象类

定义所有通知器需要实现的接口
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional, Dict, Any, List
import logging


logger = logging.getLogger(__name__)


class NotificationType(Enum):
    """通知类型枚举"""
    MESSAGE = "message"           # 普通消息
    SIGNAL_ALERT = "signal_alert" # 信号告警
    PRICE_ALERT = "price_alert"  # 价格告警
    REPORT = "report"            # 报告
    SYSTEM_ALERT = "system_alert" # 系统告警
    DAILY_DIGEST = "daily_digest" # 每日摘要
    WEEKLY_DIGEST = "weekly_digest" # 每周摘要


class NotificationPriority(Enum):
    """通知优先级"""
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


@dataclass
class NotificationMessage:
    """通知消息模型"""
    id: str = field(default_factory=lambda: datetime.now().strftime("%Y%m%d%H%M%S%f"))
    
    # 消息内容
    title: str = ""
    content: str = ""
    message_type: NotificationType = NotificationType.MESSAGE
    
    # 优先级
    priority: NotificationPriority = NotificationPriority.NORMAL
    
    # 发送者
    sender: str = "QuantFlow"
    
    # 接收者
    recipients: List[str] = field(default_factory=list)
    
    # 附加数据
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    # 时间
    timestamp: datetime = field(default_factory=datetime.now)
    
    # 发送状态
    sent: bool = False
    sent_at: Optional[datetime] = None
    error: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "title": self.title,
            "content": self.content,
            "message_type": self.message_type.value,
            "priority": self.priority.value,
            "sender": self.sender,
            "recipients": self.recipients,
            "metadata": self.metadata,
            "timestamp": self.timestamp.isoformat(),
            "sent": self.sent,
            "sent_at": self.sent_at.isoformat() if self.sent_at else None,
            "error": self.error,
        }


@dataclass
class NotifierConfig:
    """通知器配置"""
    enabled: bool = True
    name: str = "base_notifier"
    
    # 速率限制
    max_per_minute: int = 30      # 每分钟最大发送数
    max_per_hour: int = 500       # 每小时最大发送数
    
    # 重试配置
    max_retries: int = 3          # 最大重试次数
    retry_delay: int = 5          # 重试延迟（秒）
    
    # 过滤配置
    min_priority: NotificationPriority = NotificationPriority.LOW
    
    # 自定义参数
    parameters: Dict[str, Any] = field(default_factory=dict)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "NotifierConfig":
        """从字典创建配置"""
        config = cls(
            enabled=data.get("enabled", True),
            name=data.get("name", "base_notifier"),
            max_per_minute=data.get("max_per_minute", 30),
            max_per_hour=data.get("max_per_hour", 500),
            max_retries=data.get("max_retries", 3),
            retry_delay=data.get("retry_delay", 5),
            parameters=data.get("parameters", {}),
        )
        
        # 解析最小优先级
        priority_str = data.get("min_priority", "low")
        try:
            config.min_priority = NotificationPriority(priority_str)
        except ValueError:
            pass
        
        return config


class BaseNotifier(ABC):
    """通知器基类
    
    所有通知器都需要继承此类并实现相应的抽象方法
    """
    
    # 通知器名称
    name: str = "base_notifier"
    
    # 支持的通知类型
    supported_types: List[NotificationType] = [
        NotificationType.MESSAGE,
        NotificationType.SIGNAL_ALERT,
        NotificationType.PRICE_ALERT,
        NotificationType.REPORT,
        NotificationType.SYSTEM_ALERT,
    ]
    
    def __init__(self, config: Optional[NotifierConfig] = None):
        """初始化通知器
        
        Args:
            config: 通知器配置
        """
        self.config = config or NotifierConfig()
        self._sent_count_minute: int = 0
        self._sent_count_hour: int = 0
        self._last_reset_minute: datetime = datetime.now()
        self._last_reset_hour: datetime = datetime.now()
        self._initialize()
    
    def _initialize(self) -> None:
        """初始化通知器（可被子类重写）"""
        pass
    
    @property
    def is_enabled(self) -> bool:
        """检查通知器是否启用"""
        return self.config.enabled
    
    def _check_rate_limit(self) -> bool:
        """检查速率限制
        
        Returns:
            是否可以发送
        """
        now = datetime.now()
        
        # 重置分钟计数
        if (now - self._last_reset_minute).total_seconds() >= 60:
            self._sent_count_minute = 0
            self._last_reset_minute = now
        
        # 重置小时计数
        if (now - self._last_reset_hour).total_seconds() >= 3600:
            self._sent_count_hour = 0
            self._last_reset_hour = now
        
        # 检查限制
        if self._sent_count_minute >= self.config.max_per_minute:
            logger.warning(f"通知器 {self.name} 达到每分钟发送限制")
            return False
        
        if self._sent_count_hour >= self.config.max_per_hour:
            logger.warning(f"通知器 {self.name} 达到每小时发送限制")
            return False
        
        return True
    
    def _increment_count(self) -> None:
        """增加发送计数"""
        self._sent_count_minute += 1
        self._sent_count_hour += 1
    
    def _can_send(self, message: NotificationMessage) -> bool:
        """检查是否可以发送消息
        
        Args:
            message: 通知消息
            
        Returns:
            是否可以发送
        """
        # 检查启用状态
        if not self.is_enabled:
            return False
        
        # 检查速率限制
        if not self._check_rate_limit():
            return False
        
        # 检查消息类型是否支持
        if message.message_type not in self.supported_types:
            return False
        
        # 检查优先级
        priority_order = {
            NotificationPriority.LOW: 0,
            NotificationPriority.NORMAL: 1,
            NotificationPriority.HIGH: 2,
            NotificationPriority.URGENT: 3,
        }
        
        msg_priority = priority_order.get(message.priority, 0)
        min_priority = priority_order.get(self.config.min_priority, 0)
        
        if msg_priority < min_priority:
            return False
        
        return True
    
    @abstractmethod
    async def send(self, message: NotificationMessage) -> bool:
        """发送消息
        
        Args:
            message: 通知消息
            
        Returns:
            是否发送成功
        """
        pass
    
    async def send_with_retry(self, message: NotificationMessage) -> bool:
        """带重试的发送
        
        Args:
            message: 通知消息
            
        Returns:
            是否发送成功
        """
        if not self._can_send(message):
            return False
        
        last_error = None
        
        for attempt in range(self.config.max_retries):
            try:
                success = await self.send(message)
                
                if success:
                    self._increment_count()
                    message.sent = True
                    message.sent_at = datetime.now()
                    logger.info(f"消息发送成功: {message.id}")
                    return True
                
            except Exception as e:
                last_error = str(e)
                logger.warning(f"消息发送失败 (尝试 {attempt + 1}/{self.config.max_retries}): {e}")
                
                # 等待后重试
                if attempt < self.config.max_retries - 1:
                    import asyncio
                    await asyncio.sleep(self.config.retry_delay)
        
        # 所有重试都失败
        message.error = last_error
        logger.error(f"消息发送最终失败: {message.id}, 错误: {last_error}")
        return False
    
    async def send_batch(self, messages: List[NotificationMessage]) -> Dict[str, bool]:
        """批量发送消息
        
        Args:
            messages: 消息列表
            
        Returns:
            消息ID到成功状态的映射
        """
        results = {}
        
        for message in messages:
            success = await self.send_with_retry(message)
            results[message.id] = success
        
        return results
    
    async def health_check(self) -> bool:
        """健康检查
        
        Returns:
            健康状态
        """
        return True
    
    def __repr__(self) -> str:
        return f"<{self.__class__.__name__} name={self.name} enabled={self.is_enabled}>"


class CompositeNotifier(BaseNotifier):
    """组合通知器
    
    可以将多个通知器组合在一起
    """
    
    def __init__(self, config: Optional[NotifierConfig] = None):
        super().__init__(config)
        self._notifiers: List[BaseNotifier] = []
    
    def add_notifier(self, notifier: BaseNotifier) -> None:
        """添加子通知器"""
        self._notifiers.append(notifier)
    
    def remove_notifier(self, name: str) -> None:
        """移除子通知器"""
        self._notifiers = [n for n in self._notifiers if n.name != name]
    
    async def send(self, message: NotificationMessage) -> bool:
        """发送消息到所有子通知器"""
        success = False
        
        for notifier in self._notifiers:
            if notifier.is_enabled:
                try:
                    result = await notifier.send_with_retry(message)
                    if result:
                        success = True
                except Exception as e:
                    logger.error(f"子通知器 {notifier.name} 发送失败: {e}")
        
        return success
    
    @property
    def notifiers(self) -> List[BaseNotifier]:
        """获取所有子通知器"""
        return self._notifiers.copy()
