"""
QuantFlow AI 模块 - LLM 网关

统一的 LLM 接入入口，支持多种模型提供商
"""

import os
import asyncio
import logging
from typing import Optional, Dict, Any, List, Union, Callable
from dataclasses import dataclass
from abc import ABC, abstractmethod

from langchain_openai import ChatOpenAI
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage, AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain.callbacks.base import AsyncCallbackHandler

from app.ai.llm.config import LLMConfig, LLMProvider


logger = logging.getLogger(__name__)


# 异步回调处理器
class AsyncTokenCallbackHandler(AsyncCallbackHandler):
    """异步 token 回调处理器"""
    
    def __init__(self, callback: Optional[Callable] = None):
        self.callback = callback
        self.tokens = []
    
    async def on_chat_model_start(self, *args, **kwargs):
        self.tokens = []
    
    async def on_llm_new_token(self, token: str, **kwargs):
        self.tokens.append(token)
        if self.callback:
            asyncio.create_task(self.callback(token))


class LLMProviderAdapter(ABC):
    """LLM 提供商适配器基类"""
    
    @abstractmethod
    def create_client(self, config: LLMConfig) -> ChatOpenAI:
        """创建 LLM 客户端"""
        pass
    
    @abstractmethod
    def get_base_url(self, config: LLMConfig) -> str:
        """获取 API 基础 URL"""
        pass


class OpenAIAdapter(LLMProviderAdapter):
    """OpenAI 适配器"""
    
    def create_client(self, config: LLMConfig) -> ChatOpenAI:
        return ChatOpenAI(
            model=config.model,
            api_key=config.api_key,
            base_url=self.get_base_url(config),
            temperature=config.temperature,
            max_tokens=config.max_tokens,
            top_p=config.top_p,
            frequency_penalty=config.frequency_penalty,
            presence_penalty=config.presence_penalty,
            timeout=config.timeout,
            max_retries=config.max_retries,
        )
    
    def get_base_url(self, config: LLMConfig) -> str:
        return config.base_url or "https://api.openai.com/v1"


class DeepSeekAdapter(LLMProviderAdapter):
    """DeepSeek 适配器"""
    
    def create_client(self, config: LLMConfig) -> ChatOpenAI:
        # DeepSeek 兼容 OpenAI API
        return ChatOpenAI(
            model=config.model or "deepseek-chat",
            api_key=config.api_key,
            base_url=self.get_base_url(config),
            temperature=config.temperature,
            max_tokens=config.max_tokens,
        )
    
    def get_base_url(self, config: LLMConfig) -> str:
        return config.base_url or "https://api.deepseek.com/v1"


class AnthropicAdapter(LLMProviderAdapter):
    """Anthropic 适配器（通过 OpenAI 兼容接口）"""
    
    def create_client(self, config: LLMConfig) -> ChatOpenAI:
        # 需要使用第三方兼容客户端
        # 这里只是占位，实际需要配置正确的 base_url
        return ChatOpenAI(
            model=config.model,
            api_key=config.api_key,
            base_url=self.get_base_url(config),
            temperature=config.temperature,
            max_tokens=config.max_tokens,
        )
    
    def get_base_url(self, config: LLMConfig) -> str:
        # Anthropic 通过 API 代理服务使用
        return config.base_url or "https://api.anthropic.com/v1"


class LocalAdapter(LLMProviderAdapter):
    """本地模型适配器（vLLM/Ollama）"""
    
    def create_client(self, config: LLMConfig) -> ChatOpenAI:
        return ChatOpenAI(
            model=config.model or "llama3",
            api_key="not-needed",  # 本地部署不需要 API Key
            base_url=self.get_base_url(config),
            temperature=config.temperature,
            max_tokens=config.max_tokens,
        )
    
    def get_base_url(self, config: LLMConfig) -> str:
        return config.base_url or "http://localhost:8000/v1"


class AzureAdapter(LLMProviderAdapter):
    """Azure OpenAI 适配器"""
    
    def create_client(self, config: LLMConfig) -> ChatOpenAI:
        return ChatOpenAI(
            model=config.model,
            api_key=config.api_key,
            base_url=self.get_base_url(config),
            temperature=config.temperature,
            max_tokens=config.max_tokens,
            api_version="2024-02-01",
        )
    
    def get_base_url(self, config: LLMConfig) -> str:
        # Azure 格式: https://{resource}.openai.azure.com/openai/deployments/{deployment}
        return config.base_url


# 提供商适配器映射
PROVIDER_ADAPTERS: Dict[str, LLMProviderAdapter] = {
    "openai": OpenAIAdapter(),
    "deepseek": DeepSeekAdapter(),
    "anthropic": AnthropicAdapter(),
    "moonshot": OpenAIAdapter(),  # Moonshot 兼容 OpenAI
    "local": LocalAdapter(),
    "azure": AzureAdapter(),
}


