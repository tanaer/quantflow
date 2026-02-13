"""
QuantFlow AI 模块 - Agent Swarm 动态协作框架

支持动态 Agent 发现、灵活组网、对等协作
参考 OpenAI Swarm 思想实现
"""

import asyncio
import logging
from typing import Dict, Any, List, Optional, Set, Callable
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

from app.ai.llm.gateway import LLMGateway, get_llm_gateway
from app.ai.llm.config import AgentConfig


logger = logging.getLogger(__name__)


class AgentState(Enum):
    """Agent 状态"""
    IDLE = "idle"           # 空闲
    THINKING = "thinking"   # 思考中
    WORKING = "working"    #工作中
    WAITING = "waiting"    # 等待中
    DONE = "done"          # 完成


@dataclass
class Message:
    """Agent 间消息"""
    id: str
    sender: str
    receiver: str  # "broadcast" 表示广播
    content: str
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TaskResult:
    """任务结果"""
    agent_name: str
    result: Any
    success: bool
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


class SwarmAgent:
    """Swarm Agent
    
    动态协作的基本单元，可以：
    - 自主处理任务
    - 招募其他 Agent
    - 向其他 Agent 请求帮助
    - 广播消息
    """
    
    def __init__(
        self,
        name: str,
        description: str,
        instructions: str,
        llm_gateway: LLMGateway,
        tools: List[Any] = None,
        context: Dict[str, Any] = None
    ):
        self.name = name
        self.description = description
        self.instructions = instructions
        self.llm_gateway = llm_gateway
        self.tools = tools or []
        self.context = context or {}
        
        self.state = AgentState.IDLE
        self.swarm = None  # 所属 Swarm
        
        # 消息队列
        self.message_queue: asyncio.Queue = asyncio.Queue()
        
        # 协作历史
        self.collaborations: List[Dict[str, Any]] = []
    
    async def process(self, task: str, context: Dict[str, Any] = None) -> TaskResult:
        """处理任务
        
        Args:
            task: 任务描述
            context: 上下文
            
        Returns:
            任务结果
        """
        self.state = AgentState.THINKING
        
        try:
            # 准备上下文
            ctx = {**self.context, **(context or {})}
            
            # 构建提示词
            prompt = self._build_prompt(task, ctx)
            
            # 判断是否需要招募其他 Agent
            needs_help = await self._check_needs_help(task, ctx)
            
            if needs_help:
                # 招募其他 Agent
                recruited = await self._recruit_agents(task, ctx)
                
                # 并行执行
                results = await self._execute_with_collaboration(task, ctx, recruited)
                
                # 整合结果
                final_result = self._integrate_results(task, results)
            else:
                # 独立执行
                final_result = await self._execute_directly(task, ctx)
            
            self.state = AgentState.DONE
            return TaskResult(
                agent_name=self.name,
                result=final_result,
                success=True,
                metadata={"needs_help": needs_help}
            )
            
        except Exception as e:
            self.state = AgentState.DONE
            logger.error(f"Agent {self.name} 处理任务失败: {e}")
            return TaskResult(
                agent_name=self.name,
                result=None,
                success=False,
                error=str(e)
            )
    
    def _build_prompt(self, task: str, context: Dict[str, Any]) -> str:
