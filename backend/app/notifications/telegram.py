"""
QuantFlow 通知模块 - Telegram 通知器

通过 Telegram Bot 发送消息和告警
"""

import os
import logging
from typing import Optional, Dict, Any, List
from datetime import datetime
from dataclasses import dataclass

import telegram
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes

from app.notifications.base import (
    BaseNotifier,
    NotifierConfig,
    NotificationMessage,
    NotificationType,
    NotificationPriority,
)
from app.analysis import Signal


logger = logging.getLogger(__name__)


class TelegramNotifier(BaseNotifier):
    """Telegram 通知器
    
    通过 Telegram Bot 发送消息和告警
    
    支持的功能：
    - 发送文本消息
    - 发送 Markdown/HTML 格式消息
    - 发送富媒体消息（包含按钮）
    - 处理 Inline Keyboard 回调
    - 群组支持
    """
    
    name = "telegram"
    
    def __init__(self, config: Optional[NotifierConfig] = None):
        """初始化 Telegram 通知器
        
        Args:
            config: 通知器配置
        """
        # Telegram 配置
        self.bot_token: Optional[str] = None
        self.chat_id: Optional[str] = None
        self.parse_mode: str = "Markdown"  # Markdown 或 HTML
        self.disable_web_preview: bool = False
        
        # Bot 实例
        self._bot: Optional[telegram.Bot] = None
        self._application: Optional[Application] = None
        
        # 回调处理
        self._callback_handlers: Dict[str, callable] = {}
        
        super().__init__(config)
    
    def _initialize(self) -> None:
        """初始化 Telegram 通知器"""
        # 从环境变量或配置获取 token
        self.bot_token = os.getenv("TELEGRAM_BOT_TOKEN") or self.config.parameters.get("bot_token")
        self.chat_id = os.getenv("TELEGRAM_CHAT_ID") or self.config.parameters.get("chat_id")
        self.parse_mode = self.config.parameters.get("parse_mode", "Markdown")
        self.disable_web_preview = self.config.parameters.get("disable_web_preview", False)
        
        if not self.bot_token:
            logger.warning("Telegram Bot Token 未配置")
            return
        
        if not self.chat_id:
            logger.warning("Telegram Chat ID 未配置")
            return
        
        # 创建 Bot 实例
        try:
            self._bot = telegram.Bot(token=self.bot_token)
            logger.info("Telegram 通知器初始化成功")
        except Exception as e:
            logger.error(f"Telegram Bot 初始化失败: {e}")
    
    @property
    def is_configured(self) -> bool:
        """检查是否已配置"""
        return bool(self.bot_token and self.chat_id)
    
    async def send(self, message: NotificationMessage) -> bool:
        """发送消息
        
        Args:
            message: 通知消息
            
        Returns:
            是否发送成功
        """
        if not self.is_configured:
            logger.error("Telegram 未配置，无法发送消息")
            return False
        
        try:
            # 根据消息类型选择发送方法
            if message.message_type == NotificationType.SIGNAL_ALERT:
                return await self._send_signal_message(message)
            elif message.message_type == NotificationType.PRICE_ALERT:
                return await self._send_price_alert(message)
            elif message.message_type == NotificationType.REPORT:
                return await self._send_report_message(message)
            else:
                return await self._send_text_message(message)
                
        except Exception as e:
            logger.error(f"Telegram 消息发送失败: {e}")
            return False
    
    async def _send_text_message(self, message: NotificationMessage) -> bool:
        """发送文本消息
        
        Args:
            message: 通知消息
            
        Returns:
            是否发送成功
        """
        text = self._format_text_message(message)
        
        result = await self._bot.send_message(
            chat_id=self.chat_id,
            text=text,
            parse_mode=self.parse_mode,
            disable_web_page_preview=self.disable_web_preview,
        )
        
        return result is not None
    
    async def _send_signal_message(self, message: NotificationMessage) -> bool:
        """发送信号告警消息
        
        Args:
            message: 通知消息
            
        Returns:
            是否发送成功
        """
        # 构建信号消息
        text = self._format_signal_message(message)
        
        # 创建按钮
        keyboard = self._create_signal_keyboard(message)
        
        if keyboard:
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            result = await self._bot.send_message(
                chat_id=self.chat_id,
                text=text,
                parse_mode=self.parse_mode,
                reply_markup=reply_markup,
            )
        else:
            result = await self._bot.send_message(
                chat_id=self.chat_id,
                text=text,
                parse_mode=self.parse_mode,
            )
        
        return result is not None
    
    async def _send_price_alert(self, message: NotificationMessage) -> bool:
        """发送价格告警消息
        
        Args:
            message: 通知消息
            
        Returns:
            是否发送成功
        """
        text = self._format_price_alert(message)
        
        keyboard = self._create_price_keyboard(message)
        
        if keyboard:
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            result = await self._bot.send_message(
                chat_id=self.chat_id,
                text=text,
                parse_mode=self.parse_mode,
                reply_markup=reply_markup,
            )
        else:
            result = await self._bot.send_message(
                chat_id=self.chat_id,
                text=text,
                parse_mode=self.parse_mode,
            )
        
        return result is not None
    
    async def _send_report_message(self, message: NotificationMessage) -> bool:
        """发送报告消息
        
        Args:
            message: 通知消息
            
        Returns:
            是否发送成功
        """
        text = self._format_report_message(message)
        
        # 如果有附件，发送文档
        if message.metadata.get("file_path"):
            await self._bot.send_document(
                chat_id=self.chat_id,
                document=message.metadata["file_path"],
                caption=text,
                parse_mode=self.parse_mode,
            )
            return True
        
        # 否则发送文本
        return await self._bot.send_message(
            chat_id=self.chat_id,
            text=text,
            parse_mode=self.parse_mode,
        ) is not None
    
    def _format_text_message(self, message: NotificationMessage) -> str:
        """格式化文本消息
        
        Args:
            message: 通知消息
            
        Returns:
            格式化的文本
        """
        # 添加优先级emoji
        priority_emoji = {
            NotificationPriority.LOW: "",
            NotificationPriority.NORMAL: "",
            NotificationPriority.HIGH: "",
            NotificationPriority.URGENT: "🚨",
        }
        
        emoji = priority_emoji.get(message.priority, "")
        
        if message.title:
            return f"{emoji}*{message.title}*\n\n{message.content}"
        else:
            return f"{emoji}{message.content}"
    
    def _format_signal_message(self, message: NotificationMessage) -> str:
        """格式化信号消息
        
        Args:
            message: 通知消息
            
        Returns:
            格式化的文本
        """
        # 获取信号数据
        signal_data = message.metadata.get("signal", {})
        
        # 方向emoji
        direction = signal_data.get("direction", "neutral")
        direction_emoji = {
            "bullish": "🟢",
            "bearish": "🔴",
            "neutral": "⚪",
        }
        
        # 信号类型
        signal_type = signal_data.get("signal_type", "unknown")
        
        # 构建消息
        lines = [
            f"{direction_emoji.get(direction, '')} *{signal_data.get('symbol', 'N/A')}* - {signal_data.get('stock_name', '')}",
            f"类型: {signal_type.replace('_', ' ').title()}",
            f"方向: {direction.title()}",
            f"置信度: {signal_data.get('confidence', 0) * 100:.1f}%",
            "",
            f"*{message.title}*",
            "",
            message.content,
        ]
        
        # 添加原因
        if signal_data.get("reason"):
            lines.extend(["", f"📊 分析: {signal_data['reason']}"])
        
        # 添加时间
        lines.extend(["", f"🕐 {message.timestamp.strftime('%Y-%m-%d %H:%M:%S')}"])
        
        return "\n".join(lines)
    
    def _format_price_alert(self, message: NotificationMessage) -> str:
        """格式化价格告警消息
        
        Args:
            message: 通知消息
            
        Returns:
            格式化的文本
        """
        price_data = message.metadata.get("price", {})
        
        symbol = price_data.get("symbol", "N/A")
        current_price = price_data.get("current_price", 0)
        target_price = price_data.get("target_price", 0)
        alert_type = price_data.get("alert_type", "above")
        
        emoji = "🚀" if alert_type == "above" else "📉"
        
        lines = [
            f"{emoji} *价格告警* - {symbol}",
            f"当前价格: ${current_price:.2f}",
            f"目标价格: ${target_price:.2f}",
            "",
            message.content,
        ]
        
        return "\n".join(lines)
    
    def _format_report_message(self, message: NotificationMessage) -> str:
        """格式化报告消息
        
        Args:
            message: 通知消息
            
        Returns:
            格式化的文本
        """
        lines = [
            f"📊 *{message.title}*",
            "",
            message.content,
        ]
        
        # 添加统计
        stats = message.metadata.get("stats", {})
        if stats:
            lines.extend(["", "📈 统计:"])
            for key, value in stats.items():
                lines.append(f"  • {key}: {value}")
        
        return "\n".join(lines)
    
    def _create_signal_keyboard(
        self,
        message: NotificationMessage
    ) -> Optional[List[List[InlineKeyboardButton]]]:
        """创建信号消息的按钮
        
        Args:
            message: 通知消息
            
        Returns:
            按钮列表
        """
        signal_data = message.metadata.get("signal", {})
        symbol = signal_data.get("symbol", "")
        
        if not symbol:
            return None
        
        keyboard = [
            [
                InlineKeyboardButton("📈 查看详情", callback_data=f"signal_detail_{symbol}"),
                InlineKeyboardButton("⭐ 加入自选", callback_data=f"add_watchlist_{symbol}"),
            ],
            [
                InlineKeyboardButton("✅ 确认", callback_data=f"confirm_{symbol}"),
                InlineKeyboardButton("❌ 忽略", callback_data=f"dismiss_{symbol}"),
            ],
        ]
        
        return keyboard
    
    def _create_price_keyboard(
        self,
        message: NotificationMessage
    ) -> Optional[List[List[InlineKeyboardButton]]]:
        """创建价格告警消息的按钮
        
        Args:
            message: 通知消息
            
        Returns:
            按钮列表
        """
        price_data = message.metadata.get("price", {})
        symbol = price_data.get("symbol", "")
        
        if not symbol:
            return None
        
        keyboard = [
            [
                InlineKeyboardButton("📊 查看图表", callback_data=f"chart_{symbol}"),
                InlineKeyboardButton("⚙️ 设置提醒", callback_data=f"set_alert_{symbol}"),
            ],
        ]
        
        return keyboard
    
    def register_callback(self, action: str, handler: callable) -> None:
        """注册回调处理函数
        
        Args:
            action: 操作名称
            handler: 处理函数
        """
        self._callback_handlers[action] = handler
    
    async def handle_callback(self, callback_data: str) -> str:
        """处理回调
        
        Args:
            callback_data: 回调数据
            
        Returns:
            响应消息
        """
        parts = callback_data.split("_", 1)
        
        if len(parts) < 2:
            return "无效的回调数据"
        
        action = parts[0]
        value = parts[1]
        
        handler = self._callback_handlers.get(action)
        
        if handler:
            try:
                return await handler(value)
            except Exception as e:
                logger.error(f"回调处理失败: {e}")
                return f"处理失败: {e}"
        
        return f"未知的操作: {action}"
    
    async def send_to_chat(self, chat_id: str, message: NotificationMessage) -> bool:
        """发送到指定聊天
        
        Args:
            chat_id: 聊天 ID
            message: 通知消息
            
        Returns:
            是否发送成功
        """
        if not self.is_configured:
            return False
        
        try:
            text = self._format_text_message(message)
            
            result = await self._bot.send_message(
                chat_id=chat_id,
                text=text,
                parse_mode=self.parse_mode,
            )
            
            return result is not None
            
        except Exception as e:
            logger.error(f"发送消息到 {chat_id} 失败: {e}")
            return False
    
    async def health_check(self) -> bool:
        """健康检查
        
        Returns:
            健康状态
        """
        if not self.is_configured:
            return False
        
        try:
            # 尝试获取 Bot 信息
            bot_info = await self._bot.get_me()
            logger.info(f"Telegram Bot 健康: {bot_info.name}")
            return True
        except Exception as e:
            logger.error(f"Telegram 健康检查失败: {e}")
            return False
    
    async def get_chat_info(self, chat_id: Optional[str] = None) -> Dict[str, Any]:
        """获取聊天信息
        
        Args:
            chat_id: 聊天 ID，默认使用配置的 chat_id
            
        Returns:
            聊天信息
        """
        target_chat_id = chat_id or self.chat_id
        
        if not target_chat_id:
            return {}
        
        try:
            chat = await self._bot.get_chat(target_chat_id)
            return {
                "id": chat.id,
                "title": chat.title,
                "type": chat.type,
                "username": chat.username,
                "first_name": chat.first_name,
                "last_name": chat.last_name,
            }
        except Exception as e:
            logger.error(f"获取聊天信息失败: {e}")
            return {}
    
    @staticmethod
    def create_from_signal(signal: Signal) -> NotificationMessage:
        """从信号创建通知消息
        
        Args:
            signal: 信号对象
            
        Returns:
            通知消息
        """
        return NotificationMessage(
            title=signal.title,
            content=signal.description,
            message_type=NotificationType.SIGNAL_ALERT,
            priority=NotificationPriority.HIGH if signal.confidence >= 0.8 else NotificationPriority.NORMAL,
            metadata={"signal": signal.to_dict()},
        )