class LLMGateway:
    """LLM 网关
    
    统一的 LLM 接入入口，支持多种模型提供商
    """
    
    def __init__(self, config: Optional[LLMConfig] = None):
        """初始化 LLM 网关
        
        Args:
            config: LLM 配置，如果为 None 则从环境变量加载
        """
        self.config = config or LLMConfig.from_env()
        self._client: Optional[ChatOpenAI] = None
        self._fallback_client: Optional[ChatOpenAI] = None
        self._initialize()
    
    def _initialize(self) -> None:
        """初始化 LLM 客户端"""
        adapter = PROVIDER_ADAPTERS.get(
            self.config.provider.lower(),
            OpenAIAdapter()
        )
        
        self._client = adapter.create_client(self.config)
        logger.info(f"LLM 网关初始化完成: {self.config.provider}/{self.config.model}")
        
        # 初始化备用客户端
        if self.config.fallback_provider:
            fallback_config = LLMConfig(
                provider=self.config.fallback_provider,
                model=self.config.fallback_model or self.config.model,
                api_key=self.config.api_key,
                base_url=self._get_fallback_base_url(),
                temperature=self.config.temperature,
                max_tokens=self.config.max_tokens,
            )
            fallback_adapter = PROVIDER_ADAPTERS.get(
                fallback_config.provider.lower(),
                OpenAIAdapter()
            )
            self._fallback_client = fallback_adapter.create_client(fallback_config)
            logger.info(f"备用 LLM 已配置: {fallback_config.provider}/{fallback_config.model}")
    
    def _get_fallback_base_url(self) -> str:
        """获取备用客户端的 base_url"""
        provider = self.config.fallback_provider
        if provider == "deepseek":
            return "https://api.deepseek.com/v1"
        elif provider == "local":
            return "http://localhost:8000/v1"
        return "https://api.openai.com/v1"
    
    @property
    def client(self) -> ChatOpenAI:
        """获取主 LLM 客户端"""
        if not self._client:
            self._initialize()
        return self._client
    
    @property
    def fallback_client(self) -> Optional[ChatOpenAI]:
        """获取备用 LLM 客户端"""
        return self._fallback_client
    
    async def chat(
        self,
        messages: List[Union[str, BaseMessage]],
        **kwargs
    ) -> str:
        """发送聊天请求
        
        Args:
            messages: 消息列表
            **kwargs: 其他参数
            
        Returns:
            生成的回复文本
        """
        # 转换消息格式
        langchain_messages = self._convert_messages(messages)
        
        try:
            response = await self.client.ainvoke(langchain_messages, **kwargs)
            return response.content
        
        except Exception as e:
            logger.warning(f"主模型调用失败: {e}")
            
            if self._fallback_client:
                logger.info("尝试使用备用模型...")
                try:
                    response = await self._fallback_client.ainvoke(langchain_messages, **kwargs)
                    return response.content
                except Exception as e2:
                    logger.error(f"备用模型也失败: {e2}")
            
            raise
    
    async def chat_with_stream(
        self,
        messages: List[Union[str, BaseMessage]],
        callback: Optional[Callable] = None,
        **kwargs
    ) -> str:
        """流式聊天请求
        
        Args:
            messages: 消息列表
            callback: token 回调函数
            **kwargs: 其他参数
            
        Returns:
            生成的回复文本
        """
        langchain_messages = self._convert_messages(messages)
        
        handler = AsyncTokenCallbackHandler(callback) if callback else None
        
        try:
            if handler:
                response = await self.client.ainvoke(
                    langchain_messages,
                    callbacks=[handler],
                    **kwargs
                )
            else:
                response = await self.client.ainvoke(langchain_messages, **kwargs)
            
            return response.content
        
        except Exception as e:
            logger.error(f"流式调用失败: {e}")
            raise
    
    def _convert_messages(
        self,
        messages: List[Union[str, BaseMessage]]
    ) -> List[BaseMessage]:
        """转换消息格式
        
        Args:
            messages: 原始消息列表
            
        Returns:
            LangChain 消息列表
        """
        result = []
        
        for msg in messages:
            if isinstance(msg, str):
                result.append(HumanMessage(content=msg))
            elif isinstance(msg, dict):
                role = msg.get("role", "user")
                content = msg.get("content", "")
                if role == "system":
                    result.append(SystemMessage(content=content))
                elif role == "assistant":
                    result.append(AIMessage(content=content))
                else:
                    result.append(HumanMessage(content=content))
            elif isinstance(msg, BaseMessage):
                result.append(msg)
        
        return result
    
    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> str:
        """简化的生成接口
        
        Args:
            prompt: 用户提示
            system_prompt: 系统提示
            **kwargs: 其他参数
            
        Returns:
            生成的文本
        """
        messages = []
        
        if system_prompt:
            messages.append(SystemMessage(content=system_prompt))
        
        messages.append(HumanMessage(content=prompt))
        
        return await self.chat(messages, **kwargs)
    
    async def health_check(self) -> bool:
        """健康检查
        
        Returns:
            是否健康
        """
        try:
            # 发送一个简单的测试请求
            response = await self.generate("Hello", system_prompt="You are a helpful assistant.")
            return bool(response)
        except Exception as e:
            logger.error(f"LLM 健康检查失败: {e}")
            return False
    
    def get_config_info(self) -> Dict[str, Any]:
        """获取配置信息（隐藏敏感信息）"""
        return {
            "provider": self.config.provider,
            "model": self.config.model,
            "base_url": self.config.base_url,
            "temperature": self.config.temperature,
            "max_tokens": self.config.max_tokens,
            "has_fallback": self._fallback_client is not None,
        }
    
    def __repr__(self) -> str:
        return f"<LLMGateway provider={self.config.provider} model={self.config.model}>"


# 全局 LLM 网关实例
_global_gateway: Optional[LLMGateway] = None


def get_llm_gateway() -> LLMGateway:
    """获取全局 LLM 网关实例"""
    global _global_gateway
    if _global_gateway is None:
        _global_gateway = LLMGateway()
    return _global_gateway


def set_llm_gateway(gateway: LLMGateway) -> None:
    """设置全局 LLM 网关实例"""
    global _global_gateway
    _global_gateway = gateway