"""构建提示词"""
        ctx_str = "\n".join([f"- {k}: {v}" for k, v in context.items()])
        
        return f"""你是 {self.name}。

## 角色描述
{self.description}

## 指令
{self.instructions}

## 当前上下文
{ctx_str}

## 任务
{task}

请直接给出处理结果，不需要解释过程。"""
    
    async def _check_needs_help(self, task: str, context: Dict[str, Any]) -> bool:
        """判断是否需要招募其他 Agent"""
        if not self.swarm or len(self.swarm.agents) <= 1:
            return False
        
        prompt = f"""判断以下任务是否需要其他专业 Agent 协助完成：

任务: {task}

当前 Agent: {self.name} ({self.description})

请只回答 "需要" 或 "不需要"，不要其他内容。"""
        
        response = await self.llm_gateway.generate(
            prompt=prompt,
            system_prompt="你是一个任务分析助手",
            temperature=0.1,
            max_tokens=50
        )
        
        return "需要" in response
    
    async def _recruit_agents(
        self, 
        task: str, 
        context: Dict[str, Any]
    ) -> List["SwarmAgent"]:
        """招募合适的 Agent"""
        if not self.swarm:
            return []
        
        prompt = f"""从以下 Agent 列表中选择最适合协助完成此任务的 Agent：

任务: {task}

可用 Agent:
"""
        
        for name, agent in self.swarm.agents.items():
            if name != self.name:
                prompt += f"- {name}: {agent.description}\n"
        
        prompt += "\n请列出需要招募的 Agent 名称，用逗号分隔。如果不需要其他 Agent，请回复 \"无\"。"
        
        response = await self.llm_gateway.generate(
            prompt=prompt,
            system_prompt="你是一个任务分配助手",
            temperature=0.1,
            max_tokens=100
        )
        
        # 解析响应
        recruited = []
        if "无" not in response:
            names = [n.strip() for n in response.split(",")]
            for name in names:
                if name in self.swarm.agents:
                    recruited.append(self.swarm.agents[name])
        
        return recruited
    
    async def _execute_with_collaboration(
        self,
        task: str,
        context: Dict[str, Any],
        collaborators: List["SwarmAgent"]
    ) -> List[TaskResult]:
        """协作执行任务"""
        # 分解任务
        subtasks = await self._decompose_task(task, len(collaborators))
        
        # 并行执行
        tasks = []
        for i, agent in enumerate(collaborators):
            if i < len(subtasks):
                tasks.append(agent.process(subtasks[i], context))
            else:
                tasks.append(agent.process(task, context))
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # 处理结果
        task_results = []
        for result in results:
            if isinstance(result, Exception):
                task_results.append(TaskResult(
                    agent_name="unknown",
                    result=None,
                    success=False,
                    error=str(result)
                ))
            else:
                task_results.append(result)
        
        return task_results
    
    async def _decompose_task(self, task: str, num_parts: int) -> List[str]:
        """分解任务"""
        prompt = f"""将以下任务分解为 {num_parts} 个子任务：

{task}

请列出每个子任务，用换行分隔。"""
        
        response = await self.llm_gateway.generate(
            prompt=prompt,
            system_prompt="你是一个任务分解助手",
            temperature=0.2,
            max_tokens=500
        )
        
        subtasks = [s.strip() for s in response.split("\n") if s.strip()]
        
        # 确保数量足够
        while len(subtasks) < num_parts:
            subtasks.append(task)
        
        return subtasks[:num_parts]
    
    async def _execute_directly(self, task: str, context: Dict[str, Any]) -> Any:
        """直接执行任务"""
        response = await self.llm_gateway.generate(
            prompt=task,
            system_prompt=self.instructions,
            temperature=0.3,
            max_tokens=4000
        )
        
        return response
    
    def _integrate_results(self, task: str, results: List[TaskResult]) -> Any:
        """整合结果"""
        # 记录协作历史
        self.collaborations.append({
            "task": task,
            "results": [r.agent_name for r in results],
            "timestamp": datetime.now().isoformat()
        })
        
        # 简单整合
        successful = [r for r in results if r.success]
        
        if not successful:
            return "所有子任务均失败"
        
        if len(successful) == 1:
            return successful[0].result
        
        # 多结果整合
        return "\n\n".join([
            f"## {r.agent_name} 的结果:\n{r.result}"
            for r in successful
        ])
    
    async def send_message(self, message: Message) -> None:
        """发送消息给其他 Agent"""
        if message.receiver == "broadcast":
            # 广播
            if self.swarm:
                for agent in self.swarm.agents.values():
                    if agent.name != self.name:
                        await agent.receive_message(message)
        elif self.swarm and message.receiver in self.swarm.agents:
            # 发送给特定 Agent
            await self.swarm.agents[message.receiver].receive_message(message)
    
    async def receive_message(self, message: Message) -> None:
        """接收消息"""
        await self.message_queue.put(message)
    
    async def get_messages(self) -> List[Message]:
        """获取所有消息"""
        messages = []
        while not self.message_queue.empty():
            messages.append(await self.message_queue.get())
        return messages
    
    def __repr__(self) -> str:
        return f"<SwarmAgent {self.name} state={self.state.value}>"


class AgentSwarm:
    """Agent Swarm
    
    动态 Agent 协作网络，特点：
    - 无中心调度，Agent 自主协作
    - 动态发现和招募
    - 消息驱动的事件流
    - 可扩展性强
    """
    
    def __init__(
        self,
        name: str,
        llm_gateway: Optional[LLMGateway] = None,
        on_message: Optional[Callable] = None
    ):
        self.name = name
        self.llm_gateway = llm_gateway or get_llm_gateway()
        self.on_message = on_message
        
        # Agent 注册表
        self.agents: Dict[str, SwarmAgent] = {}
        
        # 消息总线
        self.message_bus: asyncio.Queue = asyncio.Queue()
        
        # 任务历史
        self.task_history: List[Dict[str, Any]] = []
        
        # 运行状态
        self.is_running = False
    
    def register_agent(
        self,
        name: str,
        description: str,
        instructions: str,
        tools: List[Any] = None,
        context: Dict[str, Any] = None
    ) -> SwarmAgent:
        """注册 Agent"""
        agent = SwarmAgent(
            name=name,
            description=description,
            instructions=instructions,
            llm_gateway=self.llm_gateway,
            tools=tools,
            context=context
        )
        
        agent.swarm = self
        self.agents[name] = agent
        
        logger.info(f"Swarm {self.name} 注册 Agent: {name}")
        
        return agent
    
    def unregister_agent(self, name: str) -> None:
        """注销 Agent"""
        if name in self.agents:
            self.agents[name].swarm = None
            del self.agents[name]
            logger.info(f"Swarm {self.name} 注销 Agent: {name}")
    
    async def run(
        self,
        task: str,
        context: Dict[str, Any] = None,
        initial_agent: Optional[str] = None
    ) -> Dict[str, Any]:
        """运行 Swarm 任务
        
        Args:
            task: 任务描述
            context: 初始上下文
            initial_agent: 初始 Agent（默认选择最合适的）
            
        Returns:
            任务结果
        """
        self.is_running = True
        start_time = datetime.now()
        
        # 选择初始 Agent
        if not initial_agent:
            initial_agent = await self._select_best_agent(task)
        
        if not initial_agent or initial_agent not in self.agents:
            return {
                "success": False,
                "error": "没有可用的 Agent"
            }
        
        # 记录任务
        task_id = f"task_{datetime.now().strftime('%Y%m%d%H%M%S')}"
        task_record = {
            "id": task_id,
            "task": task,
            "start_time": start_time.isoformat(),
            "agents_used": [],
            "status": "running"
        }
        
        # 执行任务
        result = await self._execute_task(
            initial_agent,
            task,
            context or {}
        )
        
        # 记录完成
        task_record["end_time"] = datetime.now().isoformat()
        task_record["duration"] = (datetime.now() - start_time).total_seconds()
        task_record["result"] = result.to_dict() if hasattr(result, 'to_dict') else result
        task_record["status"] = "completed" if result.success else "failed"
        
        self.task_history.append(task_record)
        
        self.is_running = False
        
        return {
            "success": result.success,
            "task_id": task_id,
            "result": result.result,
            "agent": result.agent_name,
            "duration": task_record["duration"],
            "metadata": result.metadata
        }
    
    async def _select_best_agent(self, task: str) -> Optional[str]:
        """选择最合适的 Agent"""
        if not self.agents:
            return None
        
        if len(self.agents) == 1:
            return list(self.agents.keys())[0]
        
        # 让 LLM 选择
        prompt = f"""从以下 Agent 中选择最适合完成此任务的：

任务: {task}

Agent 列表:
"""
        
        for name, agent in self.agents.items():
            prompt += f"- {name}: {agent.description}\n"
        
        prompt += "\n请只回复 Agent 名称，不要其他内容。"
        
        response = await self.llm_gateway.generate(
            prompt=prompt,
            system_prompt="你是一个任务分配助手",
            temperature=0.1,
            max_tokens=50
        )
        
        # 解析响应
        for name in self.agents.keys():
            if name.lower() in response.lower():
                return name
        
        # 默认返回第一个
        return list(self.agents.keys())[0]
    
    async def _execute_task(
        self,
        agent_name: str,
        task: str,
        context: Dict[str, Any]
    ) -> TaskResult:
        """执行任务"""
        agent = self.agents[agent_name]
        
        logger.info(f"Swarm {self.name} 开始执行: {task} (Agent: {agent_name})")
        
        result = await agent.process(task, context)
        
        logger.info(f"Swarm {self.name} 执行完成: {result.success}")
        
        return result
    
    async def broadcast(
        self,
        message: str,
        sender: str,
        timeout: float = 30.0
    ) -> Dict[str, Any]:
        """广播消息
        
        Args:
            message: 消息内容
            sender: 发送者
            timeout: 超时时间
            
        Returns:
            收集到的响应
        """
        msg = Message(
            id=f"msg_{datetime.now().strftime('%Y%m%d%H%M%S')}",
            sender=sender,
            receiver="broadcast",
            content=message
        )
        
        # 发送广播
        for agent in self.agents.values():
            if agent.name != sender:
                await agent.receive_message(msg)
        
        # 等待响应
        responses = {}
        
        async def collect(agent_name: str):
            agent = self.agents.get(agent_name)
            if not agent:
                return
            
            try:
                # 等待消息
                await asyncio.sleep(2)
                messages = await agent.get_messages()
                
                if messages:
                    responses[agent_name] = messages[0].content
            except Exception:
                pass
        
        # 并行等待
        tasks = [collect(name) for name in self.agents.keys() if name != sender]
        
        try:
            await asyncio.wait_for(asyncio.gather(*tasks), timeout=timeout)
        except asyncio.TimeoutError:
            pass
        
        return responses
    
    def get_status(self) -> Dict[str, Any]:
        """获取 Swarm 状态"""
        return {
            "name": self.name,
            "is_running": self.is_running,
            "agents": {
                name: {
                    "description": agent.description,
                    "state": agent.state.value,
                    "collaborations": len(agent.collaborations)
                }
                for name, agent in self.agents.items()
            },
            "total_tasks": len(self.task_history),
            "completed_tasks": sum(1 for t in self.task_history if t["status"] == "completed")
        }
    
    def __repr__(self) -> str:
        return f"<AgentSwarm {self.name} agents={len(self.agents)}>"


# 预设的投资分析 Swarm
class InvestmentAnalysisSwarm(AgentSwarm):
    """投资分析 Swarm
    
    预设的投资分析 Agent 协作网络
    """
    
    def __init__(self, llm_gateway: Optional[LLMGateway] = None):
        super().__init__("InvestmentAnalysis", llm_gateway)
        
        # 注册预设 Agent
        self._register_preset_agents()
    
    def _register_preset_agents(self) -> None:
        """注册预设 Agent"""
        
        # 1. 任务协调员
        self.register_agent(
            name="Coordinator",
            description="任务协调员，负责分析任务需求并分发给专业 Agent",
            instructions="""你是一个专业的投资分析项目协调员。
你的职责是：
1. 理解用户的分析需求
2. 判断需要哪些专业 Agent 协助
3. 招募合适的 Agent 并协调他们完成分析
4. 整合所有结果并给出最终建议

根据任务类型，你可能需要招募：
- MarketAnalyst: 市场情报分析
- FinancialAnalyst: 财务数据分析
- TechAnalyst: 技术分析
- RiskAnalyst: 风险评估
- ReportWriter: 报告撰写
"""
        )
        
        # 2. 市场分析师
        self.register_agent(
            name="MarketAnalyst",
            description="市场情报分析师，负责分析宏观经济、行业趋势、市场情绪",
            instructions="""你是一个专业的金融市场分析师。
你的职责是：
1. 分析宏观经济环境（利率、通胀、GDP等）
2. 跟踪行业趋势和动态
3. 评估市场情绪和资金流向
4. 识别影响股价的关键事件

请用专业但易懂的语言进行分析。"""
        )
        
        # 3. 财务分析师
        self.register_agent(
            name="FinancialAnalyst",
            description="财务数据分析师，负责分析公司财务报表、估值指标",
            instructions="""你是一个专业的财务分析师。
你的职责是：
1. 分析公司财务报表（营收、利润、现金流）
2. 计算估值指标（PE、PB、DCF等）
3. 与行业平均水平对比
4. 识别财务风险和亮点

请给出具体的数值分析和结论。"""
        )
        
        # 4. 技术分析师
        self.register_agent(
            name="TechAnalyst",
            description="技术分析师，负责分析价格走势、技术形态、交易信号",
            instructions="""你是一个专业的技术分析师。
你的职责是：
1. 分析价格趋势和均线
2. 识别技术形态（头肩顶、双底等）
3. 寻找支撑位和阻力位
4. 给出交易建议

请结合具体的技术指标进行分析。"""
        )
        
        # 5. 风险评估师
        self.register_agent(
            name="RiskAnalyst",
            description="风险评估师，负责识别和评估投资风险",
            instructions="""你是一个专业的风险评估专家。
你的职责是：
1. 识别投资标的的潜在风险
2. 评估风险的严重程度
3. 提供风险缓解建议
4. 给出风险评级

请全面评估风险，给出高/中/低的风险评级。"""
        )
        
        # 6. 报告撰写员
        self.register_agent(
            name="ReportWriter",
            description="投资报告撰写员，负责整合分析结果生成专业报告",
            instructions="""你是一个专业的投资研究报告撰写人。
你的职责是：
1. 整合所有专业分析结果
2. 撰写结构清晰的投资报告
3. 保持客观专业的语调
4. 给出明确的投资建议

报告结构：
1. 执行摘要
2. 市场概况
3. 基本面分析
4. 技术面分析
5. 风险评估
6. 投资建议

请使用 Markdown 格式。"""
        )


# 全局 Swarm 实例
_swarm_instance: Optional[AgentSwarm] = None


def get_investment_swarm() -> InvestmentAnalysisSwarm:
    """获取投资分析 Swarm"""
    global _swarm_instance
    if _swarm_instance is None:
        _swarm_instance = InvestmentAnalysisSwarm()
    return _swarm_instance


def create_custom_swarm(
    name: str,
    agents: List[Dict[str, str]],
    llm_gateway: Optional[LLMGateway] = None
) -> AgentSwarm:
    """创建自定义 Swarm
    
    Args:
        name: Swarm 名称
        agents: Agent 配置列表 [{"name": "...", "description": "...", "instructions": "..."}]
        llm_gateway: LLM 网关
        
    Returns:
        AgentSwarm 实例
    """
    swarm = AgentSwarm(name, llm_gateway)
    
    for agent_config in agents:
        swarm.register_agent(**agent_config)
    
    return swarm
